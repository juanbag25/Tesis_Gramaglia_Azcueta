"""Cabecera de fragmentación de BLE y marco con largo de TCP."""

import pytest

from contratos import ble, ble_uuids, muestra, tramas
from contratos import mensajes_pb2 as pb
from contratos.muestra import Muestra


def test_tamanos():
    assert ble.CONTENIDO_MAX == 179
    m = Muestra(1, 0, 0, (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0, 0))
    paquete = ble.notificacion_stream([m] * 4, 9)
    assert len(paquete) == 3 + 4 * 39 <= ble.BYTES_UTILES


def test_fragmentar_y_armar():
    mensaje = bytes(range(256)) * 2
    paquetes = ble.fragmentar(mensaje, 300)
    assert [len(p) for p in paquetes] == [182, 182, 3 + 512 - 2 * 179]
    assert paquetes[0][0] == 300 & 0xFF
    a = ble.Armador()
    assert a.agregar(paquetes[0]) is None
    assert a.agregar(paquetes[1]) is None
    assert a.agregar(paquetes[2]) == mensaje
    with pytest.raises(ValueError):
        a.agregar(paquetes[1])  # fuera de orden
    assert ble.Armador().agregar(ble.fragmentar(b"", 0)[0]) == b""
    with pytest.raises(ValueError):
        ble.fragmentar(bytes(179 * 255 + 1), 0)


def test_stream_ida_y_vuelta():
    ms = [Muestra(3, i, 1000 * i, (i, -i, 0), (0, 0, 1), (5, 6, 7), (0, 0, 0, 0)) for i in range(4)]
    cabecera, leidas = ble.muestras_de_notificacion(ble.notificacion_stream(ms, 1))
    assert cabecera == ble.Cabecera(1, 0, 1)
    assert leidas == ms


def test_uuids():
    assert ble_uuids.SERVICIO.startswith("7d990001")
    assert list(ble_uuids.CARACTERISTICAS) == ["stream", "zancadas", "estado", "control", "ota"]
    assert len(set(ble_uuids.CARACTERISTICAS.values())) == 5
    assert "AUTHENTICATION_REQUIRED" in ble_uuids.PROPIEDADES["control"]


def test_varint():
    for n in (0, 1, 127, 128, 300, 2**32, 2**63):
        valor, fin = tramas.leer_varint(tramas.varint(n))
        assert valor == n and fin == len(tramas.varint(n))
    with pytest.raises(ValueError):
        tramas.leer_varint(b"\x80")


def test_con_largo():
    msgs = [pb.MensajeUdp(beacon=pb.Beacon(numero=i, t_cintura=10**12 + i)) for i in range(3)]
    flujo = b"".join(tramas.con_largo(m) for m in msgs)
    leidos = [pb.MensajeUdp.FromString(c) for c in tramas.separar(flujo)]
    assert leidos == msgs
    with pytest.raises(ValueError):
        list(tramas.separar(flujo[:-1]))
