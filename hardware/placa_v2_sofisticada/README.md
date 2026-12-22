# Placa v2 — versión sofisticada (KiCad 10)

Todo en una placa: **RP2350B + radio RM2 + 16 MB** (ADR-066). El diseño y sus decisiones están en `docs/arquitectura/placa_v2.md` §3 y §5: ese documento manda. Esta carpeta tiene el dibujo.

| Archivo | Qué es |
|---|---|
| `placa_v2_sofisticada.kicad_pro` | Proyecto, con reglas de 4 capas para JLCPCB (pistas y separaciones de 0,15 mm, vías de 0,45/0,2 mm, 0,3 mm al borde) y la clase `Potencia`. |
| `placa_v2_sofisticada.kicad_sch` | Esquemático en una hoja A1, por bloques: alimentación, micro y memoria, radio, sensores. Cada pin lleva una etiqueta con su red: **dos pines con la misma etiqueta están unidos**, igual que con un cable. |
| `placa_v2_sofisticada.kicad_pcb` | Placa de 4 capas, 42 × 48 mm y 1,0 mm (`placa_v2.md` §5.0). |
| `sym-lib-table`, `fp-lib-table` | Apuntan a `../bibliotecas` (RM2, ICM-45686 y la bobina del regulador; ver `bibliotecas/fuentes/LEEME.md`). |
| `generador/` | Los scripts que generan todo desde una sola lista de piezas y redes (ver abajo). |
| `fabricacion/` | Lo que se sube a JLCPCB: Gerber y taladros en un zip, la BOM y las posiciones (CPL). |

## Cómo está hecha

- **Capas:** arriba (F.Cu), las piezas y la mayoría de las pistas; **In1 = plano de masa**; **In2 = plano de 3,3 V**; abajo (B.Cu), pistas. Cada pad de masa o de 3,3 V baja por una vía a su plano.
- **Núcleo copiado del diseño mínimo de Raspberry Pi** (`generador/nucleo_minimo.json`, sacado de `Minimal-KiCAD.zip`, MIT): la bobina del regulador, sus tres capacitores, la resistencia de VREG_AVDD, las del USB y el capacitor de QSPI/OTP, con sus zonas de cobre, pistas y vías, en la misma posición respecto del pin 61. El lado de arriba del QFN tiene los mismos pines y en el mismo orden en el RP2350A del diseño mínimo y en el B.
- **Pines de alimentación del micro:** cada IOVDD baja por una pista corta hacia adentro y una vía al plano de 3,3 V; cada DVDD, a una vía de la red de 1,1 V, que el ruteador une con el regulador.
- **Radio:** la huella del RM2 trae la zona sin cobre de la antena como regla, así que nada la invade.
- **Generada desde un modelo:** el esquemático y la placa salieron de la misma lista de piezas y redes (`generador/modelo.py`), así que coinciden por construcción. Las pistas las trazó el ruteador del generador (`generador/router.py`) y las controló el DRC de KiCad, con la paridad contra el esquemático.

## Cómo se regenera

Con el Python de KiCad (`C:\Program Files\KiCad\10.0\bin\python.exe -B`):

1. `../placa_v2_simple/generador/gen_lib.py` (la biblioteca es común a las dos placas);
2. `generador/gen_pro.py` y `generador/gen_sch.py`;
3. el netlist: `kicad-cli sch export netlist -o %TEMP%\placa_v2_sofisticada.net placa_v2_sofisticada.kicad_sch`;
4. `generador/gen_pcb.py` (unos 5 minutos; `--sin-rutas` sólo ubica, `--desde-json` reusa las pistas de `tracks.json`);
5. `generador/check.py` (DRC) y `generador/fab.py` (salidas).

Si se edita la placa a mano en KiCad, los scripts ya no la reflejan.

## Antes de pedir

1. Abrir en KiCad 10 y correr el DRC: tiene que dar 0 errores.
2. En la vista previa de JLCPCB, revisar la **rotación y el pin 1** de cada pieza (sobre todo el RP2350B, la memoria, el RM2, el USB-C, la bobina —su punto va del lado de 1V1—, los SOT-23, los LED y los diodos).
3. Elegir **4 capas, 1,0 mm y ENIG**, y volver a mirar el stock (§9 de `placa_v2.md`).
