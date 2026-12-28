"""El buffer local: lo que falta escribir en la base, en orden y en disco (Vista 4 §4).

Una operación sale de la cola recién cuando la base la confirmó. Si se corta internet o se cae el
programa queda guardada, y al volver se manda de nuevo: repetirla no duplica, porque todas pisan la
misma fila o el mismo archivo (ADR-046, ADR-055).

Guarda además qué sesiones abrió este host y no cerró, que son las que cierra al arrancar (ADR-049).
Es un archivo SQLite que toma un solo proceso: dos a la vez mandarían lo mismo, y el segundo daría
por sucia la sesión que el primero está grabando.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import sqlite3
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

log = logging.getLogger(__name__)

Tipo = Literal["upsert", "actualizar", "subir"]


@dataclass(frozen=True)
class Operacion:
    tipo: Tipo
    destino: str  # la tabla, o la ruta en el storage
    datos: Any  # filas; o {"id", "valores"}; o el archivo local
    n: int = 0


@dataclass(frozen=True)
class SesionAbierta:
    id: str
    ultimo_us: int  # hora del último dato encolado
    recta: dict[str, Any]  # las columnas clock_* con la última recta


class Reintentable(Exception):
    """Falló el camino, no el dato: la misma operación, más tarde, anda."""


class Rechazada(Exception):
    """La base la entendió y dijo que no: repetirla da lo mismo."""

    def __init__(self, mensaje: str, codigo: str = "") -> None:
        self.codigo = codigo  # el de Postgres, PostgREST o HTTP
        super().__init__(mensaje)


class EnUso(Exception):
    """Otro host tiene tomada la carpeta de datos."""


class Cola:
    def __init__(self, archivo: Path) -> None:
        archivo.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(archivo, timeout=0)
        try:
            self._db.execute("pragma locking_mode = exclusive")
            # Con el diario en modo wal no se espera al disco en cada operación. Un corte de luz puede
            # perder las últimas, igual que perdería lo que todavía estaba en memoria.
            self._db.execute("pragma journal_mode = wal")
            self._db.execute("pragma synchronous = normal")
            self._db.executescript("""
                begin exclusive;
                create table if not exists pendientes (
                  n integer primary key autoincrement,
                  tipo text not null, destino text not null, datos text not null,
                  error text  -- la base la rechazó: queda apartada para revisarla
                );
                create table if not exists abiertas (id text primary key, ultimo_us integer not null, recta text not null);
                commit;
            """)
        except sqlite3.OperationalError as e:
            self._db.close()
            raise EnUso(f"ya hay un host usando {archivo.parent}: cerrarlo antes de abrir otro") from e

    def cerrar(self) -> None:
        self._db.close()

    # --- operaciones pendientes -------------------------------------------------------------------

    def agregar(self, operaciones: Iterable[Operacion], abierta: SesionAbierta | None = None,
                cerrada: str | None = None) -> None:
        """Encola todo junto o nada; en el mismo paso anota cómo queda la sesión en este host."""
        with self._db:
            self._db.executemany(
                "insert into pendientes (tipo, destino, datos) values (?, ?, ?)",
                [(o.tipo, o.destino, json.dumps(o.datos, ensure_ascii=False)) for o in operaciones],
            )
            if abierta:
                self._db.execute("insert or replace into abiertas values (?, ?, ?)",
                                 (abierta.id, abierta.ultimo_us, json.dumps(abierta.recta)))
            if cerrada:
                self._db.execute("delete from abiertas where id = ?", (cerrada,))

    def primera(self) -> Operacion | None:
        fila = self._db.execute(
            "select tipo, destino, datos, n from pendientes where error is null order by n limit 1").fetchone()
        return Operacion(fila[0], fila[1], json.loads(fila[2]), fila[3]) if fila else None

    def confirmar(self, n: int) -> None:
        with self._db:
            self._db.execute("delete from pendientes where n = ?", (n,))

    def apartar(self, n: int, error: str) -> None:
        with self._db:
            self._db.execute("update pendientes set error = ? where n = ?", (error, n))

    def reintentar_apartadas(self) -> None:
        with self._db:
            self._db.execute("update pendientes set error = null")

    def cuenta(self) -> tuple[int, int]:
        """(pendientes, apartadas)."""
        return self._db.execute(
            "select count(*) filter (where error is null), count(error) from pendientes").fetchone()

    def errores(self, cuantos: int = 5) -> list[str]:
        return [f"{destino}: {error}" for destino, error in self._db.execute(
            "select destino, error from pendientes where error is not null order by n limit ?", (cuantos,))]

    # --- sesiones de este host sin cerrar ---------------------------------------------------------

    def abiertas(self) -> list[SesionAbierta]:
        return [SesionAbierta(i, u, json.loads(r)) for i, u, r in self._db.execute("select * from abiertas")]


class Despachador:
    """Lleva la cola a la base, de a una operación y en orden: cada fila va después de las que necesita.

    Sin red espera y vuelve a probar. Lo que la base rechaza se aparta con su error, para que no
    frene a lo demás, y no se pierde.
    """

    ESPERA_S, ESPERA_MAX_S = 1.0, 10.0  # entre reintentos: se va duplicando

    def __init__(self, cola: Cola, al_cambiar: Callable[[], None] = lambda: None) -> None:
        self.problema = ""  # por qué no avanza
        self._cola, self._al_cambiar = cola, al_cambiar
        self._aplicar: Callable[[Operacion], Awaitable[None]] | None = None
        self._despertar = asyncio.Event()

    def conectar(self, aplicar: Callable[[Operacion], Awaitable[None]] | None) -> None:
        """A quién se le mandan las operaciones; None mientras no haya entrado nadie."""
        self._aplicar = aplicar
        self._despertar.set()

    def avisar(self) -> None:
        """Hay algo nuevo en la cola."""
        self._despertar.set()

    async def correr(self) -> None:
        espera = self.ESPERA_S
        while True:
            self._despertar.clear()
            operacion = self._cola.primera() if self._aplicar else None
            if operacion is None:
                await self._despertar.wait()
                continue
            try:
                await self._aplicar(operacion)
            except Reintentable as e:
                if str(e) != self.problema:
                    log.warning("la cola espera: %s", e)
                    self.problema = str(e)
                    self._al_cambiar()
                await asyncio.sleep(espera)
                espera = min(espera * 2, self.ESPERA_MAX_S)
                continue
            except Rechazada as e:
                log.error("la base rechazó %s en %s: %s", operacion.tipo, operacion.destino, e)
                self._cola.apartar(operacion.n, str(e))
            else:
                self._cola.confirmar(operacion.n)
            self.problema, espera = "", self.ESPERA_S
            self._al_cambiar()

    async def vaciar(self, espera_s: float) -> bool:
        """Espera a que no quede nada pendiente; False si no alcanzó el tiempo."""
        with contextlib.suppress(TimeoutError):
            async with asyncio.timeout(espera_s):
                while self._cola.cuenta()[0]:
                    await asyncio.sleep(0.02)
        return not self._cola.cuenta()[0]
