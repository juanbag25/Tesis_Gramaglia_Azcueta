"""La sesión de punta a punta con la cintura simulada y una base en memoria."""

import asyncio

import numpy as np
import pytest
from apoyo import DERECHO, SANO, BaseFalsa, hasta_grabar, host_de_prueba

from contratos import crudo, sintetico
from contratos.hora import Recta, de_fecha
from host.crudo import leer
from host.reproduccion import CinturaSimulada, Grabacion
from host.sesion import Fase, FueraDeLugar, calibrar_pie


@pytest.fixture(scope="module")
def marcha():
    return Grabacion.sintetica(sintetico.Parametros(duracion_s=12.0))


def simulada(grabacion, **opciones):
    return CinturaSimulada(grabacion, **{"velocidad": None, **opciones})


async def avanzar(cintura, segundos):
    """Deja pasar un rato de la marcha."""
    fin = cintura.ahora_us() + segundos * 1e6
    while cintura.ahora_us() < fin:
        await asyncio.sleep(0)


def test_una_sesion_completa(tmp_path, marcha):
    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base, tramo_s=5.0)
        cintura = simulada(marcha)
        sesion = await hasta_grabar(host, cintura, DERECHO)
        assert host.fase is Fase.SESION
        await cintura.terminada.wait()
        await host.cerrar()
        assert host.fase is Fase.CONFIGURACION
        await host.apagar()
        return base, sesion, cintura._filas

    base, sesion, mandadas = asyncio.run(main())
    (s,) = base.filas("sessions")
    assert (s["id"], s["patient_id"], s["mode"], s["reference_foot"]) == (sesion, DERECHO, "exploratory", "right")
    assert (s["end_reason"], s["feature_set_version"], s["adaptation_enabled"]) == ("normal", "1", False)
    assert s["fsr_calibration"]["left"]["f_on"] > s["fsr_calibration"]["left"]["f_off"]
    assert de_fecha(s["ended_at"]) - de_fecha(s["started_at"]) == pytest.approx(12e6, abs=0.2e6)

    # Los eventos y las zancadas son los que se generaron.
    verdad = {(e.pie, e.stride_seq, e.tipo) for e in marcha.sesion.eventos}
    assert set(base.tablas["gait_events"]) == {(sesion, *v, s["started_at"]) for v in verdad}
    for pie in ("left", "right"):
        zancadas = sorted(base.filas("strides", foot=pie), key=lambda z: z["stride_seq"])
        assert [z["stride_seq"] for z in zancadas] == list(range(1, len(zancadas) + 1))
        for esta, otra in zip(zancadas, zancadas[1:]):
            assert esta["ended_at"] == otra["started_at"]
        assert "ended_at" not in zancadas[-1]
        for z in zancadas:
            (ic,) = base.filas("gait_events", foot=pie, stride_seq=z["stride_seq"], type="IC")
            assert ic["time"] == z["started_at"]

    # Los tramos juntos son, byte por byte, lo que mandó cada equipo.
    for equipo, rol in crudo.ROLES.items():
        tramos = base.filas("raw_blobs", device_id=f"id-SIMULADO-{rol}")
        assert [t["chunk_index"] for t in tramos] == [0, 1, 2]
        juntos = np.concatenate([leer(tmp_path / t["storage_url"]) for t in tramos])
        assert juntos.tobytes() == mandadas[mandadas["device_id"] == equipo].tobytes()
        assert all(t["storage_url"] in base.archivos for t in tramos)
        assert len(base.filas("device_status", device_role=rol)) == pytest.approx(12, abs=1)


def test_reenviar_no_duplica_ni_borra(tmp_path, marcha):
    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        cintura = simulada(marcha)
        await hasta_grabar(host, cintura)
        await cintura.terminada.wait()
        await host.cerrar()
        await host.apagar()
        antes = {t: {c: dict(f) for c, f in filas.items()} for t, filas in base.tablas.items()}
        for operacion in list(base.aplicadas):  # el mismo lote, entero y en orden
            await base.aplicar(operacion)
        assert base.tablas == antes

    asyncio.run(main())


