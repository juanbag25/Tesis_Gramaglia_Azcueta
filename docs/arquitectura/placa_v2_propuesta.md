# Placa v2 — propuesta de hardware propio (máxima)

> **Reemplazada el 2026-12-10 por `placa_v2.md`.** El diseño para pedir son dos versiones más simples que ésta: simple (Pico 2 W + placa base) y sofisticada (RP2350B + RM2), sin BQ25155, sin TPS63802 y con el IMU por I²C (`placa_v2.md` §2 dice qué cambió y por qué). Este documento queda como historia, con sus fotos (§12).

> **Qué es.** Propuesta para reemplazar el Pico 2 W y los módulos sueltos (cargador, IMU, divisores) por una **placa propia**, fabricada y armada en China, que sirva a la mínima y a la máxima. **Es una propuesta: no hay nada decidido.** Las decisiones abiertas están en **CP-39** (resumidas en §10); cuando se tomen, van a un ADR. Mientras tanto rigen `esquema_alimentacion.md` y los ADR vigentes (ADR-026, ADR-030, ADR-035, ADR-041).
>
> **Origen:** pedido de Tobías (2026-11-27). Los datos de los componentes se verificaron en sus datasheets, en la guía *Hardware design with RP2350* y en el pico-sdk (2026-11-17 y 2026-11-27). Lo que falta verificar está en §11.

## 1. Principio: el mismo micro y la misma radio

El firmware está atado al RP2350 y al CYW43439:
- Pico SDK bare-metal (ADR-010, ADR-025);
- driver `cyw43` con lwIP y BTstack;
- OTA A/B con las particiones del bootrom (ADR-052);
- TFLM (ADR-020).

Cambiar de micro o de radio obliga a reescribir todo eso. La propuesta usa **los mismos dos chips del Pico 2 W, sueltos en una placa propia**: el RP2350 y el CYW43439, que va dentro del módulo **RM2** de Raspberry Pi. Cambian sólo el archivo de placa del SDK y los drivers de los periféricos.

**Una sola placa para la mínima y la máxima.** El firmware ya es el mismo en los dos horizontes (ADR-034). Lo que la máxima agrega en hardware es poder **apagarse y dormir**: ship mode, despertar por movimiento, lectura de batería y estado de carga. La placa trae todo eso. En la mínima el firmware no lo usa, y el equipo queda siempre despierto mientras esté encendido (ADR-035).

## 2. Bloques

