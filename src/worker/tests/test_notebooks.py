"""Los notebooks que se commitean son plantillas: sin salidas, que con un paciente son datos de salud, y
sin una sesión elegida. Que corran se prueba en test_base.py, que tiene de dónde leer."""

from pathlib import Path

import nbformat
import pytest

NOTEBOOKS = sorted((Path(__file__).parents[1] / "notebooks").glob("*.ipynb"))


@pytest.mark.parametrize("ruta", NOTEBOOKS, ids=lambda r: r.stem)
def test_es_una_plantilla_limpia(ruta):
    notebook = nbformat.read(ruta, as_version=4)
    nbformat.validate(notebook)
    codigo = [c for c in notebook.cells if c.cell_type == "code"]
    assert not any(c.outputs or c.execution_count for c in codigo), "borrá las salidas antes de commitear"
    (parametros,) = [c for c in codigo if "parametros" in c.metadata.get("tags", [])]
    assert parametros.source.startswith("SESION = None"), "dejá SESION = None antes de commitear"


def test_estan_los_tres():
    assert {r.stem for r in NOTEBOOKS} >= {"crudo_con_eventos", "canal_de_estado", "muestras_perdidas"}
