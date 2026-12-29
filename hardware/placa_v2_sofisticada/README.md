# Placa v2 — versión sofisticada (KiCad 10)

Todo en una placa: **RP2350B + radio RM2 + 16 MB** (ADR-066). El diseño y sus decisiones están en `docs/arquitectura/placa_v2.md` §3 y §5: ese documento manda. Esta carpeta tiene el dibujo.

> **Pendiente (CP-43): regenerar el PCB antes de pedir.** La revisión del 2026-12-27 encontró 121 de las 184 vías con el agujero dentro de un pad de soldadura, una pista y una vía debajo del IMU, y que arriba faltaban los rótulos del motor y del interruptor (`placa_v2.md` §7.1). Los scripts de `generador/` ya están corregidos (2026-12-29), pero **`placa_v2_sofisticada.kicad_pcb` y `fabricacion/` todavía son los del 2026-12-22: no se pide con ellos.** Los pasos están en *Cómo se regenera*.

| Archivo | Qué es |
|---|---|
| `placa_v2_sofisticada.kicad_pro` | Proyecto, con reglas de 4 capas para JLCPCB (pistas y separaciones de 0,15 mm, vías de 0,45/0,2 mm, 0,3 mm al borde) y la clase `Potencia`. |
| `placa_v2_sofisticada.kicad_dru` | Reglas propias del DRC: 0,12 mm de separación dentro del núcleo copiado, y el agujero de una vía a 0,2 mm o más del cobre de cualquier pad de montaje superficial. |
| `placa_v2_sofisticada.kicad_sch` | Esquemático en una hoja A1, por bloques: alimentación, micro y memoria, radio, sensores. Cada pin lleva una etiqueta con su red: **dos pines con la misma etiqueta están unidos**, igual que con un cable. |
| `placa_v2_sofisticada.kicad_pcb` | Placa de 4 capas, 42 × 48 mm y 1,0 mm (`placa_v2.md` §5.0). |
| `sym-lib-table`, `fp-lib-table` | Apuntan a `../bibliotecas` (RM2, ICM-45686 y la bobina del regulador; ver `bibliotecas/fuentes/LEEME.md`). |
| `generador/` | Los scripts que generan todo desde una sola lista de piezas y redes (ver abajo). |
| `fabricacion/` | Lo que se sube a JLCPCB: Gerber y taladros en un zip, la BOM y las posiciones (CPL). |

## Cómo está hecha

- **Capas:** arriba (F.Cu), las piezas y la mayoría de las pistas; **In1 = plano de masa**; **In2 = plano de 3,3 V**; abajo (B.Cu), pistas. Cada pad de masa o de 3,3 V baja a su plano por una pista corta y una vía al lado del pad.
- **Vías fuera de los pads:** ninguna vía va dentro de un pad, ni a menos de 0,2 mm de su cobre. Con una vía adentro, al soldar en horno el estaño del pad se escurre por el agujero y la pieza puede quedar mal soldada. Lo exige el ruteador (`Router.sep_via_pad`) y lo controla el DRC con la regla de `placa_v2_sofisticada.kicad_dru`. Las únicas dos vías a menos de 0,2 mm de un pad son las de masa del núcleo copiado, junto a C5 y C6 (a 0,05 mm, como en el diseño de Raspberry Pi): su agujero queda a 0,22 mm del pad.
- **Orden del ruteo:** las vías a los planos necesitan lugar al lado de su pad. Las del desacople del micro y de la memoria, los capacitores del cristal y el regulador (`PRIMERO_AL_PLANO`) se ponen antes de rutear las señales, porque después las pistas las encierran; las demás, al final, para no taparles la salida a los pads de paso fino.
- **IMU:** arriba no hay cobre debajo del sensor, entre sus filas de pads, ni vías bajo su cuerpo (áreas de regla, `SIN_COBRE` en `gen_pcb.py`); debajo quedan los planos. Sus pads de masa y de 3,3 V no llevan vía propia: van por una pista a su capacitor o a su resistencia (`ANTES`), que es quien baja al plano.
- **Núcleo copiado del diseño mínimo de Raspberry Pi** (`generador/nucleo_minimo.json`, sacado de `Minimal-KiCAD.zip`, MIT): la bobina del regulador, sus tres capacitores, la resistencia de VREG_AVDD, las del USB y el capacitor de QSPI/OTP, con sus zonas de cobre, pistas y vías, en la misma posición respecto del pin 61. El lado de arriba del QFN tiene los mismos pines y en el mismo orden en el RP2350A del diseño mínimo y en el B.
- **Pines de alimentación del micro:** cada IOVDD baja por una pista corta hacia adentro y una vía al plano de 3,3 V; cada DVDD, a una vía de la red de 1,1 V, que el ruteador une con el regulador.
- **Radio:** la huella del RM2 trae la zona sin cobre de la antena como regla, así que nada la invade.
- **Generada desde un modelo:** el esquemático y la placa salieron de la misma lista de piezas y redes (`generador/modelo.py`), así que coinciden por construcción. Las pistas las trazó el ruteador del generador (`generador/router.py`) y las controló el DRC de KiCad, con la paridad contra el esquemático.

## Cómo se regenera

Con el Python de KiCad (`C:\Program Files\KiCad\10.0\bin\python.exe -B`):

1. `../placa_v2_simple/generador/gen_lib.py` (la biblioteca es común a las dos placas);
2. `generador/gen_pro.py` y `generador/gen_sch.py`;
3. el netlist: `kicad-cli sch export netlist -o %TEMP%\placa_v2_sofisticada.net placa_v2_sofisticada.kicad_sch`;
4. `generador/gen_pcb.py` (unos 5 minutos; `--sin-rutas` sólo ubica, `--desde-json` reusa las pistas de `tracks.json`). Tiene que terminar con `todas las redes ruteadas` y `pistas 664 · vías 183` (la cuenta incluye tres vías fijas de la red de 1,1 V que el ruteo no usa y no van a la placa: en el PCB quedan 180);
5. `generador/check.py` (DRC: 0 violaciones, nada sin conectar y la paridad en 0), `generador/fab.py` (salidas para JLCPCB) y `../fab_pcbway_nextpcb.py` (las de PCBWay y NextPCB).

Para rehacer sólo el PCB alcanza con los pasos 3 a 5: el esquemático y la biblioteca no cambiaron con la corrección. Los números del paso 4 salen de correr estos mismos scripts el 2026-12-28 con una imitación de `pcbnew`, sin KiCad: con el generador anterior, esa imitación dio las mismas 589 pistas y 184 vías que el `.kicad_pcb` guardado. Si KiCad da otros números, hay que mirar por qué antes de seguir.

Si se edita la placa a mano en KiCad, los scripts ya no la reflejan.

## Antes de pedir

1. Regenerar (arriba) y correr el DRC en KiCad 10: tiene que dar 0 errores. La regla de las vías entra en ese DRC.
2. En la vista previa de JLCPCB, revisar la **rotación y el pin 1** de cada pieza (sobre todo el RP2350B, la memoria, el RM2, el USB-C, la bobina —su punto va del lado de 1V1—, los SOT-23, los LED y los diodos).
3. Elegir **4 capas, 1,0 mm y ENIG**, y volver a mirar el stock (§9 de `placa_v2.md`).