| Bloque | Propuesta | Por qué |
|---|---|---|
| **Micro** | **RP2350B** (QFN-80, 10 × 10 mm; LCSC C42415655) | 48 GPIO y **8 entradas de ADC** (GPIO40–47). Los 4 FSR van directo, **sin el mux** de ADR-041, y la adquisición de ADR-014 (ADC en round-robin + DMA) queda igual. |
| **Radio** | **RM2** (CYW43439; 14,5 × 16,5 × 2,55 mm; 21 pads de 1,5 mm; antena integrada; certificación modular por región; ~USD 4) | Es el mismo chip que el Pico 2 W. Sus pines por defecto son los del Pico W (§5), y el pico-sdk ya define una placa RP2350B + RM2 con esos pines (`pimoroni_pico_plus2_w_rp2350.h`), así que el código de red no cambia. En el RP2350B, GPIO29 no es ADC: la radio no ocupa ninguna entrada analógica. |
| **Flash** | **16 MB** QSPI (W25Q128JV, la del diseño mínimo de Raspberry Pi) | Entran los dos firmwares A/B, los slots A/B de cada modelo y, en la cintura, la imagen de una plantilla en tránsito (Vista 2 §8). Los 4 MB del Pico 2 W quedan justos. |
| **PSRAM** (opcional) | 8 MB en el segundo chip select | Sólo si el punto 11 del backlog (memoria y latencia) lo pide (decisión 6). |
| **Reloj** | Cristal de 12 MHz **ABM8-272-T3**, con el circuito de la guía (30 ppm, carga de 10 pF, 1 kΩ en serie) | La guía lo recomienda con insistencia. La deriva la corrige el backbone de sync (ADR-004). |
| **Regulador del núcleo** | El interno del RP2350, con la bobina **AOTA-B201610S3R3-101-T** (3,3 µH, con marca de polaridad) y el layout de la guía | La guía advierte que con otra bobina, o con ésta mal orientada, el regulador funciona peor. VREG_AVDD lleva un filtro RC de 33 Ω y 4,7 µF. |
| **IMU** | **ICM-45686** (LGA-14, 3 × 2,5 mm; LCSC C22459454) por **SPI**, con INT1, INT2 y la entrada de reloj externo ruteadas | Es la decisión 2 de CP-39. Por SPI, la lectura dentro del tick de 100 Hz es mucho más corta que por I²C (ADR-026). INT1 sirve para DATA_READY y para despertar por movimiento (ADR-035, máxima). La entrada de reloj, a un GPIO con salida de reloj, es opcional: permitiría darle al IMU el reloj del micro. Trae sensor de temperatura para el gate térmico (ADR-043 rev, CP-25). |
| **FSR** | 4 divisores (FSR 402 + `R_fija` 0402) con un capacitor por canal, a GPIO40–43. El **riel de los FSR sale de la salida LS/LDO del cargador**, en modo interruptor y alimentada desde 3V3 | Siguen excitados desde el mismo 3,3 V que usa el ADC como referencia (ratiométrico, `esquema_alimentacion.md` §4). El micro corta ese riel cuando el equipo duerme. `R_fija` se ajusta en el piloto (ADR-058). |
| **Motor** | MOSFET N de nivel lógico + diodo flyback + capacitor local, alimentado desde PMID | Queda fuera del riel de sensores, como hoy, con PWM limitado si el motor es de 3 V. Un LRA necesitaría un driver aparte (decisión 7, CP-01). |
| **Carga y power path** | **TI BQ25155** (DSBGA-20, 2,0 × 1,6 mm; LCSC C2861172) | Ver §3. |
| **3,3 V** | **TI TPS63802** (VSON-10, 2 × 3 mm; LCSC C2845237) | Buck-boost de 2 A, con entrada de 1,3 a 5,5 V, 11 µA de consumo propio, bobina de 0,47 µH y al menos 22 µF a la salida. Sostiene 3,3 V de 4,2 a 3,0 V, como el RT6154 del Pico 2 W, con margen para los picos del WiFi. El RM2 pide 3,0–4,8 V y rinde menos por debajo de 3,2 V: por eso se alimenta del 3V3 regulado y no directo de la celda. |
| **Batería** | 1S LiPo con PCM propio, a un **JST-SH de 2 pines** | La capacidad depende de dónde vaya (decisión 1). El conector sirve para desconectarla. Si la celda trae NTC, va al TS del cargador. |
| **Carga y datos** | Conector magnético de 4 pines (VBUS, D+, D−, GND) o USB-C (decisión 5), con protección ESD | Un solo conector para cargar y, en desarrollo, programar por USB. |
| **Depuración** | Pads de SWD (SWCLK, SWDIO, GND), RUN y BOOTSEL (QSPI_SS) | Sin botones ni conector montados, y sin LEDs: avisan el motor y la app. |

Las fotos de cada pieza están en §12.

## 3. Alimentación

```
USB 5 V ──► BQ25155 (IN) ──► PMID ──┬──► TPS63802 ──► 3V3 ──┬──► RP2350B, flash, RM2, IMU
                  │                  │                      └──► LS del BQ25155 ──► divisores FSR
                 BAT                 └──► motor (MOSFET)
                  │
          celda con PCM (JST-SH)
```

- **Con USB:** el sistema corre de la entrada a través de PMID y la celda se carga aparte, sin el consumo del micro encima. Así la carga termina bien, que era el problema del ítem 5 del checklist.
- **Sin USB:** el FET de batería conecta BAT con PMID (100–135 mΩ). Lo vigila una protección de sobrecorriente programable de **1,2 o 1,6 A**.
- **No hace falta diodo ni P-FET externo:** el *power path* tiene FETs de bloqueo entre la entrada y PMID. Eso resuelve el problema de `esquema_alimentacion.md` §6, donde el USB cargaba la celda por D1 sin control.
- **Carga:** de 1,25 a 500 mA, programable por I²C; se fija en ≤0,5C de la celda que se use.
- **Entrada:** UVLO de 3,4 V, protección de sobretensión a ~5,4–5,8 V y límite de corriente de 50 a 600 mA.
- **Medición:** ADC de 16 bits con VIN, IIN, PMID, VBAT, IBAT, TS y una entrada externa. La batería deja de leerse por GPIO29, que en el Pico 2 W comparte con el reloj de la radio (`pinout_pico2.md`).
- **Avisos al micro:** INT (interrupción) y PG (power good), las dos de drenador abierto.

