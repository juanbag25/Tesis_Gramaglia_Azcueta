"""La fuente BLE con un bleak de mentira: que use bien el contrato. Con el equipo se prueba en la etapa 4."""

import asyncio
from types import SimpleNamespace

import pytest
from bleak.exc import BleakError

from contratos import ble_uuids
from host import fuente_ble
from host.fuente import CONTROL, STREAM, ZANCADAS

CINTURA = SimpleNamespace(service_uuids=[ble_uuids.SERVICIO.upper()])
OTRO = SimpleNamespace(service_uuids=["0000180f-0000-1000-8000-00805f9b34fb"])


class Cliente:
    """Lo que la fuente usa de BleakClient."""

    ultimo = None

    def __init__(self, equipo, disconnected_callback):
        self.equipo, self.desconectada = equipo, disconnected_callback
        self.avisos, self.escrito, self.falla = {}, [], None
        Cliente.ultimo = self

    async def connect(self): ...

    async def start_notify(self, uuid, callback):
        self.avisos[uuid] = callback

    async def write_gatt_char(self, uuid, datos, response):
        if self.falla:
            raise self.falla
        self.escrito.append((uuid, datos, response))

    async def disconnect(self):
        self.desconectada(self)  # bleak avisa también cuando el que corta es el host


@pytest.fixture
def aire(monkeypatch):
    """Los equipos que se ven anunciando."""
    anuncios = [("auriculares", OTRO), ("cintura", CINTURA)]

    async def buscar(filtro, timeout):
        return next((equipo for equipo, anuncio in anuncios if filtro(equipo, anuncio)), None)

    monkeypatch.setattr(fuente_ble.BleakScanner, "find_device_by_filter", buscar)
    monkeypatch.setattr(fuente_ble, "BleakClient", Cliente)
    return anuncios


def test_se_conecta_a_la_cintura_y_escucha_los_cuatro_canales(aire):
    async def main():
        llego, cortes = [], []
        fuente = fuente_ble.CinturaBLE()
        await fuente.abrir(lambda canal, datos: llego.append((canal, datos)), lambda: cortes.append(1))
        cliente = Cliente.ultimo
        assert cliente.equipo == "cintura"
        assert set(cliente.avisos) == {ble_uuids.STREAM, ble_uuids.ZANCADAS, ble_uuids.ESTADO, ble_uuids.CONTROL}
        cliente.avisos[ble_uuids.STREAM](None, bytearray(b"abc"))
        cliente.avisos[ble_uuids.ZANCADAS](None, bytearray(b"de"))
        assert llego == [(STREAM, b"abc"), (ZANCADAS, b"de")]
        await fuente.escribir(b"hola")
        assert cliente.escrito == [(ble_uuids.CONTROL, b"hola", True)]  # con confirmación
        await fuente.cerrar()
        assert cortes == []  # la cerró el host: no es un corte
        with pytest.raises(ConnectionError):
            await fuente.escribir(b"nada")

    asyncio.run(main())


def test_un_corte_se_avisa_una_vez(aire):
    async def main():
        cortes = []
        fuente = fuente_ble.CinturaBLE()
        await fuente.abrir(lambda *_: None, lambda: cortes.append(1))
        Cliente.ultimo.desconectada(Cliente.ultimo)
        await fuente.cerrar()
        assert cortes == [1]

    asyncio.run(main())


def test_los_errores_de_bleak_salen_como_connection_error(aire, monkeypatch):
    async def main():
        fuente = fuente_ble.CinturaBLE()
        await fuente.abrir(lambda *_: None, lambda: None)
        Cliente.ultimo.falla = BleakError("se fue")
        with pytest.raises(ConnectionError, match="se fue"):
            await fuente.escribir(b"x")
        aire.clear()
        with pytest.raises(ConnectionError, match="no aparece ninguna cintura"):
            await fuente_ble.CinturaBLE().abrir(lambda *_: None, lambda: None)

        async def sin_bluetooth(filtro, timeout):
            raise BleakError("el Bluetooth está apagado")

        monkeypatch.setattr(fuente_ble.BleakScanner, "find_device_by_filter", sin_bluetooth)
        with pytest.raises(ConnectionError, match="apagado"):
            await fuente_ble.CinturaBLE().abrir(lambda *_: None, lambda: None)

    asyncio.run(main())


def test_los_canales_son_los_del_contrato():
    assert fuente_ble.CARACTERISTICAS[CONTROL] == ble_uuids.CONTROL
    assert set(fuente_ble.CARACTERISTICAS.values()) == set(ble_uuids.CARACTERISTICAS.values()) - {ble_uuids.OTA}
