# Vista 1 — Sistema (general)

> **Nivel de abstracción:** alto. La "foto" del sistema: qué nodos hay, cómo se conectan y cómo fluyen los datos de punta a punta. No entra en internals de firmware (Vista 2) ni en fórmulas de features (Vista 3).
>
> **Estado:** consolidada — el detalle migró aquí desde el maestro (§3–§7, §13). El maestro conserva un overview + puntero a esta vista.

## 1. Nodos y hardware

| Nodo | Cómputo | Sensores | Actuador | Rol |
|---|---|---|---|---|
| **Plantilla izquierda** | Raspberry Pi Pico 2 W (RP2350, Cortex-M33 @150 MHz, 520 KB SRAM, WiFi+BLE CYW43439) | MPU-6050 (IMU 6-DOF, I²C) + **2× FSR** (ADC0-1; punta+talón) | Motor vibrador (PWM) | Sensado del pie izq + feedback |
| **Plantilla derecha** | Ídem | Ídem | Motor vibrador (PWM) | Sensado del pie der + feedback |
| **Unidad de cintura** | Raspberry Pi Pico 2 W | MPU-6050 | — | **Hub**: AP WiFi, maestro de sync, fusión bilateral, detección, uplink BLE |

**Muestreo:** 100 Hz. **Canales por pie:** **11 hoy** — `lin_accel` XYZ (sin gravedad), giro XYZ y **orientación** pitch/roll/yaw, más **2× FSR** (ADR-042); el formato de paquete reserva **4 slots** de FSR — el máximo de diseño (ADR-041). La cintura suma su IMU como referencia de tronco/pelvis (~L4-L5): **9 canales** post-AHRS —los mismos de las plantillas, sin FSR—, que habilitan las features del bloque I y **se graban en las capturas** (ADR-048).