## 4. Encendido y apagado

- **Apagado = ship mode:** 10 nA típicos y 150 nA como máximo. La celda queda desconectada y el equipo se puede guardar meses.
  - Se entra con un bit por I²C (`EN_SHIPMODE`): desde la app, por el canal de control (ADR-033), o automáticamente con batería baja.
  - Si el cargador está enchufado, espera a que lo desenchufen.
  - Reemplaza el corte por baja tensión del pendiente A de `esquema_alimentacion.md` §7.
- **Encendido:** enchufarlo al cargador, o dar un toque al botón conectado a MR.
- **Botón en MR:** el toque corto lo despierta; la pulsación larga lo reinicia por hardware o lo pasa a ship mode, según cómo se configure. Se propone sólo en la cintura; en la plantilla no hace falta.
- **Máxima:** el dormant con despertar por movimiento por INT1 (ADR-035, opción B diferida) queda posible sin tocar la placa: es sólo firmware.
- **Alternativa (decisión 4):** un slide switch en serie con la celda. Es lo más simple, pero ocupa lugar y es una pieza mecánica en algo que se pisa.

## 5. Pines fijos

| Función | GPIO | Nota |
|---|---|---|
| Radio: REG_ON | 23 | Pads 12 (Wi-Fi on) y 13 (Bluetooth on) del RM2 |
| Radio: datos e interrupción | 24 | Pads 5 y 6 (con 470 Ω) y 10 (nIRQ, con 10 kΩ) |
| Radio: CS | 25 | Pad 9 |
| Radio: reloj | 29 | Pad 3 |
| FSR 1–4 | 40–43 | ADC 0–3 |
| Analógicos libres | 44–46 | ADC 4–6 (por ejemplo, respaldo de VBAT) |
| PSRAM CS (opcional) | 47 | Como en la Pico Plus 2 W |

El resto se asigna en el esquemático, con el datasheet del RP2350B: el SPI y las interrupciones del IMU, el I²C y la interrupción del cargador, el PWM del motor y la depuración.

## 6. Qué resuelve del checklist (`esquema_alimentacion.md` §7)

| Ítem | Cómo |
|---|---|
| 1. Cargador limitado | BQ25155, con la corriente fijada por I²C (≤500 mA) |
| 2. 4 FSR | 8 ADC del RP2350B, sin mux |
| 3. INT del IMU | INT1 e INT2 ruteadas |
| 4. Alimentación | Power path + buck-boost; sensores desde 3V3; motor desde PMID |
| 5. Estado del cargador | INT, PG y registros por I²C |
| 6. Corte por unidad | Ship mode, botón en la cintura y JST en todas |
| 7. Celda y alojamiento | **Abierto** (decisión 1) |
| 8. Reset | Pad de RUN; pulsación larga en MR |
| 9. Tensión del motor | PWM limitado, o un motor de 3 V nominal |

## 7. Impacto en el firmware

- **Archivo de placa del SDK** (como `pimoroni_pico_plus2_w_rp2350.h`), con la radio en los pines del Pico 2 W: el código de red no cambia.
- **ADC:** 4 canales directos (ADR-014), sin el código del mux.
- **Drivers nuevos:** ICM-45686 por SPI (si se confirma) y BQ25155 por I²C (carga, ship mode, ADC e interrupción).
- **Sin cambios:** las funciones de features, que son puras (ADR-021), y el formato de la muestra, que ya tiene 4 slots de FSR (ADR-041). Con 4 FSR se pueden prender el bloque E y la #18 (ADR-023, ADR-040).
- **Conviene separar ya los drivers por placa:** el banco con el Pico 2 W y la placa v2 sólo difieren en esa capa.

## 8. Tamaño (estimado)

Del orden de **22 × 30 mm con componentes en las dos caras**. Como referencia, el Pico 2 W solo mide 21 × 51 mm, sin el cargador ni el IMU. El componente más grande es el RM2, que va en un borde con la zona de la antena libre de cobre (datasheet del RM2, §2.4). El número real sale del layout.

