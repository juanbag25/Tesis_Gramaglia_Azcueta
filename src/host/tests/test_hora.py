"""La recta t_device -> UTC (ADR-056)."""

import numpy as np
import pytest

from host.cintura import Par
from host.hora import Reloj

T0, UTC0 = 7_000_000, 1_798_000_000_000_000


def reloj_de(segundos, deriva_ppm, demora_ms=(4, 40), semilla=1):
    """Intercambios con demoras al azar y distintas de ida que de vuelta, como las del BLE."""
    azar, reloj = np.random.default_rng(semilla), Reloj()
    for s in segundos:
        ida, vuelta = azar.uniform(*demora_ms, size=2) * 1000
        utc = UTC0 + round(s * 1e6 * (1 + deriva_ppm * 1e-6))
        reloj.agregar(Par(T0 + round(s * 1e6), utc + round((vuelta - ida) / 2), (ida + vuelta) / 2))
    return reloj


def test_una_hora_con_deriva():
    recta = reloj_de(np.arange(0, 3600, 10), deriva_ppm=35.0).recta()
    assert recta.deriva_ppm == pytest.approx(35.0, abs=2.0)
    for s in (0, 1800, 3600):
        verdad = UTC0 + s * 1e6 * (1 + 35e-6)
        assert abs(recta.a_utc_us(T0 + round(s * 1e6)) - verdad) < 4_000
    assert 1_000 < recta.rmse_us < 20_000


def test_con_pocos_pares_no_inventa_deriva():
    """Dos pares a 10 s con 20 ms de demora daban miles de ppm sin la referencia del cristal."""
    for semilla in range(20):
        assert abs(reloj_de([0, 10], 0.0, (5, 60), semilla).recta().deriva_ppm) < 50


def test_pesan_mas_los_intercambios_rapidos():
    reloj = Reloj()
    reloj.agregar(Par(T0, UTC0, 2_000))
    reloj.agregar(Par(T0, UTC0 + 80_000, 100_000))
    assert abs(reloj.recta().a_utc_us(T0) - UTC0) < 200


def test_sin_intercambios_no_hay_recta():
    with pytest.raises(ValueError, match="intercambio de hora"):
        Reloj().recta()
