# Placa v2 — dos versiones para pedir armadas (CP-39)

> **Qué es.** El diseño de la placa propia en **dos versiones**, para mandar a fabricar las dos a JLCPCB y usar según convenga:
> - **Simple:** el Pico 2 W soldado plano sobre una placa base. El micro, la radio, la memoria y el regulador vienen hechos.
> - **Sofisticada:** las mismas piezas sueltas (RP2350B + radio RM2) en una sola placa, más chica.
>
> Las dos usan los mismos conectores, cables, batería e interruptor, y corren el mismo firmware con un archivo de placa distinto.
>
> **Estado:** **aprobada por Tobías (2026-12-10) y por Juan (2026-12-18): ADR-066**, que revisa ADR-026, 030, 035 y 041 (§11). Los PCB de las dos están dibujados (§4.0 y §5.0); **se regeneraron con KiCad el 2026-12-29**, después de la revisión del 2026-12-27 (§7.1, CP-43). La batería es la LiPo 102050 de 1000 mAh del banco (CP-41, resuelta el 2026-12-24). `esquema_alimentacion.md` sigue describiendo el prototipo de banco.
>
> **Fuente única.** Este documento manda sobre la página interactiva (https://claude.ai/artifact/VANDJGzoUemvEEJ6UF3P8N, con esquemáticos por bloques, planos y listas para tildar; es privada, y para que la abra otro hay que compartirla desde su menú Share). Si algo cambia, se corrige primero acá. Reemplaza el diseño de `placa_v2_propuesta.md` (2026-11-27), que queda como historia.

## 1. Las dos versiones

| | **Simple** | **Sofisticada** |
|---|---|---|
| Qué es | Pico 2 W + placa base | Todo en una placa |
| Tamaño | **55,5 × 42** × 7 mm (PCB dibujado, §4.0) | **42 × 48** × 6,5 mm (PCB dibujado, §5.0) |
| Micro, reloj, memoria, radio, USB | Vienen hechos en el Pico 2 W | Sueltos, copiados del diseño mínimo del RP2350B de Raspberry Pi (§5.5) |
| 4 FSR | 3 entradas analógicas + una llave para el 4º (ADR-041) | 4 entradas directas (RP2350B) |
| Memoria | 4 MB (la prueba B1 del plan dice si alcanzan para el OTA A/B) | 16 MB |
| Placa | 2 capas, 1,6 mm | 4 capas, 1,0 mm, ENIG |
| Armado | JLCPCB arma todo; el Pico 2 W se compra antes por su compra global | JLCPCB arma todo; la radio RM2 se compra antes por su compra global |
| Riesgo de diseño | Bajo | Medio: hay que copiar bien el circuito del micro |

**Para qué cada una.** La simple es la apuesta segura: lo difícil viene probado y el firmware es el del banco. La sofisticada es más chica y tiene 16 MB, pero depende de copiar bien el circuito del micro. Pedir las dos permite seguir con la que funcione mejor.

**Una placa para las tres unidades.** Cualquiera de las dos sirve también para la cintura: se arma igual y no se le conectan FSR ni motor (J3–J7 quedan vacíos).

## 2. Qué cambió respecto de la propuesta del 2026-11-27

Tobías pidió el 2026-12-01 dejar sólo lo esencial, explicar cada pieza y hacer dos versiones, una con módulos ya armados y otra lo más chica posible. Contra `placa_v2_propuesta.md`:

| Antes (2026-11-27) | Ahora | Por qué |
|---|---|---|
| Cargador BQ25155 por I²C, con ship mode | **MCP73831**, con la corriente fijada por una resistencia | Sin I²C ni configuración: carga sola. El ship mode no hace falta en la mínima (ADR-035). |
| Buck-boost TPS63802 | Simple: el regulador del Pico. Sofisticada: **LDO AP2112K-3.3** | Con una LiPo, el LDO pierde poco y es mucho más simple. |
| Botón en MR, sólo en la cintura | **Interruptor** en la carcasa, a un pin de encendido (EN), en las tres unidades | Prender y apagar fácil, con la batería cargando aunque esté apagado (§8). |
| Conector magnético o USB-C | **USB-C** para cargar y programar | Estándar, y un solo conector. |
| IMU por SPI | **ICM-45686 por I²C**, en los mismos pines que el IMU de hoy (GP20/GP21) | A 100 Hz, I²C alcanza; el driver es uno solo para las dos placas. |
| Arnés de 8 pines | **Un conector de 2 pines por FSR** (J3–J6) | Cada sensor va a su lugar del pie con su propio cable. |
| PSRAM, ESD, Tag-Connect | Afuera | No hacen falta para la mínima. |
| MOSFET para el motor | **NPN MMBT2222A**, como la placa de hoy | Mismo circuito que ya funciona en el banco. |
| Pimoroni Pico Plus 2 W (variante evaluada el 2026-12-01) | Descartado | Es grande y le sobran cosas. |

## 3. Lo que comparten

### 3.1 Conectores

Todos laterales: el cable sale paralelo a la placa. Los mismos en las dos versiones, así el mazo de cables sirve para cualquiera.

| Conector | Para qué | Pin 1 | Pin 2 | Tipo (LCSC) |
|---|---|---|---|---|
| J1 | Cargar y programar | — | — | USB-C de 16 pines HRO TYPE-C-31-M-12 (C165948) |
| J2 | Batería | + | − | JST-PH 2 pines, entrada lateral (clon XY, C54582899) |
| J3 | FSR punta | 3,3 V | señal | JST-SH 2 pines, entrada lateral (C160402) |
| J4 | FSR talón | 3,3 V | señal | ídem |
| J5 | FSR medial | 3,3 V | señal | ídem |
| J6 | FSR lateral | 3,3 V | señal | ídem |
| J7 | Motor | + (VSYS) | − | ídem |
| J8 | Interruptor | EN | GND | ídem |

**Rotular en la serigrafía** cada conector con su nombre (punta, talón, medial, lateral, motor, on/off) y la polaridad de J2 y J7. El cable de un FSR no lleva GND: aunque se dañe, no puede cortocircuitar la alimentación.

### 3.2 Alimentación y carga

```
Simple:
USB-C ─► VBUS_USB ─┬─► U1 MCP73831 ─► VBAT ◄─ Q3 ◄─ J2 batería
                   │                   │
                   └─► D1 ─► VBUS (pin 40 del Pico) ─► diodo del Pico ─► VSYS
                                  │ (gate)             Q1: VBAT ─► VSYS, sólo sin USB
                                  └──────────────────► Q1

Sofisticada:
USB-C ─► VBUS_USB ─┬─► U4 MCP73831 ─► VBAT ◄─ Q3 ◄─ J2 batería
                   ├─► D1 ─► VSYS ◄─ Q1 ◄─ VBAT (sólo sin USB)
                   └─► gate de Q1           VSYS ─► U5 AP2112K ─► 3V3
```

- **Con USB:** el equipo funciona del USB y la batería carga aparte, sin el consumo del micro encima: así la carga termina bien. Q1 queda abierto (su gate está en 5 V).
- **Sin USB:** Q1 conecta la batería a VSYS casi sin pérdida. En la simple, el Pico ya trae las resistencias que bajan su VBUS a 0 V; en la sofisticada lo hace R20. Es el circuito de la figura 10 del datasheet del Pico 2 W, con el mismo transistor (DMG2305UX).
- **Carga:** MCP73831T-2ACI/OT (4,20 V), con R6 = 4,7 kΩ → unos 213 mA (I = 1000 / R6 en kΩ). Va bien para celdas de 450 mAh en adelante. Para la elegida, la 102050 de 1000 mAh (CP-41), es su carga estándar (0,2C): una carga completa lleva unas 5 a 6 h (estimado). Con una celda más chica, se cambia R6. La luz roja (LED1) se prende mientras carga. Sin batería y con USB, la luz suele titilar: el MCP73831 busca una celda que no está.
- **Batería al revés:** Q3, un P-FET igual a Q1 puesto al revés, no conduce y no se quema nada. Bien puesta, conduce casi sin pérdida, también para cargar. Si además está enchufado el USB, el cargador ve una celda casi vacía y entra en precarga, con una corriente baja (el 10 % de la programada en la variante 2ACI: falta confirmarlo en la tabla de variantes del datasheet), que Q3 disipa sin problema.
- **Motor:** se alimenta de VSYS, fuera del 3,3 V de los sensores, como fija `esquema_alimentacion.md` (en el banco andaba a 3,3 V: §3.6).
- **El 3,3 V de los sensores:** en la simple, el del Pico (pin 36); en la sofisticada, el del AP2112K. Los FSR y el ADC usan el mismo riel, así que la lectura es ratiométrica.

### 3.3 Encendido

- Un **interruptor de dos posiciones** va en la carcasa, donde se alcance fácil (deslizante o pulsador con traba), y llega por cable a **J8**. En OFF une EN con GND y se apaga todo lo de 3,3 V; en ON lo suelta y prende.
  - Simple: EN es el pin 3V3_EN (37) del Pico, que trae 100 kΩ hacia VSYS. Es la función que documenta su datasheet.
  - Sofisticada: EN es el pin de habilitación de U5, con R21 (100 kΩ) hacia VSYS.
- **Un capacitor de 100 nF en EN** (C10 en la simple, C29 en la sofisticada) filtra el ruido del cable para que el equipo no se apague ni se reinicie solo.
- **Apagado** consume unos 50–55 µA (las resistencias de EN y de la medición de la batería): menos del 4 % de una celda de 1000 mAh por mes. La batería **se sigue cargando** con el equipo apagado.
- **Para programar, el interruptor va en ON:** con EN a GND, el 3,3 V está apagado.
- No hay encendido por movimiento ni gestión de energía, como fija ADR-035 para la mínima.

### 3.4 IMU

TDK **ICM-45686** (LGA-14, 3 × 2,5 mm), soldado en la placa: es el mismo sensor de los módulos que compraron. Va por **I²C** en GP20 (SDA) y GP21 (SCL), los mismos pines que el IMU de hoy (`boards/banco_pico2w/pines.h`), con la dirección **0x68**, y su interrupción **INT1 va a GP22** (DATA_READY, ADR-026).

| Pin | Nombre | Conexión |
|---|---|---|
| 1 | AP_SDO / AP_AD0 | GND (dirección 0x68) |
| 4 | INT1 | GP22 |
| 5 | VDDIO | 3V3, con 100 nF (X7R) |
| 6 | GND | GND |
| 8 | VDD | 3V3, con 100 nF (X7R) |
| 12 | AP_CS | 3V3 (elige I²C) |
| 13 | AP_SCL | GP21, con 4,7 kΩ a 3V3 |
| 14 | AP_SDA | GP20, con 4,7 kΩ a 3V3 |
| 2, 3, 7, 10, 11 | RESV | sin conectar |
| 9 | INT2 / FSYNC / CLKIN | sin conectar |

Fuente: datasheet DS-000577 (pines, modo I²C y capacitores de la tabla 11).

### 3.5 FSR

Cada FSR forma un divisor con una resistencia de 10 kΩ a masa: cuando lo pisan, la tensión del punto medio sube. Cada entrada lleva **100 nF a masa**, que con los 10 kΩ forman un filtro de unos 160 Hz: deja pasar la pisada y frena el ruido que juntan los cables largos, que pasan junto al del motor. El ADC muestrea a ~1 kHz antes de decimar (ADR-014), así que el filtro también evita el aliasing. El valor de 10 kΩ se ajusta en el piloto para que ningún FSR sature (ADR-058).

Los cables: fino y flexible (28 AWG de silicona, por ejemplo), trenzado de a dos, con la ficha JST-SH ya armada, y pegado a la plantilla cerca del sensor para que no se doble en la soldadura de las patas del FSR 402.

### 3.6 Motor

Transistor NPN **MMBT2222A** en GP18 (PWM), con 1 kΩ en la base y un diodo flyback **B5819W** en paralelo con el motor, que protege al transistor del pico de tensión que devuelve el motor al cortarse. El motor es un vibrador de moneda de dos cables (ERM) y en el banco andaba a 3,3 V, con el transistor modulando la intensidad (Tobías, 2026-12-18). En la placa recibe VSYS: hasta 4,2 V de la batería y unos 4,4–4,7 V con el USB. Para que vibre como en el banco, **el firmware limita el PWM a un promedio de ~3,3 V**: con la lectura de VSYS (GP29), el ciclo útil es 3,3 / VSYS (≈ 79 % con la batería llena); sin esa lectura, alcanza un tope fijo de ~79 %, porque con el USB enchufado nadie camina. **Alternativa:** alimentarlo del 3,3 V, como en el banco, cambia sólo dos pads (J7 pin 1 y el cátodo de D2); a cambio, la corriente del motor pasa por el regulador del Pico y por el riel de los FSR y del ADC, que es lo que `esquema_alimentacion.md` prohíbe.

### 3.7 Lado de la plantilla (CP-40)

**JP1**, un puente de soldadura entre **GP17** y GND, deja lista la opción (c) de CP-40 sin costo: el firmware lo lee con la resistencia interna del pin (abierto = 1, cerrado = 0). Qué valor es cada lado lo fija CP-40. Si Juan elige otra opción, el puente queda sin usar.

## 4. Versión simple: Pico 2 W + placa base

### 4.0 El PCB (dibujado el 2026-12-18)

Está en `hardware/placa_v2_simple/` (KiCad 10), con las salidas para JLCPCB en `fabricacion/`. Lo que quedó al dibujarlo:

| Tema | Cómo quedó | Por qué |
|---|---|---|
| Tamaño | **55,5 × 42 mm**, 1,6 mm de espesor | El Pico ocupa 51 × 21 mm; debajo va una franja de 12 mm con las piezas y, en el borde, los conectores. Es algo más que lo estimado (≈ 51 × 36) para que todo entre en 2 capas: Tobías prefirió un poco más de placa antes que más capas. |
| Capas | **2**: arriba, las piezas y la mayoría de las pistas; abajo, las pistas que cruzan; las dos con relleno de masa, unidas por una vía al lado de cada pad de masa (nunca adentro: §7.1) | Lo más simple y barato de fabricar. |
| Conectores | Abajo, de izquierda a derecha: J3 punta, J4 talón, J5 medial, J6 lateral, J8 interruptor, J2 batería y J1 USB-C en la esquina. En el borde izquierdo, J7 motor | El motor pasó al costado para dejarle la esquina derecha al USB-C, a la batería y al cargador. |
| USB-C | HRO TYPE-C-31-M-12 (C165948); D+ y D− suben por el borde derecho hasta TP3 y TP2 del Pico, sin cambiar de capa | KiCad trae su huella exacta y JLCPCB lo arma de una cara. |
| Agujeros | Tres M2: dos en la huella del Pico (sus agujeros del lado del USB, así un tornillo sujeta las dos placas) y H1 en la esquina de la antena, con tornillo de nylon | Los otros dos agujeros del Pico quedan sobre el recorte de la antena. |
| Antena | Recorte de 14,2 × 9 mm abierto al borde, y las zonas sin cobre de la huella del Pico | Datasheet del Pico 2 W §2.2.1. |
| Pads | TP1 (BOOT) y TP2 (RUN) en la franja de piezas, al alcance; JP1 (lado) cerca del pin 22 | Se llega a los tres con la placa armada. |
| Pistas | 0,2 mm las señales, 0,25 mm AGND y 0,4 mm la potencia; vías de 0,6/0,3 mm | Los pads del IMU y del USB-C van cada 0,5 mm. |
| IMU | Arriba, sin cobre entre sus filas de pads; abajo, bajo su cuerpo, sólo el relleno de masa; ninguna vía debajo (áreas de regla) | §7.1. |
| Serigrafía | El nombre de cada conector, «+» en J7 y J2, BOOT, RUN y LADO, con letras de 1 mm de alto; atrás, el título y la guía de conectores | §3.1 y §7.1. |
| Verificación | **DRC de KiCad 10: 0 errores, 0 avisos y nada sin conectar, con la paridad contra el esquemático; ERC: 0** (2026-12-18). **Repetido con el PCB regenerado el 2026-12-29 (§7.1, CP-43): DRC en 0, con la regla de las vías; 343 pistas y 82 vías.** BOM de 23 líneas y CPL de 39 piezas | Las pistas las trazó un ruteador automático (`hardware/placa_v2_simple/generador/`). |

### 4.1 Pines del Pico 2 W

Todos los pines que se usan están en la misma fila del Pico (21 a 40).

| Pin | Nombre | Conexión |
|---|---|---|
| 22 | GP17 | LADO → JP1 → GND |
| 24 | GP18 | MOT_PWM → R5 → base de Q2 |
| 25 | GP19 | MUX_SEL → S de U3 |
| 26 | GP20 | I2C_SDA → U2, R10 |
| 27 | GP21 | I2C_SCL → U2, R11 |
| 29 | GP22 | IMU_INT ← INT1 de U2 |
| 30 | RUN | pad RUN |
| 31 | GP26 / ADC0 | FSR punta (J3) |
| 32 | GP27 / ADC1 | FSR talón (J4) |
| 33 | AGND | masa de R1–R4 y C6–C9 |
| 34 | GP28 / ADC2 | A de U3 (medial o lateral) |
| 36 | 3V3 | riel 3V3 |
| 37 | 3V3_EN | EN (J8, C10) |
| 39 | VSYS | VSYS |
| 40 | VBUS | VBUS_PICO (cátodo de D1, gate de Q1) |
| 3, 8, 13, 18, 23, 28, 38 | GND | GND |
| TP1 | GND | GND |
| TP2 / TP3 | USB DM / DP | D− y D+ de J1 |
| TP6 | BOOTSEL | pad BOOT |
| TP4, TP5 | — | sin cobre debajo (el datasheet lo permite) |

GP29 sigue midiendo VSYS/3 por dentro del Pico (ADC3), como en el banco. El micro-USB del Pico queda sin uso.

### 4.2 Lista de materiales

Stock en JLCPCB del 2026-12-10; se vuelve a mirar al pedir. «Extendida» = pieza no básica de JLCPCB (cobra 3 USD por tipo).

| Ref | Pieza | Modelo | Encapsulado | Código | Tipo | Stock |
|---|---|---|---|---|---|---|
| M1 | Raspberry Pi Pico 2 W | SC1633 | módulo 51 × 21 mm | C42394205 | compra global | 0 (DigiKey 2648-SC1633TR-ND; Mouser 358-SC1633) |
| U1 | Cargador LiPo | MCP73831T-2ACI/OT | SOT-23-5 | C424093 | extendida | 7673 |
| U2 | IMU | ICM-45686 | LGA-14 | C22459454 | extendida | 823 |
| U3 | Llave analógica | SN74LVC1G3157DBVR (UMW) | SOT-23-6 | C3040658 | extendida | 104.097 |
| Q1, Q3 | P-FET | DMG2305UX-7 | SOT-23 | C150470 | extendida | 155.020 |
| Q2 | NPN | MMBT2222A | SOT-23 | C8512 | básica | 602.994 |
| D1, D2 | Schottky 1 A, 40 V | B5819W | SOD-123 | C8598 | básica | 1.738.152 |
| LED1 | LED rojo | KT-0603R | 0603 | C2286 | básica | 9.822.861 |
| J1 | USB-C 16 pines | HRO TYPE-C-31-M-12 | SMD (patas de la carcasa pasantes) | C165948 | extendida | 189.492 |
| J2 | JST-PH 2 pines lateral | XY-S2B-PH-SM4-TB | SMD | C54582899 | extendida | 3876 |
| J3–J8 | JST-SH 2 pines lateral | SM02B-SRSS-TB | SMD | C160402 | extendida | 153.484 |
| R1–R4 | 10 kΩ | 0402WGF1002TCE | 0402 | C25744 | básica | 32,8 M |
| R5, R7 | 1 kΩ | 0402WGF1001TCE | 0402 | C11702 | básica | 24,4 M |
| R6 | 4,7 kΩ (corriente de carga) | 0402WGF4701TCE | 0402 | C25900 | básica | 12,5 M |
| R8, R9 | 5,1 kΩ (CC del USB-C) | 0402WGF5101TCE | 0402 | C25905 | básica | 5,7 M |
| R10, R11 | 4,7 kΩ (I²C) | 0402WGF4701TCE | 0402 | C25900 | básica | 12,5 M |
| C1, C2 | 4,7 µF 16 V | CL10A475KO8NNNC | 0603 | C19666 | básica | 4,0 M |
| C3–C10 | 100 nF | CL05B104KO5NNNC | 0402 | C1525 | básica | 38 M |
| JP1 | Puente de soldadura | — | 2 pads | — | — | — |
| TP1, TP2 | Pads BOOT y RUN (programación) | — | pads de 1,5 mm | — | — | — |
| H1 | Agujero M2 (2,2 mm, sin cobre), en la esquina de la antena; los otros dos están en la huella del Pico | — | — | — | — | — |

C3 y C4 son del IMU; C5, de U3; C6–C9, de los FSR (punta, talón, medial, lateral); C10, de EN. **7 tipos de piezas extendidas** más el Pico 2 W.

**Fuera de la placa:** BT1 (la LiPo 102050 de 1000 mAh del banco, con protección de 2 A; trae cables sueltos y se le suelda un cable con ficha JST-PH, con el rojo en el pin 1), FSR1–FSR4 (Interlink FSR 402 con cable y ficha JST-SH), M2 (el motor de hoy con cable y ficha JST-SH), SW1 (interruptor con cable y ficha JST-SH; por ejemplo SS-12D00-G3, C22355741).

### 4.3 Conexiones

| Red | Une |
|---|---|
| VBUS_USB | J1 VBUS · U1 VDD (4) · C1 · ánodo de D1 · R7 |
| VBUS_PICO | cátodo de D1 · Pico VBUS (40) · gate de Q1 |
| BAT+ | J2 pin 1 · drain de Q3 |
| VBAT | source de Q3 · U1 VBAT (3) · C2 · drain de Q1 |
| VSYS | source de Q1 · Pico VSYS (39) · J7 pin 1 · cátodo de D2 |
| 3V3 | Pico 3V3 (36) · U2 VDD, VDDIO, AP_CS · C3, C4 · R10, R11 · U3 VCC · C5 · J3–J6 pin 1 |
| GND | Pico GND y TP1 · J1 GND y carcasa · J2 pin 2 · U1 VSS (2) · C1, C2 · R6 · gate de Q3 · R8, R9 · U2 GND y AP_AD0 · C3, C4, C5 · U3 GND · emisor de Q2 · J8 pin 2 · C10 · JP1 |
| AGND | Pico AGND (33) · R1–R4 · C6–C9 (sólo esto: se une a GND dentro del Pico) |
| EN | Pico 3V3_EN (37) · C10 · J8 pin 1 |
| USB_DP / USB_DM | J1 A6+B6 → TP3 · J1 A7+B7 → TP2 |
| CC1 / CC2 | J1 A5 → R8 → GND · J1 B5 → R9 → GND |
| BOOT | TP6 · pad BOOT |
| RUN | Pico RUN (30) · pad RUN |
| LADO | GP17 · JP1 |
| I2C_SDA / I2C_SCL | GP20 · U2 AP_SDA · R10 / GP21 · U2 AP_SCL · R11 |
| IMU_INT | U2 INT1 · GP22 |
| FSR_PUNTA | J3 pin 2 · R1 · C6 · GP26 |
| FSR_TALON | J4 pin 2 · R2 · C7 · GP27 |
| FSR_MED | J5 pin 2 · R3 · C8 · U3 B1 (3) |
| FSR_LAT | J6 pin 2 · R4 · C9 · U3 B2 (1) |
| FSR_MUX | U3 A (4) · GP28 |
| MUX_SEL | GP19 · U3 S (6): en bajo lee el medial; en alto, el lateral |
| MOT_PWM / MOT_B | GP18 · R5 / R5 · base de Q2 |
| MOT_N | colector de Q2 · ánodo de D2 · J7 pin 2 |
| STAT / LED1_A | U1 STAT (1) · cátodo de LED1 / ánodo de LED1 · R7 |
| PROG | U1 PROG (5) · R6 |

### 4.4 Notas de diseño

- **Huella del Pico:** la de la figura 5 de su datasheet (§2.2), con los pads de TP1, TP2, TP3 y TP6 y los 4 pads de masa para la carcasa del micro-USB. La pasta va **163 % más grande** que la huella (figura 6). Debajo de TP4, TP5 y los tres pads de SWD, que no se usan y quedan a la vista por abajo del módulo, sin cobre: son áreas de regla del PCB (§7.1).
- **Antena:** la placa base lleva un **recorte de 14 × 9 mm** bajo la antena del Pico, en el borde (§2.2.1). Nada cerca de la antena en ninguna dirección; masa a los costados mejora un poco.
- **Montaje:** tres agujeros M2. Dos están en la huella del Pico y coinciden con sus agujeros del lado del USB, así un tornillo sujeta las dos placas; el tercero, H1, va en la esquina de la antena, con tornillo de nylon. Los dos agujeros del Pico del lado de la antena quedan sobre el recorte.
- **USB-C con datos:** D+ y D− van a TP3 y TP2, como permite el datasheet (§2.1). No se enchufan los dos USB a la vez: comparten las líneas de datos. D1 impide que el micro-USB del Pico alimente al cargador o devuelva 5 V por el USB-C.
- **Aviso de USB:** el Pico lo lee en WL_GPIO2 con un divisor de 10 kΩ y 10 kΩ desde su VBUS. Por D1, ese VBUS queda unos 0,3 V por debajo del USB (~2,35 V en el pin en vez de 2,5 V). Hay que verificar en el banco que se lea bien; si no, se puentea D1.
- **Llave del 4º FSR:** con los 100 nF de cada entrada, el cambio de canal es inmediato (la llave tiene unos ohms). Igual se valida en el punto 11 del backlog, como pide ADR-041.

## 5. Versión sofisticada: RP2350B + RM2

**Estado (2026-12-22):** esquemático y PCB listos, en `hardware/placa_v2_sofisticada/` (§5.0).

### 5.0 El PCB (dibujado el 2026-12-22)

Está en `hardware/placa_v2_sofisticada/` (KiCad 10), con las salidas para JLCPCB en `fabricacion/`. Lo que quedó al dibujarlo:

| Tema | Cómo quedó | Por qué |
|---|---|---|
| Tamaño | **42 × 48 mm**, 1,0 mm de espesor | Más que lo estimado (≈ 32 × 42): la antena del RM2 pide una franja sin cobre de 35,5 mm a lo largo de un borde, y los ocho conectores necesitan borde. |
| Capas | **4**: arriba piezas y pistas; In1, plano de masa entero; In2, plano de 3,3 V; abajo, pistas | Con los dos planos, cada pin de alimentación baja por una vía corta y las señales tienen masa continua debajo. |
| Núcleo | El regulador (bobina, sus tres capacitores de 4,7 µF y la resistencia de 33 Ω), las resistencias del USB y el capacitor de QSPI/OTP **copiados del diseño mínimo de Raspberry Pi**: piezas, zonas de cobre, pistas y vías, en la misma posición respecto del pin 61. C5 y C6 usan su 0402 «ancho», con los pads más separados: entre ellos pasa el cobre de VREG_LX | El lado de arriba del QFN tiene los mismos pines, en el mismo orden, en el RP2350A del diseño mínimo y en el B. La guía pide no apartarse de ese layout. |
| Alimentación del micro | Cada IOVDD baja por una pista corta hacia adentro del QFN y una vía al plano de 3,3 V; los DVDD, igual, a la red de 1,1 V que viene del regulador | Así los pines de señal salen libres hacia afuera. |
| Radio | RM2 abajo a la izquierda, con la antena hacia el borde de abajo; la zona sin cobre de su huella es una regla del DRC | Sus pads de SPI quedan mirando al micro. |
| Conectores | Arriba, el USB-C. A la derecha, la batería y los cuatro FSR, de arriba abajo lateral, medial, talón y punta (el orden de los pines del ADC), con sus divisores en escalera. A la izquierda, interruptor y motor | Las pistas de los FSR no se cruzan. |
| Agujeros | Tres M2: dos arriba en las esquinas y uno a la izquierda | Abajo está la franja de la antena. |
| Pads | SWD en fila (IO, CK, GND, RUN) debajo del micro, a la derecha de la radio; BOOT arriba a la izquierda; JP1 (lado) a la izquierda | Se llega con la placa armada. |
| Pistas | 0,15 mm las señales, 0,3–0,4 mm la potencia; vías de 0,45/0,2 mm (las del núcleo, 0,6/0,25 como en el diseño mínimo). Separación de 0,15 mm, salvo 0,12 mm dentro del bloque copiado (VREG_LX, 1V1 y 3V3), con una regla propia del DRC | Pines del QFN cada 0,4 mm; JLCPCB fabrica 4 capas con 0,09 mm. |
| IMU | Arriba, sin cobre entre sus filas de pads ni vías bajo su cuerpo (áreas de regla); debajo quedan los planos. Sus pads de masa y de 3,3 V van por una pista a su capacitor o a su resistencia, que es quien baja al plano | §7.1. |
| Serigrafía | El nombre de cada conector (los cuatro FSR, MOTOR y ON/OFF), «+» en J7 y J2, IO, CK, GND, RUN, BOOT y LADO, con letras de 1 mm de alto; atrás, el título y la guía de conectores | §3.1 y §7.1. |
| Verificación | **DRC de KiCad 10: 0 errores, 0 avisos y nada sin conectar, con la paridad contra el esquemático; ERC: 0** (2026-12-22). **Repetido con el PCB regenerado el 2026-12-29 (§7.1, CP-43): DRC en 0, con la regla de las vías; 664 pistas y 180 vías.** BOM de 38 líneas (el RM2, por su número de fabricante) y CPL de 84 piezas | Las pistas las trazó el ruteador automático del generador. |

### 5.1 Pines del RP2350B

| GPIO | Función | Conexión |
|---|---|---|
| GP17 | LADO | JP1 → GND |
| GP18 | MOT_PWM | R5 → base de Q2 |
| GP20 / GP21 | I2C0 SDA / SCL | U6, R10, R11 |
| GP22 | IMU_INT | INT1 de U6 |
| GP23 | Radio: WL_ON / BT_ON | pads 12 y 13 del RM2 |
| GP24 | Radio: datos e interrupción | pad 5; pad 6 por R17 (470 Ω); pad 10 por R18 (10 kΩ) |
| GP25 | Radio: CS | pad 9 |
| GP29 | Radio: reloj | pad 3 |
| GP40–GP43 | ADC0–ADC3 | FSR punta, talón, medial, lateral |
| GP44 | ADC4 | VBAT/3 (R22, R23, C28) |
| USB_DP / USB_DM | USB | R14 / R15 (27 Ω) → J1 |
| QSPI | memoria | U2; QSPI_SS también a R16 (1 kΩ) → pad BOOT |
| XIN / XOUT | reloj | Y1, C3, C4; XOUT por R13 (1 kΩ) |
| SWCLK / SWDIO / RUN | depuración | pads TP1–TP4 |

La radio va en los mismos pines que en el Pico 2 W (tabla 1 del datasheet del RM2), así que el código de red no cambia. En el RP2350B, GPIO29 no es ADC: la radio no ocupa ninguna entrada analógica.

### 5.2 Radio RM2

- **Alimentación:** Vin (pad 16) y VDDIO (pad 14) a 3V3, con C23 (10 µF) y C24 (100 nF) cerca. El RM2 pide 3,0–4,8 V y rinde menos debajo de 3,2 V: por eso va del 3,3 V regulado y no directo de la celda.
- **GPIO0 (pad 8):** luz de encendido (LED2, por R26), el mismo pin que usa la luz del Pico 2 W.
- **GPIO2 (pad 17):** aviso de USB, con el mismo divisor que el Pico 2 W (R24 y R25, 10 kΩ y 10 kΩ desde VBUS_USB).
- **Masas y el resto de los pads:** pads 1, 4, 7, 11, 15 y 21 a masa; 2, 18 (GPIO1), 19 y 20 sin conectar (tabla 2 del datasheet RP-008943-DS-7). Símbolo y huella: los de Raspberry Pi (RP-008966-DP-1), con la zona sin cobre de la antena agregada como regla del DRC.
- **Antena:** al borde de la placa, con la zona sin metal de su datasheet (§2.4, figura 6), sin cobre en ninguna capa.

### 5.3 Lista de materiales

| Ref | Pieza | Modelo | Encapsulado | Código | Tipo | Stock |
|---|---|---|---|---|---|---|
| U1 | Micro | RP2350B | QFN-80, 10 × 10 mm | C42415655 | extendida | 6524 |
| U2 | Memoria flash 16 MB | W25Q128JVPIQ | WSON-8, 6 × 5 mm | C190862 | extendida | 13.249 |
| U3 | Radio | RM2 (SC1169, RMC20452T) | módulo 14,5 × 16,5 mm | — | compra global | (DigiKey SC1169; Mouser 358-SC1169) |
| U4 | Cargador LiPo | MCP73831T-2ACI/OT | SOT-23-5 | C424093 | extendida | 7673 |
| U5 | Regulador 3,3 V, 600 mA | AP2112K-3.3TRG1 | SOT-23-5 | C51118 | extendida | 13.546 |
| U6 | IMU | ICM-45686 | LGA-14 | C22459454 | extendida | 823 |
| Y1 | Cristal 12 MHz | ABM8-272-T3 | 3,2 × 2,5 mm | C20625731 | extendida | 12.943 |
| L1 | Bobina 3,3 µH con marca de polaridad | AOTA-B201610S3R3-101-T | 2016 | C42411119 | extendida | 457 (LCSC: 0) |
| Q1, Q3 | P-FET | DMG2305UX-7 | SOT-23 | C150470 | extendida | 155.020 |
| Q2 | NPN | MMBT2222A | SOT-23 | C8512 | básica | 602.994 |
| D1, D2 | Schottky 1 A, 40 V | B5819W | SOD-123 | C8598 | básica | 1.738.152 |
| LED1 | LED rojo (carga) | KT-0603R | 0603 | C2286 | básica | 9.822.861 |
| LED2 | LED verde amarillento (encendido) | KT-0603YG | 0603 | C2289 | extendida | 97.976 |
| J1 | USB-C 16 pines | HRO TYPE-C-31-M-12 | SMD (patas de la carcasa pasantes) | C165948 | extendida | 189.492 |
| J2 | JST-PH 2 pines lateral | XY-S2B-PH-SM4-TB | SMD | C54582899 | extendida | 3876 |
| J3–J8 | JST-SH 2 pines lateral | SM02B-SRSS-TB | SMD | C160402 | extendida | 153.484 |
| R1–R4, R18, R24, R25 | 10 kΩ | 0402WGF1002TCE | 0402 | C25744 | básica | 32,8 M |
| R5, R7, R13, R16, R26 | 1 kΩ | 0402WGF1001TCE | 0402 | C11702 | básica | 24,4 M |
| R6, R10, R11 | 4,7 kΩ | 0402WGF4701TCE | 0402 | C25900 | básica | 12,5 M |
| R8, R9 | 5,1 kΩ | 0402WGF5101TCE | 0402 | C25905 | básica | 5,7 M |
| R12 | 33 Ω (filtro de VREG_AVDD) | 0402WGF330JTCE | 0402 | C25105 | básica | 4,1 M |
| R14, R15 | 27 Ω (USB) | 0402WGF270JTCE | 0402 | C25100 | extendida | 374.075 |
| R17 | 470 Ω | 0402WGF4700TCE | 0402 | C25117 | básica | 2,3 M |
| R19 | 200 Ω (filtro de ADC_AVDD) | 0402WGF2000TCE | 0402 | C25087 | básica | 1,7 M |
| R20, R21, R23 | 100 kΩ | 0402WGF1003TCE | 0402 | C25741 | básica | 14,7 M |
| R22 | 200 kΩ | 0402WGF2003TCE | 0402 | C25764 | básica | 2,7 M |
| C1, C2 | 4,7 µF 16 V | CL10A475KO8NNNC | 0603 | C19666 | básica | 4,0 M |
| C3, C4 | 15 pF C0G | 0402CG150J500NT | 0402 | C1548 | básica | 1,3 M |
| C5–C7 | 4,7 µF | CL05A475MP5NRNC | 0402 | C23733 | básica | 3,7 M |
| C8–C21, C24, C28–C35 | 100 nF | CL05B104KO5NNNC | 0402 | C1525 | básica | 38 M |
| C22 | 2,2 µF | CL05A225MQ5NSNC | 0402 | C12530 | básica | 3,1 M |
| C23, C25, C27 | 10 µF | CL10A106KP8NNNC | 0603 | C19702 | básica | 12,2 M |
| C26 | 1 µF | CL05A105KA5NQNC | 0402 | C52923 | básica | 13,3 M |
| TP1–TP5 | Pads SWDIO, SWCLK, GND, RUN, BOOT | — | pads | — | — | — |
| JP1 | Puente de soldadura | — | 2 pads | — | — | — |
| H1–H3 | Agujeros M2 (2,2 mm, sin cobre) | — | — | — | — | — |

Dónde va cada capacitor: C3/C4 cristal · C5 VREG_VIN · C6 salida del regulador del núcleo (DVDD) · C7 filtro de VREG_AVDD (con R12) · C8–C21 desacople de U1 y U2 · C22 ADC_AVDD · C23/C24 radio · C25 entrada de U5 (VSYS) · C26/C27 salida de U5 · C28 VBAT_S · C29 EN · C30/C31 IMU · C32–C35 FSR. **13 tipos de piezas extendidas** más el RM2.

**Fuera de la placa:** lo mismo que en la simple (§4.2).

### 5.4 Conexiones

| Red | Une |
|---|---|
| VBUS_USB | J1 VBUS · U4 VDD (4) · C1 · ánodo de D1 · gate de Q1 · R20 (a GND) · R7 · R24 |
| VSYS | cátodo de D1 · source de Q1 · U5 VIN (1) · C25 · R21 · J7 pin 1 · cátodo de D2 |
| BAT+ | J2 pin 1 · drain de Q3 |
| VBAT | source de Q3 · U4 VBAT (3) · C2 · drain de Q1 · R22 |
| 3V3 | U5 VOUT (5) · C26, C27 · U1 IOVDD, VREG_VIN (C5), USB_OTP_VDD, QSPI_IOVDD · VREG_AVDD por R12 (C7) · ADC_AVDD por R19 (C22) · U2 VCC · U3 Vin y VDDIO · C23, C24 · U6 VDD, VDDIO, AP_CS · C30, C31 · R10, R11 · J3–J6 pin 1 |
| 1V1 | VREG_LX por L1 · VREG_FB y los DVDD de U1 · C6 |
| GND | capa entera de masa · VREG_PGND (con su retorno propio, según la guía) · todo lo demás |
| EN | U5 EN (3) · R21 · C29 · J8 pin 1 |
| USB_DP / USB_DM | J1 A6+B6 → R14 → U1 USB_DP · J1 A7+B7 → R15 → U1 USB_DM |
| CC1 / CC2 | J1 A5 → R8 → GND · J1 B5 → R9 → GND |
| QSPI | U1 QSPI_SS, SCLK, SD0–SD3 · U2 /CS, CLK, IO0–IO3 · QSPI_SS también a R16 → pad BOOT |
| XIN / XOUT | U1 XIN · Y1 · C3 / U1 XOUT · R13 · Y1 · C4 |
| SWD | U1 SWDIO, SWCLK, RUN · TP1, TP2, TP4 (TP3 = GND) |
| LADO | GP17 · JP1 |
| RADIO | GP23 → pads 12 y 13 · GP24 → pad 5, R17 → pad 6, R18 → pad 10 · GP25 → pad 9 · GP29 → pad 3 |
| LED_ON | RM2 GPIO0 (pad 8) · R26 · LED2 → GND |
| VBUS_S | R24, R25 · RM2 GPIO2 (pad 17) |
| VBAT_S | R22, R23, C28 · GP44 |
| I2C_SDA / I2C_SCL | GP20 · U6 AP_SDA · R10 / GP21 · U6 AP_SCL · R11 |
| IMU_INT | U6 INT1 · GP22 |
| FSR | J3 pin 2 · R1 · C32 · GP40 / J4 · R2 · C33 · GP41 / J5 · R3 · C34 · GP42 / J6 · R4 · C35 · GP43 (R y C a GND) |
| MOT_PWM / MOT_B | GP18 · R5 / R5 · base de Q2 |
| MOT_N | colector de Q2 · ánodo de D2 · J7 pin 2 |
| STAT / PROG | como en la simple, con U4 |

### 5.5 Notas de diseño

- **Se copia el diseño mínimo** que publica Raspberry Pi para KiCad (*Hardware design with RP2350*, §2–§5). El que publica es del **RP2350A** (QFN-60), pero los pines del lado de arriba, desde la esquina derecha (regulador, USB y memoria), siguen el mismo orden en el B: su layout se traslada respecto de esa esquina.
  - **Regulador del núcleo:** L1 = AOTA-B201610S3R3-101-T **orientada por su punto**, C5–C7 de 4,7 µF y R12 de 33 Ω, con su layout. La guía advierte que con otra bobina, o con ésta al revés, el regulador anda peor, y que apartarse de su layout es «a tu propio riesgo».
  - **Cristal:** ABM8-272-T3 con 15 pF a cada lado y 1 kΩ en serie, pistas lo más cortas posible. Raspberry Pi lo ajustó para **IOVDD = 3,3 V**: con menos tensión puede no arrancar.
  - **Memoria:** la misma W25Q128JV, en WSON-8 en lugar de SOIC-8. QSPI_SS lleva 1 kΩ al pad BOOT; el pull-up de 10 kΩ, que la guía marca como «no montar» con esta memoria, no se pone.
  - **USB:** 27 Ω en serie pegadas al micro y par diferencial de 90 Ω sobre masa continua.
  - **Desacople:** 100 nF por pin de alimentación; la cantidad exacta sale del esquema del diseño mínimo.
- **Lo que cambia respecto del diseño mínimo:**
  - **3,3 V:** el diseño mínimo usa un **NCP1117**, que necesita alrededor de 1 V más que la salida: con una LiPo (hasta 4,2 V) no llega a 3,3 V. Acá va un **AP2112K-3.3**, lineal también, de baja caída.
  - **ADC_AVDD:** filtro de 200 Ω y 2,2 µF, el mismo del Pico 2 W (datasheet §3.3), así las cuentas se comparan con las del banco.
  - **Placa de 4 capas y 1,0 mm** (el diseño mínimo es de 2): con 1,0 mm y 4 capas, el ancho de las pistas del USB para 90 Ω sale de la calculadora de impedancia de JLCPCB con el stackup elegido.
- **Batería baja:** debajo de unos 3,45 V de batería, el AP2112K ya no llega a 3,3 V (su caída típica es de 250 mV a 600 mA). El **corte por baja tensión del firmware va en unos 3,5 V** (pendiente A de `esquema_alimentacion.md` §7).
- **Medición de la batería:** R22 y R23 (200 kΩ y 100 kΩ) llevan **un tercio** de VBAT a GP44, la misma relación con la que el Pico 2 W mide VSYS en GP29. C28 la filtra. Consume unos 14 µA.
- **Primer encendido:** una placa nueva entra sola en modo de carga por USB, porque la memoria viene vacía. Probar el USB y el modo BOOT antes de cerrar la carcasa: al cerrarla se pierden los pads, así que **el OTA tiene que estar probado antes** (ADR-052).

## 6. Para el firmware

La capa de placa (`src/firmware/boards/`) la escribe Juan. Hoy existe `banco_pico2w/pines.h`; cada versión necesita la suya (por ejemplo `placa_v2_simple/` y `placa_v2_sofisticada/`), con estos pines:

| Función | Simple (Pico 2 W) | Sofisticada (RP2350B) |
|---|---|---|
| IMU (I2C0) | GP20 SDA, GP21 SCL, 0x68 | igual |
| INT1 del IMU | GP22 | igual |
| Motor (PWM) | GP18 | igual |
| Lado (JP1, con pull-up interno) | GP17 | igual |
| FSR punta / talón | GP26 (ADC0) / GP27 (ADC1) | GP40 (ADC0) / GP41 (ADC1) |
| FSR medial / lateral | GP28 (ADC2), con GP19 en 0 / en 1 | GP42 (ADC2) / GP43 (ADC3) |
| Batería | GP29 (ADC3) = VSYS / 3 | GP44 (ADC4) = VBAT / 3 |
| Radio | la del Pico 2 W | GP23, GP24, GP25, GP29, igual que el Pico 2 W |
| Luz de encendido | WL_GPIO0 | GPIO0 del RM2 (mismo número) |
| Aviso de USB | WL_GPIO2 | GPIO2 del RM2 (mismo número) |
| Memoria | 4 MB | 16 MB |

- Punta y talón quedan en los canales 0 y 1 del ADC, como en el banco.
- La batería se calcula igual en las dos (lectura × 3). En la simple es VSYS, que sin USB es la batería a través de Q1.
- Con 4 FSR se pueden prender el bloque E y la #18 (ADR-023, ADR-040); el formato de la muestra ya tiene los 4 slots (ADR-041).

## 7. Revisión antes del PCB (2026-12-10)

Se revisaron las dos versiones contra los datasheets del Pico 2 W, el RM2, el ICM-45686 y el MCP73831, la guía *Hardware design with RP2350*, las capacidades de armado de JLCPCB y el stock de JLCPCB y LCSC de ese día.

| Tema | Qué se encontró | Qué cambió |
|---|---|---|
| Uso · FSR | Los 4 FSR iban en un conector de 5 pines con un cable común: no se podía llevar cada sensor por separado. | Un conector de 2 pines por FSR (J3–J6), cada uno con su 3,3 V. |
| Uso · encendido | La sofisticada no tenía luz de encendido. | LED2 en el GPIO0 del RM2, el pin de la luz del Pico 2 W. |
| Uso · USB | La simple tenía dos USB: el micro-USB del Pico para programar y el USB-C para cargar. | El USB-C también programa, por TP2 y TP3. El modo BOOT queda en un pad (TP6) y se agrega uno de RUN (ítem 8 del checklist). |
| Uso · programar | Con el interruptor en OFF no se puede programar. | Queda indicado: para programar, ON. |
| Uso · conectores | FSR, motor e interruptor usan la misma ficha y se pueden confundir. Casi todos los cruces son inofensivos, pero el interruptor o un FSR en J7 pueden dañar Q2 o el FSR. | Rotular conectores y fichas; un color de cable propio para el motor. |
| Funcionamiento · ruido | Los cables de los FSR son largos y pasan junto al del motor. | 100 nF en cada entrada (filtro de ~160 Hz). |
| Funcionamiento · batería invertida | La polaridad de las fichas JST-PH cambia según el fabricante: una batería al revés quemaba el cargador. | Q3 (P-FET igual a Q1). |
| Funcionamiento · interruptor | El cable del interruptor puede juntar ruido y apagar o reiniciar el equipo. | 100 nF en EN. |
| Funcionamiento · aviso de USB | En la sofisticada, el divisor tenía valores propios: no se sabía si la radio lo lee bien. | El del Pico 2 W: 10 kΩ y 10 kΩ. |
| Funcionamiento · masa del ADC | El Pico 2 W tiene una masa propia para el ADC (AGND, pin 33). | R1–R4 y C6–C9 vuelven a AGND. |
| Funcionamiento · batería baja | Debajo de ~3,45 V el AP2112K ya no llega a 3,3 V; la radio y el cristal lo necesitan. | Corte del firmware en ~3,5 V. |
| Funcionamiento · medición de la batería | El divisor de 1 MΩ y 1 MΩ era muy alto: la fuga del pin podía correr la lectura. | 200 kΩ y 100 kΩ, un tercio, como el Pico 2 W. |
| Funcionamiento · motor | VSYS tenía sólo 1 µF a la entrada del regulador, y el motor arranca con picos de corriente. | C25 pasa a 10 µF. |
| Documentación · regulador | Se había escrito que el AP2112K es el regulador del diseño mínimo de Raspberry Pi; ese diseño usa un NCP1117. | Corregido; el AP2112K se queda (§5.5). |
| Stock · batería | El JST S2B-PH-SM4-TB (C295747) tenía 4 unidades. | Clon pin a pin XY-S2B-PH-SM4-TB (C54582899). |
| Stock · diodo | El RB521S30T1G (C145179) tenía 6. | B5819W, el mismo de D1 (básica). |
| Stock · LED | El LED verde elegido (C72043) se agotó. | KT-0603YG (C2289). |
| Stock · bobina | La AOTA figura agotada en LCSC. | JLCPCB tiene 457 propias, que es lo que cuenta para el armado. |
| Pedido · módulos | El Pico 2 W y el RM2 no están en el stock de JLCPCB. | Compra global de JLCPCB (§9): los dos vienen en rollo. |
| Pedido · armado | El armado estándar pide placas de 70 × 70 mm como mínimo. | Armado económico, de una cara. |
| Firmware · lado | CP-40 no decide cómo sabe cada plantilla su lado. | JP1 en GP17. |
| Firmware · memoria | La simple tiene 4 MB. | La prueba B1 lo verifica; la sofisticada tiene 16 MB. |

### 7.1 Revisión de los PCB dibujados (2026-12-27)

Se revisaron los dos PCB contra este documento, los datasheets del Pico 2 W, el RM2 y el ICM-45686, la guía *Hardware design with RP2350* y las reglas de JLCPCB. Las conexiones y las huellas están bien: cada PCB coincide con su esquemático y con este documento pin por pin (168 pines en la simple y 325 en la sofisticada). Lo que hubo que corregir está en el dibujo, y se corrigió en los generadores (`hardware/<placa>/generador/`) el 2026-12-29. **Los dos PCB se regeneraron con KiCad 10 el 2026-12-29 (CP-43, resuelta): DRC con 0 violaciones, nada sin conectar y la paridad en 0.** En la simple, la corrida con KiCad encontró 11 vías a menos de 0,2 mm de los pads de pasta sola del Pico (la pasta agrandada de sus bordes, sin cobre), que la imitación de `pcbnew` no modelaba; `gen_pcb.py` ahora también aparta las vías de esos pads, y la placa quedó con 343 pistas y 82 vías.

| Tema | Qué se encontró | Qué cambió |
|---|---|---|
| Armado · vías | El ruteador ponía las vías **dentro** de los pads de soldadura: 57 de 80 en la simple y 121 de 184 en la sofisticada, entre ellos pads del IMU, de la memoria y del USB-C. Al soldar en horno, el estaño del pad se escurre por el agujero y la pieza puede quedar mal soldada; JLCPCB lo advierte en su guía de vías en pads. | Las vías van al lado del pad, con una pista corta, a 0,2 mm o más del cobre de cualquier pad. El DRC lo controla con una regla propia (`<placa>.kicad_dru`). Quedan como estaban las dos vías de masa del núcleo copiado de Raspberry Pi, a 0,05 mm de C5 y C6: su agujero está a 0,22 mm del pad. |
| Armado · IMU | Debajo del sensor pasaba una pista (simple) o una pista y una vía (sofisticada), y había vías en sus pads. Las guías de armado de TDK para sus sensores piden no poner pistas ni vías debajo del encapsulado. *Falta verificarlo contra la nota AN-000393, la de esta familia, que no se pudo abrir.* | Arriba, sin cobre entre las filas de pads del sensor y sin vías bajo su cuerpo (áreas de regla). En la simple, abajo queda sólo el relleno de masa. En la sofisticada, sus pads de masa y de 3,3 V van por una pista a su capacitor o a su resistencia. |
| Uso · rótulos | En la sofisticada faltaban arriba los rótulos del motor, del interruptor y de LADO, y el «+» del motor (§3.1). Los dos conectores son iguales, y el interruptor enchufado en el del motor puede dañar Q2 (§7). | Agregados. Además, los rótulos de arriba de las dos placas pasan de 0,8 a 1 mm de alto, el mínimo que indica JLCPCB. Los textos de atrás siguen como estaban (0,8 a 1,2 mm). |
| Pico · pads sin usar | Debajo de TP4, TP5 y los pads de SWD del Pico había relleno de masa, aunque §4.4 dice que no llevan cobre debajo. | Tres zonas sin cobre arriba (áreas de regla). |
| Ruteador · borde | El ruteador no controlaba la distancia al borde izquierdo ni al de arriba de la placa. En los PCB dibujados no llegó a notarse: ninguna pista quedó a menos de 0,3 mm. | Corregido. |
| Masa de la simple | Con las vías fuera de los pads, una vía de masa puede caer en una isla del relleno, que las pistas cortan, y no unir nada. | El generador comprueba al final que todos los pads de masa quedan unidos por pistas, vías o relleno, y une con una pista al que quede aparte. |

**Cómo se probó.** En la computadora de Juan no hay KiCad. Los generadores se corrieron con una imitación de `pcbnew` hecha para esto. Con los scripts anteriores, esa imitación reproduce pista por pista los dos PCB guardados (300 pistas y 80 vías en la simple; 589 y 184 en la sofisticada), así que lo que da con los scripts corregidos es lo que tendría que dar KiCad. El resultado: todas las redes llegan (338 pistas y 82 vías; 664 y 180), ninguna vía queda dentro de un pad ni a menos de 0,2 mm, y un control propio no encuentra cortos, separaciones menores que la regla ni redes sin unir. Ese control calcula el relleno por su cuenta y no reemplaza al DRC de KiCad, que es lo que falta.

**Para confirmar al pedir (CP-44):** si el armado económico de JLCPCB acepta los módulos de compra global; la rotación de cada pieza en la vista previa, porque el CPL lleva las rotaciones de KiCad sin corregir, sobre todo la de la bobina L1; y el stock del Pico 2 W.

## 8. Uso

- **Prender y apagar:** el interruptor de la carcasa. La luz de encendido muestra que está prendido (en la simple, la del Pico).
- **Cargar:** por el USB-C, con cualquier cargador de 5 V, prendido o apagado. La luz roja se prende mientras carga.
- **Programar:** por el mismo USB-C, con el interruptor en ON. Si algún día no arranca: BOOT a GND y RUN a GND un instante (o BOOT a GND al enchufar).
- **FSR:** cada uno a su conector (J3 punta, J4 talón, J5 medial, J6 lateral), en cualquier lugar del pie; se cambian por separado.
- **Motor:** a J7, en cualquier lugar de la zapatilla.
- **Batería:** la LiPo 102050 de 1000 mAh (CP-41), a J2. Trae cables sueltos: se le suelda un cable con ficha JST-PH de 2 pines, de a un cable por vez y con termocontraíble, con el rojo en el «+» de la placa. Si se enchufa al revés, no prende y no se quema nada; se dan vuelta los terminales en la ficha.
- **La carcasa** (la hacen ustedes):
  - de plástico, sin metal cerca de la antena, y con la batería lejos de ella (la 102050 mide 10 × 20 × 52 mm: no entra bajo el pie, así que en las plantillas la carcasa va en el lateral o el talón del zapato; en la sofisticada, la celda es 4 mm más larga que la placa);
  - tres tornillos M2 en cada una, con separadores; los que quedan cerca de la antena, de nylon;
  - el USB-C a la vista y ventanitas para las luces;
  - los cables sujetos a la entrada: las fichas JST-SH traban sólo por fricción;
  - el interruptor donde se alcance fácil.

## 9. Pedido a JLCPCB, llave en mano

Las dos se pueden pedir **armadas completas** por jlcpcb.com (sitio en inglés, pago en dólares) y **retirar en China**. Sólo falta en el depósito de JLCPCB el módulo de cada una.

1. **Compra global de los módulos.** En *Parts Manager → Order Parts → Global Sourcing Parts* se buscan por número de fabricante: **SC1633** (Pico 2 W) y **SC1169** (RM2). JLCPCB los compra a DigiKey o Mouser y los guarda para el armado (no se envían sueltos). La revisión tarda 1–3 días hábiles y la compra 9–20; hay que pagar dentro de la hora. A los módulos les puede corresponder entre 3 y 30 % de aduana.
2. **Placa y armado.** Cuando los módulos aparecen en *My Parts Lib*, se sube el pedido con los Gerber, la BOM y el CPL (§10), y se elige el **armado económico**, de una cara.
3. **Revisión y pago.** JLCPCB revisa los archivos (DFM) y cotiza. El armado cobra 8 USD de puesta en marcha, 1,50 USD de stencil, 0,0017 USD por soldadura y 3 USD por cada tipo de pieza extendida (7 en la simple, 13 en la sofisticada), más las piezas.
4. **Entrega en China.** Con dirección en China continental se cobra un 8 % de IVA sobre la mercadería; la misma política incluye el retiro en persona (*self-pickup*), que se elige al pagar.

**Cantidades (Tobías, 2026-12-18): al menos 6 simples y 4 sofisticadas.** Con tres placas por equipo (dos plantillas y la cintura), las 6 simples arman dos equipos y las 4 sofisticadas uno, con una de repuesto. Hacen falta 6 Pico 2 W y 4 RM2 por compra global (uno más de cada uno cubre una pieza que se pierda en el armado). JLCPCB fabrica las placas por cantidades fijas y puede armar menos de las que fabrica: la cantidad exacta de placas se ve al cotizar.

El stock cambia todos los días (las tablas de §4.2 y §5.3 son del 2026-12-10). Lo más justo: el ICM-45686 (823), la bobina AOTA (457) y el clon del JST-PH (3876). Se mira de nuevo antes de pagar.

## 10. Paso al PCB: qué queda listo

- **Herramienta:** KiCad 10 (instalado en la computadora de Tobías).
- **Carpeta:** `hardware/`, un proyecto por placa: `hardware/placa_v2_simple/` y `hardware/placa_v2_sofisticada/` (ver `hardware/README.md`). El `.gitignore` ya ignora los respaldos y la caché de KiCad y deja versionar la BOM y el CPL.
- **Archivos de referencia** (bajados el 2026-12-18; lo que se usa quedó en `hardware/bibliotecas/fuentes/`, con su origen):
  - el diseño mínimo del RP2350 en KiCad: https://datasheets.raspberrypi.com/rp2350/Minimal-KiCAD.zip (de ahí salen el símbolo y la huella del RP2350B, y el circuito y el layout del núcleo y del cristal);
  - el símbolo y la huella del RM2 para KiCad, de la página de archivos de diseño del RM2 en pip.raspberrypi.com;
  - la huella del Pico 2 W: se dibuja desde la figura 5 de su datasheet (o se parte de una huella del Pico y se le agregan TP1, TP2, TP3, TP6 y los pads de la carcasa del USB), y se controla contra esa figura;
  - para las piezas que no trae KiCad (clon del JST-PH, ICM-45686, bobina AOTA), la huella del fabricante o la de LCSC, controlada contra el datasheet. El USB-C pasó a ser el HRO TYPE-C-31-M-12 (C165948), que KiCad trae con su huella exacta (2026-12-13).
- **Huellas de KiCad que sirven tal cual:** JST SH SM02B-SRSS-TB y JST PH S2B-PH-SM4-TB horizontales, cristal ABM8 de 3,2 × 2,5, WSON-8 de 6 × 5, SOT-23, SOT-23-5, SOT-23-6, SOD-123, 0402 y 0603.
- **Cada pieza lleva su código de LCSC** en un campo del símbolo, para generar la BOM de JLCPCB.
- **Reglas de JLCPCB (armado económico):** piezas de una sola cara; nada más chico que 0402; QFN de 0,4 mm de paso, sí; placa de al menos 10 × 10 mm; 2 a 50 unidades; sin medios agujeros (*castellated*) en nuestra placa.
- **Reglas de layout de las dos:** antenas como en §4.4 y §5.2; D+ con D+ y D− con D− en el USB-C (A6 con B6, A7 con B7); cada conector con sus piezas al lado; los filtros de los FSR cerca del pin del ADC; cobre de masa alrededor del cargador para disipar (con la batería baja, U1/U4 disipan hasta ~0,4 W); rótulos de §3.1, de 1 mm de alto; marca de pin 1 y de polaridad en LED, diodos y bobina; **las vías, al lado de los pads y nunca adentro** (0,2 mm o más entre el cobre de la vía y el del pad); nada de cobre arriba debajo del IMU, ni vías bajo su cuerpo (§7.1).
- **Salidas para el pedido**, en `hardware/<placa>/fabricacion/`: los Gerber y los agujeros en un zip, la BOM (*Comment, Designator, Footprint, LCSC Part #*) y el CPL (*Designator, Mid X, Mid Y, Layer, Rotation*).
- **Controles antes de pedir:** ERC y DRC sin errores (el DRC incluye la regla propia de las vías, en `<placa>.kicad_dru`); vista 3D; cada huella contra su datasheet (sobre todo el Pico 2 W, el RM2, el ICM-45686 y el USB-C); y, en la vista previa de JLCPCB, la rotación y el pin 1 de cada pieza.

## 11. Decisiones con Juan

**Juan dio el OK el 2026-12-18 (ADR-066).** Los puntos 1 a 3 quedaron así; 4 a 6 siguen como se plantearon.

1. **Aprobar las dos versiones (CP-39): aprobadas.** Cambian:
   - **ADR-035:** el interruptor accesible en EN, en las tres unidades (ADR-035 ponía un slide switch en serie sólo en la cintura y nada en la plantilla), y la batería con ficha en lugar de soldada;
   - **ADR-026 y ADR-030:** el ICM-45686 reemplaza al MPU-6050, con su interrupción en GP22;
   - **ADR-041:** en la sofisticada, los 4 FSR sin llave.
2. **Las decisiones de CP-39 que esta propuesta responde:** (2) ICM-45686 por I²C; (3) las dos variantes: Pico 2 W (RP2350A) con llave y RP2350B directo; (4) interruptor en EN; (5) USB-C; (6) sin PSRAM; (7) ERM con NPN, como hoy; (8) una placa para las tres unidades. **La (1)**, dónde van la electrónica y la celda, pasó a CP-41 y se resolvió el 2026-12-24: la 102050 del banco, en la carcasa de cada unidad.
3. **Motor (CP-01, resuelta):** vibrador de moneda de dos cables (ERM), que en el banco andaba a 3,3 V; en la placa va desde VSYS y el firmware limita el PWM (§3.6).
4. **Lado (CP-40):** JP1 deja lista la opción (c).
5. **Estado de la carga:** el firmware sabe si hay USB (aviso de USB), pero no si la carga terminó: eso lo muestra la luz roja. El ítem 5 del checklist pedía la señal del cargador en un GPIO. Si hace falta, se agrega con un divisor.
6. **Corte por baja tensión en ~3,5 V** (pendiente A).

## 12. Fotos

Las de LCSC muestran la pieza sobre una grilla de 1 mm. Están en `img/placa_v2/`; las de la propuesta anterior siguen en `placa_v2_propuesta.md` §12.

| Pieza | Foto | Fuente |
|---|---|---|
| **Pico 2 W** (simple, M1) | <img src="img/placa_v2/pico-2-w.jpg" width="120" alt="Pico 2 W"> | Raspberry Pi, datasheet del Pico 2 W |
| **RP2350B** (sofisticada, U1) | <img src="img/placa_v2/rp2350b.jpg" width="120" alt="RP2350B"> | [LCSC C42415655](https://www.lcsc.com/product-detail/C42415655.html) |
| **RM2** (sofisticada, U3) | <img src="img/placa_v2/rm2.jpg" width="120" alt="RM2"> | Raspberry Pi, datasheet del RM2 (CC BY-ND 4.0) |
| **W25Q128JVPIQ** (U2) | <img src="img/placa_v2/flash-w25q128.jpg" width="120" alt="W25Q128"> | [LCSC C190862](https://www.lcsc.com/product-detail/C190862.html) |
| **ABM8-272-T3** (Y1) | <img src="img/placa_v2/cristal-abm8.jpg" width="120" alt="Cristal ABM8"> | [LCSC C20625731](https://www.lcsc.com/product-detail/C20625731.html) |
| **AOTA-B201610S3R3** (L1) | <img src="img/placa_v2/bobina-aota-3u3.jpg" width="120" alt="Bobina AOTA"> | [LCSC C42411119](https://www.lcsc.com/product-detail/C42411119.html) |
| **AP2112K-3.3** (U5) | <img src="img/placa_v2/ldo-ap2112k.jpg" width="120" alt="AP2112K"> | [LCSC C51118](https://www.lcsc.com/product-detail/C51118.html) |
| **ICM-45686** (IMU) | <img src="img/placa_v2/icm45686.jpg" width="120" alt="ICM-45686"> | [LCSC C22459454](https://www.lcsc.com/product-detail/C22459454.html) |
| **MCP73831** (cargador) | <img src="img/placa_v2/cargador-mcp73831.jpg" width="120" alt="MCP73831"> | [LCSC C424093](https://www.lcsc.com/product-detail/C424093.html) |
| **DMG2305UX** (Q1, Q3) | <img src="img/placa_v2/pfet-dmg2305ux.jpg" width="120" alt="DMG2305UX"> | [LCSC C150470](https://www.lcsc.com/product-detail/C150470.html) |
| **SN74LVC1G3157** (simple, U3) | <img src="img/placa_v2/mux-3157.jpg" width="120" alt="SN74LVC1G3157"> | [LCSC C3040658](https://www.lcsc.com/product-detail/C3040658.html) |
| **MMBT2222A** (Q2) | <img src="img/placa_v2/npn-mmbt2222a.jpg" width="120" alt="MMBT2222A"> | [LCSC C8512](https://www.lcsc.com/product-detail/C8512.html) |
| **B5819W** (D1, D2) | <img src="img/placa_v2/schottky-b5819w.jpg" width="120" alt="B5819W"> | [LCSC C8598](https://www.lcsc.com/product-detail/C8598.html) |
| **KT-0603R** (LED1) | <img src="img/placa_v2/led-0603.jpg" width="120" alt="LED rojo 0603"> | [LCSC C2286](https://www.lcsc.com/product-detail/C2286.html) |
| **KT-0603YG** (sofisticada, LED2) | <img src="img/placa_v2/led-0603-verde.jpg" width="120" alt="LED verde 0603"> | [LCSC C2289](https://www.lcsc.com/product-detail/C2289.html) |
| **USB-C 16 pines** (J1; la foto es de un modelo equivalente) | <img src="img/placa_v2/usb-c-16p.jpg" width="120" alt="USB-C"> | [LCSC C165948](https://www.lcsc.com/product-detail/C165948.html) (el elegido) |
| **XY-S2B-PH-SM4-TB** (J2) | <img src="img/placa_v2/jst-ph-clon.jpg" width="120" alt="JST-PH clon"> | [LCSC C54582899](https://www.lcsc.com/product-detail/C54582899.html) |
| **SM02B-SRSS-TB** (J3–J8) | <img src="img/placa_v2/jst-sh-2p.jpg" width="120" alt="JST-SH 2 pines"> | [LCSC C160402](https://www.lcsc.com/product-detail/C160402.html) |
| **Resistencias 0402** | <img src="img/placa_v2/resistencia-0402.jpg" width="120" alt="Resistencia 0402"> | [LCSC C25744](https://www.lcsc.com/product-detail/C25744.html) |
| **Capacitores 0402 / 0603** | <img src="img/placa_v2/capacitor-0402.jpg" width="120" alt="Capacitor 0402"> <img src="img/placa_v2/capacitor-0603.jpg" width="120" alt="Capacitor 0603"> | [LCSC C1525](https://www.lcsc.com/product-detail/C1525.html) · [C19702](https://www.lcsc.com/product-detail/C19702.html) |
| **Interruptor** (SW1, ej.) | <img src="img/placa_v2/interruptor-deslizante.jpg" width="120" alt="Interruptor deslizante"> | [LCSC C22355741](https://www.lcsc.com/product-detail/C22355741.html) |
| **FSR 402** | <img src="img/placa_v2/fsr402.jpg" width="120" alt="FSR 402"> | [SparkFun](https://www.sparkfun.com/force-sensitive-resistor-0-5.html) |
| **Motor ERM** (referencia) | <img src="img/placa_v2/motor-erm.jpg" width="120" alt="Motor ERM"> | [LCSC C2894731](https://www.lcsc.com/product-detail/C2894731.html) |
| **LiPo** (referencia) | <img src="img/placa_v2/lipo.jpg" width="120" alt="LiPo"> | [Kristoferb, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Lipolybattery.jpg) (CC BY-SA 3.0) |

## Referencias

- **Raspberry Pi:** datasheet del Pico 2 W (RP-008304-DS-2: §2.1 puntos de prueba, §2.2 huella y pasta, §2.2.1 antena, §3.3 ADC, §3.4 VSYS/3 y aviso de USB, §3.5 alimentación y figura 10); *Hardware design with RP2350* (RP-008280-DS-2) y su diseño mínimo en KiCad; datasheet del RM2 (RP-008943: tabla 1 de pines, §2.4 antena).
- **TDK:** ICM-45686, datasheet DS-000577.
- **Microchip:** MCP73831/2. **Diodes:** DMG2305UX, AP2112K.
- **JLCPCB:** compra global (*How to use JLCPCB Global Sourcing Parts Service*), capacidades de armado, costos del armado (*PCB Assembly FAQs*) e IVA y retiro en China (*Update VAT refund policy China*, 2024-07-16).
- **Distribuidores:** DigiKey (SC1633, SC1169), Mouser (358-SC1633, 358-SC1169), LCSC y la página de cada pieza en JLCPCB (stock del 2026-12-10).
- **Repo:** `placa_v2_propuesta.md` (propuesta anterior); `esquema_alimentacion.md` §6–7; `src/firmware/boards/banco_pico2w/pines.h`; ADR-014, ADR-023, ADR-026, ADR-030, ADR-035, ADR-040, ADR-041, ADR-052, ADR-058; CP-01, CP-39, CP-40.
