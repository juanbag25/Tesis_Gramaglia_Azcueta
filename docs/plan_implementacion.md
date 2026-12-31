# Plan de implementación

> **Qué es.** El orden de trabajo para pasar del diseño cerrado (ADR-000 a 066, SPEC-01 a 11) al sistema andando, empezando por la mínima. Sirve para saber qué se hace primero, qué se puede hacer en paralelo y cuándo está "listo" cada paso, y para ordenar el trabajo por componente.
>
> **Qué no es.** No es un cronograma: no tiene fechas ni plazos (`memoria/changelog.md`, 2026-11-08). Tampoco cambia el diseño: ordena lo que ya está decidido. Si al implementar algo hace falta cambiar una decisión, se abre una cuestión (CP), se resuelve con un ADR y el OK de Juan, y recién después se ajusta este plan.
>
> **Fuentes únicas.** El detalle de cada componente está en su vista; las decisiones, en la bitácora; lo abierto, en `docs/cuestiones_pendientes.md`. Acá sólo hay orden, dependencias y criterios de "listo".

## 1. Criterios del orden

1. **Mínima primero, sin nada descartable.** Se construye la mínima tal como la define el diseño, y todo escala a la máxima sin reescritura: el firmware no sabe con qué host habla (ADR-034); un modelo pasa de `hub` a `host` cambiando `inference_target` (ADR-011 rev, ADR-013); el worker usa `service_role` en la laptop igual que en la nube (ADR-009, ADR-032); el enlace BLE se dimensiona desde el principio a los límites del celular, con un MTU de ~185 B (ADR-051). No se toman atajos que después haya que tirar, como mandar las plantillas por USB a la laptop.
2. **Primero, los cimientos para iterar rápido:** lo que hace barato escribir código nuevo, probarlo sin hardware y ver el resultado.
3. **Las pruebas técnicas, donde destraban:** aisladas, en paralelo y antes del código que depende de ellas. Ninguna frena lo que no depende de ella.
4. **El camino crítico es llegar a los datos y al primer modelo:** la captura exploratoria —crudo de los tres equipos más los eventos y las zancadas numeradas por la plantilla, con las features calculadas off-device (ADR-005 rev c, ADR-015, ADR-046, ADR-048)— y la evaluación de Mahalanobis, el primer escalón de la Vista 3 §7.1. Lo demás avanza en paralelo, sin salir del plan.
5. **Con los PCB que ya están hechos.** El desarrollo y las pruebas se hacen con los PCB actuales (el "prototipo de banco" de los ADR): Pico 2 W, MPU-6050 y 2 FSR por plantilla (Vista 1 §1, `esquema_alimentacion.md`). Son temporales, para hacer pruebas: alcanza con que anden y capten datos, y no se dedica tiempo a revisar ni mejorar su alimentación, salvo lo que es de seguridad (etapa 0). La placa v2 (ADR-066) la trae resuelta, llega más adelante y ninguna etapa la espera. Las capturas con personas se harán probablemente con ella, sin descartar los actuales (etapa 0). Lo que hay que hacer cuando esté va aparte, al final de la §4.

## 2. Carriles y reparto

| Carril | Qué | Carpeta |
|---|---|---|
| **F** — firmware | plantillas, cintura y código compartido en C | `src/firmware/` |
| **B** — banco | pruebas técnicas y hardware | — |
| **P** — host | ingesta, UI de control y pipeline de la sesión | `src/host/` |
| **D** — base | migraciones, tests pgTAP y CI de la base | `src/db/` |
| **W** — worker | features off-device, modelos y evaluación | `src/worker/` |
| **X** — no es código | comité, protocolo, decisiones de hardware | — |

**Reparto:** Juan escribe todo el código, de todos los carriles. Con una sola persona en el código, lo que el mapa muestra en paralelo se intercala, con prioridad para el camino crítico (§1, criterio 4). La cadena sin hardware (etapa 2) sigue sirviendo para iterar sin depender del banco. Cada contrato tiene una punta en el firmware y otra en Python, y CI verifica que las dos coincidan.

**Reglas para no pisarse** (se suman a las de `CLAUDE.md` §2):
- **Los contratos de `src/firmware/shared/`** —la muestra, `mensajes.proto`, `features.toml`, el `.gatt` y el sobre de los artefactos— tienen una punta en C y otra en Python. Los cambia una sola sesión de trabajo a la vez, y los tests de CI (ida y vuelta, tabla generada, golden vectors) detectan si una punta quedó atrás.
- **El código generado no se edita:** lo regenera CI, que falla si no coincide (ADR-050, ADR-054).
- **Cada feature se implementa dos veces,** en C (carril F) y en Python (carril W), y se reconcilian con golden vectors (ADR-021). Primero se escribe la de Python, que fija los vectores: la exploración es *Python-first* (ADR-021, ADR-005 rev c).
- **Migraciones:** las reglas de ADR-045 y de `CLAUDE.md` §4.

