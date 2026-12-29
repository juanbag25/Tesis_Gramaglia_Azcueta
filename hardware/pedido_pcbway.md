# Pedido de la placa v2 en PCBWay (armado llave en mano)

Qué elegir en cada campo del formulario de PCBWay para que las placas funcionen y salgan lo más baratas posible. Vale para las dos versiones; donde cambia, la tabla tiene una columna por placa. Revisado el 2026-12-29 contra las reglas de diseño de cada `.kicad_pro` y `.kicad_dru`.

> **Archivos vigentes: los del 2026-12-29**, con los PCB regenerados con KiCad después de la revisión de las vías (CP-43): DRC en 0 en las dos placas. Si algo cambia en una placa, se regenera (pasos en el `README.md` de cada placa, que terminan con `fab.py` y `fab_pcbway_nextpcb.py`) y se sube todo de nuevo.
>
> **Recordatorio (pedido de Tobías, 2026-12-26):** el valor de las resistencias de los FSR (R1–R4, hoy 10 kΩ) se decide con la medición de la curva de los sensores. Si cambia, cambia la BOM.

## 1. Archivos que se suben

| Qué | Simple | Sofisticada |
|---|---|---|
| Gerber | `placa_v2_simple/fabricacion/placa_v2_simple_gerber.zip` | `placa_v2_sofisticada/fabricacion/placa_v2_sofisticada_gerber.zip` |
| BOM | `placa_v2_simple/fabricacion/pcbway_nextpcb/placa_v2_simple_bom.csv` | `placa_v2_sofisticada/fabricacion/pcbway_nextpcb/placa_v2_sofisticada_bom.csv` |
| Posiciones (centroid) | `placa_v2_simple/fabricacion/pcbway_nextpcb/placa_v2_simple_posiciones.csv` | `placa_v2_sofisticada/fabricacion/pcbway_nextpcb/placa_v2_sofisticada_posiciones.csv` |

El Gerber es el mismo que para JLCPCB. La BOM y las posiciones son las de la carpeta `pcbway_nextpcb`, **no** las de JLCPCB: PCBWay compra por fabricante y número de parte, no por código de LCSC.

## 2. Página del PCB

| Campo | Simple | Sofisticada | Por qué |
|---|---|---|---|
| Board type | Single pieces | Single pieces | Si hace falta panel, lo arma PCBWay al revisar |
| Different design in panel | 1 | 1 | |
| Size (single) | 55.6 × 42.1 mm | 48.1 × 42.1 mm | Lo lee del Gerber |
| Quantity (single) | 10 | 5 | Se fabrican de a 5 o 10: cuestan casi lo mismo que menos. Se arman sólo las del punto 3 |
| Layers | **2 Layers** | **4 Layers** | Si no coincide con el Gerber, rechazan el PCB |
| Material | FR-4 | FR-4 | |
| FR4-TG | TG 130-140 (o el que viene) | TG 130-140 (o el que viene) | El más barato; aguanta la soldadura sin plomo |
| Thickness | **1.6** | **1.0** | Es el espesor de cada diseño |
| Min track/spacing | **6/6mil** | **4/4mil** | Simple: pistas y separaciones de 0,2 mm. Sofisticada: separaciones de 0,15 mm y, junto al regulador del RP2350, de 0,12 mm (4,7 mil; regla del diseño mínimo de Raspberry Pi en el `.kicad_dru`). Con 5/5 mil esa zona no entra |
| Min hole size | **0.3mm** | **0.2mm** | Vías de 0,6/0,3 mm en la simple; de 0,45/0,2 y 0,6/0,25 mm en la sofisticada |
| Solder mask | Green | Green | El más barato |
| Silkscreen | White | White | |
| UV printing | None | None | |
| Edge connector | No | No | |
| Surface finish | HASL lead free, **con la casilla tildada** | HASL lead free, **con la casilla tildada** | La casilla acepta que la pasen a ENIG sin costo, que es mejor para el IMU (LGA) y el RP2350B (QFN). Si ENIG sale menos de ~US$ 15 más, conviene elegirlo directamente |
| Via process | Tenting vias | Tenting vias | Con Gerber no cambia nada |
| Finished copper | 1 oz Cu | 1 oz Cu | |
| Remove product No. | No | No | Sacarlo cuesta US$ 1,5; el número chico impreso no molesta |
| Customized Services (castellated, edge plating, impedance…) | Nada | Nada | |
| SMD-Stencil | Sin tildar | Sin tildar | El stencil del armado va incluido en el armado |

## 3. Página del armado (tildar «The PCBs above need assembly»)