@pytest.mark.parametrize("corte", ["link_lost", "insole_lost", "reboot"])
def test_un_corte_cierra_la_sesion_donde_terminan_los_datos(tmp_path, marcha, corte):
    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        cintura = simulada(marcha)
        await hasta_grabar(host, cintura)
        await avanzar(cintura, 6)
        cintura.simular(corte)
        assert host.ultima["motivo"] == corte
        assert host.fase is (Fase.ENCENDIDO if corte == "link_lost" else Fase.CONFIGURACION)
        assert await host.despachador.vaciar(5)
        (s,) = base.filas("sessions")
        assert s["end_reason"] == corte
        ultimo = max(f["time"] for t in ("gait_events", "device_status") for f in base.filas(t))
        crudo_hasta = max(f["end_time"] for f in base.filas("raw_blobs"))
        assert s["ended_at"] == max(ultimo, crudo_hasta)
        assert de_fecha(s["ended_at"]) - de_fecha(s["started_at"]) == pytest.approx(6e6, abs=0.3e6)

        if corte == "reboot":  # la misma sesión no se retoma: se abre otra (ADR-049)
            await host.preparar(SANO, "operational")
            await host.calibrar("sentado")
            await host.calibrar("parado")
            await avanzar(cintura, 1)
            await host.iniciar()
            await cintura.terminada.wait()
            await host.cerrar()
            assert await host.despachador.vaciar(5)
            assert [x["end_reason"] for x in base.filas("sessions")] == ["reboot", "normal"]
        await host.apagar()

    asyncio.run(main())


def test_una_sesion_que_quedo_abierta_se_cierra_al_arrancar(tmp_path, marcha):
    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        cintura = simulada(marcha, deriva_ppm=30.0)
        await hasta_grabar(host, cintura)
        await avanzar(cintura, 8)
        # Se cae el programa: nadie cierra nada, y lo que estaba en memoria se pierde.
        for tarea in host._tareas:
            tarea.cancel()
        await cintura.cerrar()
        host.cola.cerrar()

        otro = await host_de_prueba(tmp_path, base)
        assert otro.sucias == 1
        assert await otro.despachador.vaciar(5)
        (s,) = base.filas("sessions")
        assert s["end_reason"] == "unclean"
        filas = [f["time"] for t in ("gait_events", "device_status") for f in base.filas(t)]
        assert de_fecha(max(filas)) <= de_fecha(s["ended_at"]) < de_fecha(max(filas)) + 1e6
        assert de_fecha(s["ended_at"]) - de_fecha(s["started_at"]) == pytest.approx(7e6, abs=1.2e6)
        assert Recta.de_sesion(s).t0_device > 0
        await otro.apagar()

        tercero = await host_de_prueba(tmp_path, base)
        assert tercero.sucias == 0
        await tercero.apagar()

    asyncio.run(main())


def test_apagar_en_plena_sesion_la_deja_cerrada(tmp_path, marcha):
    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        cintura = simulada(marcha)
        await hasta_grabar(host, cintura)
        await avanzar(cintura, 3)
        await host.apagar()
        (s,) = base.filas("sessions")
        assert s["end_reason"] == "unclean"
        assert len(base.filas("raw_blobs")) == 3

    asyncio.run(main())


def test_la_recta_encuentra_la_deriva(tmp_path):
    marcha = Grabacion.sintetica(sintetico.Parametros(duracion_s=240.0))

    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        cintura = simulada(marcha, deriva_ppm=40.0)
        await hasta_grabar(host, cintura)
        await cintura.terminada.wait()
        await host.cerrar()
        await host.apagar()
        (s,) = base.filas("sessions")
        assert s["clock_drift_ppm"] == pytest.approx(40.0, abs=2.0)
        t = 5_000_000 + 120_000_000
        assert abs(Recta.de_sesion(s).a_utc_us(t) - (cintura._utc0 + 120_000_000 * (1 + 40e-6))) < 500

    asyncio.run(main())