## 3. Mapa

| Etapa | Carriles | Listo cuando |
|---|---|---|
| **0** · Arranque | X | el trámite del comité está iniciado, hay borrador de protocolo, las celdas, si se usan, se cargan con corriente limitada y las herramientas están en las dos computadoras |
| **1** · Cimientos ✅ | F, P, W | CI en verde con los contratos v1 y el arnés C↔Python |
| **2** · Cadena sin hardware ✅ | P, D, W | una sesión sintética llega a la base local y al Parquet, se grafica y reenviarla no duplica nada |
| **3** · Banco | B, F | cada prueba dejó su resultado en la CP o el ADR que informa |
| **4** · Captura de punta a punta en banco | F, P, W | una sesión de banco queda completa en la base y en Parquet, y un corte la cierra con su motivo |
| Compuertas G1–G3 | X, D | base remota creada por migraciones, protocolo definido, comité aprobado |
| **5** · Piloto y capturas exploratorias | todos | dataset exploratorio en la base remota, con los valores del piloto anotados |
| **6** · Features off-device y primer detector | W (F en paralelo) | informe de Mahalanobis, CP-37 decidida y `feature_set_version` congelado |
| **7** · Captura operativa | F, P, W | paridad en verde en CI y sobre una sesión operativa real |
| **8** · El borde | F, P, W | una sesión edge con un voluntario sano anda de punta a punta y la prueba de OTA de ADR-052 está aprobada |
| **9** · Escalera de modelos | W, F | cada modelo cumple el criterio de la Vista 3 §7.1 |

```mermaid
flowchart LR
    E0["0 · Arranque<br/>comité, protocolo, banco seguro"]
    E1["1 · Cimientos<br/>build, contratos, arnés, CI"]
    E2["2 · Cadena sin hardware<br/>simulador, host, base local"]
    E3["3 · Banco<br/>pruebas B1 a B7"]
    E4["4 · Captura de punta a punta<br/>en banco"]
    G["Compuertas G1 a G3<br/>base remota, protocolo, comité"]
    E5["5 · Piloto y<br/>capturas exploratorias"]
    E6["6 · Features off-device<br/>y primer detector"]
    E7["7 · Captura operativa<br/>features del micro y paridad"]
    E8["8 · El borde<br/>v1 por OTA, edge, feedback"]
    E9["9 · Escalera de modelos"]
    E1 --> E2 --> E4
    E1 --> E3 --> E4
    E4 --> G
    E0 --> G
    G --> E5 --> E6 --> E7 --> E8 --> E9
    E4 -. "carril F en paralelo<br/>con las etapas 5 y 6" .-> E8
```

## 4. Etapas

### Etapa 0 — Arranque (no es código; empieza ya y corre en paralelo con todo)

- **Comité de ética (CP-18).** Iniciar el trámite ya: un comité tarda, y es la compuerta de toda captura con personas, incluidos los voluntarios sanos. El pedido lleva el borrador de protocolo (CP-33); la descripción del equipo —la placa v2 y también los PCB actuales, para no descartar ninguno—, con la seguridad de la celda, que va en la carcasa y no bajo el pie (`esquema_alimentacion.md` §7, ítem 7; CP-41); el consentimiento; la anonimización (`external_code`, PII mínima); la seguridad de los datos (RLS por paciente); el nivel de pairing (passkey fijo, ADR-028) y el borrado al reasignar la cintura. **Conviene preguntar en el mismo trámite** si las pruebas de desarrollo en las que los autores caminan con el equipo —datos que no entran al dataset— necesitan aprobación: de eso depende cuándo se puede afinar la detección de pasos con marcha real y hacer el piloto.
- **Protocolo de captura (CP-33).** Borrador: con quién, cuántos, qué tareas y qué anomalías inducidas; la calibración de ~200 zancadas por pie en tandas (ADR-060); la captura piloto (ADR-042); y la validación del patrón "riesgo" con voluntarios sanos antes de usar el feedback con pacientes (SPEC-09).
- **Hardware de las primeras capturas.** Las capturas con personas de la etapa 5 se harán probablemente con la **placa v2**, sin descartar los PCB actuales. Se define al llegar a esa etapa y no frena nada: con cualquiera de las dos, la exploratoria sirve para afinar la detección de pasos, elegir features y evaluar Mahalanobis, y los baselines que se despliegan salen de la captura operativa (ADR-057, ADR-060).
- **Seguridad de banco.** En la mesa, lo más simple es alimentar cada Pico por su USB, con la celda desconectada. Si se usa la celda, quedan dos reglas: cargarla con corriente limitada, porque el módulo actual entrega 2,4 A y la celda admite 0,2C estándar y 0,5C máximo (`esquema_alimentacion.md` §7, ítem 1); y desconectarla antes de enchufar el USB del Pico, porque con la celda en VSYS el USB la carga a través de D1 sin control (§5, paso 7) y con el módulo en VBUS se unen dos fuentes de 5 V (§6).
- **Herramientas en las dos computadoras:** Docker y la CLI de Supabase, el toolchain del Pico y Python.

