"""Lectura y validación del catálogo de features (ADR-021, ADR-054).

La fuente es shared/catalogo/features.toml. El paquete se instala editable desde el repo
(host y worker lo declaran así), por eso lee el TOML de su lugar en el árbol.
tools/generar.py usa este módulo para escribir la tabla de C, así que lo que valida acá vale
también para el firmware.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

RUTA = Path(__file__).resolve().parents[2] / "catalogo" / "features.toml"

FORMATO = 1
N_FEATURES = 47
BLOQUES = tuple("ABCDEFGHI")
SCOPES = ("foot", "bilateral", "trunk")
INSTANCIAS = ("unica", "fsr_x_subfase", "region", "banda", "eje", "feature_por_pie")

# Entradas y requisitos, en el orden de sus bits en la tabla de C (no se reordenan: es contrato).
BANDERAS = (
    # requisitos: eventos y módulos de cómputo
    "IC", "TO", "MS", "zupt", "buffer_zancadas", "fft", "coords_fsr", "umbral_fsr",
    # entradas: señales del crudo
    "fsr", "fsr_ml", "lin_accel", "giro", "orientacion", "imu_cintura",
)
REQUISITOS = BANDERAS[:8]
ENTRADAS = BANDERAS[8:]


@dataclass(frozen=True)
class Feature:
    id: int
    nombre: str
    bloque: str
    scope: str
    calculo: str
    entradas: tuple[str, ...]
    requisitos: tuple[str, ...]
    unidad: str
    fase: int | None = None
    depende_de: tuple[int, ...] = ()
    instancias: str = "unica"
    params: dict[str, Any] = field(default_factory=dict)
    tolerancia: dict[str, Any] | None = None

    @property
    def banderas(self) -> int:
        return sum(1 << BANDERAS.index(b) for b in (*self.requisitos, *self.entradas))


@dataclass(frozen=True)
class SetActivo:
    feature_set_version: int
    nombre: str
    ids: tuple[int, ...]


@dataclass(frozen=True)
class Catalogo:
    features: tuple[Feature, ...]
    sets: tuple[SetActivo, ...]

    def por_id(self) -> dict[int, Feature]:
        return {f.id: f for f in self.features}

    def set_activo(self, feature_set_version: int) -> SetActivo:
        for s in self.sets:
            if s.feature_set_version == feature_set_version:
                return s
        raise KeyError(f"no hay set con feature_set_version = {feature_set_version}")


class CatalogoInvalido(ValueError):
    pass


def cargar(ruta: Path = RUTA) -> Catalogo:
    with open(ruta, "rb") as f:
        datos = tomllib.load(f)
    catalogo = _armar(datos)
    errores = validar(catalogo)
    if errores:
        raise CatalogoInvalido("features.toml no es válido:\n  - " + "\n  - ".join(errores))
    return catalogo


def _armar(datos: dict[str, Any]) -> Catalogo:
    if datos.get("formato") != FORMATO:
        raise CatalogoInvalido(f"formato = {datos.get('formato')!r}; este lector entiende {FORMATO}")
    conocidos = {"id", "nombre", "bloque", "scope", "fase", "calculo", "entradas", "requisitos",
                 "depende_de", "instancias", "unidad", "params", "tolerancia"}
    features = []
    for d in datos.get("feature", []):
        extra = set(d) - conocidos
        if extra:
            raise CatalogoInvalido(f"feature {d.get('id')}: campos desconocidos {sorted(extra)}")
        features.append(
            Feature(
                id=d["id"],
                nombre=d["nombre"],
                bloque=d["bloque"],
                scope=d["scope"],
                calculo=d["calculo"],
                entradas=tuple(d["entradas"]),
                requisitos=tuple(d["requisitos"]),
                unidad=d["unidad"],
                fase=d.get("fase"),
                depende_de=tuple(d.get("depende_de", ())),
                instancias=d.get("instancias", "unica"),
                params=dict(d.get("params", {})),
                tolerancia=d.get("tolerancia"),
            )
        )
    sets = tuple(
        SetActivo(s["feature_set_version"], s["nombre"], tuple(s["ids"])) for s in datos.get("set", [])
    )
    return Catalogo(tuple(sorted(features, key=lambda f: f.id)), sets)


def validar(c: Catalogo) -> list[str]:
    errores: list[str] = []
    ids = [f.id for f in c.features]
    if sorted(ids) != list(range(1, N_FEATURES + 1)):
        errores.append(f"los ids tienen que ser 1..{N_FEATURES}, sin repetir")
    nombres = [f.nombre for f in c.features]
    if len(set(nombres)) != len(nombres):
        errores.append("hay nombres repetidos")
    por_id = c.por_id()
    for f in c.features:
        donde = f"feature {f.id} ({f.nombre})"
        if f.bloque not in BLOQUES:
            errores.append(f"{donde}: bloque {f.bloque!r}")
        if f.scope not in SCOPES:
            errores.append(f"{donde}: scope {f.scope!r}")
        if f.instancias not in INSTANCIAS:
            errores.append(f"{donde}: instancias {f.instancias!r}")
        if f.fase is not None and f.fase not in (1, 2, 3, 4):
            errores.append(f"{donde}: fase {f.fase!r}")
        for e in f.entradas:
            if e not in ENTRADAS:
                errores.append(f"{donde}: entrada desconocida {e!r}")
        for r in f.requisitos:
            if r not in REQUISITOS:
                errores.append(f"{donde}: requisito desconocido {r!r}")
        for d in f.depende_de:
            if d not in por_id:
                errores.append(f"{donde}: depende de {d}, que no existe")
            elif d == f.id:
                errores.append(f"{donde}: depende de sí misma")
    errores += _ciclos(c)
    versiones = [s.feature_set_version for s in c.sets]
    if len(set(versiones)) != len(versiones):
        errores.append("hay feature_set_version repetidos")
    for s in c.sets:
        donde = f"set {s.feature_set_version} ({s.nombre})"
        if len(set(s.ids)) != len(s.ids):
            errores.append(f"{donde}: ids repetidos")
        for i in s.ids:
            if i not in por_id:
                errores.append(f"{donde}: el id {i} no existe")
                continue
            faltan = [d for d in por_id[i].depende_de if d not in s.ids]
            if faltan:
                errores.append(f"{donde}: la feature {i} depende de {faltan}, que no están en el set")
    return errores


def _ciclos(c: Catalogo) -> list[str]:
    por_id = c.por_id()
    estado: dict[int, int] = {}  # 1 = visitando, 2 = listo

    def visitar(i: int) -> bool:
        if estado.get(i) == 1:
            return True
        if estado.get(i) == 2 or i not in por_id:
            return False
        estado[i] = 1
        if any(visitar(d) for d in por_id[i].depende_de):
            return True
        estado[i] = 2
        return False

    return ["hay un ciclo de dependencias"] if any(visitar(f.id) for f in c.features) else []