## 9. Fabricación

**Recomendado: JLCPCB** (jlcpcb.com).
- **Pedido:** sitio en inglés, pago en dólares, y placa + armado (PCBA) en el mismo pedido.
- **Entrega dentro de China,** con el IVA chino aplicado, según su centro de ayuda. Hay que confirmarlo en el checkout con la dirección real.
- **Componentes:** salen de LCSC, que tiene los cuatro chips clave (códigos en §2). **El stock varía:** el BQ25155 y el ICM-45686 aparecieron con stock bajo o cero según el día.
- **El RM2 no está en LCSC.** Va por su servicio de compra global o por consignación, que también acepta envíos desde dentro de China a su depósito de Zhuhai.
- **Ojo:** un pedido **combinado LCSC + JLCPCB no se envía dentro de China**. Los componentes van dentro del pedido de armado.
- **Barniz acrílico:**
  - sólo en el armado estándar;
  - USD 0,16 por placa de limpieza, más USD 6,42 de ingeniería por una cara o USD 9,64 por las dos;
  - la boquilla cubre como mínimo 17 × 17 mm.
- **Otros servicios:** impresión 3D para la carcasa y placas flexibles para el arnés de los FSR.

**Alternativas:**
- **PCBWay:** sus páginas no confirman entregas dentro de China; hay que preguntar a service@pcbway.com.
- **Sitios para clientes de China (jlc.com):** más rápidos y baratos, pero en chino, y piden teléfono chino y Alipay o WeChat.

**Especificaciones preliminares a pedir:**
- 4 capas, 0,8 mm de espesor y terminación ENIG;
- probablemente vías dentro de los pads para el BGA del cargador;
- armado en las dos caras y barniz;
- 8 a 10 placas: los tres equipos, repuestos y placas para el banco.

**Proceso:**
1. Cerrar CP-39 con Juan y registrar el ADR.
2. Esquemático en KiCad, desde el diseño mínimo del RP2350B que publica Raspberry Pi (en KiCad) y el esquemático de la Waveshare RP2350B-Plus-W. Cada componente lleva su código de LCSC.
3. Layout:
   - la antena del RM2 en un borde;
   - el regulador del núcleo según la guía;
   - la parte de los FSR lejos de los reguladores.
4. Gerber, BOM y posiciones a JLCPCB, revisión de fabricación y pedido.
5. Prueba de banco antes de sellar nada. El OTA sigue siendo obligatorio antes de cerrar una plantilla (ADR-052).

## 10. Decisiones abiertas (CP-39)

1. **Dónde van la electrónica y la celda.** Recomendado: un módulo en el lateral o el talón del zapato con la 102050, que da ~10 h. Los FSR y el motor quedan en la plantilla (el motor bajo el pie, para que se sienta), unidos al módulo por un arnés flexible. Dentro de la plantilla, una celda fina daría ~4 h, y la LiPo quedaría pisada y flexionada en cada paso.
2. **IMU:** ICM-45686 por SPI (recomendado; el MPU-6050 está obsoleto) o seguir con el MPU-6050.
3. **Micro:** RP2350B (recomendado) o RP2350A (7 × 7 mm), que vuelve a necesitar el mux para el 4º FSR.
4. **Encendido:** ship mode más el botón en la cintura (recomendado) o slide switch.
5. **Conector de carga:** magnético de 4 pines con USB, que se puede sellar y le resulta fácil al paciente, o USB-C.
6. **PSRAM:** dejar el lugar y montarla sólo en la cintura si el punto 11 del backlog lo pide.
7. **Motor:** ERM con MOSFET (recomendado) o LRA con driver (CP-01).
8. **Una sola placa para las tres unidades** (recomendado). La cintura usa la misma placa y no le conecta FSR ni motor.

## 11. Pendiente de verificar al diseñar

- **ICM-45686:** pinout, rangos de VDD y VDDIO, y requisitos de la entrada de reloj (datasheet DS-000577, no leído completo).
- **BQ25155:**
  - dirección I²C y tiempos del botón;
  - registro de ship mode y cómo se prende y apaga la salida LS;
  - paso de bolas del encapsulado.
- **RM2:** la zona libre de la antena (§2.4 de su datasheet, que está en una figura).
- **Corriente pico real** del WiFi más el motor, contra la protección de 1,2 o 1,6 A.
- **Stock en LCSC** al momento del pedido.

