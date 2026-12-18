# Placa v2 — versión simple (KiCad 10)

Placa base para el **Pico 2 W** soldado plano (ADR-066). El diseño y sus decisiones están en `docs/arquitectura/placa_v2.md` §3 y §4: ese documento manda. Esta carpeta tiene el dibujo.

| Archivo | Qué es |
|---|---|
| `placa_v2_simple.kicad_pro` | Proyecto, con las reglas de JLCPCB (pistas y separaciones de 0,15 mm como mínimo, vías de 0,6/0,3 mm, 0,3 mm al borde) y las clases de red (`Potencia`: 0,5 mm). |
| `placa_v2_simple.kicad_sch` | Esquemático: cada pin lleva una etiqueta con su red. |
| `placa_v2_simple.kicad_pcb` | Placa de 2 capas, 55,5 × 42 mm. |
| `sym-lib-table`, `fp-lib-table` | Apuntan a `../bibliotecas` (símbolos del Pico 2 W, el ICM-45686 y la llave; huella del Pico 2 W, con sus dos agujeros de montaje del lado del USB). |
| `generador/` | Los scripts que generaron todo desde una sola lista de piezas y redes (ver abajo). |
| `fabricacion/` | Lo que se sube a JLCPCB: Gerber y taladros en un zip, la BOM y las posiciones (CPL). |

## Cómo está hecha

- **Capas:** 2. Arriba (F.Cu), las piezas y la mayoría de las pistas; abajo (B.Cu), las pistas que cruzan. Las dos capas tienen relleno de masa, unido por vías junto a cada pad de masa.
- **Antena:** recorte de 14 × 9 mm bajo la antena del Pico y las zonas sin cobre de su huella (datasheet §2.2.1).
- **Generada desde un modelo:** el esquemático y la placa salieron de la misma lista de piezas y redes (`generador/modelo.py`), así que coinciden por construcción. Las pistas las trazó un ruteador automático (`generador/router.py`, búsqueda A* en una grilla de 0,05 mm) y las controló el DRC de KiCad, con la paridad contra el esquemático. Los scripts corren con el Python de KiCad (`C:\Program Files\KiCad\10.0\bin\python.exe`): `gen_lib.py` → `gen_pro.py` → `gen_sch.py` → netlist con `kicad-cli sch export netlist` → `gen_pcb.py` → `check.py` (DRC) → `fab.py` (salidas). De acá en adelante se puede editar en KiCad; si se edita a mano, los scripts ya no reflejan la placa.

## Antes de pedir

1. Abrir en KiCad 10 y correr el DRC: tiene que dar 0 errores.
2. En la vista previa de JLCPCB, revisar la **rotación y el pin 1** de cada pieza (sobre todo el Pico 2 W, el USB-C, los SOT-23, los LED y los diodos).
3. Volver a mirar el stock (§9 de `placa_v2.md`).
