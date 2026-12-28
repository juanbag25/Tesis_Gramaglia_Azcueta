"""La recta que traduce t_device a UTC (ADR-056): la ajusta el host y la vuelve a usar el worker.

    utc = t0_utc + (t_device - t0_device) * (1 + deriva_ppm / 1e6)

t_device es la cuenta en µs de la cintura. Queda una recta por sesión, en las columnas clock_* de
`sessions`. Las cuentas se hacen con enteros y sólo la corrección por deriva pasa por coma flotante:
un instante UTC en µs ya usa casi todos los dígitos de un float de 64 bits.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

EPOCA = datetime(1970, 1, 1, tzinfo=UTC)


def a_fecha(utc_us: int) -> datetime:
    """µs desde 1970 -> fecha y hora en UTC, sin perder el µs."""
    return EPOCA + timedelta(microseconds=int(utc_us))


def de_fecha(fecha: datetime | str) -> int:
    """Fecha y hora con huso (o su texto, como lo devuelve la base) -> µs desde 1970."""
    if isinstance(fecha, str):
        fecha = datetime.fromisoformat(fecha)
    if fecha.tzinfo is None:
        raise ValueError(f"la fecha no dice su huso horario: {fecha}")
    return (fecha - EPOCA) // timedelta(microseconds=1)


@dataclass(frozen=True)
class Recta:
    t0_device: int
    t0_utc_us: int
    deriva_ppm: float = 0.0
    rmse_us: float | None = None  # residuo del ajuste

    def a_utc_us(self, t_device: Any) -> Any:
        """t_device (un número o un arreglo) -> µs desde 1970."""
        if isinstance(t_device, np.ndarray):
            transcurrido = t_device.astype(np.int64) - self.t0_device
            return self.t0_utc_us + transcurrido + np.rint(transcurrido * (self.deriva_ppm * 1e-6)).astype(np.int64)
        transcurrido = int(t_device) - self.t0_device
        return self.t0_utc_us + transcurrido + round(transcurrido * (self.deriva_ppm * 1e-6))

    def a_fecha(self, t_device: int) -> datetime:
        return a_fecha(self.a_utc_us(int(t_device)))

    def columnas(self) -> dict[str, Any]:
        """Las columnas de `sessions` que guardan la recta."""
        return {
            "clock_t0_device": self.t0_device,
            "clock_t0_utc": a_fecha(self.t0_utc_us).isoformat(),
            "clock_drift_ppm": self.deriva_ppm,
            "clock_fit_rmse_us": self.rmse_us,
        }

    @classmethod
    def de_sesion(cls, fila: Mapping[str, Any]) -> Recta:
        """La recta de una fila de `sessions`."""
        if fila.get("clock_t0_device") is None or fila.get("clock_t0_utc") is None:
            raise ValueError("la sesión no tiene la recta de hora (clock_*)")
        return cls(int(fila["clock_t0_device"]), de_fecha(fila["clock_t0_utc"]),
                   float(fila.get("clock_drift_ppm") or 0.0), fila.get("clock_fit_rmse_us"))