## 12. Cómo es cada componente

Una foto real por pieza. Las de LCSC muestran el componente sobre una grilla de 1 mm, con la regla en centímetros: así se ve su tamaño real. Donde dice «ej.», la foto es de un modelo concreto que cumple con lo pedido en §2, no de una elección cerrada. Las fotos están en `img/placa_v2/`.

La misma lista, con las fotos dentro del esquemático por bloques y casillas para revisar cada componente y cada conexión, está en una página interactiva: https://claude.ai/artifact/VANDJGzoUemvEEJ6UF3P8N. Es privada: para que la abra otra persona hay que compartirla desde su menú Share.

| Componente | Foto | Fuente |
|---|---|---|
| **U3** · RP2350B (QFN-80, 10 × 10 mm) | <img src="img/placa_v2/rp2350b.jpg" width="120" alt="RP2350B"> | [LCSC C42415655](https://www.lcsc.com/product-detail/C42415655.html) |
| **U6** · RM2 (14,5 × 16,5 mm, antena impresa) | <img src="img/placa_v2/rm2.jpg" width="120" alt="RM2"> | Raspberry Pi, datasheet del RM2 (CC BY-ND 4.0) |
| **U7** · ICM-45686 (LGA-14, 3 × 2,5 mm) | <img src="img/placa_v2/icm45686.jpg" width="120" alt="ICM-45686"> | [LCSC C22459454](https://www.lcsc.com/product-detail/C22459454.html) |
| **U1** · BQ25155 (DSBGA-20, 2,0 × 1,6 mm) | <img src="img/placa_v2/bq25155.jpg" width="120" alt="BQ25155"> | [LCSC C2861172](https://www.lcsc.com/product-detail/C2861172.html) |
| **U2** · TPS63802 (VSON-10, 2 × 3 mm) | <img src="img/placa_v2/tps63802.jpg" width="120" alt="TPS63802"> | [LCSC C2845237](https://www.lcsc.com/product-detail/C2845237.html) |
| **L1** · 0,47 µH en 2016 (ej.: Chilisin BDCD00201610R47MS1) | <img src="img/placa_v2/bobina-047uh.jpg" width="120" alt="Bobina de 0,47 µH"> | [LCSC C2838393](https://www.lcsc.com/product-detail/C2838393.html) |
| **L2** · Abracon AOTA-B201610S3R3-101-T (3,3 µH) | <img src="img/placa_v2/bobina-aota-3u3.jpg" width="120" alt="Bobina AOTA"> | [LCSC C42411119](https://www.lcsc.com/product-detail/C42411119.html) |
| **Y1** · ABM8-272-T3 (12 MHz, 3,2 × 2,5 mm) | <img src="img/placa_v2/cristal-abm8.jpg" width="120" alt="Cristal ABM8"> | [LCSC C20625731](https://www.lcsc.com/product-detail/C20625731.html) |
| **U4** · W25Q128JVPIQ (WSON-8, 6 × 5 mm) | <img src="img/placa_v2/flash-w25q128.jpg" width="120" alt="Flash W25Q128"> | [LCSC C190862](https://www.lcsc.com/product-detail/C190862.html) |
| **U5** · APS6404L-3SQR-ZR (opcional, USON-8) | <img src="img/placa_v2/psram-aps6404.jpg" width="120" alt="PSRAM APS6404L"> | [LCSC C3040877](https://www.lcsc.com/product-detail/C3040877.html) |
| **U8** · ESD (ej.: USBLC6-2SC6, SOT-23-6) | <img src="img/placa_v2/esd-usblc6.jpg" width="120" alt="USBLC6-2SC6"> | [LCSC C7519](https://www.lcsc.com/product-detail/C7519.html) |
| **Q1** · MOSFET N (ej.: AO3400A, SOT-23) | <img src="img/placa_v2/mosfet-ao3400a.jpg" width="120" alt="AO3400A"> | [LCSC C20917](https://www.lcsc.com/product-detail/C20917.html) |
| **D1** · Schottky (ej.: RB521S30T1G, SOD-523) | <img src="img/placa_v2/schottky-rb521s.jpg" width="120" alt="RB521S30"> | [LCSC C145179](https://www.lcsc.com/product-detail/C145179.html) |
| **J2** · JST SM02B-SRSS-TB (batería) | <img src="img/placa_v2/jst-sh-2p.jpg" width="120" alt="JST-SH 2 pines"> | [LCSC C160402](https://www.lcsc.com/product-detail/C160402.html) |
| **J3** · JST SM08B-SRSS-TB (arnés, si es cable) | <img src="img/placa_v2/jst-sh-8p.jpg" width="120" alt="JST-SH 8 pines"> | [LCSC C160407](https://www.lcsc.com/product-detail/C160407.html) |
| **J1**, opción magnética (ej.: Xinyangze YZ103915020T-04025-02) | <img src="img/placa_v2/pogo-magnetico-4p.jpg" width="120" alt="Conector magnético de 4 pines"> | [LCSC C6276862](https://www.lcsc.com/product-detail/C6276862.html) |
| **J1**, opción USB-C (ej.: 16 pines) | <img src="img/placa_v2/usb-c-16p.jpg" width="120" alt="USB-C de 16 pines"> | [LCSC C2765186](https://www.lcsc.com/product-detail/C2765186.html) |
| **SW1** · pulsador lateral, sólo cintura (ej.: ALPS SKSLLAE010) | <img src="img/placa_v2/pulsador-lateral.jpg" width="120" alt="Pulsador lateral"> | [LCSC C139802](https://www.lcsc.com/product-detail/C139802.html) |
| **Resistencias 0402** (R3 a R23) | <img src="img/placa_v2/resistencia-0402.jpg" width="120" alt="Resistencia 0402"> | [LCSC C25744](https://www.lcsc.com/product-detail/C25744.html) |
| **Capacitores 0402** (desacople, cristal, FSR) | <img src="img/placa_v2/capacitor-0402.jpg" width="120" alt="Capacitor 0402"> | [LCSC C1525](https://www.lcsc.com/product-detail/C1525.html) |
| **Capacitores 0603** (potencia y motor) | <img src="img/placa_v2/capacitor-0603.jpg" width="120" alt="Capacitor 0603"> | [LCSC C19702](https://www.lcsc.com/product-detail/C19702.html) |
| **M1** · motor ERM (referencia: KOTL, cilíndrico; el de moneda es igual de válido) | <img src="img/placa_v2/motor-erm.jpg" width="120" alt="Motor vibrador ERM"> | [LCSC C2894731](https://www.lcsc.com/product-detail/C2894731.html) |
| **FSR1–FSR4** · Interlink FSR 402 (13 mm) | <img src="img/placa_v2/fsr402.jpg" width="120" alt="FSR 402"> | [SparkFun](https://www.sparkfun.com/force-sensitive-resistor-0-5.html) |
| **TP1** · cable Tag-Connect TC2030-NL (la placa lleva sólo los pads) | <img src="img/placa_v2/tag-connect.jpg" width="120" alt="Cable Tag-Connect"> | [Tag-Connect](https://www.tag-connect.com/product/tc2030-idc-nl) |
| **BT1** · celda LiPo (foto de referencia) | <img src="img/placa_v2/lipo.jpg" width="120" alt="Celda LiPo"> | [Kristoferb, Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Lipolybattery.jpg) (CC BY-SA 3.0) |

## Referencias

- **Raspberry Pi:**
  - datasheet del RM2 (RP-008943);
  - *Hardware design with RP2350* (RP-008280) y los diseños mínimos en KiCad;
  - datasheet del Pico 2 W (RP-008304-DS-2);
  - `pimoroni_pico_plus2_w_rp2350.h` en el pico-sdk.
- **TI:** BQ25155 (SLUSDO1B) y TPS63802 (SLVSEU9D).
- **TDK:** ICM-45686 (DS-000577 y el product brief PB-000109).
- **JLCPCB:** ayuda sobre el IVA en entregas dentro de China, la compra global, la consignación desde China y el barniz.
- **LCSC:** pedidos combinados con JLCPCB.
- **Documentos y decisiones del repo:**
  - `esquema_alimentacion.md`;
  - ADR-014, ADR-021, ADR-026, ADR-030, ADR-033, ADR-034, ADR-035, ADR-041, ADR-043 rev, ADR-052 y ADR-058;
  - CP-01, CP-09, CP-25 y CP-39.