**Listo:** el trámite del comité está iniciado, hay un borrador del protocolo, las celdas, si se usan, se cargan con corriente limitada y las herramientas están instaladas en las dos computadoras.

### Etapa 1 — Cimientos: build, contratos, arnés de pruebas y CI ✅

- **F — build del firmware.** Proyecto CMake del Pico SDK con `insole/`, `waist/` y `shared/`, con las versiones del SDK y del toolchain ancladas y verificadas al implementar (`stack_tecnologico.md`). Un comando para compilar y otro para grabar; logs por UART o USB. Grabar y depurar por SWD, con una sonda de depuración, evitaría el USB del Pico y, con él, abrir el switch cada vez; se prueba en el banco. **Capa de drivers por placa,** separada de la lógica: hoy, los PCB actuales (`boards/banco_pico2w/`); cuando llegue, la placa v2, que sólo difiere en esa capa (`placa_v2.md` §6). Es la misma separación que pide la regla de funciones puras (ADR-021, nota del 2026-11-08).
- **P y W — entornos de Python** con lockfile, uno por componente: el host no necesita TensorFlow. Una versión de Python que tenga `tomllib` (3.11 o más, ADR-054) y que soporte TF/LiteRT *(verificado el 2026-12-01: Python 3.13; ver `stack_tecnologico.md`)*.
- **Contratos v1, con lo que necesita la captura:**
  - **La muestra de 39 B** (Vista 1 §4) con la **escala de cada campo**, que quedó para la implementación (ADR-042, ADR-055); para los FSR, si va el promedio o la suma de las 10 lecturas (ADR-058). *Fijadas en ADR-065.* Empaquetador en C y lector en Python.
  - **`mensajes.proto`** con los mensajes de la captura: eventos y zancadas, estado, comandos de SPEC-11 y sus respuestas, beacon, registro de la sincronización e intercambio de hora, con los `max_size`/`max_count` de nanopb (ADR-050). Los vectores, scores, snippets y el OTA se agregan en su etapa, con las reglas de evolución de ADR-050.
  - **`features.toml`** con las 47 features y el set activo 2-FSR (ADR-023, ADR-040), y el script que genera la tabla de C (ADR-054).
  - **El `.gatt` de la cintura,** con los UUID publicados para el host y la cabecera de fragmentación (ADR-051).
- **Arnés C↔Python.** El C puro se compila también para la computadora, con su runner de tests; Python con pytest; golden vectors sintéticos, con la excepción en `.gitignore` para su carpeta que pide la Vista 2 (regla de paridad, ADR-021). Un **generador sintético de marcha**: muestras de los tres equipos con IC, TO y MS conocidos y anomalías configurables (asimetría, `no_crossover`, pausas). Sirve para los golden vectors, para el `seed.sql` y para probar el host.
- **CI (GitHub Actions):** compila los dos firmwares; corre los tests nativos de C y los de Python; la ida y vuelta de `mensajes.proto` entre C y Python (ADR-050, punto 8); y regenera el código generado y falla si difiere (ADR-054, punto 3).

**Listo:** CI en verde en `master`, y en CI: los dos firmwares compilan; una muestra empaquetada en C se lee igual en Python; un mensaje va y vuelve entre C y Python; la tabla de C coincide con el TOML; y una función pura de ejemplo pasa su golden vector en C y en Python.

### Etapa 2 — La cadena sin hardware ✅

