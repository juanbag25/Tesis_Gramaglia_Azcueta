"""El entorno del worker: los contratos y la pila numérica."""

import numpy as np
import pandas as pd

from contratos import catalogo, muestra, sintetico
from contratos.muestra import Equipo


def test_crudo_sintetico_en_unidades_fisicas():
    s = sintetico.generar(sintetico.Parametros(duracion_s=3.0))
    izq = pd.DataFrame(muestra.a_unidades_fisicas(s.muestras[Equipo.PLANTILLA_IZQUIERDA]))
    assert len(izq) == 300
    assert izq["gy"].abs().max() > 100  # el pie gira cientos de °/s en el vuelo
    assert np.isclose(izq["fsr2"].max(), 2600, rtol=0.02)  # pico del talón, en cuentas del ADC


def test_lee_el_catalogo():
    c = catalogo.cargar()
    assert len(c.set_activo(1).ids) == 38
