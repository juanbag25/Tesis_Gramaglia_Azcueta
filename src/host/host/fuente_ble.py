"""La cintura real, por BLE, con bleak (ADR-051).

Está escrita contra el contrato y probada con un cliente de mentira. Con el equipo se completa en la
etapa 4 del plan, cuando la cintura tenga su servicio: el emparejado con clave (ADR-028, que en
Windows se hace una vez desde la configuración de Bluetooth), el MTU que se negocia y cuánto tarda en
darse cuenta de un corte.
"""

from __future__ import annotations

import contextlib

from bleak import BleakClient, BleakScanner
from bleak.exc import BleakError

from contratos import ble_uuids
from host.fuente import CONTROL, ESTADO, STREAM, ZANCADAS, AlCortarse, AlRecibir, Fuente

CARACTERISTICAS = {
    CONTROL: ble_uuids.CONTROL,
    ESTADO: ble_uuids.ESTADO,
    ZANCADAS: ble_uuids.ZANCADAS,
    STREAM: ble_uuids.STREAM,
}


class CinturaBLE(Fuente):
    nombre = "cintura por BLE"

    def __init__(self, busqueda_s: float = 10.0) -> None:
        self._busqueda_s = busqueda_s
        self._cliente: BleakClient | None = None

    async def abrir(self, al_recibir: AlRecibir, al_cortarse: AlCortarse) -> None:
        def desconectada(cliente: BleakClient) -> None:
            if self._cliente is cliente:  # si no, la cerró el host
                self._cliente = None
                al_cortarse()

        servicio = ble_uuids.SERVICIO.lower()
        try:
            equipo = await BleakScanner.find_device_by_filter(
                lambda _, anuncio: servicio in (u.lower() for u in anuncio.service_uuids), timeout=self._busqueda_s)
            if equipo is None:
                raise ConnectionError("no aparece ninguna cintura: ¿está prendida y cerca?")
            self._cliente = BleakClient(equipo, disconnected_callback=desconectada)
            await self._cliente.connect()
            for canal, uuid in CARACTERISTICAS.items():
                await self._cliente.start_notify(uuid, lambda _, datos, canal=canal: al_recibir(canal, bytes(datos)))
        except (BleakError, TimeoutError, OSError) as e:
            await self.cerrar()
            raise ConnectionError(f"no se pudo conectar con la cintura: {e}") from e

    async def escribir(self, paquete: bytes) -> None:
        if self._cliente is None:
            raise ConnectionError("la cintura no está conectada")
        try:
            await self._cliente.write_gatt_char(ble_uuids.CONTROL, paquete, response=True)
        except (BleakError, OSError) as e:
            raise ConnectionError(f"no se pudo escribir en la cintura: {e}") from e

    async def cerrar(self) -> None:
        cliente, self._cliente = self._cliente, None
        if cliente is not None:
            with contextlib.suppress(BleakError, TimeoutError, OSError):
                await cliente.disconnect()