- **D — base local.** `supabase init` con `--workdir src/db`; la migración base desde `schema.sql`, que corre por primera vez contra Postgres 17 con `pg_partman` y `pg_cron` (nunca se ejecutó contra una base); `seed.sql` con datos sintéticos y el usuario del investigador (`owner`); la suite pgTAP de ADR-047; el script del snapshot; y el job de CI (base efímera, migraciones, tests, chequeo del snapshot). Los buckets del storage (crudo, modelos, firmware) y sus políticas van en la migración base (ADR-055, ADR-059).
- **P — esqueleto del host,** con la **fuente de datos intercambiable** detrás de una sola interfaz: BLE (`bleak`) o reproducción (el generador sintético o tramos Parquet ya grabados). Es la interfaz de transporte que aísla el punto de variación (maestro §2.3). Ingesta a tramos Parquet (ADR-055) y *upserts* en la base local —`sessions`, `devices`, `strides`, `gait_events`, `device_status`, `raw_blobs`— escribiendo con el usuario del investigador (ADR-032, ADR-047), con la recta de hora (ADR-056). UI con FastAPI: **panel en vivo** (señales, eventos y canal de estado) y el esqueleto del pipeline de la sesión: alta con `create_patient()` (sano o afectado, y lado afectado — ADR-063), modo, cierre con `end_reason` y cierre de las sesiones sucias al arrancar (ADR-049).
- **W — lectura.** El lector del crudo, que junta los tramos, aplica las escalas y pasa `t_device` a UTC (ADR-055, punto 8); la lectura de la base con `service_role`; y notebooks plantilla: crudo con los eventos encima, canal de estado y pérdidas por `seq`.

**Listo:** una sesión sintética de los tres equipos pasa por el host a la base local y al Parquet, el notebook la grafica, y reenviar el mismo lote no duplica nada (ADR-046, ADR-055). pgTAP en verde en CI.

### Etapa 3 — Banco: pruebas técnicas que destraban

Arranca apenas compila el firmware y corre en paralelo con las etapas 1 y 2. Las pruebas son independientes entre sí; el detalle de cada una está en la §5.

- **B1** — A/B del bootrom, tabla de particiones y presupuesto de flash.
- **B2** — `pico-tflmicro` en el RP2350 (CP-21).
- **B3** — coexistencia WiFi-AP + BLE con el caudal de captura. Su código es el esqueleto de radio de la etapa 4.
- **B4** — pairing con passkey entre BTstack y `bleak`.
- **B5** — IMU de los PCB actuales (MPU-6050): driver, temperatura y warm-up (CP-25).
- **B6** — saturación de los FSR (ADR-058). El motor ya está definido: es un ERM (CP-01, resuelta por ADR-066).
- **B7** — consumo con la radio sin ahorro (CP-09). Se mide en la placa v2, porque la autonomía que importa es la suya; esta etapa se cierra sin esta prueba.

Salvo B7, se hacen con los PCB actuales tal como están (§1, criterio 5).

**Estado (2026-12-28):** la lectura de los sensores a 100 Hz ya anda y se probó con una plantilla real (`src/firmware/README.md`). Las mediciones de B5 y B6 quedan para cuando la plantilla esté montada en la zapatilla (Juan) y mientras tanto no frenan nada: B5 hace falta para el gate térmico de la etapa 4 y B6, para el piloto.

**Listo:** cada prueba dejó su resultado escrito en la CP o el ADR que informa.

### Etapa 4 — Captura de punta a punta en banco

- **Antes, CP-40:** cómo sabe cada plantilla su lado. La opción que se elija tiene que servir en los PCB actuales, que no traen el puente JP1 de la placa v2.
- **F — plantilla.** Adquisición en el core 1: ADC a ~1 kHz con DMA y decimación ×10, e IMU por DMA en el tick (ADR-014, ADR-024 rev, ADR-026). AHRS con Fusion (SPEC-04; verificar la licencia al vendorizar), que deja el crudo post-AHRS (ADR-042). Eventos IC, TO y MS con su `stride_seq` (SPEC-01, SPEC-02), escritos como funciones puras y probados en la computadora contra su gemelo en Python. Muestras por UDP; eventos y zancadas por TCP. Sincronización: recepción del beacon, regresión de drift y registro (ADR-004, ADR-061), con el ahorro de energía del WiFi apagado. Canal de estado, heartbeat (pendiente B de `esquema_alimentacion.md`, necesario por ADR-049) y los comandos de SPEC-11: `calibrate(pose)` con el indicador de quietud y el promedio de cada FSR, `set_step_thresholds`, `arm` y `close`.
- **F — cintura.** AP para las plantillas; beacon con la hora puesta al entregarlo a lwIP (ADR-061, punto 3); su propio crudo (ADR-048); el servicio BLE de ADR-051, con prioridades y fragmentación; SPEC-11 para los modos de captura: `provision` con la lista de modelos vacía (ADR-057), calibración, umbrales, `arm` con `reference_foot`, `close` e intercambio de hora; canal de estado (temperatura de los tres IMU, batería, uptime, pérdidas, error de sync estimado); heartbeat y vuelta a reposo ante un corte (ADR-049); pairing con passkey fijo y bond, con auto-advertise cuando no hay bond (ADR-028).
- **P — host.** Transporte BLE. El pipeline de 9 fases para los modos de captura (Vista 4 §4.1): gate térmico con el criterio de B5 y temporizador de respaldo; las dos poses con `F_on`/`F_off` calculados y guardados en `sessions.fsr_calibration` (ADR-062); verificación; sesión; cierre, y `continues_session_id` si se abre otra después de un corte. `device_status` desde la fase 7 y el registro de la sincronización como `kind = sync` (ADR-059, ADR-061).
- **W — gemelos de SPEC-01 y SPEC-02 en Python,** para los golden vectors y para reprocesar offline con otros umbrales (ADR-062, punto 3). **La detección de eventos en captura la hace siempre la plantilla** (ADR-015, ADR-046): el gemelo no la reemplaza.

