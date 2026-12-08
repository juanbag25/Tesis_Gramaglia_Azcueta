"""Ubica el `eco` de C (src/firmware/shared/tests/eco.c) para las pruebas de ida y vuelta.

Se compila con `uv run src/firmware/tools/fw.py probar`. Si no está, esas pruebas se saltean;
con MARCHA_EXIGIR_C=1 (CI) fallan.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

FW = Path(__file__).resolve().parents[3]


@pytest.fixture(scope="session")
def eco() -> Path:
    candidatos = [os.environ.get("MARCHA_ECO", "")]
    candidatos += [str(FW / "build/pc/shared/tests" / n) for n in ("eco.exe", "eco")]
    for c in candidatos:
        if c and Path(c).is_file():
            return Path(c)
    if os.environ.get("MARCHA_EXIGIR_C") == "1":
        pytest.fail("no está el eco de C: correr tools/fw.py probar antes")
    pytest.skip("no está el eco de C (tools/fw.py probar lo compila)")
    return Path(shutil.which("eco") or "")
