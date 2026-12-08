# firmware/ — Firmware on-device (C/C++, Pico SDK)

Firmware para los tres micros (Raspberry Pi Pico 2 W, RP2350). **C/C++ con el Pico SDK**, bare-metal (ADR-010, ADR-025). Reparto de cores uniforme en los tres: **core 0 = radio, core 1 = procesamiento** (ADR-024 rev).

## Subcarpetas

- `insole/` — **plantillas**: adquisición determinística a 100 Hz (FSR por ADC + DMA con sobremuestreo y decimación; IMU MPU-6050 leído en el tick maestro por DMA — ADR-014/026), AHRS en el micro (el crudo sale post-AHRS — ADR-042), detección de eventos **IC/TO/MS** y numeración de zancadas (`stride_seq` — SPEC-01/02, ADR-046), features **por-pie** en captura operativa y edge (ADR-005 rev c), ring buffer de crudo y motor PWM.
- `waist/` — **cintura (hub)**: WiFi AP para las plantillas, maestro de sincronización (beacon + drift — ADR-004), fusión bilateral y numeración de ciclos (`cycle_seq`), inferencia de clases L/E (SPEC-08), decisión de feedback (SPEC-09), uplink BLE al host (servicio de ADR-051, definido en un `.gatt`; pairing ADR-028), ciclo de vida de la sesión (SPEC-11) y OTA A/B sobre el bootrom del RP2350 (ADR-052).
- `shared/` — **código compartido**: catálogo `features.toml` y su tabla de C generada (ADR-021/054), formato de la muestra, `mensajes.proto` (nanopb — ADR-050), sincronización, protocolo OTA (ADR-052) y cargador del sobre de los artefactos (ADR-053).

**Guías de implementación:** `docs/arquitectura/vistas/2_specs_algoritmos_firmware.md` (SPEC-01 a SPEC-11). Overview: Vista 2.

## Clases de modelo que corren acá (ADR-011 rev)

- **L:** infiere y se adapta en la cintura (Mahalanobis); el estado adaptado vive en RAM y sube en el check-in de la sesión (ADR-043 rev).
- **E:** infiere en la cintura —AE denso int8 con TFLite Micro + CMSIS-NN; Isolation Forest recorriendo árboles en C—, reentrena el worker y llega por OTA.
- **H / W:** no corren en el micro (host en tiempo real / worker offline).

## Cómo se compila, se graba y se prueba

Un comando para cada cosa (plan de implementación, etapa 1). Desde la raíz del repo:

```
uv run src/firmware/tools/instalar_toolchain.py   # una vez: baja lo anclado a ~/.pico-sdk
uv run src/firmware/tools/fw.py compilar          # plantilla y cintura -> build/banco_pico2w/
uv run src/firmware/tools/fw.py grabar cintura    # o plantilla, por USB con picotool
uv run src/firmware/tools/fw.py probar            # el C puro de shared/ y sus tests, en la PC
```

- **Versiones ancladas:** el SDK, el toolchain y picotool, en el bloque de la extensión de VS Code de `CMakeLists.txt`; CMake y Ninja, en `tools/instalar_toolchain.py`. Hoy: Pico SDK 2.3.1, GCC de ARM 15.2.Rel1, CMake 4.3.4, Ninja 1.13.2 y picotool 2.3.1, el bundle oficial de la extensión para ese SDK. La extensión oficial "Raspberry Pi Pico" de VS Code usa las mismas carpetas (`~/.pico-sdk/<herramienta>/<versión>`), así que se puede usar igual.
- **Grabar por USB obliga a enchufar el Pico:** con la celda en VSYS, abrir antes el switch (`esquema_alimentacion.md` §5, paso 7). Con una sonda de depuración se graba por SWD y la consola sale por UART, sin el USB.
- **Tests en la PC:** necesitan un compilador de C (en Windows, GCC de WinLibs: `winget install BrechtSanders.WinLibs.POSIX.UCRT`).

## Estructura

- `CMakeLists.txt` — raíz. Con `MARCHA_PC=ON` compila sólo `shared/` y sus tests, sin el SDK.
- `boards/` — **capa de drivers por placa** (`placa.h`); hoy `banco_pico2w/`. La lógica no cambia de una placa a otra (CP-39).
- `shared/` — los **contratos v1** (Vista 1 §4), en C puro:
  - `muestra/` — la muestra de 39 B, con las escalas de ADR-065;
  - `ble/` — la cabecera de fragmentación de BLE (ADR-051);
  - `mensajes/` — `mensajes.proto` y sus límites de nanopb (`mensajes.options`), ADR-050;
  - `catalogo/` — `features.toml`, ADR-054;
  - `generado/` — el C generado desde el `.proto` y el TOML. **No se edita a mano:** se regenera con `tools/generar.py`, y CI falla si no coincide;
  - `terceros/nanopb/` — el runtime de nanopb 0.4.9.3, sin modificar (licencia zlib);
  - `python/` — el lado Python de los contratos (paquete `contratos`, con su `uv.lock`) y el **generador sintético de marcha**;
  - `tests/` — los tests de C para la PC, el `eco` para las idas y vueltas con Python y los **golden vectors** (`golden/`, versionados).
- `tools/` — `instalar_toolchain.py`, `fw.py` y `generar.py`.
- CI: `.github/workflows/ci.yml` compila los dos firmwares, corre los tests de C y de Python, las idas y vueltas C↔Python y el chequeo del código generado.

Para regenerar el código después de tocar un contrato:

```
uv run --project src/firmware/shared/python python src/firmware/tools/generar.py
```

## Dependencias

Del Pico SDK: lwIP, BTstack y `pico_sha256`. Además, **nanopb** (en `shared/terceros/`) y, en sus etapas, **CMSIS-DSP**, **TFLite Micro + CMSIS-NN** (`pico-tflmicro`, validar en RP2350 — CP-21) y **Fusion** (AHRS). Cada una se ancla y se le verifica la licencia al traerla (plan, §5).

## Notas de hardware

- **2 FSR hoy** (punta ADC0/GP26, talón ADC1/GP27); máximo de diseño 4, con mux en la próxima revisión del PCB (ADR-041). Pinout: `docs/investigacion/pinout_pico2.md`.
- Coexistencia WiFi-AP + BLE en el CYW43439 (un solo radio): validar temprano.
- Antes de sellar una plantilla el OTA tiene que estar probado: al cerrarla se pierde el acceso al BOOTSEL.

> **Contratos definidos** (ADR-050 a 056; tabla en la Vista 1 §4): mensajes, tabla GATT, protocolo OTA, sobre de los artefactos, catálogo y base de tiempo (`t_device` = cuenta de la cintura). **Hecho (etapa 1):** el proyecto CMake con los esqueletos de `insole/` y `waist/`, la capa de drivers y los contratos v1 con su arnés C↔Python. **Pendiente:** la adquisición, la radio y SPEC-11 (etapa 4), y verificar en el datasheet del RP2350 el arranque "a prueba" del bootrom antes de implementar el OTA de firmware (B1).