**Listo:** una sesión de banco con los tres equipos —las plantillas cargadas a mano, o puestas si el comité lo permite para pruebas de desarrollo— queda completa en la base local (sesión, equipos, zancadas, eventos, estado) y en Parquet (los tres equipos más el registro de sync), con los eventos graficados sobre el crudo. Un corte forzado (apagar el BLE o una plantilla) cierra la sesión con su `end_reason`.

### Compuertas antes de la primera captura con personas

- **G1 — La base existe como migraciones (ADR-045):** proyecto remoto en Postgres 17, CI aplicando las migraciones desde `master` y el storage con sus políticas. La cuenta y los secretos de CI los configuran los autores.
- **G2 — Protocolo definido (CP-33).**
- **G3 — Comité aprobado (CP-18).**

### Etapa 5 — Piloto y capturas exploratorias

- **Piloto** (captura corta, antes de la formal y con la misma placa): fija `β` de Madgwick, que después no se puede cambiar sobre lo ya capturado (ADR-042); ajusta `F_on`/`F_off` (ADR-062); fija el umbral de pausa y mira la fracción de IC de baja confianza (ADR-064, punto 4); verifica que ningún FSR sature con la `R_fija` (ADR-058); mide la demora del beacon en la cintura (ADR-061, punto 3); y confirma el gate térmico (CP-25). Los valores que cambien se anotan en su ADR o SPEC, con el OK de Juan.
- **Capturas exploratorias** según el protocolo (CP-33), con la placa que se haya definido (etapa 0).

**Listo:** el dataset exploratorio está en la base remota y el storage, con la calidad de cada sesión a la vista (`device_status`, pérdidas por `seq`, registro de la sincronización).

### Etapa 6 — Features off-device y primer detector

