"""El diálogo con la cintura, con una fuente mínima del otro lado."""

import asyncio

import numpy as np
import pytest
from apoyo import muestras

from contratos import ble
from contratos import mensajes_pb2 as pb
from host.cintura import Cintura, ComandoRechazado
from host.fuente import CONTROL, ESTADO, STREAM, ZANCADAS, Fuente


class Eco(Fuente):
    """Contesta lo que le digan, o no contesta."""

    def __init__(self, contestar=None):
        self.contestar, self.ahora = contestar, 1_000_000

    async def abrir(self, al_recibir, al_cortarse):
        self.al_recibir, self.al_cortarse, self.armador = al_recibir, al_cortarse, ble.Armador()

    async def cerrar(self): ...

    async def escribir(self, paquete):
        mensaje = self.armador.agregar(paquete)
        if mensaje is not None and self.contestar:
            self.contestar(self, pb.Comando.FromString(mensaje))

    def mandar(self, canal, mensaje, numero=0):
        for paquete in ble.fragmentar(mensaje.SerializeToString(), numero):
            self.al_recibir(canal, paquete)

    def ahora_us(self):
        return self.ahora


class Anotador:
    def __init__(self):
        self.llego = []

    def muestras(self, a): self.llego.append(("muestras", a))
    def evento(self, e): self.llego.append(("evento", e))
    def reporte(self, r): self.llego.append(("reporte", r))
    def info(self, i): self.llego.append(("info", i))
    def corte(self): self.llego.append(("corte", None))


def con_cintura(contestar, prueba):
    async def main():
        fuente, anotador = Eco(contestar), Anotador()
        cintura = Cintura(fuente, anotador)
        await cintura.conectar()
        await prueba(cintura, fuente, anotador)

    asyncio.run(main())


def test_un_comando_largo_va_y_vuelve():
    detalle = "x" * 600  # más de un paquete para cada lado

    def contestar(fuente, comando):
        assert list(comando.provision.set_activo.ids) == list(range(1, 300))
        fuente.mandar(CONTROL, pb.Respuesta(id=comando.id, resultado=pb.RESULTADO_OK, detalle=detalle))

    async def prueba(cintura, fuente, anotador):
        r = await cintura.pedir(provision=pb.Provision(set_activo=pb.SetActivo(feature_set_version=1, ids=range(1, 300))))
        assert r.detalle == detalle

    con_cintura(contestar, prueba)


def test_rechazo_silencio_y_respuesta_ajena():
    def contestar(fuente, comando):
        if comando.WhichOneof("cuerpo") == "cerrar":
            fuente.mandar(CONTROL, pb.Respuesta(id=comando.id + 7, resultado=pb.RESULTADO_OK))  # no es para este
            fuente.mandar(CONTROL, pb.Respuesta(id=comando.id, resultado=pb.RESULTADO_ERROR_ESTADO, detalle="no hay sesión"))

    async def prueba(cintura, fuente, anotador):
        with pytest.raises(ComandoRechazado, match="no hay sesión") as e:
            await cintura.pedir(cerrar=pb.Cerrar())
        assert e.value.resultado == pb.RESULTADO_ERROR_ESTADO
        with pytest.raises(TimeoutError, match="no contestó pedir_info"):
            await cintura.pedir(espera_s=0.02, pedir_info=pb.PedirInfo())

    con_cintura(contestar, prueba)


def test_un_corte_suelta_a_quien_esperaba():
    async def prueba(cintura, fuente, anotador):
        espera = asyncio.create_task(cintura.pedir(cerrar=pb.Cerrar()))
        await asyncio.sleep(0)
        fuente.al_cortarse()
        with pytest.raises(ConnectionError):
            await espera
        assert anotador.llego == [("corte", None)]

    con_cintura(None, prueba)


def test_el_intercambio_de_hora_toma_el_punto_medio():
    def contestar(fuente, comando):
        fuente.ahora += 30_000
        fuente.mandar(CONTROL, pb.Respuesta(id=comando.id, resultado=pb.RESULTADO_OK, hora=pb.RespuestaHora(t_device=77)))
        fuente.ahora += 500_000  # lo que tarde el host en atender la respuesta no cuenta

    async def prueba(cintura, fuente, anotador):
        par = await cintura.hora()
        assert (par.t_device, par.utc_us, par.incertidumbre_us) == (77, 1_015_000, 15_000)

    con_cintura(contestar, prueba)


def test_reparte_lo_que_llega_y_descarta_lo_ilegible():
    async def prueba(cintura, fuente, anotador):
        a = muestras(4)
        fuente.al_recibir(STREAM, next(iter(ble.fragmentar(a.tobytes(), 1))))
        fuente.mandar(ZANCADAS, pb.MensajeZancadas(evento=pb.Evento(tipo=pb.EVENTO_IC, pie=pb.PIE_DERECHO, stride_seq=9)))
        fuente.mandar(ESTADO, pb.MensajeEstado(reporte=pb.ReporteEstado(equipo=3, uptime_s=4)))
        fuente.mandar(ESTADO, pb.MensajeEstado(quietud=pb.IndicadorQuietud(equipo=1)))  # de la etapa 4: se ignora
        assert [q for q, _ in anotador.llego] == ["muestras", "evento", "reporte"]
        assert np.array_equal(anotador.llego[0][1], a)
        assert cintura.descartados == 0
        fuente.al_recibir(STREAM, bytes(ble.CABECERA_BYTES + 40))  # no son muestras enteras
        fuente.mandar(ZANCADAS, pb.MensajeZancadas(evento=pb.Evento(stride_seq=1)))  # sin pie ni tipo
        fuente.al_recibir(ESTADO, b"\x01")
        assert cintura.descartados == 3 and len(anotador.llego) == 3

    con_cintura(None, prueba)
