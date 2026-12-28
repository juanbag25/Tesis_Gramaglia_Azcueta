"""El ajuste de la recta t_device -> UTC con los intercambios de hora de la sesión (ADR-056).

Regresión pesada de la hora del host contra la cuenta de la cintura: pesan más los intercambios más
rápidos, que son los más precisos. La pendiente arranca de lo que promete el cristal, deriva cero con
unas decenas de ppm de tolerancia, y los pares la corrigen a medida que cubren más tiempo. Sin esa
referencia, dos pares separados por 10 s con 20 ms de demora cada uno darían derivas de miles de ppm.
"""

from __future__ import annotations

import numpy as np

from contratos.hora import Recta
from host.cintura import Par

TOLERANCIA_PPM = 50.0  # desvío esperable entre el cristal de la cintura y el reloj de la computadora
PISO_US = 1000.0  # ningún intercambio vale más que esto, por rápido que haya sido


class Reloj:
    def __init__(self) -> None:
        self._pares: list[Par] = []

    def __len__(self) -> int:
        return len(self._pares)

    def agregar(self, par: Par) -> None:
        self._pares.append(par)

    def recta(self) -> Recta:
        if not self._pares:
            raise ValueError("todavía no hubo ningún intercambio de hora con la cintura")
        primero = self._pares[0]
        # Restar el primer par antes de pasar a coma flotante deja números chicos, sin perder el µs.
        x = np.array([p.t_device - primero.t_device for p in self._pares], dtype=float)
        y = np.array([p.utc_us - primero.utc_us for p in self._pares], dtype=float) - x
        peso = 1.0 / (np.array([p.incertidumbre_us for p in self._pares]) ** 2 + PISO_US**2)
        peso_total = peso.sum()
        x0, y0 = (peso @ x) / peso_total, (peso @ y) / peso_total
        dx, dy = x - x0, y - y0
        deriva = (peso * dx) @ dy / ((peso * dx) @ dx + 1.0 / (TOLERANCIA_PPM * 1e-6) ** 2)
        residuo = dy - deriva * dx
        return Recta(
            t0_device=primero.t_device + round(x0),
            t0_utc_us=primero.utc_us + round(x0) + round(y0),
            deriva_ppm=float(deriva * 1e6),
            rmse_us=float(np.sqrt((peso @ residuo**2) / peso_total)),
        )
