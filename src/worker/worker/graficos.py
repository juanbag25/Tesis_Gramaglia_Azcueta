"""El estilo de los gráficos y las piezas que comparten los notebooks.

Las señales llevan los colores del panel del host. Los equipos llevan otros, así un mismo color no
quiere decir dos cosas.
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

TINTA, GRIS, GRILLA, BORDE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
PUNTA, TALON, IMU = "#257de0", "#f47230", "#00b894"
EQUIPOS = {
    "insole_left": ("Plantilla izquierda", "#6a4ce2"),
    "insole_right": ("Plantilla derecha", "#008a17"),
    "waist": ("Cintura", "#ee7fac"),
}


def estilo() -> None:
    """Se llama una vez, al principio del notebook."""
    plt.rcParams.update({
        "figure.dpi": 100, "figure.constrained_layout.use": True, "font.size": 10,
        "text.color": TINTA, "axes.titlecolor": TINTA, "axes.labelcolor": GRIS,
        "xtick.color": GRIS, "ytick.color": GRIS, "axes.edgecolor": BORDE,
        "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
        "axes.grid": True, "axes.grid.axis": "y", "axes.axisbelow": True,
        "grid.color": GRILLA, "grid.linewidth": 0.8, "ytick.major.size": 0,
        "axes.titlesize": 10, "axes.titlelocation": "left", "axes.xmargin": 0.01,
        "lines.linewidth": 1.5, "lines.solid_capstyle": "round", "legend.frameon": False,
    })


def eventos(ax: Axes, tabla: pd.DataFrame, marcas: bool = True) -> None:
    """Una línea fina en cada evento y, arriba, su marca. El círculo vacío es un MS sin cruce: el pie
    nunca pasó la carga al antepié, y eso es una señal de anomalía, no un error (ADR-038)."""
    altura = ax.get_xaxis_transform()  # en x van segundos y en y, la fracción del alto
    ax.vlines(tabla["t_s"], 0, 1, transform=altura, color=BORDE, linewidth=0.8, zorder=1)
    if not marcas:
        return
    sin_cruce = tabla["flags"].map(lambda f: "no_crossover" in f).astype(bool)
    for nombre, cuales, marca, relleno in (
        ("IC", tabla["type"] == "IC", "v", TINTA),
        ("MS", (tabla["type"] == "MS") & ~sin_cruce, "o", TINTA),
        ("MS sin cruce", (tabla["type"] == "MS") & sin_cruce, "o", "none"),
        ("TO", tabla["type"] == "TO", "^", TINTA),
    ):
        t = tabla.loc[cuales, "t_s"]
        if len(t):
            ax.plot(t, [1.05] * len(t), marca, transform=altura, clip_on=False, markersize=5,
                    markeredgecolor=TINTA, markerfacecolor=relleno, label=nombre)


def titular(fig: Figure, texto: str) -> None:
    """El título y, debajo, una sola leyenda para toda la figura. Va al final, con todo dibujado."""
    claves = {nombre: clave for ax in fig.axes for clave, nombre in zip(*ax.get_legend_handles_labels())}
    claves = dict(sorted(claves.items(), key=lambda c: c[1].get_marker() != "None"))  # las líneas primero
    fig.legend(claves.values(), claves.keys(), loc="outside upper left", ncols=max(1, len(claves)), handlelength=1.4,
               title=texto, title_fontproperties={"weight": "bold", "size": 12}, alignment="left")