def test_las_perdidas_se_cuentan_igual_de_los_dos_lados(tmp_path):
    marcha = Grabacion.sintetica(sintetico.Parametros(duracion_s=20.0, fraccion_perdidas=0.05))

    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        cintura = simulada(marcha)
        await hasta_grabar(host, cintura)
        await cintura.terminada.wait()
        await avanzar(cintura, 1.1)  # un reporte más, ya con todo mandado
        await host.cerrar()
        assert await host.despachador.vaciar(5)
        for rol, perdidas in host.ultima["perdidas"].items():
            assert 60 < perdidas < 140  # ~5 % de 2000
            assert max(f["packets_lost"] for f in base.filas("device_status", device_role=rol)) == perdidas
        await host.apagar()

    asyncio.run(main())


def test_cada_cosa_en_su_fase(tmp_path, marcha):
    async def main():
        base = BaseFalsa()
        host = await host_de_prueba(tmp_path, base)
        with pytest.raises(FueraDeLugar, match="fase 0"):
            await host.iniciar()
        base.es_local = False
        with pytest.raises(FueraDeLugar, match="base local"):
            await host.conectar(simulada(marcha))
        base.es_local = True
        cintura = simulada(marcha)
        await host.conectar(cintura)
        with pytest.raises(FueraDeLugar, match="fase 2"):
            await host.calibrar("sentado")
        with pytest.raises(FueraDeLugar, match="elegir el paciente"):
            await host.preparar("nadie", "exploratory")
        assert host.fase is Fase.CONFIGURACION
        await host.preparar(SANO, "exploratory")
        await host.calibrar("sentado")
        assert host.fase is Fase.CALIBRACION and host.calibracion is None
        await host.calibrar("parado")
        assert host.fase is Fase.VERIFICACION and all(c["bien"] for c in host.verificacion())
        await host.preparar(SANO, "exploratory")  # se puede volver atrás, y hay que calibrar de nuevo
        assert host.fase is Fase.CALIBRACION and host.calibracion is None
        await host.desconectar()
        assert host.fase is Fase.ENCENDIDO
        assert not base.filas("sessions")
        await host.apagar()

    asyncio.run(main())


def test_los_umbrales_son_los_de_adr_062():
    c = calibrar_pie([1000.0, 2000.0], [9000.0, 14000.0])
    assert (c["cero"], c["carga"]["total"]) == ({"fsr1": 1000.0, "fsr2": 2000.0, "total": 3000.0}, 23000.0)
    assert (c["f_on"], c["f_off"]) == (3000 + 0.15 * 20000, 3000 + 0.10 * 20000)
    with pytest.raises(FueraDeLugar, match="revisar la plantilla"):
        calibrar_pie([1000.0, 2000.0], [1000.0, 1500.0])


def test_una_grabacion_se_puede_volver_a_reproducir(tmp_path, marcha):
    async def sesion(grabacion, datos):
        base = BaseFalsa()
        host = await host_de_prueba(datos, base, tramo_s=5.0)
        cintura = simulada(grabacion)
        id_ = await hasta_grabar(host, cintura)
        await cintura.terminada.wait()
        await host.cerrar()
        await host.apagar()
        return base, datos / "raw" / SANO / id_

    async def main():
        base, carpeta = await sesion(marcha, tmp_path / "una")
        otra, _ = await sesion(Grabacion.de_tramos(carpeta), tmp_path / "dos")
        assert sum(t["n_samples"] for t in otra.filas("raw_blobs")) == 3600
        for pie in ("left", "right"):
            assert len(otra.filas("strides", foot=pie)) == pytest.approx(len(base.filas("strides", foot=pie)), abs=1)

    asyncio.run(main())