| Campo | Simple | Sofisticada | Por qué |
|---|---|---|---|
| 3 flexible options | Turnkey | Turnkey | PCBWay compra todas las piezas |
| Board type | Single pieces | Single pieces | |
| Assembly side(s) | Top side | Top side | Todas las piezas van arriba |
| Quantity | 6 | 4 | En PCBWay la cantidad a armar es libre |
| Contains sensitive components/parts | No | No | Las piezas llegan nuevas y selladas contra la humedad; «Yes» puede sumar costo |
| Alternatives/substitutes made in China | No | No | Con «Yes» podrían cambiar también las piezas críticas; las pasivas ya tienen permiso en la nota de la BOM |
| Function test | No | No | Las probamos nosotros |
| Firmware loading | No | No | Se carga por USB |
| Number of Unique Parts | 17 | 33 | Números de parte distintos: los seis conectores J3–J8 son la misma pieza, y en la sofisticada C5–C7 también |
| Number of SMD Parts | 39 | 84 | |
| Number of BGA/QFP Parts | 2 (IMU y Pico 2 W) | 4 (RP2350B, IMU, flash y RM2) | |
| Number of Through-Hole Parts | 0 | 0 | |
| Depanel the boards to delivery | No | No | Si llegan en panel, se separan a mano |
| Conformal coating · Press-fit · Box build · Cable wire harness | No | No | |
| Package box | Neutral box | Neutral box | |
| Flying Probe Testing | No | No | El PCB ya viene con prueba eléctrica |
| Number of X-ray test | 1 | 1 | Confirma que soldaron bien las piezas sin patas a la vista; el resto se ve al probar. Para más seguridad, todas |

## 4. Nota al pedido (en inglés, para el ingeniero de PCBWay)

**Simple:**

```
R&D prototype, 6 boards assembled. Board: 2 layers, 55.6 x 42.1 mm, 1.6 mm thick, all parts on TOP side only, SMD only.
M1 is a Raspberry Pi Pico 2 W module (SC1633, WITHOUT headers) soldered flat as an SMD part: solder it on its castellated edge pads AND on its four bottom test pads TP1, TP2, TP3 and TP6 (the board has paste pads under the module for them).
Exact part numbers, no substitutions: M1 SC1633, U2 ICM-45686 (LGA-14), U1 MCP73831T-2ACI/OT, Q1/Q3 DMG2305UX-7, J1 USB-C TYPE-C-31-M-12, J3-J8 JST SH SM02B-SRSS-TB, J2 JST PH 2-pin (pin 1 = +).
Passives, LEDs, diodes, MMBT2222A and U3 (SN74LVC1G3157, TI or UMW): equivalents OK as stated in the BOM notes.
Please contact us BEFORE any substitution, out-of-stock or long lead time part, or DFM issue.
X-ray inspection of U2 and M1 requested. No function test, no firmware loading, no conformal coating. If you panelize, mouse-bite tabs are fine; we depanel ourselves.
```

**Sofisticada:**

```
R&D prototype, 4 boards assembled (5 bare PCBs). Board: 4 layers, 48.1 x 42.1 mm, 1.0 mm thick, all parts on TOP side only, SMD only.
Copper layers: L1 Top = F_Cu.gtl, L2 Inner1 = In1_Cu.g1 (GND plane), L3 Inner2 = In2_Cu.g2 (3.3 V plane), L4 Bottom = B_Cu.gbl. The *-drl_map.gbr files are drill maps for reference only.
Minimum clearance is 0.12 mm (4.7 mil) near the RP2350B core regulator; elsewhere 0.15 mm. Minimum via 0.45/0.2 mm.
Exact part numbers, no substitutions: U1 RP2350B (QFN-80, 0.4 mm pitch, exposed pad with thermal vias), U6 ICM-45686 (LGA-14), U3 Raspberry Pi RM2 (RMC20452T / SC1169, keep the orientation of the placement file; antenna end at the board edge), U2 W25Q128JVPIQ, U4 MCP73831T-2ACI/OT, U5 AP2112K-3.3TRG1, Y1 ABM8-272-T3, L1 AOTA-B201610S3R3-101-T, J1 TYPE-C-31-M-12, J3-J8 JST SH SM02B-SRSS-TB, J2 JST PH 2-pin (pin 1 = +).
Passives, LEDs, diodes and MMBT2222A: equivalents OK as stated in the BOM notes.
Please contact us BEFORE any substitution, out-of-stock or long lead time part, or DFM issue. Do not change the copper near the RM2 antenna.
X-ray inspection of U1 and U6 requested. No function test, no firmware loading, no conformal coating. If you panelize, mouse-bite tabs are fine; we depanel ourselves.
```

## 5. Checkout y después

1. **Envío:** cargar la dirección de destino (China continental) antes de pagar, para ver qué métodos ofrecen; elegir el más barato.
2. **Product description** (declaración de aduana), si la pide: «PCBA - assembled printed circuit board (electronic sensor module, research prototype)». Sin código HS: lo pone la fábrica.
3. **Mandar a revisión, sin pagar.** PCBWay revisa los archivos, busca las piezas y manda la cotización final (PCB + piezas + armado + rayos X + envío).
4. **Antes de aprobar, confirmar por escrito:** que tienen las piezas críticas (Pico 2 W en la simple; RP2350B, RM2 e ICM-45686 en la sofisticada) y el plazo total, y que no cambiaron ninguna pieza sin preguntar.
5. **Si rechazan el PCB por las capas:** responder con la lista de capas de la nota y revisar que el formulario diga 2 o 4 Layers según la placa.
