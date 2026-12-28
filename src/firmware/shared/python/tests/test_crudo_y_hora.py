"""Lo que acuerdan el host y el worker: el formato del crudo (ADR-055) y la recta de hora (ADR-056)."""

from datetime import UTC, datetime, timedelta, timezone

import numpy as np
import pytest

from contratos import crudo, muestra
from contratos.hora import Recta, a_fecha, de_fecha


def test_la_ruta_del_crudo_es_la_de_adr_055():
    assert crudo.ruta("p", "s", "waist", 7) == "raw/p/s/waist/samples/00007.parquet"
    assert crudo.ruta("p", "s", "insole_left", 0, crudo.SYNC) == "raw/p/s/insole_left/sync/00000.parquet"
    with pytest.raises(ValueError):
        crudo.ruta("p", "s", "plantilla", 0)


def test_los_metadatos_van_y_vuelven():
    m = crudo.Metadatos("abc", "insole_right", 3, (100, 30_099), firmware="1.2.0")
    assert crudo.Metadatos.del_pie(m.a_pie()) == m
    assert m.escalas["ax"] == muestra.ESCALAS["ax"]
    with pytest.raises(ValueError, match="no lo escribió el host"):
        crudo.Metadatos.del_pie({b"pandas": b"{}"})
    otro = crudo.Metadatos("abc", "waist", 0, (0, 1), formato=2)
    with pytest.raises(ValueError, match="formato de crudo 2"):
        crudo.Metadatos.del_pie(otro.a_pie())


def test_la_hora_no_pierde_microsegundos():
    fecha = datetime(2026, 12, 27, 3, 4, 5, 678_901, tzinfo=UTC)
    assert a_fecha(de_fecha(fecha)) == fecha
    assert de_fecha(fecha.isoformat()) == de_fecha(fecha)
    argentina = fecha.astimezone(timezone(timedelta(hours=-3)))
    assert de_fecha(argentina) == de_fecha(fecha)
    with pytest.raises(ValueError, match="huso"):
        de_fecha("2026-12-27T03:04:05")


def test_la_recta_traduce_igual_un_numero_que_un_arreglo():
    t0 = de_fecha(datetime(2026, 12, 27, tzinfo=UTC))
    recta = Recta(t0_device=5_000_000, t0_utc_us=t0, deriva_ppm=20.0, rmse_us=12.5)
    ocho_horas = 5_000_000 + 8 * 3600 * 1_000_000
    assert recta.a_utc_us(5_000_000) == t0
    assert recta.a_utc_us(ocho_horas) == t0 + 8 * 3600 * 1_000_000 + 576_000  # 20 ppm en 8 h son 0,576 s
    t = np.array([0, 5_000_000, 5_000_001, ocho_horas], dtype=np.uint64)
    assert recta.a_utc_us(t).tolist() == [recta.a_utc_us(int(x)) for x in t]


def test_la_recta_va_y_vuelve_de_la_sesion():
    recta = Recta(123_456_789, de_fecha("2026-12-27T10:00:00.123456+00:00"), -7.25, 850.0)
    assert Recta.de_sesion(recta.columnas()) == recta
    with pytest.raises(ValueError, match="no tiene la recta"):
        Recta.de_sesion({"clock_t0_device": None, "clock_t0_utc": None})
