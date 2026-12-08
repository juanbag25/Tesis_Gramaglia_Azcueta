"""Generador sintético de marcha: eventos conocidos y anomalías configurables."""

import numpy as np

from contratos import ble, muestra, sintetico
from contratos.muestra import Equipo
from contratos.sintetico import Parametros, Pausa, Pie


def eventos_por_zancada(sesion, pie):
    zancadas = {}
    for e in sesion.eventos:
        if e.pie == pie:
            zancadas.setdefault(e.stride_seq, {})[e.tipo] = e
    return zancadas


def test_basico():
    s = sintetico.generar(Parametros(duracion_s=20.0))
    for equipo in Equipo.PLANTILLA_IZQUIERDA, Equipo.PLANTILLA_DERECHA, Equipo.CINTURA:
        a = s.muestras[equipo]
        assert len(a) == 2000
        assert (a["device_id"] == equipo).all()
        assert (np.diff(a["t_device"].astype(np.int64)) == 10_000).all()
        assert (np.diff(a["seq"].astype(np.int64)) == 1).all()
    assert (s.muestras[Equipo.CINTURA][["fsr1", "fsr2", "fsr3", "fsr4"]].tolist() == [(0, 0, 0, 0)] * 2000)
    assert (s.muestras[Equipo.PLANTILLA_IZQUIERDA]["fsr3"] == 0).all()
    for pie in ("left", "right"):
        zancadas = eventos_por_zancada(s, pie)
        assert min(zancadas) == 1  # la primera zancada después de arm() es la 1
        completas = [z for z in zancadas.values() if set(z) == {"IC", "MS", "TO"}]
        assert len(completas) >= 14  # 20 s / 1,2 s por zancada
        for z in completas:
            assert z["IC"].t_device < z["MS"].t_device < z["TO"].t_device
            assert z["MS"].banderas == 0
        ics = sorted(z["IC"].t_device for z in zancadas.values() if "IC" in z)
        assert np.allclose(np.diff(ics), 1_200_000, atol=20_000)


def test_umbrales_adr062():
    s = sintetico.generar(Parametros(duracion_s=2.0))
    cal = s.calibracion["left"]
    rango = cal["carga"]["total"] - cal["cero"]["total"]
    assert cal["f_on"] == cal["cero"]["total"] + 0.15 * rango
    assert cal["f_off"] == cal["cero"]["total"] + 0.10 * rango
    assert cal["cero"]["fsr2"] == 2000  # talón: 200 cuentas x 10 lecturas


def test_no_crossover_solo_en_el_pie_indicado():
    s = sintetico.generar(Parametros(duracion_s=15.0, derecho=Pie(no_crossover=True, fraccion_apoyo=0.58)))
    ms_der = [e for e in s.eventos if e.tipo == "MS" and e.pie == "right"]
    ms_izq = [e for e in s.eventos if e.tipo == "MS" and e.pie == "left"]
    assert ms_der and all(e.banderas == sintetico.BANDERA_NO_CROSSOVER | sintetico.BANDERA_BAJA_CONFIANZA
                          for e in ms_der)
    assert ms_izq and all(e.banderas == 0 for e in ms_izq)


def test_pausa_deja_una_zancada_larga():
    s = sintetico.generar(Parametros(duracion_s=20.0, pausas=(Pausa(desde_s=6.0, duracion_s=3.0),)))
    assert len(s.pausas_us) == 1
    inicio, fin = s.pausas_us[0]
    assert fin - inicio == 3_000_000
    for pie in ("left", "right"):
        ics = sorted(e.t_device for e in s.eventos if e.tipo == "IC" and e.pie == pie)
        assert max(np.diff(ics)) >= 1_200_000 + 2_900_000
        assert not any(inicio < e.t_device < fin for e in s.eventos if e.pie == pie)
    quieta = s.muestras[Equipo.PLANTILLA_IZQUIERDA]
    dentro = (quieta["t_device"] > inicio + 100_000) & (quieta["t_device"] < fin - 100_000)
    assert np.abs(quieta["gy"][dentro]).max() < 5  # quieto: giro casi nulo (ruido)


def test_perdidas_dejan_huecos_en_seq():
    s = sintetico.generar(Parametros(duracion_s=10.0, fraccion_perdidas=0.05, seq0=(10, 20, 4_294_967_290)))
    izq = s.muestras[Equipo.PLANTILLA_IZQUIERDA]
    assert 900 < len(izq) < 990
    assert izq["seq"][0] >= 10
    cintura = s.muestras[Equipo.CINTURA]["seq"].astype(np.int64)
    assert cintura.min() < 10  # el seq da la vuelta en 2^32


def test_notificaciones_stream():
    s = sintetico.generar(Parametros(duracion_s=1.0))
    notificaciones = sintetico.notificaciones_stream(s)
    assert len(notificaciones) == 3 * 100 // 4
    leidas = [m for n in notificaciones for m in ble.muestras_de_notificacion(n)[1]]
    esperado = sintetico.intercaladas(s)
    assert [muestra.empaquetar(m) for m in leidas] == [esperado[i : i + 1].tobytes() for i in range(len(esperado))]


def test_eventos_proto():
    s = sintetico.generar(Parametros(duracion_s=3.0))
    mensajes = sintetico.eventos_proto(s)
    assert len(mensajes) == len(s.eventos)
    assert all(m.WhichOneof("cuerpo") == "evento" for m in mensajes)
