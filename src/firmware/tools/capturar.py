#!/usr/bin/env python3
# /// script
# requires-python = ">=3.13"
# dependencies = ["matplotlib>=3.10", "numpy>=2.3", "pyserial>=3.5"]
# ///
"""Muestra en vivo, guarda y resume lo que miden los sensores de una plantilla, por USB.

Es el lado de la computadora de las pruebas de banco B5 y B6 (plan de implementación §5). La
plantilla tiene que tener grabado el firmware `sensores`, y la alimenta el USB: la celda, desconectada.

    uv run src/firmware/tools/fw.py grabar sensores
    uv run src/firmware/tools/capturar.py --etiqueta quieta       # hasta cerrar la ventana
    uv run src/firmware/tools/capturar.py --etiqueta desde_frio --segundos 1800
    uv run src/firmware/tools/capturar.py --abrir <captura.csv>   # resume de nuevo una guardada

Encuentra el Pico solo, y si no está enchufado lo espera. Cada captura queda en ~/capturas_marcha,
fuera del repo: un CSV con cada muestra tal como llegó y un PNG con las señales. Si dura más de 2
minutos suma otro PNG y una tabla con la temperatura del IMU y el offset del giro (B5).
"""

from __future__ import annotations

import argparse
import re
import signal
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import matplotlib
import numpy as np
import serial
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter, NullFormatter
from serial.tools import list_ports

HZ = 100
TOPE_FSR = 40_950  # 10 lecturas de 12 bits (ADR-065)
USB_RASPBERRY = 0x2E8A
COLUMNAS = "seq,t_us,ax,ay,az,gx,gy,gz,temp,fsr1,fsr2,fsr3,fsr4,imu_ok"  # las de bench/sensores/main.c
EN_VIVO_S = 10
LARGA_S = 120

# Quieta: en todo el tramo, el módulo y los tres giros varían menos que esto (desvío estándar). El
# ruido del sensor anda por 0,003 g y 0,05 °/s (ADR-065).
QUIETA_G, QUIETA_DPS = 0.02, 0.5
UMBRALES_C_MIN = (1.0, 0.5, 0.2, 0.1)  # candidatos para declarar estable la temperatura (CP-25)

TINTA, GRIS, GRILLA, BORDE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
EJES = (("x", "#257de0"), ("y", "#f47230"), ("z", "#00b894"))
FSR = (("punta", "#6a4ce2"), ("talón", "#ee7fac"))
ESTILO = {
    "text.color": TINTA, "xtick.color": GRIS, "ytick.color": GRIS, "axes.labelcolor": GRIS,
    "axes.edgecolor": BORDE, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.axisbelow": True, "grid.color": GRILLA, "grid.linewidth": 0.8,
    "axes.titlesize": 11, "axes.titlelocation": "left", "legend.frameon": False, "lines.linewidth": 1.2,
}


def es(valor: float, decimales: int = 0) -> str:
    """Número con coma decimal y punto de miles."""
    return f"{valor:,.{decimales}f}".translate(str.maketrans(",.", ".,"))


CON_COMA = FuncFormatter(lambda valor, _: f"{valor:g}".replace(".", ",").replace("-", "\N{MINUS SIGN}"))


