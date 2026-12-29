# Placa v2 — versión simple (KiCad 10)

Placa base para el **Pico 2 W** soldado plano (ADR-066). El diseño y sus decisiones están en `docs/arquitectura/placa_v2.md` §3 y §4: ese documento manda. Esta carpeta tiene el dibujo.

> **Regenerado con KiCad 10 el 2026-12-29 (CP-43).** La revisión del 2026-12-27 encontró 57 de las 80 vías con el agujero dentro de un pad de soldadura (`placa_v2.md` §7.1). Con los generadores corregidos, `placa_v2_simple.kicad_pcb` y `fabricacion/` se rehicieron: 343 pistas y 82 vías, DRC con 0 violaciones, nada sin conectar y la paridad en 0, con la regla de las vías incluida.

| Archivo | Qué es |
|---|---|
| `placa_v2_simple.kicad_pro` | Proyecto, con las reglas de JLCPCB (pistas y separaciones de 0,15 mm como mínimo, vías de 0,6/0,3 mm, 0,3 mm al borde) y las clases de red (`Potencia`: 0,5 mm). |
| `placa_v2_simple.kicad_dru` | Regla propia del DRC: el agujero de una vía, a 0,2 mm o más del cobre de cualquier pad de montaje superficial. |
| `placa_v2_simple.kicad_sch` | Esquemático: cada pin lleva una etiqueta con su red. |
| `placa_v2_simple.kicad_pcb` | Placa de 2 capas, 55,5 × 42 mm. |
| `sym-lib-table`, `fp-lib-table` | Apuntan a `../bibliotecas` (símbolos del Pico 2 W, el ICM-45686 y la llave; huella del Pico 2 W, con sus dos agujeros de montaje del lado del USB). |
| `generador/` | Los scripts que generaron todo desde una sola lista de piezas y redes (ver abajo). |
| `fabricacion/` | Lo que se sube a JLCPCB: Gerber y taladros en un zip, la BOM y las posiciones (CPL). |

## Cómo está hecha

- **Capas:** 2. Arriba (F.Cu), las piezas y la mayoría de las pistas; abajo (B.Cu), las pistas que cruzan. Las dos capas tienen relleno de masa, unido por una vía al lado de cada pad de masa.
- **Vías fuera de los pads:** ninguna vía va dentro de un pad, ni a menos de 0,2 mm de su cobre. Con una vía adentro, al soldar en horno el estaño del pad se escurre por el agujero y la pieza puede quedar mal soldada. El pad que necesita una vía llega a ella con una pista corta. Lo exige el ruteador (`Router.sep_via_pad`) y lo controla el DRC con la regla de `placa_v2_simple.kicad_dru`.
- **Zonas sin cobre** (áreas de regla, `SIN_COBRE` en `gen_pcb.py`): arriba, debajo del IMU, entre sus filas de pads; abajo, bajo el cuerpo del IMU, sólo el relleno de masa, sin pistas ni vías; y arriba, debajo de TP4, TP5 y los tres pads de SWD del Pico, que quedan a la vista por abajo del módulo y no se usan.
- **Masa unida por construcción:** `gen_pcb.py` pone primero la vía de cada pad de masa, después rutea las señales y al final comprueba que todos los pads de masa quedan unidos por pistas, vías o relleno; al que queda aparte lo une con una pista (`unir_masa`). Las pistas cortan el relleno en islas, y una vía que cae en una isla no une nada.
- **Antena:** recorte de 14 × 9 mm bajo la antena del Pico y las zonas sin cobre de su huella (datasheet §2.2.1).
- **Generada desde un modelo:** el esquemático y la placa salieron de la misma lista de piezas y redes (`generador/modelo.py`), así que coinciden por construcción. Las pistas las trazó un ruteador automático (`generador/router.py`, búsqueda A* en una grilla de 0,05 mm) y las controló el DRC de KiCad, con la paridad contra el esquemático. Los scripts corren con el Python de KiCad (`C:\Program Files\KiCad\10.0\bin\python.exe`): `gen_lib.py` → `gen_pro.py` → `gen_sch.py` → netlist con `kicad-cli sch export netlist` → `gen_pcb.py` → `check.py` (DRC) → `fab.py` (salidas). De acá en adelante se puede editar en KiCad; si se edita a mano, los scripts ya no reflejan la placa.

## Cómo se regenera

Con el Python de KiCad (`C:\Program Files\KiCad\10.0\bin\python.exe -B`), desde esta carpeta. Para rehacer sólo el PCB no hace falta volver a correr `gen_lib.py`, `gen_pro.py` ni `gen_sch.py`: el esquemático no cambió.

1. El netlist: `kicad-cli sch export netlist -o %TEMP%\placa_v2_simple.net placa_v2_simple.kicad_sch`.
2. `generador/gen_pcb.py`. Tiene que terminar con las líneas `masa por pista: U2.6`, `masa unida por pista: R6.2` y `pistas 343 · vías 82`, sin ninguna que diga `FALLA`. (La imitación de `pcbnew` daba 338: no modelaba los pads de pasta sola del Pico, que desde el 2026-12-29 también apartan las vías.)
3. `generador/check.py` (DRC): 0 violaciones, nada sin conectar y la paridad en 0.
4. `generador/fab.py` (salidas para JLCPCB) y `../fab_pcbway_nextpcb.py` (las de PCBWay y NextPCB).

Los números del paso 2 salen de correr estos mismos scripts el 2026-12-28 con una imitación de `pcbnew`, sin KiCad: con el generador anterior, esa imitación dio las mismas 300 pistas y 80 vías que el `.kicad_pcb` guardado. Si KiCad da otros números, hay que mirar por qué antes de seguir.

## Antes de pedir

1. Regenerar (arriba) y correr el DRC en KiCad 10: tiene que dar 0 errores. La regla de las vías entra en ese DRC.
2. En la vista previa de JLCPCB, revisar la **rotación y el pin 1** de cada pieza (sobre todo el Pico 2 W, el USB-C, los SOT-23, los LED y los diodos).
3. Volver a mirar el stock (§9 de `placa_v2.md`).