**Pinout de referencia (plantilla).** Hoy hay **2 FSR conectados**: **ADC0/GP26 (punta)** y **ADC1/GP27 (talón)** — eje antero-posterior. El 3º y el 4º FSR (**medial/lateral**, para COP_ML) llegan en la **próxima revisión del PCB**: el 3º va a **ADC2/GP28** y el 4º **exige un mux analógico**, porque GP29 mide VSYS y quedan sólo 3 ADC libres (**ADR-041**; CP-01). Hasta entonces, las features de fuerza medio-lateral (bloque E + #18) quedan **definidas pero desactivadas** en el set activo.

| GPIO | Pin | Modo | Conectado a |
|---|---|---|---|
| GP20 | 26 | I²C0 SDA | IMU MPU-6050 |
| GP21 | 27 | I²C0 SCL | IMU MPU-6050 |
| GP26 | 31 | ADC0 | FSR 1 — **punta** (divisor) |
| GP27 | 32 | ADC1 | FSR 2 — **talón** (divisor) |
| GP28 | 34 | ADC2 | FSR 3 — medial/lateral (divisor) *(próxima rev del PCB; el 4º, por mux — ADR-041)* |
| GP18 | 24 | PWM | Base NPN → motor vibrador (con diodo flyback) |

**Radio (coexistencia).** El CYW43439 es un único chip WiFi+BLE con **una antena** en 2.4 GHz. La cintura sostiene **WiFi-AP (a las plantillas) + BLE (al host)** en simultáneo por **coexistencia** (time-division del radio). Es un requisito permanente de la máxima, asumido desde la mínima (ver Riesgos, maestro §15).

## 2. Vista general (cuatro planos)

1. **Plano de sensado y borde** (los 3 micros): adquisición a 100 Hz, sincronización, detección de eventos, cálculo de features (captura operativa / edge), inferencia local (clases L/E) y feedback vibrotáctil.
2. **Plano de transporte:** WiFi (plantillas↔cintura) y BLE (cintura↔host), cada uno con un **canal rápido-tolerante** (stream) + un **canal confiable** (control/modelos).
3. **Plano de host y cómputo:** laptop (mínima) o celular + worker en la nube (máxima). Ingesta, entrenamiento/reentrenamiento pesado, orquestación.
4. **Plano de persistencia:** Supabase (Postgres 17 con series particionadas + object storage + auth — ADR-044), **sistema de registro** de datos, features, scores y modelos.

```mermaid
flowchart LR
    subgraph BORDE["Plano de borde (3× Pico 2 W)"]
        PI["Plantilla IZQ\nIMU+2FSR+motor\n100 Hz"]
        PD["Plantilla DER\nIMU+2FSR+motor\n100 Hz"]
        CI["Unidad CINTURA\nIMU · Hub\nAP · Sync · Detector"]
    end
    subgraph HOST["Plano host + cómputo"]
        LT["Laptop (mínima)\no Celular (máxima)\nIngesta + buffer"]
        WK["Worker de reentrenamiento\nLaptop (mín) / Nube (máx)"]
    end
    subgraph CLOUD["Persistencia — Supabase"]
        DB[("PostgreSQL 17 · series particionadas\nmetadata · zancadas · features · scores")]
        OBJ[("Object Storage\ncrudo Parquet · modelos · firmware")]
        AUTH["Auth + RLS por paciente"]
    end

    PI -- "WiFi UDP stream + TCP control" --> CI
    PD -- "WiFi UDP stream + TCP control" --> CI
    CI -- "feedback (WiFi)" --> PI
    CI -- "feedback (WiFi)" --> PD
    CI -- "BLE: GATT notif (stream) + writes ACK (control)" --> LT
    LT -- "HTTPS" --> DB
    LT -- "HTTPS" --> OBJ
    WK -- "pull datos" --> DB
    WK -- "push modelo" --> OBJ
    WK -- "registrar versión" --> DB
    WK -- "modelo nuevo → host → micro (OTA)" --> LT
    LT -- "OTA pesos/firmware" --> CI
```

## 3. Topología de red

### 3.1 Plantillas ↔ cintura — WiFi, cintura como Access Point
La cintura crea su propia red WiFi (SSID propio) y actúa como **Access Point (AP)**; las dos plantillas se conectan como **estaciones (STA)**. Este enlace es **permanente**: no cambia entre mínima y máxima. La cintura es, por diseño, el punto de convergencia de ambos pies → el lugar natural de la fusión bilateral (Vista 3 / maestro §7). **Justificación:** una estrella de un solo salto minimiza complejidad, no depende de infraestructura externa (funciona en cualquier lado) y coloca la fusión donde los datos ya coinciden. [ADR-001]

### 3.2 Cintura ↔ host — BLE desde la mínima
La cintura expone un **servidor GATT BLE**; el host (laptop en mínima, celular en máxima) es el **central**. Se adopta BLE **desde la mínima** porque: el firmware BLE de la cintura es **idéntico** mande a laptop o celular (periférico agnóstico al central → se reutiliza al 100 % en la máxima); se enfrenta **temprano** el riesgo central de la máxima (coexistencia WiFi-AP + BLE); y el caudal está **por debajo** de lo que BLE soporta: el pico son las capturas, ~11,7 KB/s con el crudo de las dos plantillas y de la cintura (ADR-048); en edge viajan sólo zancadas, features y scores (~0,5 KB/s, ADR-049) y los snippets ante anomalía; el margen real, con el WiFi compartiendo la radio, se valida en banco. **Restricción de diseño:** dimensionar a las restricciones del celular desde el inicio (MTU BLE ~185 B en iOS, límites de connection-interval). **Beneficio colateral:** el uplink no ocupa el WiFi del host → la laptop conserva internet para empujar a Supabase. [ADR-002]

### 3.3 Modelo de conectividad (tipo auriculares BLE)
Los micros funcionan como **auriculares Bluetooth**: **nunca se conectan a una red WiFi de internet**. El único WiFi es el enlace **privado** plantillas↔cintura (cintura = AP, sin salida a internet). La cintura habla con su **host** (compu/celu) sólo por **BLE**, y es el **host** quien tiene internet y empuja a Supabase; el **OTA** de pesos/firmware también va **por BLE** desde el host. No hay provisioning de redes de infraestructura. El emparejado plantilla↔cintura es **fijo/de fábrica**. **Pairing cintura↔host (ADR-028):** auto-advertise sin bond (primer uso) + **gesto sin botón** (sacudir la cintura ~5 s con las plantillas quietas) para re-emparejar; **passkey fijo impreso** (v1); **bond list multi-host** (reconecta el host que inicia, uno a la vez). Clear-all/pantalla → máxima; UX en la app (CP-15).

## 4. Transporte y protocolos

Principio: **dos canales por enlace**, uno optimizado para latencia y otro para integridad. [ADR-003]

| Enlace | Canal rápido-tolerante (stream 100 Hz) | Canal confiable (control, modelos, config) |
|---|---|---|
| **Plantillas ↔ cintura (WiFi)** | **UDP** con nº de secuencia + timestamp por muestra | **TCP** |
| **Cintura ↔ host (BLE)** | **Notificaciones GATT** (sin ACK) | **Writes con respuesta / Indicaciones** (con ACK) |

**Justificación.** A 100 Hz, perder una muestra ocasional es irrelevante (la próxima llega en 10 ms), mientras que la retransmisión de TCP mete *head-of-line blocking* — picos de latencia en el peor momento del stream. UDP con seq+timestamp detecta y tolera huecos sin frenar el flujo. TCP para control porque pesos/firmware exigen **todos los bytes en orden**. Sobre BLE el mismo principio: **notificaciones** (≈UDP) + **writes con ACK/indicaciones** (≈TCP).

**Formato de paquete de muestra (stream):** `[device_id | seq (uint32) | t_device (uint64, µs) | ax ay az (int16, lin_accel) | gx gy gz (int16) | pitch roll yaw (int16) | fsr1 fsr2 fsr3 fsr4 (uint16)]`. Los FSR van en **cuentas del ADC**, sin curva de fuerza (ADR-058). **Escalas (ADR-065):** aceleración en 1 mg, giro en 0,1 °/s y ángulos en 0,01°; cada FSR es la **suma** de las 10 lecturas de la decimación (÷10 = cuentas). Little-endian y sin relleno; el detalle está en `src/firmware/shared/muestra/muestra.h`. En las capturas **la cintura también emite muestras** con este mismo formato —los FSR en cero— para grabar el crudo del tronco (ADR-048).

**Qué viaja (ADR-042).** El IMU va **post-AHRS**: aceleración lineal **sin gravedad**, giro calibrado y **orientación**. La orientación tiene que viajar porque, una vez removida la gravedad, **no se puede reconstruir** desde el dato guardado (integrar el giro solo deriva sin la referencia de vertical) — y el bloque F (#26-29) y SPEC-03 la necesitan para el cálculo off-device de la fase exploratoria. Cuesta 6 B/muestra.

**`t_device` es `uint64` (CP-27).** En `uint32` de µs el contador da la vuelta a los **71,6 min**, y ADR-035 deja el equipo despierto ~10 h de corrido (~8 vueltas): eso desordena el emparejado entre pies y rompe la regresión de drift de ADR-004. Con 8 B el problema desaparece por 584.000 años, a costa de 4 B/muestra. El `seq` en `uint32` está bien: a 100 Hz tarda **497 días**.

**Costo total:** 29 → **39 B/muestra** (+6 de orientación, +4 del `uint64`) ≈ **7,8 KB/s** entre las dos plantillas (contra ~5,8 antes). Mismo orden que los slots de FSR de ADR-041; BLE lo absorbe. **Cuatro slots fijos de FSR** — el máximo de diseño (**ADR-041**) — con los no poblados en cero; hoy sólo `fsr1` (punta) y `fsr2` (talón) llevan dato. El **set activo del catálogo** (ADR-021) declara cuáles son válidos, así que **el protocolo no cambia al sumar hardware**. Cuesta 4 bytes por muestra (400 B/s por pie, sobre los ~7,8 KB/s de las dos plantillas) y evita versionar el protocolo con plantillas ya selladas. El `seq` y `t_device` son la base de la sincronización (§5) y de la detección de pérdidas.

**Mensajes por zancada (ADR-046).** Además del stream, las plantillas mandan sus **eventos** (IC/MS/TO) y sus **vectores de features por pie** con el **`stride_seq`** de la zancada a la que pertenecen; la cintura manda el **vector bilateral** y los **scores** con el **`cycle_seq`** del ciclo. Esos números, asignados en el borde desde `arm()`, son la identidad con la que se guardan en la base: el host escribe con *upsert*, así que reenviar un lote después de un corte no duplica nada.

**Contratos de interfaz (ADR-050 a 056, resuelven CP-34).** Cada conversación entre programas tiene su formulario fijo, escrito en un solo lugar:

| Contrato | Qué fija | Dónde vive | ADR |
|---|---|---|---|
| Muestra | 39 B fijos (arriba), con las escalas de ADR-065 | `shared/muestra/` (C) y `contratos/muestra.py` | ADR-042, ADR-065 |
| Mensajes | Eventos, vectores, scores, snippets, comandos, estado, beacon, hora, OTA; reglas de evolución | `shared/mensajes/mensajes.proto` → C (nanopb) y Python | ADR-050 |
| Enlace BLE | Servicio propio: `stream`, `zancadas`, `estado`, `control`, `ota` + batería e información del dispositivo; muestras de a 4 por notificación; cabecera de fragmentación de 3 B | `waist/cintura.gatt` (BTstack) + UUID para el host (`contratos/ble_uuids.py`, generado) | ADR-051, ADR-065 |
| OTA | Aviso → pedazos → acuses con retoma → SHA-256 → conmutación; firmware sobre el A/B del bootrom | `shared/` + host | ADR-052 |
| Artefactos | Sobre: cabecera fija + contenido por tipo + huella SHA-256 | escritor en el worker, lector en la cintura | ADR-053 |
| Catálogo | `features.toml` + tabla de C generada; set activo como lista de ids | `shared/catalogo/` | ADR-054 |
| Crudo | Parquet por sesión, equipo y tramo de minutos | `contratos/crudo.py` (Python): el host escribe, el worker lee | ADR-055 |
| Hora | `t_device` (cuenta de la cintura) → UTC con una recta por sesión | `contratos/hora.py` (Python) + `sessions` | ADR-056 |

**Qué canal lleva cada mensaje (ADR-050).** Los mensajes por zancada de las plantillas van por el canal confiable: son la identidad de la zancada y no se pueden perder.

| Mensaje | Plantillas ↔ cintura (WiFi) | Cintura ↔ host (BLE) |
|---|---|---|
| Muestra (39 B fijos) | UDP | `stream` |
| Eventos y vectores por pie | TCP | `zancadas` |
| Vector bilateral y scores | — (los calcula la cintura) | `zancadas` |
| Snippet de crudo ante anomalía (edge) | TCP | `zancadas` |
| Estado (batería, temperatura, uptime, pérdidas) | TCP | `estado` |
| Comandos de SPEC-11 y sus respuestas | TCP | `control` |
| Beacon de sincronización | UDP (broadcast) | — |
| Registro de la sincronización: beacons recibidos y correcciones aplicadas (ADR-061) | TCP | `estado` |
| Intercambio de hora (ADR-056) | — | `control` |
| OTA (ADR-052) | TCP | `ota` |

## 5. Sincronización (alto nivel)

La sincronización es crítica: la **simetría inter-miembro** exige relacionar ambos pies sobre una **misma línea de tiempo a nivel de muestra**. Muchas features se calculan sobre **ventanas de la señal bilateral** o requieren **simultaneidad** (double support; velocidad/cruces por cero del COP-ML; LDLJ; entropías; PSD). El emparejado por evento por sí solo **no** alcanza. [ADR-004]

- **Backbone de reloj — único mecanismo de sincronización:** timestamp + nº de secuencia por muestra (alinea por instante de generación, no de llegada) + **beacon** periódico que la cintura emite **por WiFi** a las plantillas (estilo *Reference Broadcast*) + **corrección de drift** por regresión lineal (offset + skew). Va en la **capa de aplicación**, así que el mecanismo es portable a otro transporte, pero **el enlace que hay que sincronizar a nivel de muestra es plantillas↔cintura, que es WiFi y no cambia entre mínima y máxima**. La precisión alcanzable no está fijada como requisito: el presupuesto de error es **CP-28**, **diferida a la máxima** (2026-10-17) —en la mínima se asume que no afecta las features—. Es lo que ordena las muestras de ambos pies (ventanas, simultaneidad) y lo que **corrige el drift** de cristal.
- **Emparejado de zancadas — usa el reloj ya sincronizado, no es sync:** el **contacto inicial (IC)** (umbral FSR + pico IMU) se detecta igual para las features espacio-temporales; sobre el **timeline común** del backbone, los tiempos de IC de cada pie **asocian la zancada izquierda con la derecha** para la simetría **por zancada** (Symmetry Index). O sea: **con los relojes sincronizados (beacon) se emparejan las zancadas** — el IC no sincroniza nada.

**Que quede claro (ADR-004):** el IC **no** sincroniza relojes ni es una "red de seguridad" ante el drift — de eso se encarga el **backbone** (corrección de drift). El IC es sólo el **marcador biomecánico de zancada**, y el emparejado izq↔der es una **consecuencia de tener el reloj sincronizado**. Un IC anómalo es **señal de anomalía** (se mide como feature); usarlo como marca temporal de zancada no entra en conflicto con medir su morfología.

**Hora real (UTC) — no es sincronización (ADR-056).** El backbone deja un solo reloj dentro del equipo: todo `t_device` que llega al host está en la cuenta de la cintura. Pero esa cuenta no sabe la fecha. La traducción a UTC la hace el **host**, con una recta (desfase + deriva) que ajusta intercambiando la hora con la cintura cada ~10 s; la recta final queda en `sessions`, y el crudo y los eventos conservan `t_device` para poder rehacerla.

**Registro de la sincronización (ADR-061).** Cada plantilla reporta cuándo recibió cada beacon (en su propia cuenta) y las correcciones que aplica, y el host lo guarda con el crudo. Así la sincronización se puede medir y rehacer después, aunque CP-28 esté diferida. Las tres placas apagan el ahorro de energía del WiFi, que viene prendido por defecto en el driver del CYW43 y demoraría los beacons.

> El **detalle de implementación** de la sincronización (beacon en firmware, regresión de drift, formato del mensaje de referencia) vive en la **Vista 2** (firmware).

## 6. Dónde corre cada operación

| Operación | Captura (dataset/eval) | Edge (uso real) |
|---|---|---|
| Muestreo 100 Hz | Plantillas | Plantillas |
| Detección de eventos (IC/TO/MS) y numeración de zancadas | Plantilla (per-pie) | Plantilla (per-pie) |
| Cálculo de features por-pie | Exploratoria: **off-device (Python)** · Operativa: **plantillas (on-device)** | **Plantillas (on-device)** |
| Fusión bilateral (simetría, double support) | **Cintura** | **Cintura** |
| Inferencia en tiempo real (feedback) | Opcional, en host, sólo para evaluar | **Cintura (hub)** o **host** — clases L/E/H; nunca en el worker |
| Inferencia batch/offline (análisis, re-scoring) | Worker | Worker — clase W |
| Adaptación online (clase L) | Según `adaptation_enabled` de la sesión; estado en RAM, se versiona en el check-in [ADR-043 rev] | Ídem |
| Reentrenamiento | L: cintura · E/H/W: worker (laptop) | L: cintura · E/H/W: worker (nube) |
| Almacenamiento de crudo | Continuo → host → object storage | Snippet por anomalía → host → storage |
| Almacenamiento zancadas/eventos/features/scores | Zancadas y eventos del micro → DB en toda captura; operativa: además features del micro (junto al crudo) | Continuo → host → DB |
| Feedback vibrotáctil | (opcional) | Cintura decide → motor de la plantilla |

En una línea: **tiempo real y feedback = cintura (o host si el modelo no entra); entrenamiento pesado y análisis offline = worker; el host es puente + almacenamiento** (y, en clase H, motor de inferencia RT). [ADR-013, ADR-011 rev]

## 7. Evolución mínima → máxima

| Componente | Mínima | Máxima | ¿Cambia? |
|---|---|---|---|
| Plantillas ↔ cintura | WiFi (AP), UDP+TCP | Ídem | **No** |
| Sincronización | Backbone de reloj (capa app, beacon por WiFi); el emparejado por IC usa ese reloj | Ídem | **No** |
| Cintura ↔ host | **BLE** (GATT) | **BLE** (GATT) | **No** (sólo cambia el central) |
| Host | Laptop (ingesta + worker) | Celular (ingesta + puente) | Sí (app) |
| Worker de reentrenamiento | Laptop | **Nube** | Sí (ubicación) |
| Base de datos | Supabase | Supabase | **No** |
| Retención | Tiered (dataset) | Tiered (crudo por anomalía) | Evoluciona la fase |
| OTA | Pesos + firmware A/B | Ídem | **No** |

Los únicos puntos de variación (app del host y ubicación del worker) están **aislados detrás de interfaces** (transporte y despliegue), por lo que la migración no toca el borde ni la persistencia.

**El switch mínima↔máxima no existe en el micro (CP-16 / ADR-034).** El micro es **agnóstico al tipo de central**: no detecta si habla con una computadora o un celular, y su firmware es idéntico en ambos horizontes. **El flujo lo determina el host** (laptop → worker local; celular → worker en la nube). El **modo** de operación (captura exploratoria / operativa / edge) es un **comando explícito** por el canal de control (UI, ADR-033), nunca una inferencia sobre el tipo de host. El host **declara su tipo** (`sessions.host_type`) al abrir la sesión, sólo para **trazabilidad del dataset**.

## ADRs relevantes
ADR-001 (topología WiFi/AP), ADR-002 (uplink BLE), ADR-003 (transporte), ADR-004 (sincronización), ADR-013 (ubicación de inferencia), ADR-011 rev (ruteo micro→host), **ADR-042** (crudo post-AHRS y formato de paquete), **ADR-043 rev** (ciclo de vida de la sesión), **ADR-046** (identidad de las series: `stride_seq` y `cycle_seq` en los mensajes), **ADR-048** (crudo de la cintura en las capturas), **ADR-049** (cortes y reinicios), **ADR-050 a 056** (contratos de interfaz: mensajes, enlace BLE, OTA, artefactos, catálogo, crudo y hora).

## Stack (resumen; detalle en `../stack_tecnologico.md`)
WiFi (lwIP), BLE (BTstack, tabla GATT en un `.gatt`), sincronización de capa de aplicación (código propio), mensajes con Protocol Buffers (nanopb en el micro, protobuf en Python).

**Diagrama de esta vista:** `../diagrama_arquitectura.mermaid` (topología + flujos); reproducido en §2.

## Pendiente de definir / investigar
- **CP-01:** confirmar el 3er FSR en ADC2/GP28 contra el PCB.
- **CP-28:** presupuesto de error de sincronización — **diferida a la máxima**; en la mínima se asume que no afecta las features (explicación en el apéndice de ADR-004).
- Provisioning de credenciales WiFi (sólo si se adopta red de infraestructura; hoy no requerido).
- Compresión de datos en transmisión (sólo si es necesario).