class Captura:
    """Las muestras de una captura, separadas por sensor."""

    def __init__(self, filas, notas: tuple[str, ...] = ()):
        m = np.asarray(filas, dtype=float).reshape(-1, COLUMNAS.count(",") + 2)
        self.notas = notas
        self.seq = m[:, 0]
        self.t = m[:, 1] / 1e6  # segundos desde que arrancó el micro
        self.acel, self.giro, self.temp = m[:, 2:5], m[:, 5:8], m[:, 8]
        self.fsr = m[:, 9:11]  # punta y talón; los otros dos slots no tienen sensor
        self.imu_ok = m[:, 13] > 0
        self.t_pc = m[:, 14]
        self.modulo = np.linalg.norm(self.acel, axis=1)

    @classmethod
    def leer(cls, ruta: Path) -> Captura:
        lineas = ruta.read_text(encoding="utf-8").splitlines()
        filas = [linea for linea in lineas if linea[:1].isdigit()]
        if not filas:
            sys.exit(f"{ruta} no tiene ninguna muestra.")
        notas = tuple(linea[2:] for linea in lineas if linea.startswith("# "))
        return cls(np.loadtxt(filas, delimiter=",", ndmin=2), notas)

    def perdidas(self) -> int:
        return int(self.seq[-1] - self.seq[0]) + 1 - len(self.seq)

    def hz_de_la_pc(self) -> float:
        """La frecuencia de los ticks medida con el reloj de la computadora. Lo que tarda en llegar
        una muestra sólo suma: se comparan las que menos tardaron en cada punta de la captura."""
        atraso, k = self.t_pc - self.t, len(self.t) // 4
        i, j = np.argmin(atraso[:k]), len(atraso) - k + np.argmin(atraso[-k:])
        return (self.seq[j] - self.seq[i]) / (self.t_pc[j] - self.t_pc[i])

    def tramos(self, segundos: int) -> SimpleNamespace:
        """Parte la captura en tramos iguales: el promedio y el ruido de cada uno, y si estuvo quieta."""
        n = segundos * HZ
        k = len(self.seq) // n

        def partir(x: np.ndarray) -> np.ndarray:
            return x[: k * n].reshape(k, n, *x.shape[1:])

        ruido_g, ruido_dps = partir(self.modulo).std(axis=1), partir(self.giro).std(axis=1)
        return SimpleNamespace(
            fin=partir(self.t)[:, -1] if k else np.empty(0),
            temp=partir(self.temp).mean(axis=1),
            modulo=partir(self.modulo).mean(axis=1),
            giro=partir(self.giro).mean(axis=1),
            ruido_g=ruido_g,
            ruido_dps=ruido_dps,
            quieta=(ruido_g < QUIETA_G) & (ruido_dps < QUIETA_DPS).all(axis=1),
        )


class Lector(threading.Thread):
    """Lee el puerto y guarda, en un hilo propio: así dibujar no frena la captura."""

    def __init__(self, puerto: serial.SerialBase, archivo):
        super().__init__(daemon=True)
        self.puerto, self.archivo = puerto, archivo
        self.filas: list[list[float]] = []
        self.ilegibles = 0
        self.fin = threading.Event()
        self.motivo = ""

    def terminar(self, motivo: str = "") -> None:
        self.motivo = self.motivo or motivo
        self.fin.set()

    def run(self) -> None:
        inicio = time.monotonic()
        resto = b""
        while not self.fin.is_set():
            try:
                resto += self.puerto.read(4096)  # vuelve a los 50 ms con lo que haya
            except (serial.SerialException, OSError):
                self.terminar("Se cortó el USB: la captura llega hasta ahí.")
            t_pc = time.monotonic() - inicio
            *lineas, resto = resto.split(b"\n")
            for linea in lineas:
                if self.fin.is_set():
                    break
                self.anotar(linea.decode("utf-8", "replace").strip(), t_pc)

    def anotar(self, linea: str, t_pc: float) -> None:
        if linea.startswith("#"):
            print(linea[2:], flush=True)
            self.archivo.write(linea + "\n")
            return
        if linea.startswith("seq,"):
            if linea != COLUMNAS:
                self.terminar("El firmware manda otras columnas: hay que compilarlo y grabarlo de nuevo.")
            self.archivo.write(linea + ",t_pc\n")
            return
        try:
            fila = [float(campo) for campo in linea.split(",")]
        except ValueError:
            fila = []
        if len(fila) != COLUMNAS.count(",") + 1:
            self.ilegibles += 1
            self.archivo.write(f"# ilegible: {linea}\n")
            return
        self.filas.append([*fila, t_pc])
        self.archivo.write(f"{linea},{t_pc:.3f}\n")


