"""El host desde la terminal.

    uv run --project src/host python -m host panel        # la interfaz, en http://127.0.0.1:8000
    uv run --project src/host python -m host sintetica    # una sesión sintética completa, sin interfaz

Escribe en la base local que levanta `db.py`; para otra, ver host/config.py.
"""

from __future__ import annotations

import argparse
import asyncio
import logging

from host import config
from host.cola import EnUso
from host.reproduccion import CinturaSimulada, Grabacion
from host.sesion import Orquestador


async def sintetica(args: argparse.Namespace) -> None:
    """Las mismas fases que recorre el operador en el panel, una atrás de la otra."""
    lado = {"izquierdo": "left", "derecho": "right"}.get(args.sin_cruce)
    marcha = Grabacion.de_marcha(args.duracion, args.perdidas, lado)
    host = Orquestador(config.leer())
    try:
        await host.arrancar()
        if host.base is None:
            raise SystemExit(host.sin_base or "faltan MARCHA_USUARIO y MARCHA_CLAVE (host/config.py)")
        pacientes = {p["external_code"]: p["id"] for p in await host.base.pacientes()}
        if args.paciente not in pacientes:
            raise SystemExit(f"no existe {args.paciente}; están: {', '.join(pacientes) or 'ninguno'}")
        cintura = CinturaSimulada(marcha, velocidad=None)
        await host.conectar(cintura)
        await host.preparar(pacientes[args.paciente], args.modo)
        await host.calibrar("sentado")
        await host.calibrar("parado")
        await host.iniciar()
        await cintura.terminada.wait()
        await host.cerrar()
        completa = await host.despachador.vaciar(120)
        s, (pendientes, apartadas) = host.ultima, host.cola.cuenta()
        print(f"Sesión {s['id']} de {args.paciente}: {s['segundos']:g} s, "
              f"{s['zancadas']['left']} zancadas izquierdas y {s['zancadas']['right']} derechas, "
              f"{sum(s['muestras'].values())} muestras ({sum(s['perdidas'].values())} perdidas)")
        if not completa or apartadas:
            raise SystemExit(f"quedaron {pendientes} operaciones sin mandar y {apartadas} rechazadas: "
                             f"{host.despachador.problema or host.cola.errores()}")
        print(f"Está en la base; el crudo quedó además en {host.config.datos}")
    finally:
        await host.apagar()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="orden", required=True)
    p = sub.add_parser("panel", help="la interfaz de control, para abrir en el navegador")
    p.add_argument("--puerto", type=int, default=8000)
    p = sub.add_parser("sintetica", help="guarda una sesión sintética completa, lo más rápido que se pueda")
    p.add_argument("--paciente", default="SINTETICO-SANO", help="código de un paciente que ya exista (%(default)s)")
    p.add_argument("--modo", choices=("exploratory", "operational"), default="exploratory")
    p.add_argument("--duracion", type=float, default=60.0, metavar="S", help="segundos de marcha (%(default)g)")
    p.add_argument("--perdidas", type=float, default=0.0, metavar="F", help="fracción de muestras que no llegan")
    p.add_argument("--sin-cruce", choices=("izquierdo", "derecho"),
                   help="un pie que nunca pasa la carga al antepié (no_crossover)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s: %(message)s")

    try:
        if args.orden == "panel":
            from host import panel

            panel.servir(args.puerto)
        else:
            asyncio.run(sintetica(args))
    except EnUso as e:
        raise SystemExit(str(e)) from None


if __name__ == "__main__":
    main()
