"""De lo que llega a las filas: zancadas, eventos y estado (ADR-046, ADR-064)."""

from datetime import timedelta

import pytest
from apoyo import muestras

from contratos import mensajes_pb2 as pb
from contratos.hora import a_fecha
from host.cintura import Par
from host.hora import Reloj
from host.ingesta import EquipoRegistrado, Ingesta

UTC0 = 1_798_000_000_000_000
INICIO = a_fecha(UTC0)


@pytest.fixture
def ingesta(tmp_path):
    reloj = Reloj()
    reloj.agregar(Par(0, UTC0, 1000))
    equipos = {rol: EquipoRegistrado(f"id-{rol}", "1.0") for rol in ("insole_left", "insole_right", "waist")}
    return Ingesta("s", "p", INICIO, equipos, reloj, tmp_path, duracion_tramo_s=1.0)


def evento(tipo, numero, t_s, pie=pb.PIE_IZQUIERDO, **campos):
    return pb.Evento(tipo=tipo, pie=pie, stride_seq=numero, t_device=round(t_s * 1e6), **{"confianza": 0.9, **campos})


def por_tabla(operaciones):
    return [(o.destino, o.datos) for o in operaciones if o.tipo == "upsert"]


def a_los(segundos):
    return (INICIO + timedelta(seconds=segundos)).isoformat()


def test_el_ic_siguiente_cierra_la_zancada(ingesta):
    ingesta.evento(evento(pb.EVENTO_IC, 1, 1.0))
    ingesta.evento(evento(pb.EVENTO_MS, 1, 1.3, banderas=pb.BANDERA_NO_CROSSOVER | pb.BANDERA_BAJA_CONFIANZA))
    (zancadas, abiertas), (_, eventos) = por_tabla(ingesta.volcar())
    assert zancadas == "strides"
    assert abiertas == [{"session_id": "s", "patient_id": "p", "session_started_at": INICIO.isoformat(), "foot": "left",
                         "stride_seq": 1, "device_id": "id-insole_left", "started_at": a_los(1.0), "flags": []}]
    assert [(e["type"], e["flags"]) for e in eventos] == [("IC", []), ("MS", ["baja_confianza", "no_crossover"])]

    ingesta.evento(evento(pb.EVENTO_TO, 1, 1.8))
    ingesta.evento(evento(pb.EVENTO_IC, 2, 2.2, banderas=pb.BANDERA_BAJA_CONFIANZA))
    abiertas, cerradas, eventos = (filas for _, filas in por_tabla(ingesta.volcar()))
    assert [(z["stride_seq"], z["flags"], "ended_at" in z) for z in abiertas] == [(2, ["baja_confianza"], False)]
    assert [(z["stride_seq"], z["started_at"], z["ended_at"]) for z in cerradas] == [(1, a_los(1.0), a_los(2.2))]
    assert [(e["type"], e["stride_seq"], e["time"]) for e in eventos] == [("TO", 1, a_los(1.8)), ("IC", 2, a_los(2.2))]
    assert ingesta.volcar() == []
    assert ingesta.zancadas == {"left": 2, "right": 0}


def test_los_pies_no_se_mezclan(ingesta):
    ingesta.evento(evento(pb.EVENTO_IC, 1, 1.0))
    ingesta.evento(evento(pb.EVENTO_IC, 1, 1.6, pie=pb.PIE_DERECHO))
    ingesta.evento(evento(pb.EVENTO_IC, 2, 2.2))
    abiertas, cerradas, _ = (filas for _, filas in por_tabla(ingesta.volcar()))
    assert [(z["foot"], z["stride_seq"], z["device_id"]) for z in abiertas] == [
        ("right", 1, "id-insole_right"), ("left", 2, "id-insole_left")]
    assert [(z["foot"], z["stride_seq"]) for z in cerradas] == [("left", 1)]


def test_si_se_pierde_un_ic_la_zancada_queda_marcada(ingesta):
    ingesta.evento(evento(pb.EVENTO_IC, 1, 1.0))
    ingesta.evento(evento(pb.EVENTO_MS, 2, 2.5))  # el IC 2 no llegó
    ingesta.evento(evento(pb.EVENTO_TO, 2, 3.0))
    ingesta.evento(evento(pb.EVENTO_IC, 4, 4.6))  # y de la 3 no llegó nada
    (_, abiertas), (_, eventos) = por_tabla(ingesta.volcar())
    assert [(z["stride_seq"], z["started_at"], z["flags"]) for z in abiertas] == [
        (1, a_los(1.0), []), (2, a_los(2.5), ["baja_confianza"]), (4, a_los(4.6), [])]
    assert len(eventos) == 4


def test_un_valor_que_json_no_tiene_va_como_null(ingesta):
    ingesta.evento(evento(pb.EVENTO_IC, 1, 1.0, confianza=float("nan")))
    ingesta.reporte(pb.ReporteEstado(equipo=1, t_device=1_000_000, temperatura_imu_c=float("inf"), bateria_mv=4000))
    _, (_, eventos), (_, estados) = por_tabla(ingesta.volcar())
    assert eventos[0]["confidence"] is None
    assert (estados[0]["imu_temp_c"], estados[0]["battery_mv"], estados[0]["time"]) == (None, 4000, a_los(1.0))


def test_el_archivo_sube_antes_que_su_fila(ingesta):
    a = muestras(150, t0=0)
    for i in range(0, 150, 4):
        ingesta.muestras(a[i : i + 4])
    subir, registrar = ingesta.volcar()
    assert (subir.tipo, subir.destino) == ("subir", "raw/p/s/insole_left/samples/00000.parquet")
    fila = registrar.datos[0]
    assert (fila["chunk_index"], fila["n_samples"], fila["device_id"]) == (0, 100, "id-insole_left")
    assert (fila["start_time"], fila["end_time"]) == (a_los(0), a_los(0.99))
    assert [o.tipo for o in ingesta.terminar()] == ["subir", "upsert"]


def test_cuenta_lo_que_falta_por_el_seq(ingesta):
    a = muestras(100)
    ingesta.muestras(a[:10])
    ingesta.muestras(a[15:20])
    ingesta.muestras(a[60:])
    conteo = ingesta.conteo["insole_left"]
    assert (conteo.llegaron, conteo.perdidas) == (55, 45)
    assert ingesta.conteo["waist"].perdidas == 0


def test_un_disco_lleno_se_avisa_y_no_frena_el_cierre(ingesta, monkeypatch):
    import pyarrow.parquet as pq

    def lleno(*_, **__):
        raise OSError("disco lleno")

    ingesta.muestras(muestras(50))
    ingesta.evento(evento(pb.EVENTO_IC, 1, 1.0))
    monkeypatch.setattr(pq, "write_table", lleno)
    assert [o.destino for o in ingesta.terminar()] == ["strides", "gait_events"]
    assert "disco lleno" in ingesta.problema
