"""El buffer local y quien lo vacía."""

import asyncio

import pytest

from host.cola import Cola, Despachador, EnUso, Operacion, Rechazada, Reintentable, SesionAbierta


def op(destino, datos=None):
    return Operacion("upsert", destino, datos or [{"id": 1}])


@pytest.fixture
def archivo(tmp_path):
    return tmp_path / "cola.sqlite"


def test_sobrevive_al_programa_y_mantiene_el_orden(archivo):
    cola = Cola(archivo)
    cola.agregar([op("a", [{"nota": "ñandú"}]), op("b")], abierta=SesionAbierta("s1", 5, {"clock_t0_device": 1}))
    cola.agregar([op("c")])
    cola.cerrar()
    cola = Cola(archivo)
    assert cola.abiertas() == [SesionAbierta("s1", 5, {"clock_t0_device": 1})]
    orden = []
    while (o := cola.primera()) is not None:
        orden.append((o.destino, o.datos))
        cola.confirmar(o.n)
    assert orden == [("a", [{"nota": "ñandú"}]), ("b", [{"id": 1}]), ("c", [{"id": 1}])]
    cola.agregar([], cerrada="s1")
    assert cola.abiertas() == []
    cola.cerrar()


def test_no_la_toman_dos_programas(archivo):
    cola = Cola(archivo)
    with pytest.raises(EnUso, match="ya hay un host"):
        Cola(archivo)
    cola.agregar([op("a")])  # el primero sigue andando
    cola.cerrar()
    Cola(archivo).cerrar()


def test_el_despachador_espera_la_red_y_aparta_lo_rechazado(archivo, monkeypatch):
    monkeypatch.setattr(Despachador, "ESPERA_S", 0.01)
    cola, aplicadas, cortes = Cola(archivo), [], iter([True, True])

    async def aplicar(o):
        if o.destino == "b" and next(cortes, False):
            raise Reintentable("sin red")
        if o.destino == "mala":
            raise Rechazada("no existe la sesión")
        aplicadas.append(o.destino)

    async def main():
        d = Despachador(cola)
        tarea = asyncio.create_task(d.correr())
        cola.agregar([op("a"), op("b"), op("mala"), op("c")])
        d.avisar()
        assert not await d.vaciar(0.05)  # todavía no entró nadie a la base: no se pierde nada
        d.conectar(aplicar)
        assert await d.vaciar(5)
        tarea.cancel()
        assert d.problema == ""

    asyncio.run(main())
    assert aplicadas == ["a", "b", "c"]
    assert cola.cuenta() == (0, 1)
    assert cola.errores() == ["mala: no existe la sesión"]
    cola.reintentar_apartadas()
    assert cola.cuenta() == (1, 0)
    cola.cerrar()