class Paneles:
    """Las señales, un panel por magnitud y con el tiempo en común."""

    def __init__(self, fig, con_temperatura: bool, unidad: str = "s"):
        self.ejes = fig.subplots(4 if con_temperatura else 3, sharex=True)
        acel, giro, fsr = self.ejes[:3]
        acel.set_title("Aceleración, con la gravedad (g)")
        giro.set_title("Velocidad angular (°/s)")
        fsr.set_title("FSR (suma de 10 lecturas del ADC)")
        self.lineas = [acel.plot([], [], color=TINTA, label="módulo")[0]]
        for eje in (acel, giro):
            self.lineas += [eje.plot([], [], color=color, label=nombre)[0] for nombre, color in EJES]
        self.lineas += [fsr.plot([], [], color=color, label=nombre)[0] for nombre, color in FSR]
        fsr.axhline(TOPE_FSR, color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
        fsr.text(0.002, TOPE_FSR, "tope del ADC: 40.950", transform=fsr.get_yaxis_transform(),
                 color=GRIS, fontsize=8, va="bottom")
        fsr.set_ylim(-1000, TOPE_FSR * 1.12)
        for eje in self.ejes:
            eje.yaxis.set_major_formatter(CON_COMA)
        fsr.yaxis.set_major_formatter(FuncFormatter(lambda valor, _: es(valor)))
        for eje in (acel, giro, fsr):
            eje.legend(loc="lower right", bbox_to_anchor=(1, 1), ncols=4, borderaxespad=0.2, fontsize=9)
        if con_temperatura:
            self.ejes[3].set_title("Temperatura del IMU (°C)")
            self.lineas += self.ejes[3].plot([], [], color=TINTA)
        self.ejes[-1].set_xlabel(f"Tiempo desde que arrancó el micro ({unidad})")
        self.ejes[-1].xaxis.set_major_formatter(CON_COMA)

    def poner(self, c: Captura, t: np.ndarray) -> None:
        columnas = [c.modulo, *c.acel.T, *c.giro.T, *c.fsr.T, c.temp]
        for linea, valores in zip(self.lineas, columnas):
            linea.set_data(t, valores)
        self.ejes[0].set_xlim(t[0], max(t[-1], t[0] + 1e-3))
        for eje, valores, minimo in ((self.ejes[0], c.modulo, 1.5), (self.ejes[1], c.giro, 5)):
            maximo = max(np.nanmax(np.abs(valores), initial=0) * 1.1, minimo)
            eje.set_ylim(-maximo, maximo)
        if len(self.ejes) == 4 and np.isfinite(c.temp).any():
            self.ejes[3].set_ylim(np.nanmin(c.temp) - 0.5, np.nanmax(c.temp) + 0.5)


class Ventana:
    """Los últimos segundos de la captura, en vivo."""

    def __init__(self, titulo: str):
        import matplotlib.pyplot as plt

        self.titulo, self.abierta = titulo, True
        self.fig = plt.figure(titulo, figsize=(11, 8), layout="constrained")
        self.paneles = Paneles(self.fig, con_temperatura=False)
        self.fig.suptitle(f"{titulo}: esperando muestras", fontsize=12, x=0.01, ha="left")
        self.fig.canvas.mpl_connect("close_event", self._cerrar)
        plt.show(block=False)
        self.refrescar([])  # el primer dibujo tarda ~1 s: que sea antes de empezar a leer

    def _cerrar(self, _evento) -> None:
        self.abierta = False

    def refrescar(self, filas: list) -> None:
        if filas:
            c = Captura(filas[-EN_VIVO_S * HZ:])
            perdidas = int(c.seq[-1] - filas[0][0]) + 1 - len(filas)
            imu = f"IMU a {es(c.temp[-1], 1)} °C" if c.imu_ok[-1] else "EL IMU NO CONTESTA"
            self.paneles.poner(c, c.t)
            self.fig.suptitle(f"{self.titulo}: {es(c.t[-1] - filas[0][1] / 1e6)} s, "
                              f"{es(perdidas)} muestras perdidas, {imu}", fontsize=12, x=0.01, ha="left")
            self.fig.canvas.draw_idle()
        self.fig.canvas.start_event_loop(0.1)


def esperar_pico() -> str:
    """El puerto del Pico. Si no está enchufado, espera a que aparezca."""
    avisado = False
    while True:
        puertos = [p.device for p in list_ports.comports() if p.vid == USB_RASPBERRY]
        if len(puertos) == 1:
            return puertos[0]
        if puertos:
            sys.exit(f"Hay más de un Pico enchufado: elegir uno con --puerto ({', '.join(puertos)}).")
        if not avisado:
            print("Esperando la plantilla: enchufala por USB, con la celda desconectada.", flush=True)
            avisado = True
        time.sleep(0.2)


def abrir(nombre: str) -> serial.SerialBase:
    """Abre el puerto y recién después levanta DTR, que es cuando el firmware manda el encabezado."""
    limite = time.monotonic() + 5  # recién enchufado, Windows tarda un momento en liberarlo
    while True:
        puerto = serial.serial_for_url(nombre, timeout=0.05, do_not_open=True)
        puerto.dtr = False
        try:
            puerto.open()
            break
        except serial.SerialException as error:
            if time.monotonic() > limite:
                sys.exit(f"No se pudo abrir {nombre}; ¿lo está usando otro programa? ({error})")
            time.sleep(0.2)
    puerto.dtr = True
    return puerto


def no_suspender() -> None:
    """Que Windows no se suspenda mientras dure el programa: cortaría el USB, y B5 lleva media hora."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)  # ES_CONTINUOUS | ES_SYSTEM_REQUIRED


def capturar(args: argparse.Namespace) -> Path:
    nombre = args.puerto or esperar_pico()
    no_suspender()
    ventana = None if args.sin_ventana else Ventana(args.etiqueta or "Captura")
    puerto = abrir(nombre)
    ahora = datetime.now()
    etiqueta = re.sub(r"\W+", "_", args.etiqueta).strip("_")
    args.carpeta.mkdir(parents=True, exist_ok=True)
    ruta = args.carpeta / f"{ahora:%Y-%m-%d_%H%M%S}{'_' + etiqueta if etiqueta else ''}.csv"

    with ruta.open("w", encoding="utf-8", newline="\n") as archivo:
        archivo.write(f"# captura: {ahora:%Y-%m-%d %H:%M:%S} {args.etiqueta}\n")
        lector = Lector(puerto, archivo)
        signal.signal(signal.SIGINT, lambda *_: lector.terminar())
        lector.start()
        print("Capturando. Termina al cerrar la ventana o con Ctrl+C.", flush=True)
        inicio, avisado = time.monotonic(), False
        while not lector.fin.is_set():
            if ventana:
                ventana.refrescar(lector.filas)
                if not ventana.abierta:
                    break
            else:
                time.sleep(0.1)
            if lector.filas and args.segundos:
                if lector.filas[-1][1] - lector.filas[0][1] >= args.segundos * 1e6:
                    break
            if not lector.filas and not avisado and time.monotonic() - inicio > 5:
                print("No llega ninguna muestra: ¿tiene grabado el firmware `sensores`?", flush=True)
                avisado = True
        lector.terminar()
        lector.join()
    puerto.close()
    if lector.motivo:
        print(lector.motivo)
    if lector.ilegibles:
        print(f"Líneas que no se entendieron: {lector.ilegibles} (quedaron en el CSV, marcadas).")
    if not lector.filas:
        ruta.unlink()
        sys.exit("No llegó ninguna muestra.")
    return ruta


def zumbido(valores: np.ndarray) -> int:
    """Muestras de un FSR con zumbido de la red. Cada muestra suma 10 ms, medio ciclo de 50 Hz: el
    zumbido se ve como un zigzag, una muestra arriba y la siguiente abajo. Un golpe puede dar uno o
    dos de esos quiebres, pero no seis seguidos."""
    if len(valores) < 8:
        return 0
    d = np.diff(valores)
    quiebra = (d[:-1] * d[1:] < 0) & (np.minimum(np.abs(d[:-1]), np.abs(d[1:])) > 1000)
    sostenido = np.convolve(quiebra, np.ones(6), "valid") == 6
    return int(quiebra.sum()) if sostenido.any() else 0


def resumir(c: Captura) -> None:
    n, dura = len(c.seq), c.t[-1] - c.t[0]
    print(f"\n{es(n)} muestras en {es(dura, 1)} s", end="")
    periodo = np.diff(c.t)[np.diff(c.seq) == 1] * 1e3
    if periodo.size:
        print(f": {es((n - 1) / dura, 2)} por segundo")
        print(f"  período        de {es(periodo.min(), 3)} a {es(periodo.max(), 3)} ms según el micro", end="")
        print(f"; un tick cada {es(1e3 / c.hz_de_la_pc(), 2)} ms según la computadora" if dura > 10 else "")
    else:
        print()
    perdidas = c.perdidas()
    print(f"  perdidas       {es(perdidas)} ({es(100 * perdidas / (n + perdidas), 2)} %)")
    if not c.imu_ok.all():
        print(f"  IMU            no contestó en {es((~c.imu_ok).sum())} muestras")

    s = c.tramos(1)
    if s.quieta.any():
        giro, ruido = s.giro[s.quieta].mean(axis=0), s.ruido_dps[s.quieta].mean()
        print(f"  quieta         {s.quieta.sum()} s: módulo {es(s.modulo[s.quieta].mean(), 3)} g; "
              f"giro x {es(giro[0], 2)}, y {es(giro[1], 2)}, z {es(giro[2], 2)} °/s; "
              f"ruido {es(1000 * s.ruido_g[s.quieta].mean(), 1)} mg y {es(ruido, 2)} °/s")
    else:
        print("  quieta         en ningún segundo entero")
    if c.imu_ok.any():
        print(f"  máximos        {es(np.nanmax(np.abs(c.acel)), 1)} g y {es(np.nanmax(np.abs(c.giro)))} °/s en un eje "
              "(el sensor llega a 16 g y 2.000 °/s)")
        validas = c.temp[c.imu_ok]
        print(f"  temperatura    {es(validas[0], 1)} °C al empezar, {es(validas[-1], 1)} °C al terminar")
    for (nombre, _), valores in zip(FSR, c.fsr.T):
        en_el_tope = 100 * (valores > 0.99 * TOPE_FSR).mean()
        aviso = f"; LLEGA AL TOPE en el {es(en_el_tope, 1)} % de las muestras" if en_el_tope else ""
        if n_zumbido := zumbido(valores):
            aviso += f"; ZUMBIDO DE 50 Hz en {es(n_zumbido)} muestras: ahí no mide presión"
        print(f"  FSR {nombre:<10} máximo {es(valores.max())} ({es(100 * valores.max() / TOPE_FSR)} % del tope), "
              f"mínimo {es(valores.min())}{aviso}")


def estabilizacion(c: Captura) -> SimpleNamespace:
    """B5: qué pasa con la temperatura del IMU y el offset del giro desde que arranca el micro.

    La derivada sale del último minuto, en promedios de 10 s: es lo que puede calcular el host en
    una sesión. El offset del giro es su promedio con la plantilla quieta.
    """
    s = c.tramos(10)
    minutos = s.fin / 60
    derivada = np.full(len(minutos), np.nan)
    for i in range(5, len(minutos)):
        derivada[i] = np.polyfit(minutos[i - 5:i + 1], s.temp[i - 5:i + 1], 1)[0]
    offset = np.where(s.quieta[:, None], s.giro, np.nan)

    print("\nEstabilización del IMU (B5), con el tiempo desde que arrancó el micro")
    print("  si el umbral es   se cumple a los   con el IMU a   y desde ahí el offset del giro se corre")
    for umbral in UMBRALES_C_MIN:
        cumple = np.flatnonzero((np.abs(derivada) < umbral) & s.quieta)
        if not cumple.size:
            print(f"  {es(umbral, 1)} °C/min        no se cumple en la captura")
            continue
        i = cumple[0]
        corre = np.nanmax(np.abs(offset[i:] - offset[i]))
        print(f"  {es(umbral, 1)} °C/min        {es(minutos[i], 1):>5} min         {es(s.temp[i], 1)} °C"
              f"        hasta {es(corre, 2)} °/s")
    return SimpleNamespace(minutos=minutos, temp=s.temp, derivada=derivada, offset=offset)


def graficar(c: Captura, ruta: Path) -> None:
    fig = Figure(figsize=(12, 10), dpi=130, layout="constrained")
    larga = c.t[-1] - c.t[0] > LARGA_S
    Paneles(fig, con_temperatura=True, unidad="min" if larga else "s").poner(c, c.t / 60 if larga else c.t)
    fig.suptitle(c.notas[0].removeprefix("captura: ") if c.notas else ruta.stem, fontsize=12, x=0.01, ha="left")
    fig.savefig(ruta)


def graficar_estabilizacion(e: SimpleNamespace, c: Captura, ruta: Path) -> None:
    fig = Figure(figsize=(12, 8), dpi=130, layout="constrained")
    temp, derivada, giro = fig.subplots(3, sharex=True)
    temp.set_title("Temperatura del IMU (°C), promedio de 10 s")
    temp.plot(e.minutos, e.temp, color=TINTA)
    derivada.set_title("Cuánto cambia la temperatura (°C/min, sin signo), con el último minuto")
    derivada.plot(e.minutos, np.abs(e.derivada), color=TINTA)
    derivada.set_yscale("log")
    derivada.set_ylim(0.01, max(2, np.nanmax(np.abs(e.derivada), initial=0)))  # más abajo es ruido
    derivada.yaxis.set_minor_formatter(NullFormatter())
    for umbral in UMBRALES_C_MIN:
        derivada.axhline(umbral, color=GRIS, linewidth=1, linestyle=(0, (4, 3)))
        derivada.text(1.002, umbral, es(umbral, 1), transform=derivada.get_yaxis_transform(),
                      color=GRIS, fontsize=8, va="center")
    giro.set_title("Offset del giro respecto del final de la captura (°/s), con la plantilla quieta")
    quietos = e.offset[~np.isnan(e.offset).any(axis=1)]
    for i, (nombre, color) in enumerate(EJES):
        giro.plot(e.minutos, e.offset[:, i] - (quietos[-1, i] if len(quietos) else 0), color=color, label=nombre)
    giro.legend(loc="lower right", bbox_to_anchor=(1, 1), ncols=3, borderaxespad=0.2, fontsize=9)
    for eje in (temp, derivada, giro):
        eje.yaxis.set_major_formatter(CON_COMA)
    giro.set_xlabel("Tiempo desde que arrancó el micro (min)")
    giro.xaxis.set_major_formatter(CON_COMA)
    fig.suptitle(c.notas[0].removeprefix("captura: ") if c.notas else ruta.stem, fontsize=12, x=0.01, ha="left")
    fig.savefig(ruta)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--etiqueta", default="", help="qué se está midiendo; va en el nombre del archivo")
    parser.add_argument("--segundos", type=float, help="termina sola después de este tiempo")
    parser.add_argument("--puerto", help="COM7, por ejemplo; hace falta sólo con más de un Pico enchufado")
    parser.add_argument("--carpeta", type=Path, default=Path.home() / "capturas_marcha")
    parser.add_argument("--sin-ventana", action="store_true", help="captura sin mostrar las señales en vivo")
    parser.add_argument("--abrir", type=Path, metavar="CSV", help="resume y grafica una captura guardada")
    args = parser.parse_args()

    matplotlib.rcParams.update(ESTILO)
    ruta = args.abrir or capturar(args)
    c = Captura.leer(ruta)
    resumir(c)
    salidas = [ruta, ruta.with_suffix(".png")]
    graficar(c, salidas[1])
    if c.t[-1] - c.t[0] > LARGA_S:
        salidas.append(ruta.with_name(f"{ruta.stem}_estabilizacion.png"))
        graficar_estabilizacion(estabilizacion(c), c, salidas[2])
    print("\nGuardado en:")
    for salida in salidas:
        print(f"  {salida}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("\nCancelado.")