- **W — features en Python** del set activo: bloques A, B, C (por FSR y por sub-fase), D, F, G y H. Antes de programar #32-34, cotejar el LDLJ con las ecuaciones del paper. Las bilaterales salen con la regla de emparejado de ADR-064, la misma que usará la cintura; en esta fase las calcula el worker, como todas las features de la exploratoria (ADR-005 rev c). Las zancadas de arranque y las de IC de baja confianza quedan fuera del baseline; las de `no_crossover`, adentro (ADR-064).
- **W — Mahalanobis offline,** por sujeto: baseline de ~200 zancadas por pie y ~20 features (ADR-060), y comparación de los tres métodos de umbral (χ², percentil empírico y Hotelling — CP-37) en falsas alarmas y en detección de las anomalías inducidas (AUC). La selección de features (#12) va junto: con 200 zancadas, el detector necesita un vector de ~20 features.
- **W — benchmark offline** (OC-SVM, GMM, VAE — Vista 3 §7.1) y, si Mahalanobis no alcanza la métrica, los escalones siguientes, también offline.
- **W — #12 cierra la fase:** `feature_set_version` congelado en `features.toml`, que es la salida de la exploratoria (ADR-005 rev c).
- Con estos datos también se pueden mirar CP-35 (normalización de los FSR, offline con `sessions.fsr_calibration`), CP-22 (salidas clínicas) y los espectros del tronco que pide SPEC-10, con el crudo de la cintura (ADR-048); el bloque I sigue apagado hasta tomar esas decisiones (ADR-040).

**En paralelo, el carril F avanza con lo que no depende del set congelado:** el protocolo de OTA y el OTA de firmware sobre el A/B del bootrom (ADR-052); el cargador del sobre en C (ADR-053); Mahalanobis en C con modelos sintéticos (SPEC-08); el ring buffer y los snippets (Vista 2 §7); los patrones del motor, un ERM (SPEC-09), con el PWM limitado a un promedio de ~3,3 V si se alimenta de la celda (ADR-066, punto 4); el gesto de pairing y la bond list (ADR-028); el corte por baja tensión (pendiente A de `esquema_alimentacion.md`); y features en C del catálogo contra los golden vectors de Python, que no se pierden aunque alguna quede fuera del set, porque el catálogo es una biblioteca (ADR-040).

**Listo:** informe de la evaluación de Mahalanobis, CP-37 decidida con datos y `feature_set_version` congelado.

### Etapa 7 — Captura operativa: features del micro y paridad

- **F —** las features por pie del set congelado en C, puras (SPEC-02, SPEC-03, SPEC-05 y SPEC-07 si el bloque H quedó en el set): la plantilla las calcula y las manda por TCP. La cintura empareja (ADR-064), numera `cycle_seq` (ADR-046) y calcula las bilaterales: simetría y double support.
- **CI —** test de paridad de cada feature con su tolerancia, atado a `feature_set_version` (ADR-018, ADR-021).
- **P y W —** `feature_vectors` con `features_source = device`; el worker re-extrae del mismo crudo con `offline` y compara: la paridad sobre datos reales (ADR-018, ADR-036).
- **#11, en parte:** tiempo de las features en el core 1 de la plantilla y el reparto de cores (ADR-024 rev).
- **Capturas operativas,** incluidas las de calibración, de ~200 zancadas por pie (ADR-060).

**Listo:** paridad en verde en CI y dentro de tolerancia sobre una sesión operativa real.

### Etapa 8 — El borde: modelo v1 por OTA, edge, adaptación y feedback

- **W —** la versión 1 de Mahalanobis y los umbrales T1–T3 con la sesión de calibración (ADR-057), en el sobre (ADR-053), registrada con `models.source_session_id` y su `feedback_config` (ADR-059). CI: el sobre que escribe Python lo carga el C y da el mismo score (ADR-053, punto 6).
- **F y P —** OTA de modelos del host a la cintura (ADR-052); `provision` con la lista de modelos, cada uno con su par de slots (ADR-059); estampa de paciente y verificación en `arm()` en modo edge (ADR-043 rev, ADR-057); `session_models` y `model_deployments`.
- **F —** Mahalanobis en la cintura con CMSIS-DSP (<100 µs, #11), scores y métrica de drift; adaptación en RAM si la sesión tiene `adaptation_enabled`, y `close()` que devuelve μ y Σ en el sobre para que el host registre la versión N+1 (ADR-043 rev); feedback de SPEC-09 (ventana, bandas, histéresis y refractario → comando → PWM); modo edge con los snippets del ring buffer (`anomaly_raw_snippets`) y `wipe_raw_buffers` al cambiar de paciente; OTA de firmware con *store-and-forward* a las plantillas y la prueba obligatoria de ADR-052, punto 7.
- **P —** runtime espejo de Mahalanobis en el host y el cambio de `inference_target`, para que el paso de `hub` a `host` exista desde el primer modelo (ADR-011 rev, ADR-013); puente OTA; check-in.
- **Compuertas: G4** — ninguna plantilla se sella sin la prueba de OTA de ADR-052, punto 7, porque al sellarla se pierde el BOOTSEL. Si para capturar con personas hiciera falta sellar antes, esta prueba pasa a ser compuerta de esas capturas. **G5** — el patrón "riesgo" se valida con voluntarios sanos antes de usar el feedback con pacientes (CP-33, SPEC-09).

**Listo:** una sesión edge con un voluntario sano: el modelo v1 llega por OTA, la cintura puntúa en vivo, el feedback responde a una anomalía inducida según las bandas y, al cerrar, la versión adaptada queda como N+1. La prueba de OTA de ADR-052 está aprobada en una plantilla.

### Etapa 9 — Escalera de modelos y reentrenamiento

Sigue la estrategia progresiva de la Vista 3 §7.1: se sube de escalón cuando el anterior no alcanza la métrica.

- **Isolation Forest** (clase E): árboles en C en la cintura; reentrena el worker.
- **Autoencoder denso int8** (clase E): TF/Keras con PTQ (ADR-022), y TFLite Micro según el resultado de CP-21 (B2) o CMSIS-NN directo, el fallback de ADR-020.
- **LSTM AE** (clase E, H o W, según #11).
- **Reentrenamiento:** `retrain_jobs` por drift, schedule o manual, con Mahalanobis como sensor de drift (Vista 3 §3); y el runtime espejo de clase H para lo que no entre en la cintura.
- **#11 completo.**

**Listo:** cada modelo cumple el criterio de la Vista 3 §7.1.

### Cuando llegue la placa v2 (ADR-066)

No es una etapa ni una compuerta: entra cuando esté, sin frenar lo que se venga haciendo con los PCB actuales.

- **Firmware:** un archivo por versión en `boards/` y el driver del ICM-45686, antes de la primera captura con ella. La lógica y el formato de la muestra no cambian (`placa_v2.md` §6, ADR-065).
- **Pruebas:** se repite B5 con el ICM-45686 y se hace B7, el consumo. B1 vale igual para la simple, que también tiene 4 MB; la sofisticada tiene 16.
- **Baseline:** cambiar de placa obliga a rehacerlo (ADR-058, ADR-066). Si la v2 ya está andando al empezar la etapa 7, conviene usarla en la captura operativa; si no, la etapa 7 se hace con los PCB actuales y la calibración se repite al cambiar. Si la exploratoria se hizo con los PCB actuales, las features del IMU se habrán elegido con el MPU-6050.
- **4 FSR:** permiten prender el bloque E y la #18 (ADR-040), con otro `feature_set_version`. En la simple, #11 mide además la llave que comparten el 3º y el 4º.
- **Uso:** la celda se carga aparte, con unos 213 mA, y para programar el interruptor va en ON (`placa_v2.md` §3.2 y §3.3), al revés que en los PCB actuales.
- **Batería:** la LiPo 102050 de 1000 mAh del banco, en la carcasa, con un cable con ficha JST-PH soldado (CP-41, resuelta por Tobías; `placa_v2.md` §3.2).

## 5. Pruebas técnicas

| # | Prueba | Qué fija o descarta | Etapa | Antes de | Ref |
|---|---|---|---|---|---|
| B1 | A/B del bootrom: cómo arranca a prueba una imagen, `explicit_buy` y la vuelta atrás. Tabla de particiones. Que entren en 4 MB dos firmwares, los slots de cada modelo, los bonds y, en la cintura, la imagen de una plantilla en tránsito | La semántica que ADR-052 pide verificar en el datasheet; el mapa de la flash | 3 | que crezca el firmware (todas las imágenes se arman para su partición) y el OTA (etapas 6 y 8) | ADR-052; Vista 2 §8 |
| B2 | `pico-tflmicro` en el RP2350 con un modelo int8 de juguete, y CMSIS-NN con los kernels del M33 | CP-21; si falla, el fallback es CMSIS-NN directo (ADR-020, opción C) | 3 | el firmware que dependa de SPEC-08 (etapa 9) | CP-21; ADR-020 |
| B3 | Coexistencia WiFi-AP + BLE con el caudal de captura: tres streams, ~11,7 KB/s, 4 muestras por notificación, ~75 notificaciones por segundo. Pérdidas por `seq`; que el control no se demore bajo carga; el ahorro del CYW43 apagado contra prendido, medido en el atraso de los beacons; la lectura de VSYS por GPIO29 con la radio activa | Que aguanta el transporte de ADR-002, ADR-048 y ADR-051; la línea de ADR-061; cómo leer la batería | 3 | el firmware de radio (etapa 4) | ADR-002; ADR-048; ADR-051; ADR-061; maestro §15; `pinout_pico2.md` |
| B4 | Pairing LE Secure Connections con Passkey Entry entre BTstack y `bleak`, en las dos laptops; bond y reconexión | Que el host puede abrir el enlace cifrado y autenticado que exige ADR-051 (punto 5). *No está en los docs: se agrega porque el soporte de passkey de `bleak` en cada sistema operativo no está verificado* | 3 | el transporte BLE del host (etapa 4) | ADR-028; ADR-051 |
| B5 | IMU de los PCB actuales (MPU-6050): driver con DMA en el tick, ODR de ~1 kHz y DLPF; temperatura; warm-up desde frío | CP-25: cuánto tarda y con qué umbral se destraba el gate | 3 | el gate térmico del pipeline (etapa 4) | CP-25; ADR-026; ADR-043 rev; SPEC-04 |
| B6 | FSR: que no saturen con la `R_fija` actual, parado y en apoyo de un pie. Si llegan al tope, mirar primero que los divisores salgan de 3V3 y no de 5 V. *El motor salió de esta prueba: es un ERM (CP-01, resuelta por ADR-066)* | ADR-058 (saturación) | 3 | el piloto | ADR-058; ADR-066; `esquema_alimentacion.md` §4 |
| B7 | Consumo con la radio sin ahorro de energía, en la placa v2 | La autonomía real (CP-09; no es compuerta) | cuando llegue la v2 | el uso de varias horas (etapa 8) | CP-09; ADR-035; ADR-061 |
| P1 | Piloto: `β`, `F_on`/`F_off`, pausa, fracción de IC de baja confianza, saturación, demora del beacon, gate térmico | Los valores "de arranque" de los ADR | 5 | la captura formal | ADR-042; ADR-058; ADR-061; ADR-062; ADR-064; CP-25 |
| — | `schema.sql` contra Postgres 17 con `pg_partman` y `pg_cron` | Que el diseño de la base corre. **Hecho (2026-12-27):** corre, sin cambiar ninguna tabla | 2 | G1 | ADR-044; ADR-045 |
| — | LDLJ (#32-34) contra las ecuaciones del paper | La fórmula, antes de programarla | 6 | el bloque G en Python y en C | Vista 3, Parte A |
| — | Licencias al vendorizar: Fusion, CMSIS-DSP, nanopb, `pico-tflmicro` | Que se pueden incluir | al vendorizar | — | SPEC-04; ADR-019 |
| #11 | Footprint y latencia: Mahalanobis <100 µs, AE en ~ms, reparto de cores, IMU de la cintura a 100 o 50 Hz, clase del LSTM y, si la placa lleva mux, su tiempo de establecimiento | La clase y el lugar de cada modelo; si hace falta un fallback | 7 a 9 | promover cada modelo | backlog #11; ADR-024 rev; ADR-026; ADR-041 |

## 6. Compuertas

| Compuerta | Antes de | Es código | Ref |
|---|---|---|---|
| Seguridad de banco: corriente de carga y switch abierto antes del USB | trabajar con celdas en banco | no | `esquema_alimentacion.md` §5 y §7 |
| **G1** — base creada como migraciones, remota, con CI y storage | la primera captura | sí, más la configuración de los autores | ADR-045 |
| **G2** — protocolo definido | capturar con personas | no | CP-33 |
| **G3** — comité aprobado | capturar con personas, también voluntarios sanos | no | CP-18 |
| Piloto hecho | la captura formal | no (es una captura) | ADR-042 |
| `feature_set_version` congelado | la captura operativa | no (es análisis) | ADR-005 rev c |
| Paridad en verde | promover features del micro y entrenar modelos desplegables | sí | ADR-018; ADR-021 |
| CP-21 resuelta | el firmware que dependa de SPEC-08 | prueba de banco | CP-21 |
| **G4** — prueba de OTA de ADR-052, punto 7 | sellar una plantilla | sí, en banco | ADR-052 |
| **G5** — patrón "riesgo" validado con voluntarios sanos | el feedback con pacientes | no (es una prueba con personas) | CP-33; SPEC-09 |

## 7. Lo que queda para la máxima

Lo deja para la máxima el diseño, no este plan:

- **La app móvil** reemplaza a la UI de la laptop (ADR-033); el firmware no cambia (ADR-034).
- **El worker en la nube** (ADR-009); el proveedor es CP-06.
- **El dashboard clínico** (ADR-033) y, con él, las columnas generadas de CP-20.
- **La cintura sostiene la sesión ante cortes** (ADR-049, opción B).
- **Borrar todo, la pantalla y OOB** en el pairing (ADR-028).
- **Wake-on-motion y el ahorro de energía del WiFi** (ADR-035).
- **La precisión de la sincronización** contra una referencia externa (CP-28) y **la validación contra un gold standard** (CP-33).
- **El archivo en frío** de las series (CP-32).

Lo que la mínima ya deja listo para la máxima: el firmware idéntico (ADR-034); `inference_target` (ADR-011 rev, ADR-013); identidades idempotentes, `end_reason` y `continues_session_id` (ADR-046, ADR-049); el worker con `service_role` (ADR-009, ADR-032); el MTU de 185 B (ADR-051); `host_type` en la sesión (ADR-034); y la RLS por paciente, que suma los roles `clinician` y `patient` sin cambiar el esquema (ADR-032).

## 8. Cómo se usa este plan

- Al cerrar una etapa, se marca con ✅ en el mapa (§3) y en su título, y se registra en `memoria/changelog.md`. `CLAUDE.md` y `memoria/memory.md` apuntan a este archivo, sin copiar la lista.
- Las pruebas de la §5 dejan su resultado en la CP o el ADR que informan; acá sólo se marca que se hicieron.
- Si una etapa destapa una cuestión de diseño, se abre una CP, se resuelve con un ADR y el OK de Juan, y recién después se ajusta este plan.
