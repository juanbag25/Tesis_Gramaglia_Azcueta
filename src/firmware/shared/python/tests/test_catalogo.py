"""Catálogo de features (features.toml): lectura y validación."""

import dataclasses

import pytest

from contratos import catalogo


def test_carga_y_conteo():
    c = catalogo.cargar()
    assert len(c.features) == 47
    assert [f.id for f in c.features] == list(range(1, 48))
    bloques = {}
    for f in c.features:
        bloques.setdefault(f.bloque, []).append(f.id)
    assert {b: len(ids) for b, ids in bloques.items()} == {
        "A": 9, "B": 4, "C": 6, "D": 6, "E": 5, "F": 6, "G": 3, "H": 5, "I": 3,
    }


def test_set_activo_2fsr():
    """ADR-023 y ADR-040: apagadas #18 y el bloque E (hardware) y el bloque I (alcance)."""
    c = catalogo.cargar()
    s = c.set_activo(1)
    assert s.nombre == "2fsr"
    apagadas = set(range(1, 48)) - set(s.ids)
    assert apagadas == {18, 22, 23, 24, 25, 42, 45, 46, 47}
    por_id = c.por_id()
    assert not any("fsr_ml" in por_id[i].entradas or "imu_cintura" in por_id[i].entradas for i in s.ids)


def test_fichas_conocidas():
    p = catalogo.cargar().por_id()
    assert p[4].scope == "bilateral" and p[39].scope == "bilateral"
    assert p[45].scope == "trunk" and p[45].fase is None
    assert p[12].instancias == "fsr_x_subfase"
    assert p[7].depende_de == (6, 1)
    assert p[8].params == {"ventana_zancadas_min": 10}
    assert p[6].banderas & (1 << catalogo.BANDERAS.index("zupt"))


def test_validar_detecta_errores():
    c = catalogo.cargar()
    f0 = c.features[0]
    roto = dataclasses.replace(c, features=(dataclasses.replace(f0, bloque="Z"), *c.features[1:]))
    assert any("bloque" in e for e in catalogo.validar(roto))
    roto = dataclasses.replace(c, features=(dataclasses.replace(f0, entradas=("presion",)), *c.features[1:]))
    assert any("entrada desconocida" in e for e in catalogo.validar(roto))
    ciclo = (dataclasses.replace(f0, depende_de=(5,)), *c.features[1:])  # #5 depende de #1
    assert any("ciclo" in e for e in catalogo.validar(dataclasses.replace(c, features=ciclo)))
    sin_dep = dataclasses.replace(c, sets=(catalogo.SetActivo(9, "x", (7,)),))  # #7 necesita 6 y 1
    assert any("depende de" in e for e in catalogo.validar(sin_dep))


def test_formato_desconocido(tmp_path):
    ruta = tmp_path / "f.toml"
    ruta.write_text("formato = 2\n", encoding="utf-8")
    with pytest.raises(catalogo.CatalogoInvalido):
        catalogo.cargar(ruta)
