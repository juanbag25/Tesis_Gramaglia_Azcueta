# Changelog

> Registro cronológico de cambios en el proyecto (arquitectura, docs, código, decisiones). Entrada más reciente arriba. Formato: fecha — qué cambió — por qué / referencia.

## 2026-12-29 — PCB de la placa v2 regenerados con KiCad (CP-43 resuelta)

- **Se corrieron los generadores corregidos con KiCad 10** en la computadora de Tobías: netlist → `gen_pcb.py` → `check.py` → `fab.py` → `fab_pcbway_nextpcb.py`, para las dos placas.
- **Sofisticada:** 664 pistas y 180 vías, lo que había anticipado la imitación de `pcbnew`. DRC con 0 violaciones, nada sin conectar y la paridad en 0.
- **Simple:** el DRC de KiCad encontró 15 violaciones de la regla nueva de las vías: 11 vías a menos de 0,2 mm de los pads de pasta sola del Pico (la pasta agrandada de sus bordes, sin cobre). La imitación no modelaba esos pads. **`gen_pcb.py` ahora los cuenta como pads para apartar las vías**; la placa quedó con 343 pistas y 82 vías y el DRC en 0.
- **Control aparte, antes de pedir:** ninguna vía dentro de un pad ni a menos de 0,2 mm; ninguna vía ni pista arriba bajo el IMU; la BOM y el CPL de JLCPCB y los de PCBWay coinciden con las huellas del PCB (referencias, posiciones y rotaciones); los Gerber traen todas las capas (2 y 4 de cobre) y la fecha de la corrida; los pads TP1, TP2, TP3 y TP6 del Pico llevan pasta. **La BOM y el CPL no cambiaron:** sólo las pistas y las vías, así que lo que cambia para el pedido son los Gerber.
- **Guía del pedido en PCBWay:** `hardware/pedido_pcbway.md`, campo por campo para las dos placas, con las notas al pedido en inglés.
- Actualizados los `README.md` de las dos placas, `placa_v2.md` (estado, verificación y §7.1), `cuestiones_pendientes.md` (CP-43 a Resueltas), `CLAUDE.md` (15 abiertas y 29 resueltas), `README.md` y `memory.md`.

## 2026-12-29 — Revisión de los PCB de la placa v2: las vías salen de los pads (CP-43, CP-44)

- **Qué se encontró** (revisión del 2026-12-27 de los dos PCB contra `placa_v2.md`, los datasheets y las reglas de JLCPCB): las conexiones y las huellas están bien, pero el ruteador ponía las vías **dentro** de los pads de soldadura (57 de 80 en la simple, 121 de 184 en la sofisticada), y al soldar en horno el estaño se escurre por el agujero. Además: una pista (y en la sofisticada una vía) debajo del IMU; en la sofisticada faltaban arriba los rótulos del motor y del interruptor; y en la simple había relleno de masa debajo de pads del Pico que `placa_v2.md` pide sin cobre.
- **Qué cambió en los generadores** (`hardware/placa_v2_*/generador/`): las vías van al lado del pad, a 0,2 mm o más de cualquier pad (`router.py`); zonas sin cobre debajo del IMU y de TP4, TP5 y SWD del Pico, como áreas de regla; las vías de masa (simple) y las de los planos del desacople (sofisticada) se ponen antes de rutear las señales; la simple comprueba al final que toda la masa queda unida (`unir_masa`); los rótulos de arriba pasan a 1 mm y la sofisticada suma MOTOR, ON/OFF, «+» y LADO.
- **Regla nueva del DRC** (`<placa>.kicad_dru`, la escribe `gen_pro.py`): el agujero de una vía, a 0,2 mm o más de cualquier pad de montaje superficial. `check.py` ya no lee un informe viejo ni esconde un error de `kicad-cli`.
- **Un error del ruteador que no se había notado:** no controlaba la distancia al borde izquierdo ni al de arriba de la placa.
- **Cómo se probó:** sin KiCad, con una imitación de `pcbnew` que con los scripts anteriores reproduce pista por pista los dos PCB guardados. Con los corregidos, todas las redes llegan y un control propio no encuentra cortos, redes sin unir ni vías en pads.
- **Lo que falta (CP-43):** correr los generadores con KiCad en la computadora de Tobías, repetir el DRC y commitear el `.kicad_pcb` y `fabricacion/` nuevos. **Hasta entonces no se pide con los archivos actuales.** CP-44 junta lo que hay que confirmar al cotizar.
- **Docs:** `placa_v2.md` (§4.0, §4.4, §5.0, §7.1 nueva y §10), los `README.md` de las dos placas, `cuestiones_pendientes.md`, `CLAUDE.md`, `README.md` y `memory.md`.

## 2026-12-28 — Etapa 2 cerrada: la CI pasa en verde (ADR-045, 046, 047, 055)

- **Los cinco trabajos de CI pasan** (`b335718`). El de la base corría por primera vez en GitHub: la arma desde cero, pasa los 380 controles de pgTAP y el snapshot, y una sesión sintética va por el host a la base y vuelve por el worker, con los notebooks.
- **Integrado con lo de Tobías** (batería de la placa v2 y listas de materiales para PCBWay y NextPCB): quedan 14 cuestiones abiertas y 28 resueltas.
- **Docs:** ✅ en `docs/plan_implementacion.md` (§3 y §4) y en `README.md`; `CLAUDE.md` y `memory.md`.

## 2026-12-28 — Etapa 2, bloque 3: la lectura en el worker (ADR-055, 056, 065)

- **El worker lee lo que grabó el host:** `worker/base.py` trae las sesiones, las zancadas, los eventos y el canal de estado con `service_role`; `worker/crudo.py` junta los tramos, controla su huella, aplica las escalas que trae cada archivo y los ubica en UTC con la recta de la sesión. Contrastado con el generador sintético: muestras y eventos coinciden bit a bit.
- **Tres notebooks plantilla** (`src/worker/notebooks/`): el crudo con los eventos encima, el canal de estado y las muestras perdidas. Con matplotlib y Jupyter, que se abre en VS Code.
- **CI:** el trabajo `base` graba además una sesión con el host, la lee con el worker y corre los notebooks. Otro test falla si se commitea un notebook con salidas: con un paciente son datos de salud.
- **CP-42 (nueva):** seis referencias de la base aceptan apuntar a una fila de otro paciente. No frena nada ahora; conviene cerrarla antes de usar esas columnas.
- **La etapa 2 queda escrita y probada en la computadora, en Windows y en Linux.** Falta ver el trabajo `base` en verde en GitHub, con el próximo push: recién ahí lleva el ✅ en el plan.
- **Docs:** `src/worker/README.md`, `stack_tecnologico.md`, Vista 4 §5, el plan (§5), `README.md`, `CLAUDE.md` y `memory.md`.

## 2026-12-27 — Etapa 3: la adquisición de los PCB actuales y su prueba de banco (ADR-014, 026, 058, 065)

- **Los drivers de los sensores existen**, detrás de `boards/placa.h`: los FSR por ADC y DMA (1 kHz por sensor, suma de 10 lecturas) y el MPU-6050 por I²C y DMA, juntos en un tick de 100 Hz con un solo instante y un solo número de muestra. Corre en el core 1 y es la misma adquisición que va a usar la etapa 4. Si el IMU no contesta, la muestra sale con los FSR y sin IMU, y el driver lo busca de nuevo cada 0,1 s.
- **Firmware `sensores`** (`src/firmware/bench/sensores/`): manda cada muestra por la consola USB, sin radio ni AHRS. `fw.py` lo compila y lo graba, y CI lo compila.
- **`src/firmware/tools/capturar.py`:** muestra las señales en vivo, guarda la captura en `~/capturas_marcha` y la resume; en las de más de 2 minutos suma la estabilización térmica del IMU (B5).
- **Tests:** el paso de registros a unidades y la decimación son C puro en `shared/sensores/`, con su test en la computadora.
- **Probado con una plantilla (2026-12-28):** 100,00 muestras por segundo y ninguna perdida en 24.793 (4 minutos). Quieta da 0,97 g, con ~2 mg de ruido y el giro a ~1 °/s de offset. Cada FSR responde sin mover al otro; apretando con la mano llegaron al 10 % (punta) y al 14 % (talón) del tope.
- **Zumbido de 50 Hz en los FSR:** en otra prueba a mano, con la placa por USB, los dos captaron la red con hasta ±7.600 cuentas, y parecía presión: Juan había tocado los contactos con el dedo. `capturar.py` ahora lo detecta y lo avisa.
- **Queda para más adelante (Juan):** la saturación de los FSR (B6), que necesita la plantilla montada en la zapatilla, y la estabilización térmica (B5).
- **Docs:** SPEC-04 (el detalle del driver que ADR-026 había dejado para esta etapa), `src/firmware/README.md` y `memory.md`.

## 2026-12-27 — Etapa 2, bloque 2: el host, con la cintura simulada (ADR-033, 043, 046, 049, 055, 056)

- **El camino de los datos anda completo en la computadora:** una sesión sintética de los tres equipos pasa por el host al Parquet y a la base local, con el usuario del investigador. Reenviar todo el lote deja las filas y los archivos iguales.
- **`src/host/`:** una sola interfaz para la cintura, con dos fuentes que entregan los mismos bytes: por BLE con `bleak`, o simulada (el generador sintético o una sesión ya grabada). Encima, los mensajes, las fases de la sesión, los tramos Parquet, la recta a UTC, una cola en disco que aguanta los cortes de la base y el panel en vivo.
- **`contratos/crudo.py` y `contratos/hora.py`:** el formato del crudo y la recta a UTC, compartidos con el worker.
- **Lo que los ADR no decían y quedó así:** al arrancar se cierran como `unclean` sólo las sesiones que abrió ese host, porque en la base puede haber otra en curso desde otra computadora; una reproducción se guarda sólo en una base local; una zancada cuyo IC no llegó se guarda igual, con `baja_confianza`; las capturas van con `adaptation_enabled = false`; y la copia del crudo queda en la computadora después de subir.
- **`db.py levantar`** deja la dirección, las claves y el usuario de la base local en `src/db/.env.local`, que git ignora.
- **CI:** el trabajo `base` pasa además una sesión sintética por el host hasta la base efímera.
- **Falta, y entra en la etapa 4:** el BLE con el equipo real, el gate térmico, el indicador de quietud, el registro de la sincronización y `continues_session_id`.
- **Docs:** `src/host/README.md`, `src/db/README.md`, Vista 1 §4, `stack_tecnologico.md`, `CLAUDE.md` y `memory.md`.

## 2026-12-27 — Etapa 2, bloque 1: la base local existe (ADR-044 a 047)

- **Migración base** (`src/db/supabase/migrations/`): el diseño de `schema.sql` corrió por primera vez contra una base (PostgreSQL 17.12, `pg_partman` 5.3.1, `pg_cron` 1.6.4) y ninguna tabla cambió. Se le sumó:
  - el **storage**: buckets privados `raw`, `models` y `firmware`. El investigador lee y escribe sólo en la carpeta de un paciente accesible (la ruta empieza con el `patient_id`, ADR-055), un modelo subido no se pisa, `firmware` es de sólo lectura y nadie borra;
  - `infinite_time_partitions` en las cinco series: sin eso, `pg_partman` no agrega meses a una tabla que todavía no recibió datos;
  - quitarles a los roles de la API los permisos que Supabase deja en cada tabla nueva: `TRUNCATE`, entre otros, que la RLS no frena.
- **Seed y tests:** `seed.sql` crea el usuario del investigador y tres pacientes sintéticos. La suite pgTAP de ADR-047 son 5 archivos y ~380 chequeos; se la probó con 12 roturas a propósito y detectó las 12.
- **`src/db/scripts/db.py`:** levanta, rehace, prueba y apaga la base local, crea migraciones y genera `schema.sql`, que desde hoy es el **snapshot** y no se edita a mano.
- **CI:** trabajo nuevo `base` (base efímera, migraciones desde cero, pgTAP y chequeo del snapshot). El `db push` queda para cuando exista el proyecto remoto (G1).
- **Herramientas (OK de Juan):** CLI de Supabase 3.8.0 anclada con npm y lockfile en `src/db/`; imágenes reducidas en las computadoras y normales en CI; corren sólo la base, el login, la API y el storage. Nota en ADR-045 con los comandos que cambiaron en la serie 3.x.
- **Docs:** `src/db/README.md`, ADR-045 (nota), Vista 4 (§1.1, §1.5, §1.7, §2 y pendientes), maestro §11, `stack_tecnologico.md`, `CLAUDE.md`, `README.md` y `memory.md`: la base local ya existe.

## 2026-12-27 — Se avanza con los PCB actuales; la placa v2 entra cuando llegue

- **Decisión de Juan:** se trabaja con los PCB que ya están hechos (Pico 2 W, MPU-6050 y 2 FSR). Son temporales, para hacer pruebas: alcanza con que anden y capten datos, sin dedicarle tiempo a su alimentación. Las placas v2 (ADR-066) la traen resuelta, llegan en unos dos meses y no condicionan ninguna etapa. No cambian el orden de las etapas ni el diseño.
- **`docs/plan_implementacion.md`:**
  - nuevo criterio 5 (§1) con esa regla; las etapas 0, 1 y 3 y la prueba B5 hablan de los PCB actuales;
  - las **capturas con personas** se harán probablemente con la placa v2, sin descartar los PCB actuales: se define al llegar a la etapa 5 y no frena nada (nota en ADR-066). El pedido al comité describe los dos equipos, y el piloto se hace con la misma placa que las capturas;
  - lo de la v2 va en un solo apartado, «Cuando llegue la placa v2» (final de la §4): archivo de placa y driver del ICM-45686, B5 repetida, consumo (B7), baseline, 4 FSR, uso y batería (CP-41);
  - las pruebas de banco se hacen con los PCB tal como están, alimentados por el USB del Pico. Si se usa la celda, quedan sólo las dos reglas de seguridad: carga limitada y desconectarla antes de enchufar el USB;
  - la etapa 4 pide resolver antes CP-40, con una opción que sirva en los PCB actuales, que no traen el puente JP1;
  - el motor sale de B6, que queda sólo con la saturación de los FSR: ya se sabe que es un ERM (CP-01, ADR-066). El límite del PWM (~3,3 V de promedio si se alimenta de la celda) quedó junto a los patrones del motor;
  - el 2026-12-28 se sumó el estado de B5 y B6 (se miden con la plantilla montada en la zapatilla, más adelante; no frenan el resto) y la batería que eligió Tobías en CP-41.
- **`esquema_alimentacion.md`:** una nota arriba dice que ese cableado no es un pendiente de los PCB actuales.
- **`CLAUDE.md`:** la línea de hardware dice que, hasta que llegue la v2, todo se hace con los PCB actuales; antes lo decía sólo de las capturas exploratorias.
- **Archivos:** `docs/plan_implementacion.md`, `docs/arquitectura/esquema_alimentacion.md`, `docs/decisiones/bitacora_decisiones.md`, `CLAUDE.md`, `memoria/memory.md` y `memoria/changelog.md`.

## 2026-12-24 — Batería de la placa v2: la 102050 del banco (CP-41)

- **Tobías decidió usar las baterías que ya tienen**, si eran compatibles con las placas v2: la LiPo 102050 de 3,7 V y 1000 mAh, con protección (PCM) de 2 A. **Lo son sin cambiar nada:** el MCP73831 carga a 4,20 V y R6 = 4,7 kΩ da unos 213 mA, su carga estándar (0,2C); la autonomía estimada es de ~10 h. **CP-41 pasa a Resueltas.**
- **Ficha:** las celdas traen cables sueltos y J2 es una JST-PH de 2 pines. A cada una se le suelda un cable con la ficha ya armada, con el rojo en el pin 1 («+» en la placa); los PCB no cambian.
- **Dónde va:** con 10 mm de espesor no entra bajo el pie. Va en la carcasa de cada unidad; en las plantillas, en un módulo en el lateral o el talón del zapato.
- Actualizados `placa_v2.md` (§3.2, §4.2, §8 y §11), `esquema_alimentacion.md` (§7, ítem 7), ADR-066 (consecuencias e índice), `memory.md` y `CLAUDE.md` (13 abiertas y 28 resueltas).

## 2026-12-22 — PCB de la placa v2 sofisticada, en 4 capas

- **Tobías pidió retomar y hacer el PCB de la sofisticada** (la sesión anterior se cortó sin terminar).
- **`hardware/placa_v2_sofisticada/`: 4 capas, 42 × 48 × 1,0 mm.** In1 es el plano de masa e In2 el de 3,3 V; cada pad de masa o de 3,3 V baja por una vía. **DRC de KiCad: 0 errores, 0 avisos, nada sin conectar y paridad con el esquemático; ERC: 0.** Salidas para JLCPCB en `fabricacion/` (Gerber de 4 capas, BOM de 38 líneas con el RM2 por su número de fabricante, CPL de 84 piezas).
- **Núcleo copiado del diseño mínimo de Raspberry Pi** (`generador/nucleo_minimo.json`): el regulador (bobina, capacitores, 33 Ω) con sus zonas de cobre, pistas y vías, las resistencias del USB y el capacitor de QSPI/OTP, en la misma posición respecto del pin 61. El diseño mínimo es del RP2350A, pero el lado de arriba del QFN tiene los mismos pines en el mismo orden en el B. C5 y C6 usan el 0402 «ancho» de ese diseño (nueva huella en la biblioteca, `fuentes/`): con el 0402 de KiCad, el cobre de VREG_LX que pasa entre sus pads quedaba cortado. Una regla propia del DRC (`.kicad_dru`) acepta 0,12 mm sólo entre VREG_LX, 1V1 y 3V3, la geometría de ese bloque; el resto sigue con 0,15 mm.
- **Distribución:** USB-C arriba; batería y carga arriba a la derecha; los cuatro FSR en el borde derecho en el orden de los pines del ADC, con sus divisores en escalera para que las pistas no se crucen; motor, interruptor y regulador de 3,3 V a la izquierda; RM2 abajo a la izquierda con la antena al borde y su zona sin cobre como regla del DRC; memoria a la izquierda de los pines de QSPI, como en el diseño mínimo.
- **Tres agujeros M2**, no cuatro: abajo está la franja de la antena (Tobías ya había aceptado tres en la simple). `placa_v2.md` §1, §5 (nueva §5.0 del PCB), §5.3 y §8 actualizados.
- **Generador** (`generador/`): `gen_pcb.py` (ubicación, núcleo copiado, vías de alimentación del QFN, ruteo por F.Cu y B.Cu), `router.py` (ahora rasteriza zonas y deja 0,04 mm de margen), `check.py`, `fab.py` y `render.sh`.

## 2026-12-18 — Placa v2 sofisticada: biblioteca y esquemático (falta el PCB)

- **Tobías pidió avanzar con la sofisticada** después de pushear la simple. Con su permiso se bajaron de Raspberry Pi el símbolo y la huella del RM2 (RP-008966-DP-1), su datasheet (RP-008943-DS-7) y el diseño mínimo del RP2350 en KiCad (`Minimal-KiCAD.zip`, MIT).
- **Biblioteca** (`hardware/bibliotecas/`): se suman el símbolo y la huella del RM2 —controlada contra la figura 6 del datasheet, con la zona sin cobre de la antena agregada como regla del DRC— y la huella de la bobina del regulador del RP2350, sacada del diseño mínimo, con su punto de polaridad. Los originales quedan en `fuentes/`, con un `LEEME.md` que dice de dónde salió cada uno. `gen_lib.py` los incorpora.
- **Esquemático de la sofisticada** (`hardware/placa_v2_sofisticada/`): 94 piezas desde un modelo único (`generador/modelo.py`), con las tablas de §5 de `placa_v2.md`; ERC en 0. Reglas de 4 capas para JLCPCB en el proyecto.
- **Hallazgos:** el diseño mínimo que publica Raspberry Pi es del RP2350A (QFN-60), no del B; pero los pines del lado de arriba del QFN, desde la esquina derecha (regulador, USB, memoria), siguen el mismo orden en los dos, así que su layout se puede trasladar. En el RM2 quedaron definidos los pads a masa y los sin conectar (tabla 2 del datasheet). `placa_v2.md` §5 y §10 actualizados.
- **Falta:** el PCB de la sofisticada (4 capas; el núcleo copiado del diseño mínimo).

## 2026-12-18 — Placa v2 aprobada (ADR-066) y PCB de la simple dibujado en 2 capas

- **Juan dio el OK a las dos versiones de la placa v2** (Tobías, 2026-12-18). Nuevo **ADR-066**: la revisión 2 del hardware son dos placas que arma JLCPCB, la simple (Pico 2 W soldado sobre una placa base) y la sofisticada (RP2350B + RM2). Revisa ADR-026 y ADR-030 (el ICM-45686 reemplaza al MPU-6050, con DATA_READY en GP22), ADR-035 (interruptor en EN en las tres unidades; batería con ficha) y ADR-041 (en la sofisticada, los 4 FSR sin llave). Notas en cada ADR revisado y filas del índice actualizadas.
- **Cuestiones:** CP-39 y CP-01 pasan a Resueltas. La decisión 1 de CP-39 (qué batería y dónde va) queda como **CP-41**, con las candidatas y sus medidas típicas; no frena el pedido, porque R6 = 4,7 kΩ (~213 mA) sirve para cualquier celda de 450 mAh en adelante. CP-09 apunta a CP-41.
- **Motor (CP-01):** Tobías contó que es un vibrador de moneda de dos cables (ERM) y que en el banco andaba a 3,3 V, con el transistor modulando la intensidad. La placa lo deja en VSYS, como fija `esquema_alimentacion.md` (el motor nunca del riel de los sensores), y el firmware limita el PWM a un promedio de ~3,3 V. Pasarlo a 3,3 V son dos pads, si se prefiere.
- **Cantidades del pedido:** al menos 6 simples y 4 sofisticadas (dos equipos de la simple y uno de la sofisticada, con repuesto). En `placa_v2.md` §9.
- **PCB de la simple (`hardware/placa_v2_simple/`), terminado:** Tobías pidió que fuera lo más simple posible, sacrificando un poco de tamaño antes que agregar capas, con tres agujeros de montaje. Quedó en **2 capas y 55,5 × 42 mm** (antes, un borrador de 4 capas y 51 × 40):
  - el motor pasó al borde izquierdo y el interruptor a la fila de abajo, para dejarle la esquina derecha al USB-C, la batería y el cargador; D+ y D− suben por el borde derecho hasta TP3 y TP2 del Pico sin cambiar de capa;
  - los dos agujeros del Pico del lado del USB entraron en su huella (eran H1 y H2 sueltos, que caían dentro de su courtyard); queda H1 en la esquina de la antena;
  - las patas de sujeción de los conectores van a masa, y las zonas sin cobre de la antena ya no incluyen la pasta (el DRC las marcaba en los pines 20 y 21);
  - serigrafía: el nombre de cada conector, «+» en J7 y J2, BOOT, RUN y LADO; atrás, el título y la guía de conectores. Los campos LCSC y MPN de las huellas quedan ocultos;
  - **DRC de KiCad: 0 errores, 0 avisos, 0 sin conectar y paridad con el esquemático; ERC: 0.** Salidas para JLCPCB en `fabricacion/` (Gerber y taladros en zip, BOM, CPL).
- **Generador** (`hardware/placa_v2_simple/generador/`): el ruteador marca las pistas ya trazadas 0,03 mm más anchas (en diagonal quedaban a 0,19 mm), une primero los pads de masa que quedan encerrados entre pads a 0,5 mm, y los scripts ya no dependen de rutas de la computadora de Tobías (toman la raíz del repo de su ubicación, o `TESIS_REPO` y `KICAD_DIR`).
- Actualizados `placa_v2.md` (estado, tamaño, §3.6 motor, nueva §4.0 del PCB, agujeros, uso, cantidades y §11), el README de la placa, `CLAUDE.md`, `README.md`, `esquema_alimentacion.md` §7 y `memory.md`.

## 2026-12-10 — Placa v2 en dos versiones, revisada para pedir a JLCPCB (CP-39)

- **Pedido de Tobías (2026-12-01 y 2026-12-10):** dos versiones de la placa v2, para mandar a fabricar ambas y usar según convenga: una simple, con el Pico 2 W como módulo, y una sofisticada, lo más chica posible, sin el Pimoroni. Además: documentarlas, revisarlas antes del PCB (funcionamiento, uso, stock y pedido llave en mano a JLCPCB con retiro en China) y dejar todo listo para dibujar el PCB.
- **Nuevo `docs/arquitectura/placa_v2.md`** (aprobado por Tobías; falta el OK de Juan, CP-39). Tiene las dos versiones, lo que comparten, pines, lista de materiales con códigos y stock de JLCPCB del 2026-12-10, conexiones, notas para el firmware, la revisión, el uso, el pedido y el paso al PCB.
  - **Simple:** el Pico 2 W soldado plano sobre una placa base de ≈51 × 36 mm y 2 capas; el 4º FSR va por una llave SN74LVC1G3157 en GP28.
  - **Sofisticada:** RP2350B + RM2 + 16 MB en ≈32 × 42 mm, 4 capas y una cara; 4 FSR directos y LDO AP2112K-3.3.
  - **En las dos:** USB-C para cargar y programar, MCP73831 (≈213 mA), un P-FET de power path y otro contra la batería invertida, interruptor en EN, ICM-45686 por I²C en GP20/21 con INT1 en GP22, NPN para el motor en GP18, un conector JST-SH por FSR y JP1 en GP17 para CP-40.
- **Revisión (§7, 22 puntos).** Entre otros:
  - un conector por FSR y un filtro de 100 nF en cada entrada;
  - protección contra la batería invertida;
  - luz de encendido en la sofisticada;
  - en la simple, el USB-C con datos por TP2/TP3 y pads BOOT y RUN;
  - divisores de USB y de batería iguales a los del Pico 2 W;
  - corte por baja tensión en ~3,5 V;
  - rótulos para no confundir el conector del motor;
  - reemplazos por stock: el clon del JST-PH, el B5819W y el KT-0603YG.
- **Corrección:** la página decía que el AP2112K es el regulador del diseño mínimo de Raspberry Pi, pero ese diseño usa un NCP1117, que con una LiPo no llega a 3,3 V. Verificado en *Hardware design with RP2350*; el AP2112K se queda.
- **Pedido llave en mano, verificado:** todo está en el stock de JLCPCB salvo el Pico 2 W y el RM2, que se piden antes por su compra global (DigiKey o Mouser, en rollo). Va con el armado económico, de una cara, y se entrega o se retira en China con un 8 % de IVA.
- **Paso al PCB:** nueva carpeta `hardware/` con su README (un proyecto de KiCad 10 por placa). El `.gitignore` deja afuera los respaldos y la caché de KiCad, y versiona la BOM y el CPL.
- **`placa_v2_propuesta.md`** queda como historia, con una nota que apunta al documento nuevo. Se actualizaron CP-39 y CP-40, y los punteros de `CLAUDE.md`, `README.md`, el maestro y `esquema_alimentacion.md` §7.
- **Fotos:** 11 nuevas en `docs/arquitectura/img/placa_v2/`: Pico 2 W, cargador, P-FET, LDO, llave, Schottky, los dos LED, clon del JST-PH, NPN e interruptor.
- **Página interactiva:** versión 8, con la revisión y el pedido.
- **Archivos:** `docs/arquitectura/placa_v2.md` (nuevo), `docs/arquitectura/placa_v2_propuesta.md`, `docs/arquitectura/img/placa_v2/` (11 fotos nuevas), `docs/cuestiones_pendientes.md`, `docs/arquitectura/esquema_alimentacion.md`, `docs/arquitectura/Arquitectura_Sistema_Marcha.md`, `hardware/README.md` (nuevo), `.gitignore`, `CLAUDE.md`, `README.md`, `memoria/memory.md` y `memoria/changelog.md`.

## 2026-12-08 — Etapa 1 cerrada: CI en verde en `master`

- **Commit y push con el OK de Juan:** `821e385` trae la etapa 1 entera (los 88 archivos de la entrada siguiente).
- **El primer CI no arrancó:** `astral-sh/setup-uv` no publica un tag mayor (`v10`), sólo versiones completas. Se ancló a `v10.4.1` (`6319f0e`), después de verificar que las otras tres actions sí tienen su tag (`checkout@v7`, `cache@v5`, `upload-artifact@v7`).
- **CI en verde** (run 48083335584): compilan los dos firmwares, que quedan como artefacto. También pasan los tests de C y de Python, el chequeo del código generado y las idas y vueltas C↔Python, sin tests salteados.
- **Etapa 1 marcada ✅** en el mapa y en el título de `docs/plan_implementacion.md`. El texto de la etapa ahora dice que Python 3.13 está verificado y que las escalas las fijó ADR-065.
- **Archivos:** `docs/plan_implementacion.md`, `README.md`, `CLAUDE.md`, `memoria/memory.md` y `memoria/changelog.md`.

## 2026-12-01 — Fotos de los componentes de la placa v2

- **Pedido de Tobías:** sumar una imagen real de cada componente a la propuesta y al esquemático.
- **`placa_v2_propuesta.md` §12 (nueva):** una foto por pieza, en total 25, con su fuente. La mayoría son fichas de LCSC, que muestran la pieza sobre una grilla de 1 mm y dejan ver su tamaño real. Además:
  - el RM2, del datasheet de Raspberry Pi (CC BY-ND 4.0);
  - el FSR 402, de SparkFun;
  - el cable SWD, de Tag-Connect;
  - una LiPo de referencia, de Wikimedia Commons (CC BY-SA 3.0).
- **Modelos de ejemplo con código de LCSC:** donde la propuesta no fija un modelo, la tabla nombra uno concreto como ejemplo, sin cerrar la elección:
  - ESD USBLC6-2SC6;
  - MOSFET AO3400A;
  - Schottky RB521S30T1G;
  - bobina Chilisin BDCD00201610R47MS1;
  - pulsador ALPS SKSLLAE010;
  - conector magnético o USB-C para J1.
- **Fotos** en `docs/arquitectura/img/placa_v2/`, achicadas a 480 px (≈850 KB en total).
- **Página interactiva del esquemático:** las mismas fotos dentro de los bloques y en cada fila de la lista de verificación (link en §12).
- **Archivos:** `docs/arquitectura/placa_v2_propuesta.md`, `docs/arquitectura/img/placa_v2/` (25 fotos, nuevas) y `memoria/changelog.md`. Se subieron con el commit del 2026-12-10.

## 2026-12-01 — Etapa 1 del plan: build, contratos v1, arnés C↔Python y CI

- **Pedido:** arrancar la etapa 1 de `docs/plan_implementacion.md`. Antes, Juan aprobó la propuesta de herramientas y las escalas de la muestra, presentadas con opciones, pros y contras.
- **Herramientas de la computadora de Juan (parte de la etapa 0):**
  - uv 0.13.11, Python 3.13.17 de python.org y GCC 16.2 de WinLibs, por winget; la extensión oficial "Raspberry Pi Pico" de VS Code;
  - en `~/.pico-sdk`: el Pico SDK 2.3.1, GCC de ARM 15.2.Rel1, CMake 4.3.4, Ninja 1.13.2, picotool 2.3.1 y pioasm. Es el bundle oficial de la extensión para el SDK 2.3.1, bajado con `tools/instalar_toolchain.py`, que verifica el SHA-256 de cada descarga;
  - se borraron los restos incompletos que había en `~/.pico-sdk` (SDK 2.2.0, GCC 14.2 y CMake 3.31.5);
  - TensorFlow 2.22.0 (30/11/2026) y LiteRT 2.4.1 tienen ruedas para Python 3.13 en Windows y Linux, verificado en PyPI.
- **Decidido con Juan — ADR-065:** escalas de la muestra en unidades físicas fijas (1 mg, 0,1 °/s y 0,01°) y los FSR como suma de las 10 lecturas. Registra también los detalles del contrato v1 que fija el código: orden de bytes, códigos de `device_id`, cabecera de BLE de 3 B, largo en varint en TCP, primera zancada = 1 y `feature_set_version` entero.
- **Código nuevo (`src/firmware/`):**
  - proyecto CMake con `insole/`, `waist/` y `shared/`; con `MARCHA_PC=ON` compila sólo el C puro para la PC;
  - capa de drivers por placa en `boards/` (hoy `banco_pico2w/`);
  - `tools/`: `instalar_toolchain.py`, `fw.py` (compilar, grabar y probar) y `generar.py` (código generado y golden vectors; `--verificar` en CI);
  - contratos v1 en `shared/`: la muestra de 39 B; la cabecera de fragmentación de BLE; `mensajes.proto` con los mensajes de la captura y sus límites de nanopb; `features.toml` con las 47 fichas y el set 2-FSR (38 activas); el `.gatt` de la cintura con sus UUID para el host;
  - nanopb 0.4.9.3 copiado sin modificar (licencia zlib, verificada);
  - arnés: tests de C en la PC, `eco` para las idas y vueltas con Python y el golden vector de la cuantización (la función pura de ejemplo).
- **Python (uv, un lockfile por componente):**
  - `contratos` (`src/firmware/shared/python`): la muestra, BLE, el marco de TCP, el catálogo, `mensajes_pb2` generado y el **generador sintético de marcha** (IC, TO y MS conocidos; asimetría, `no_crossover`, pausas y pérdidas);
  - `host`, sin TensorFlow;
  - `worker`, con TensorFlow y LiteRT en el grupo opcional `ml`.
- **CI:** `.github/workflows/ci.yml` compila los dos firmwares, corre los tests de C y de Python, las idas y vueltas C↔Python y el chequeo del código generado.
- **Verificado en Windows:** compilan los dos firmwares; pasan 5 tests de C y 42 de Python (38 de `contratos`, 2 del host y 2 del worker); el código generado coincide con sus fuentes.
- **Cuestión nueva:** CP-40 (cómo sabe una plantilla si es la izquierda o la derecha).
- **Docs:** Vista 1 §4 (escalas y ubicación de cada contrato), Vista 2 §1 (capa de drivers y golden vectors), `stack_tecnologico.md` (herramientas y dónde se anclan), `.gitignore` (excepción para los golden vectors) y los README de `src/firmware`, `src/host` y `src/worker`.
- **Aprendizaje:** la app de Claude es un paquete de Windows, y lo que sus comandos escriben bajo `AppData` (Roaming y Local) queda en una copia privada de la app, invisible para VS Code y para la terminal de Juan. Por eso el Python de uv se reemplazó por el de python.org instalado con winget, y uv corre con `UV_LINK_MODE=copy`. Detalle en `memoria/memory.md`.

## 2026-12-01 — El código lo escribe Juan

- **Decisión de Juan:** escribe todo el código, de todos los carriles. Reemplaza el reparto de la entrada siguiente, que ponía a un autor en firmware y banco y al otro en host, base y worker.
- **`docs/plan_implementacion.md`:**
  - §2 dice ahora ese reparto. Lo que el mapa muestra en paralelo se intercala, con prioridad para el camino crítico.
  - Los contratos de `shared/` los cambia una sola sesión de trabajo a la vez.
  - El encabezado ya no habla de repartir el trabajo entre los dos.
- **Archivos:** `docs/plan_implementacion.md`, `memoria/memory.md` y `memoria/changelog.md`.

## 2026-12-01 — Plan de implementación por etapas, sin fechas

- **Pedido de Juan:** un plan para empezar a implementar. La mínima primero y escalable a la máxima sin reescritura; primero los cimientos para iterar rápido; las pruebas técnicas pendientes donde destraban; y llegar pronto a la captura de datos y al primer modelo. Sin fechas ni plazos, y sin cambiar el diseño.
- **Nuevo `docs/plan_implementacion.md`:**
  - criterios del orden y seis carriles de trabajo (firmware, banco, host, base, worker y lo que no es código), con reglas para que los dos autores no se pisen;
  - diez etapas, de la 0 (comité, protocolo y seguridad de banco) a la 9 (escalera de modelos), cada una con su criterio de "listo". El camino crítico va de los cimientos (build, contratos v1, arnés C↔Python y CI) a la cadena sin hardware, la captura de punta a punta en banco, las compuertas, el piloto y la exploratoria, hasta la evaluación de Mahalanobis;
  - las pruebas técnicas, ubicadas donde destraban: B1 a B7 en banco, el piloto, `schema.sql` contra una base real, el LDLJ contra el paper, las licencias y #11. **B4** (pairing con passkey desde `bleak`) no estaba en los docs;
  - las compuertas G1 a G5 y lo que el diseño deja para la máxima.
- **Decidido con Juan:**
  - las primeras capturas con personas se hacen con el prototipo de banco (Pico 2 W, MPU-6050 y 2 FSR), y CP-39 se decide en paralelo;
  - un autor toma firmware y banco, y el otro host, base y worker.
- **No cambia el diseño:** la plantilla detecta y numera las zancadas en toda captura, y el OTA, la adaptación online, el modo edge, la captura operativa con paridad y el gesto con varios hosts siguen en el plan (etapas 6 a 8).
- **Cuestiones:** CP-18 suma la pregunta de si las pruebas de desarrollo con los autores necesitan aprobación; CP-39 anota que la exploratoria no espera la placa.
- **Archivos:**
  - `docs/plan_implementacion.md` (nuevo);
  - `docs/cuestiones_pendientes.md`;
  - `CLAUDE.md` y `README.md` (punteros al plan);
  - `memoria/memory.md` y `memoria/changelog.md`.

## 2026-11-27 — Propuesta de placa propia (CP-39) y corrección de la guía de alimentación

- **Pedido de Tobías:** diseñar desde cero la placa de la máxima, con 4 FSR, el motor y una alimentación nueva, lo más chica posible, para fabricarla en China y retirarla allá. Antes de diseñarla, definir qué es lo óptimo según el código para la mínima y la máxima.
- **Nuevo `docs/arquitectura/placa_v2_propuesta.md` (propuesta, sin decidir).** Usa el mismo micro y la misma radio que el Pico 2 W, como chips sueltos:
  - RP2350B, con 8 ADC: los 4 FSR van directo, sin el mux de ADR-041;
  - RM2 (CYW43439), con los pines de radio del Pico 2 W, como la placa `pimoroni_pico_plus2_w_rp2350.h` del pico-sdk;
  - flash de 16 MB e ICM-45686 por SPI;
  - cargador BQ25155: power path, ship mode de 10 nA, botón MR, ADC de batería, ≤500 mA;
  - buck-boost TPS63802, riel de los FSR conmutado y motor por MOSFET.

  Fabricación recomendada: JLCPCB, que entrega dentro de China con IVA. El RM2 va por compra global o consignación.
- **Nueva CP-39,** con 8 decisiones abiertas: dónde van la electrónica y la celda, IMU, RP2350B o A, encendido, conector de carga, PSRAM, motor y una sola placa. No se tocó ningún ADR; si se adopta, cambian ADR-026, ADR-030, ADR-035, ADR-041 y SPEC-04.
- **Corrección de `esquema_alimentacion.md`,** verificada en el datasheet del Pico 2 W (RP-008304-DS-2):
  - §6 decía que, con la celda en VSYS, programar con la batería puesta era seguro, y no lo es. D1 sólo bloquea VSYS→VBUS: al enchufar el USB del Pico, el 5 V carga la celda por D1 sin control. El datasheet (§3.5) permite VSYS directo sólo sin USB.
  - Se agregaron el paso 7 de §5 (abrir el switch antes de enchufar el USB) y una nota en §7 que apunta a CP-39.
  - El regulador del Pico 2 W es el RT6154, no el RT6150; se corrigió también en `esquema_alimentacion.mermaid`.
- **Archivos:**
  - `docs/arquitectura/placa_v2_propuesta.md` (nuevo);
  - `docs/arquitectura/esquema_alimentacion.md` y `esquema_alimentacion.mermaid`;
  - `docs/cuestiones_pendientes.md` y `docs/arquitectura/Arquitectura_Sistema_Marcha.md`;
  - `CLAUDE.md`, `README.md`, `memoria/memory.md` y `memoria/changelog.md`.

## 2026-11-27 — Vistas y arquitectura alineadas con los ADR

- **Pedido de Juan:** antes de empezar a programar, ajustar las vistas y la arquitectura a todas las decisiones tomadas (ADR-000 a 064), leyendo todo el repo con subagentes. Las decisiones no se reabrieron: donde un documento contradecía un ADR vigente, se corrigió el documento.
- **Método:** seis subagentes ficharon la bitácora por tramos (decisión vigente, lo que quedó sin efecto, consecuencias declaradas); otros cuatro revisaron las cuestiones y el onboarding, la auditoría del traspaso del 8/11, la investigación y el marco teórico. Después, cuatro auditores (sistema + maestro, firmware, datos/ML, backend + base) propusieron reemplazos literales, y cada uno se verificó contra la bitácora antes de aplicarlo.
- **Correcciones:**
  - **ADR-057 en el ciclo de la clase L:** el maestro §9, la Vista 3, la Vista 4, `ciclo_de_vida_modelos.mermaid` y `src/worker/README.md` decían que la clase L "nunca toca el worker"; ahora dicen que el worker calcula su versión 1 (μ, Σ y T1–T3) con la sesión de calibración y no la reentrena.
  - **Exploratoria = crudo + eventos:** el maestro §7, la Vista 1 §6 y `ciclo_de_vida_modelos.mermaid` dicen que la plantilla detecta los eventos y numera las zancadas en toda captura (ADR-015, ADR-046).
  - **Base:** la ruta del Parquet lleva `{kind}` (`samples`/`sync`, ADR-061) en `schema.sql`, la Vista 4 y ADR-055; `authenticated` tiene `update` en `raw_blobs`, `anomaly_raw_snippets` y `retrain_jobs` (ADR-047: el host inserta y actualiza blobs y jobs; upsert idempotente); `device_status` guarda desde la fase 7; el ER suma `clock_fit_rmse_us`, `retrain_jobs.patient_id` y tres relaciones; "check-out" pasa a "provisioning".
  - **Sesión:** `pipeline_sesion.mermaid` suma la calibración de los FSR y `set_step_thresholds` (ADR-062), el `hw_uid`, el alta sano/afectado y `reference_foot`; `componentes_backend_app.mermaid` suma el canal de estado, el provisioning y el check-in; SPEC-04 ya no fija un warm-up de 2-3 min (gate por temperatura, CP-25).
  - **Varios:** maestro §11 (campos de `patients` y `sessions`), §15 (precisión de sync diferida a la máxima, CP-28) y lista de diagramas; Vista 1 (§ del maestro); `stack_tecnologico.md` (supabase-py también en el host; propósito de la UI); `src/README.md` (host bleak + FastAPI; la sync no se ata a WiFi/BLE); README del host y de la base; set activo completo en la Vista 2; CP-21 en SPEC-08, la Vista 2 y el backlog #11; CP-37 en lugar de χ² como método decidido; regla de ADR-058 de reconstruir el baseline al cambiar un FSR o una plantilla; restos de "roadmap" en la Vista 3, la Vista 4, CP-33 y ADR-029/045; CP-18 apuntaba a un §13 que ya no existe.
  - **LDLJ:** la fórmula de #32-33 (y #47) multiplicaba por el pico en lugar de dividir por su cuadrado y no era adimensional. Se corrigió a la forma de aceleración (LDLJ-A) según el código de los autores (Melendez-Calderon, Shirota y Balasubramanian 2021, `siva82kb/smoothness_from_imu`), con la nota de que falta cotejarla con la ecuación del paper; también en `features_anomaly_detection_stroke.md`.
  - **Bitácora:** el rótulo "(refinamiento)" de ADR-004 y la fila 004 del índice (el backbone es el único mecanismo de sincronización); el Estado de ADR-007 (revisado por ADR-044); notas de precisión en ADR-005 (CP-02 cerrada), ADR-017 (ADR-042), ADR-055 (`kind`) y ADR-063 (`arm()`).
  - **Investigación:** `alineacion_features_algoritmos.md` marcado como histórico; `features_anomaly_detection_stroke.md` con puntero a la Vista 3; `resumen_investigacion.md` remite el umbral a CP-37.
- **Decidido con Juan (2026-11-27):** (1) el pie de referencia llega a la cintura en `arm(session_id, patient_id, mode, reference_foot)` (SPEC-11; nota en ADR-063); (2) #34 usa la forma de velocidad del LDLJ sobre ω (LDLJ-V), porque ω es una velocidad angular; (3) se borran las tres capturas `Untitled diagram-2026-07-16-*.png` de `docs/arquitectura/`: nadie las enlazaba y mostraban TimescaleDB, 3 FSR e Isolation Forest como clase W.
- **Marco teórico** (pedido de Juan en la misma sesión): su cuerpo se conserva como registro de la investigación original (nota inicial; ADR-030 pedía anotar, no reescribir), así que no se borró nada. Se agregaron 19 notas *(Decidido después: … — ADR)* donde describía al proyecto distinto de lo decidido: curva de los FSR, 3-4 FSR y ADC libres, sincronización, limitación frente a Brasiliano (resuelta, como pedía ADR-030), peak force, bloque E, 41 features, umbral, ~100 zancadas, dónde aprende el modelo, <50 ms e "íntegramente edge", feedback por zancada y por intensidad, y validación contra gold standard. La nota inicial avisa que están.

## 2026-11-08 — Se descarta el cronograma

- **Decisión de Juan:** `docs/cronograma.md` se borra y no se reemplaza. La idea eran fechas aproximadas, pero el cronograma terminó cambiando cómo funciona el sistema. Desde ahora no hay cronograma ni fechas: las cosas salen cuando tengan que salir. Un plan de fechas no puede cambiar decisiones de código, de funcionamiento ni de producto; eso se decide sólo con un ADR.
- **Cuándo entró:** en `e1f40f5`, la primera tanda del 8/11 (sesión de Juan). Lo siguieron `e17b44f`, donde ADR-062 y SPEC-11 lo usaron para pasar la detección de pasos a Python, y en la compu de Tobías `9d01824`, `9915e02` (lo confirmó) y `69f281d` (el traspaso de la auditoría, armado sobre el recorte de alcance).
- **Qué se deshace:**
  - **La detección de eventos y la numeración de zancadas vuelven a la plantilla en toda captura**, como decidieron ADR-015 (16/7), ADR-038 (18/8) y ADR-046 (17/10) y como dice la Vista 1 §6. La interfaz manda los umbrales de ADR-062 a las plantillas en todas las sesiones: ADR-062 punto 4 (con nota de corrección), SPEC-01, SPEC-11 (`set_step_thresholds`) y la fase 5 de la Vista 4.
  - **El recorte de alcance:** el OTA, la adaptación online, el modo edge con snippets, las features del micro con sus tests de paridad y el emparejamiento con gesto y varios hosts vuelven a ser parte del diseño, como dicen ADR-012/052, ADR-043, ADR-005 rev c, ADR-018/021 y ADR-028. Desaparecen el "demostrador del borde opcional", los pacientes opcionales, las fases, los hitos, las fechas y la de entrega.
  - **Las referencias al cronograma** en `CLAUDE.md`, `README.md`, `docs/objetivos.md`, el maestro (sin "próximo paso: roadmap"), CP-33, CP-37, CP-38, ADR-057, ADR-058 y `memoria/memory.md`.
- **Qué queda, porque lo decidieron Juan y Tobías aparte del cronograma:** la validación contra una referencia no se hace por ahora, porque no hay acceso al MoCap (CP-33, `objetivos.md`), y la curva fuerza–cuentas de los FSR tampoco (ADR-058).
- **Emparejamiento BLE:** Juan confirmó ADR-028 tal cual, con el gesto.
- **Auditoría del traspaso:** de sus cuatro puntos, el 1, el 3 y el 4 ya estaban decididos (ADR-015/046, ADR-042 y ADR-028) y el 2 se descartó. `memoria/traspaso_2026-11-08_auditoria/README.md` queda marcado como obsoleto; la carpeta sigue como registro.
- **Archivos:** `docs/cronograma.md` (borrado) · `CLAUDE.md` · `README.md` · `docs/objetivos.md` · `docs/arquitectura/Arquitectura_Sistema_Marcha.md` · `docs/cuestiones_pendientes.md` · `docs/decisiones/bitacora_decisiones.md` · `docs/arquitectura/vistas/2_specs_algoritmos_firmware.md` · `docs/arquitectura/vistas/4_vista_backend_app.md` · `memoria/memory.md` · `memoria/traspaso_2026-11-08_auditoria/README.md`.

## 2026-11-08 — Cronograma confirmado

- `docs/cronograma.md` deja de ser propuesta: lo confirmaron Juan y Tobías (el OK de Juan lo transmitió Tobías), con la validación contra una referencia ya pasada a trabajo futuro. Cambian el encabezado y la §4 del cronograma, el *Estado actual* de `CLAUDE.md` y `memoria/memory.md`.

## 2026-11-08 — Vista 4 §1.5: las tablas de series son cinco

- La Vista 4 §1.5 decía "las cuatro tablas de series" y no nombraba `device_status`, que ADR-059 sumó como serie particionada. Ahora dice cinco, como `src/db/schema.sql` y la §1.1 de la misma vista. Archivo: `docs/arquitectura/vistas/4_vista_backend_app.md`.

## 2026-11-08 — Cierre de la revisión: ADR-062 a 064, CP-31/36/38 resueltas y la validación a trabajo futuro

Dos tandas del mismo día. La primera, en la sesión de Juan (commit `e17b44f`), se cortó por el límite de uso antes de registrar el cambio y de actualizar cuestiones, cronograma y contadores; la segunda, en la de Tobías, la completó.

- **ADR-062 — umbrales del detector de pasos:** dos poses guiadas por la interfaz en cada sesión (sentado con los pies en el aire → cero de cada FSR y bias del giro; parado quieto → carga de pie, gravedad y alineación anatómica). `F_on` = cero + 15 % y `F_off` = cero + 10 % de la diferencia —Juan subió 5 puntos los valores propuestos—, ajustables en el piloto; se guardan en `sessions.fsr_calibration`. Cierra CP-31 y la parte de umbrales de CP-35.
- **ADR-063 — tipo de sujeto y pie de referencia:** la interfaz registra sano (prueba) o afectado y el lado afectado (`patients.cohort`, CHECK que exige el lado sólo si es afectado, `create_patient()` con los dos datos); el pie de referencia del emparejado es el afectado —en los sanos, el izquierdo— y se copia en `sessions.reference_foot`.
- **ADR-064 — emparejado izquierda–derecha (Tobías confirmó la propuesta):** cada zancada del pie de referencia se empareja con la del otro pie cuyo IC cae adentro; sin par, ambigua o con pausa → no hay ciclo y la zancada queda marcada. Las features de cada pie se calculan siempre; las bilaterales sólo con par, nunca con un 0 de relleno (se leería como simetría perfecta); la zancada con pausa no deja números. Arranque e IC de baja confianza: marcadas y fuera del baseline y del entrenamiento. **Precisión de Tobías:** `no_crossover` entra al baseline, porque en un paciente que nunca pasa la carga al antepié es su marcha habitual. Ventanas sobre las últimas N zancadas válidas, "sin dato" hasta juntar N. Cierra CP-36.
- **Notas en ADR anteriores:** ADR-058 (la curva fuerza–cuentas queda como trabajo futuro) · ADR-061 (la cintura escribe la hora del beacon en el último paso antes de lwIP; la demora de la radio se mide con el registro de beacons, comparando lo que recibió cada pie) · ADR-021 (funciones de features puras, para que el test de paridad corra el C en CI; cierra CP-38) · ADR-063 (su punto 4 lo resuelve ADR-064).
- **La validación contra una referencia pasa a trabajo futuro (Tobías):** no hay acceso al MoCap del ITBA y no hace falta para programar. El objetivo de mínima 2 del anteproyecto queda cubierto en su parte de protocolo (ADR-060, ADR-062), sin la validación. Cambian CP-33, el cronograma (§3, §4, fases 0, 2, 3 y 4, Gantt, hitos y riesgos) y una nota en `objetivos.md` §7.
- **Cuestiones:** CP-31, CP-36 y CP-38 pasan a Resueltas; CP-35 queda sólo con la normalización entre sensores (no frena el código: se aplica offline); notas en CP-28 (hora del beacon) y CP-33 (validación). Quedan **13 abiertas** y **25 resueltas**. En el cronograma, la fase 0 sólo tiene que cerrar la normalización de CP-35, y CP-37 queda en la fase 4, como ya decía su fila.
- **Cronograma:** Tobías dio el OK, con la validación ya pasada a trabajo futuro; falta el de Juan. Cambian el encabezado y la §4 del cronograma, `CLAUDE.md` y `memory.md`.
- **Archivos — sesión de Juan (`e17b44f`):** `docs/decisiones/bitacora_decisiones.md` (ADR-062, ADR-063, índice, notas) · `src/db/schema.sql` · `docs/arquitectura/esquema_base_de_datos.mermaid` · `docs/arquitectura/pipeline_sesion.mermaid` · `docs/arquitectura/calibracion_baseline.mermaid` · `docs/arquitectura/vistas/2_specs_algoritmos_firmware.md` (SPEC-01, 04, 05, 10, 11) · `docs/arquitectura/vistas/2_vista_firmware.md` · `docs/arquitectura/vistas/4_vista_backend_app.md`. **Sesión de Tobías:** `docs/decisiones/bitacora_decisiones.md` (ADR-064, índice, nota en ADR-063) · `docs/arquitectura/vistas/2_specs_algoritmos_firmware.md` (SPEC-05, SPEC-09) · `docs/arquitectura/vistas/3_vista_datos_ml.md` (§5) · `docs/cuestiones_pendientes.md` · `docs/cronograma.md` · `docs/objetivos.md` · `CLAUDE.md` · `README.md` · `memoria/memory.md` · `memoria/changelog.md`.

## 2026-11-08 — Decisiones de la revisión previa a implementar (ADR-057 a 061; CP-35 a CP-38)

Juan respondió, punto por punto, la explicación de las 11 decisiones de diseño que dejó la revisión del 2026-10-17. Antes de escribir se verificó que nada estuviera decidido en otra parte: no hay otras ramas (ni locales ni en GitHub) y en las otras sesiones de la tesis sólo aparece la discusión de CP-28 del 2026-10-17, que trataba de medir la precisión y quedó diferida.

- **ADR-057 — arranque de un paciente nuevo:** la verificación "modelo = paciente" rige sólo si la sesión puntúa (edge); las capturas arrancan sin modelo, y el primer modelo y sus umbrales los calcula el worker con la calibración (versión 1).
- **ADR-058 — FSR en cuentas del ADC, sin curva de fuerza por ahora** (decisión de Juan: no hay curvas). Las features de tiempo no cambian; las de amplitud quedan en cuentas; las comparaciones entre sensores se sesgan; **cambiar un FSR o una plantilla obliga a rehacer el baseline**; las salidas que necesitan fuerza (WBA, % del peso) no están disponibles.
- **ADR-059 — ajustes del esquema y los contratos:** `public.create_patient()` (el host no podía dar de alta pacientes por la RLS; `authenticated` pierde el INSERT directo) · `feedback_source` pasa a nombrar el tipo de detector, con una sola versión `active` por paciente y algo · `session_models`, `models.source_session_id` y `sessions.feedback_config_id` · tabla `device_status` (canal de estado, particionada) · `provision()` con lista de modelos, un par de slots por modelo · `devices.hw_uid`.
- **ADR-060 — calibración de ~200 zancadas por pie.** Juan pidió chequear la cuenta: una simulación con datos sintéticos confirmó que con 100 zancadas y 45 features una zancada normal sale 1,9 veces más lejos de lo que debería y el umbral χ² del 99 % marca como raras el 70 % de las zancadas normales; con 200 zancadas y ~20 features, 3,8 %. Alcanza si Mahalanobis usa unas 20 features (lo que dejará la selección #12).
- **ADR-061 — registro de la sincronización y WiFi sin ahorro de energía:** cada plantilla reporta los beacons recibidos y sus correcciones, que el host guarda (`raw_blobs.kind = 'sync'`); y las tres placas llaman a `cyw43_wifi_pm(&cyw43_state, CYW43_NONE_PM)`. **Verificado en el código de `cyw43-driver`:** `cyw43_wifi_set_up()` aplica `CYW43_DEFAULT_PM` = `CYW43_PERFORMANCE_PM` (ahorro PM2, 200 ms) al levantar la primera interfaz.
- **Cuestiones nuevas:** CP-35 (umbrales del detector y normalización de los FSR, con la propuesta de dos poses por sesión), CP-36 (regla de emparejado izquierda↔derecha, con propuesta), CP-37 (método del umbral de Mahalanobis), CP-38 (arnés de tests C↔Python, sólo para el demostrador). **CP-33:** la alineación con el MoCap queda diferida —no hay acceso al sistema del ITBA por ahora— y la calibración pasa a ~200 zancadas. Notas en CP-22, CP-28 y CP-31. Quedan **16 abiertas** y **22 resueltas**.
- **Cronograma:** la §3 marca el estado de cada decisión; sin acceso al MoCap, la validación queda "contra una referencia, si se consigue", con alternativas más simples en los riesgos.
- **Notas en ADR anteriores:** 004, 011, 027, 042, 043, 047, 052 y 055.
- **Archivos:** `docs/decisiones/bitacora_decisiones.md` (ADR-057 a 061, índice, notas) · `src/db/schema.sql` · `docs/arquitectura/esquema_base_de_datos.mermaid` · `docs/arquitectura/pipeline_sesion.mermaid` · `docs/arquitectura/calibracion_baseline.mermaid` · `docs/arquitectura/vistas/1_vista_sistema.md` · `docs/arquitectura/vistas/2_vista_firmware.md` · `docs/arquitectura/vistas/2_specs_algoritmos_firmware.md` (SPEC-01, 05, 09, 11) · `docs/arquitectura/vistas/3_vista_datos_ml.md` · `docs/arquitectura/vistas/3_analisis_features_y_algoritmos.md` · `docs/arquitectura/vistas/4_vista_backend_app.md` · `docs/arquitectura/Arquitectura_Sistema_Marcha.md` · `docs/cuestiones_pendientes.md` · `docs/cronograma.md` · `docs/investigacion/pinout_pico2.md` · `docs/investigacion/fundamento_dft_ihr.md` · `src/db/README.md` · `CLAUDE.md` · `README.md` · `memoria/memory.md` · `memoria/changelog.md`.

## 2026-11-08 — Cronograma hasta el 1/3/2027 y contradicciones corregidas

A pedido de Juan, después de la revisión completa del repo del 2026-10-17 (hecha en chat, sin editar): reprogramar con entrega el **1 de marzo de 2027** y corregir las contradicciones entre documentos que encontró la revisión. Se verificó antes de editar que `HEAD` coincidía con `origin/master`.

- **`docs/cronograma.md` (nuevo, propuesta a confirmar):** reemplaza el calendario del anteproyecto (seis fases, abr–nov 2026), que queda como registro (ADR-030), y hace de roadmap. Compara el plan original con lo hecho, lista lo que falta, fija el **alcance** (entran los objetivos de mínima del anteproyecto; demostrador del borde opcional con go/no-go el 22/1; OTA, adaptación online, edge completo, PCB nuevo y bloques E/I en el micro, a trabajo futuro), el calendario por fases, dos Gantt (proyecto completo y detalle), hitos y riesgos. Camino crítico: protocolo + comité de ética el 20/11 → software para capturar (M1, 18/12) → capturas 11/1–7/2 → resultados 14/2 → revisión de tutores → entrega.
- **Contradicciones corregidas (sin decisiones nuevas):** el IC como "refinamiento de sync" (SPEC-01, Vista 2 §3, maestro §15) → emparejado de zancadas sobre el reloj ya sincronizado (ADR-004) · "la clase L no viaja por OTA" (maestro §9, Vista 3 §2 y §6, Vista 4 §6; nota en ADR-011) → baja en cada provisioning por el protocolo de OTA, lo que no tiene es worker · `diagrama_arquitectura.mermaid`: eventos y features por TCP, no UDP (ADR-050), e IC/TO/MS · Vista 2: OTA a las plantillas por TCP desde la cintura · maestro §15: A/B del bootrom, sin bootloader propio · maestro §0 y Vista 3: el esquema lo definen las migraciones (ADR-045) · caudal BLE "en uso" (maestro §5, Vista 1 §3.2 y §4) · 3º/4º FSR con mux (Vista 1 §1, `pinout_pico2.md` reescrito, con la nota de GP29/VSYS) · `imufusion` y los 8 canales (SPEC-04, satélite de análisis; nota en ADR-020) · "8 fases" → 9, de la 0 a la 8 (Vista 4, SPEC-11, índice de ADR-043, memoria) · índice de ADR-043 (el check-out que la rev eliminó) e índice de ADR-017 · notas en ADR-000 y ADR-023; referencias de ADR-024 · la fase 5 del pipeline calibra también la IMU de la cintura (Vista 4 §4.1, `pipeline_sesion.mermaid`) · SPEC-09: "riesgo" sólo por T3 mientras no haya indicadores de caída activos · `resumen_investigacion.md`, `marco_teorico/README.md`, `decisiones/README.md` y `esquema_alimentacion.md` al día · "tesis de maestría" → Proyecto Final de Carrera de Bioingeniería (ITBA, 16.30), según el anteproyecto.
- **Pendientes huérfanos reubicados:** la confirmación del motor (ERM o LRA, tensión nominal) pasa a **CP-01**; la validación de que el patrón "riesgo" no sobresalte ni desestabilice pasa a **CP-33** (SPEC-09 y ADR-027 los colgaban de CP-04, que es seguridad de datos y está resuelta).
- **CP-21 actualizada con un dato verificado:** el issue #18 de `pico-tflmicro` que cita ADR-020 se cerró como resuelto el 27/12/2024 (el mantenedor confirmó que corre en RP2350); el README del repo sigue nombrando sólo el RP2040, así que la prueba de banco sigue valiendo. Maestro §15 y `CLAUDE.md` al día.
- **Sin registrar todavía:** las 11 decisiones de diseño que quedan (§3 del cronograma) se le explicaron a Juan en llano; quedan para registrarlas como CPs si él lo confirma. Cuestiones: siguen **12 abiertas** y **22 resueltas**.
- **Archivos:** `docs/cronograma.md` (nuevo) · `docs/cuestiones_pendientes.md` (CP-01, CP-21, CP-33) · `docs/decisiones/bitacora_decisiones.md` (índice de 017 y 043; notas en ADR-000, 011, 020, 023, 027; referencias de ADR-024) · `docs/decisiones/README.md` · `docs/arquitectura/Arquitectura_Sistema_Marcha.md` · `docs/arquitectura/vistas/1_vista_sistema.md` · `docs/arquitectura/vistas/2_vista_firmware.md` · `docs/arquitectura/vistas/2_specs_algoritmos_firmware.md` · `docs/arquitectura/vistas/3_vista_datos_ml.md` · `docs/arquitectura/vistas/3_analisis_features_y_algoritmos.md` · `docs/arquitectura/vistas/4_vista_backend_app.md` · `docs/arquitectura/diagrama_arquitectura.mermaid` · `docs/arquitectura/pipeline_sesion.mermaid` · `docs/arquitectura/esquema_alimentacion.md` · `docs/investigacion/pinout_pico2.md` · `docs/investigacion/resumen_investigacion.md` · `docs/marco_teorico/README.md` · `CLAUDE.md` · `README.md` · `memoria/memory.md` · `memoria/changelog.md`.

## 2026-10-17 — Contratos de interfaz (ADR-050 a 056; cierra CP-34) y CP-28 diferida a la máxima

Decisiones de Juan del 2026-10-17, después de la explicación desde cero de CP-34 y CP-28. En CP-34 se aceptaron las siete opciones recomendadas; Juan pidió que cada ADR deje en su apéndice qué es cada cosa, por qué se eligió y la explicación tal como se dio.

- **ADR-050 — mensajes (a):** Protocol Buffers. Un `mensajes.proto` en `shared/` genera el C (nanopb, sin memoria dinámica) y el Python; reglas de evolución (números de campo fijos y nunca reutilizados, campos nuevos opcionales, significado nuevo = mensaje nuevo); test de ida y vuelta en CI. La muestra sigue en sus 39 B fijos. Tabla de qué canal lleva cada mensaje: los eventos y vectores de las plantillas van por TCP, porque son la identidad de la zancada.
- **ADR-051 — BLE (b):** servicio propio con una característica por canal (`stream`, `zancadas`, `estado`, `control`, `ota`) + *Battery* y *Device Information*; muestras de a 4 por notificación (156 B); cabecera común de fragmentación; control y estado con prioridad sobre el stream; el contrato es el `.gatt` de BTstack.
- **ADR-052 — OTA (c):** protocolo propio de cinco pasos (aviso, pedazos con offset, acuses con retoma, SHA-256 de lo escrito en flash, conmutación), igual para modelos y firmware; el firmware usa las **particiones A/B y el arranque a prueba del bootrom del RP2350** (`explicit_buy`), sin bootloader propio; *store-and-forward* de la cintura a las plantillas; sólo fuera de sesión; prueba obligatoria antes de sellar. **Precisa ADR-012.** Queda a verificar en el datasheet la semántica exacta del arranque a prueba.
- **ADR-053 — artefactos (d):** sobre común: cabecera fija (tipo, `model_id`, `patient_id`, versión, `feature_set_version`, largo) + contenido por tipo (μ/Σ⁻¹, tablas de árboles, flatbuffer tal cual; la normalización viaja adentro) + SHA-256 al final. La misma huella en el registry, el OTA y la flash; el estado de clase L vuelve en el mismo sobre. Arregla la referencia rota de SPEC-11 al "formato de slot de SPEC-08".
- **ADR-054 — catálogo (e):** `features.toml` + tabla de C generada (CI verifica que coincida); el set activo viaja como lista de ids en `provision()`. **Precisa ADR-021** ("JSON/TOML" → TOML).
- **ADR-055 — crudo (f):** Parquet por sesión, equipo y tramo de unos minutos (5 min sugerido); columnas = el paquete tal cual (enteros) + escalas en los metadatos; zstd; ruta `raw/{patient_id}/{session_id}/{equipo}/{tramo}.parquet`; `raw_blobs` idempotente por tramo.
- **ADR-056 — hora (g):** `t_device` es la cuenta de la cintura; el host la traduce a UTC con una recta (desfase + deriva) ajustada con intercambios de hora cada ~10 s, al estilo NTP; guarda la recta final en `sessions` y conserva `t_device` en el crudo y en `gait_events`. No es CP-28.
- **Tres detalles derivados, señalados a Juan para revisar:** los mensajes por zancada de las plantillas van por TCP; `gait_events.t_device` como ancla exacta con el crudo; unicidad de `raw_blobs` por tramo (con `device_id` obligatorio).
- **CP-28 diferida a la máxima** (Juan): en la mínima se asume que el error de sync no afecta las features (riesgo aceptado). La fase 6 verifica que la sincronización esté activa, sin umbral numérico; el canal de estado sigue publicando el error estimado. La explicación en llano (relojes por teléfono, los tres momentos en que se aplicaría, opciones ≤1/≤5/≤0,1 ms) quedó como **apéndice de ADR-004**.
- **Esquema:** `sessions.clock_t0_device`, `clock_t0_utc`, `clock_drift_ppm`, `clock_fit_rmse_us`; `gait_events.t_device`; `raw_blobs.chunk_index` + unicidad + `device_id not null`; `models.artifact_format` con CHECK `envelope_v1`.
- **Cuestiones:** CP-34 → Resueltas; CP-28 sigue abierta, diferida. Quedan **12 abiertas** y **22 resueltas**.
- **Archivos:** `bitacora_decisiones.md` (ADR-050 a 056 + índice; apéndice CP-28 en ADR-004; notas en ADR-003, 008, 012, 021 y 043; punto 4 de ADR-048) · `src/db/schema.sql` · `esquema_base_de_datos.mermaid` · `pipeline_sesion.mermaid` · `vistas/1_vista_sistema.md` (§4 contratos y canales, §5 hora y CP-28) · `vistas/2_vista_firmware.md` (§1, §8) · `vistas/2_specs_algoritmos_firmware.md` (SPEC-08, SPEC-11) · `vistas/3_vista_datos_ml.md` · `vistas/3_analisis_features_y_algoritmos.md` · `vistas/4_vista_backend_app.md` (§1.4, §4, §4.1, §4.2, §6) · `stack_tecnologico.md` · `Arquitectura_Sistema_Marcha.md` (transporte, OTA) · `cuestiones_pendientes.md` · `src/firmware/README.md` · `src/host/README.md` · `src/worker/README.md` · `src/db/README.md` · `CLAUDE.md` · `README.md` · `memory.md` · `changelog.md`.

## 2026-10-17 — Crudo de la cintura y bordes de la sesión (ADR-048 y ADR-049; cierra CP-30)

Decisiones de Juan del 2026-10-17, tras la explicación de opciones del relevamiento pre-implementación.

- **ADR-048 — el crudo de la cintura se graba en las capturas (opción A; resuelve la parte de la cintura de CP-33).** En exploratoria y operativa la cintura emite su propio stream con el paquete de 39 B de las plantillas, los FSR en cero. Aclaración de Juan que el ADR deja escrita: *crudo* no es la salida tal cual del sensor, sino la señal post-AHRS de ADR-042 (aceleración lineal xyz sin gravedad, giro xyz y ángulos). El caudal BLE pasa de ~7,8 a ~11,7 KB/s durante las capturas, a validar junto con la coexistencia. Sin ese crudo, el bloque I (tronco) no se hubiera podido explorar con ningún dataset.
- **ADR-049 — la sesión ante cortes y reinicios (cierra CP-30).** **Mínima, opción A:** un corte (BLE con el host, pérdida de una plantilla o reinicio de un micro) cierra la sesión con su `end_reason`; para seguir se abre otra, que puede apuntar a la anterior con `continues_session_id`. **Máxima, opción B — decidida, se implementa más adelante:** la cintura sostiene la sesión ante cortes de enlace, guarda lo que no puede mandar y lo reenvía sin duplicar; un reinicio abre una sesión de continuación. Una sesión que nadie cerró la cierra el host (`unclean`). La restricción de contadores que ADR-046 había anotado deja de aplicar: tras un reinicio nunca se retoma la misma sesión. El heartbeat cintura→plantillas pasa a ser necesario.
- **CP-33:** el protocolo de captura **no bloquea el código** (Juan): se define antes de la primera captura con personas.
- **Pendientes de decisión:** **CP-34** (contratos de interfaz) y **CP-28** (número de sync), re-explicadas desde lo básico a pedido de Juan.
- **Cuestiones:** CP-30 → Resueltas. Quedan **13 abiertas** y **21 resueltas**.
- **Archivos:** `bitacora_decisiones.md` (ADR-048 y 049 + índice; nota en ADR-046) · `src/db/schema.sql` (`sessions.end_reason`, `sessions.continues_session_id`) · `esquema_base_de_datos.mermaid` · `vistas/1_vista_sistema.md` (§1, §3.2, §4) · `vistas/2_vista_firmware.md` (§1, §7) · `vistas/2_specs_algoritmos_firmware.md` (SPEC-10, SPEC-11) · `vistas/4_vista_backend_app.md` (§1.4, §1.6, §4.1) · `Arquitectura_Sistema_Marcha.md` (caudal) · `esquema_alimentacion.md` (heartbeat) · `cuestiones_pendientes.md` · `CLAUDE.md` · `README.md` · `memory.md` · `changelog.md`.

## 2026-10-17 — Documentación vieja corregida antes de implementar

Con el OK de Juan, se corrigió lo que el relevamiento detectó y que van a leer los agentes que implementen.

- **`src/firmware/README.md` y `src/worker/README.md` reescritos** con la arquitectura vigente. Decían 3 FSR, detección sólo de IC, features por-pie calculadas en la cintura, clases `L/E/W` sin la H, PyTorch, Isolation Forest como clase W y un worker que reentrena "E y W". Ahora remiten a las SPECs, a ADR-042/043/046 y a **CP-34** (contratos de interfaz) como pendiente.
- **`docs/descripcion_proyecto.md` marcado como histórico** con el criterio de ADR-030 (como el anteproyecto): no se actualiza y, ante discrepancia, manda la arquitectura. El encabezado lista las diferencias principales (una sola plantilla con todo on-device, FSR medial/lateral, eventos por IMU, "< 50 ms", warm-up de 3 s, validación no ratificada → CP-33). No se borró: ADR-011 lo cita. Ahora figura en la estructura del repo de `CLAUDE.md`.
- **Restos menores:** la Vista 3 todavía presentaba `imufusion` como "re-extracción desde crudo, condicional" (ADR-042 lo dejó sin ese uso); `objetivos.md` decía "taxonomía L/E/W"; el encabezado de la bitácora pedía mantener el "Resumen de decisiones" del maestro, que ADR-039 eliminó.
- **Archivos:** `src/firmware/README.md` · `src/worker/README.md` · `docs/descripcion_proyecto.md` · `vistas/3_vista_datos_ml.md` · `objetivos.md` · `bitacora_decisiones.md` (encabezado) · `CLAUDE.md` · `changelog.md`.

## 2026-10-17 — Relevamiento de lo pendiente antes de implementar: CP-33 y CP-34

A pedido de Juan: verificar qué cuestiones o decisiones quedan antes de empezar a implementar código, base y arquitectura. Se recorrieron las cuestiones abiertas, los "pendiente" de las cuatro vistas, el stack, los README de `src/`, el marco teórico y los documentos fuera del orden de lectura.

- **CP-33 (nueva) — protocolo de captura y validación.** La arquitectura dice *cómo* se captura pero no *con quién, cuántos, qué tareas y contra qué referencia*. El marco teórico §10.5 propone tres niveles (sanos contra *gold standard*; anomalías inducidas en sanos; piloto clínico) y nunca se ratificó. Define el primer hito del roadmap y el alcance del trámite de ética. Suma dos preguntas que no estaban: si se graba el crudo del IMU de la cintura (sin él no se puede explorar el bloque I después) y la captura piloto que ADR-042 pide para fijar `β`.
- **CP-34 (nueva) — contratos de interfaz.** Está definido *qué* viaja entre firmware, host, worker y base, pero no *cómo*: serialización y versionado de los mensajes, GATT, protocolo del OTA, formato de los artefactos, formato del catálogo (ADR-021 dejó "JSON/TOML"), esquema del Parquet y **la base de tiempo `t_device` → UTC**, que nadie definió. Hace falta antes de que dos personas codifiquen en paralelo.
- **CP-18 ampliada:** además de la gobernanza de datos, es la compuerta de toda captura con personas, incluidos los voluntarios sanos; conviene iniciar el trámite en paralelo.
- **Sin decisiones tomadas:** sólo se registran. Abiertas: **12 → 14**.
- **Detectado, sin corregir todavía** (espera el OK de Juan): `src/firmware/README.md` y `src/worker/README.md` describen un sistema anterior (3 FSR, sólo IC, clases `L/E/W`, PyTorch, Isolation Forest como W); `docs/descripcion_proyecto.md` es una descripción previa a la arquitectura, fuera del orden de lectura, que la contradice en varios puntos (todo on-device, FSR medial/lateral, eventos por IMU, "latencia < 50 ms"); quedan restos menores en la Vista 3 (`imufusion`), en `objetivos.md` (`L/E/W`) y en el encabezado de la bitácora (menciona el "Resumen de decisiones" que ADR-039 eliminó).
- **Archivos:** `cuestiones_pendientes.md` · `CLAUDE.md` · `README.md` · `memory.md` · `changelog.md`.

## 2026-10-17 — Rediseño de la base: particionado nativo, migraciones, identidad de las series y exposición por la API (ADR-044 a 047; cierra CP-23, CP-26 y CP-29)

Decisiones confirmadas por Juan el 2026-10-17, tras la explicación del 2026-10-11 (problema, opciones y lo que hace la industria). Se resolvieron juntas porque tocan las mismas tablas y vencen antes de la primera captura.

- **ADR-044 — series sin TimescaleDB (cierra CP-26).** Supabase deprecó `timescaledb` en Postgres 17, y la edición que ofrecía (Apache 2) **nunca tuvo** continuous aggregates, compresión ni políticas de retención: Timescale sólo aportaba el particionado. Pasa a **particionado nativo + `pg_partman` + `pg_cron`**, con particiones **mensuales por inicio de sesión** (`session_started_at`): la sesión queda entera, el reenvío no duplica y las FK entre series comparten el valor. Sin retención automática; el archivo en frío queda como **CP-32** (máxima). Revisa la capa de series de ADR-007 y reemplaza el punto 3 de ADR-031 (continuous aggregates → vistas materializadas o tablas de resumen, cuando exista el dashboard).
- **ADR-045 — migraciones (cierra CP-23).** CLI de Supabase con el proyecto en `src/db/supabase/`; cada cambio es una migración nueva que **aplica CI desde `master`** (base efímera → migraciones → pgTAP → chequeo del snapshot → `db push`). Una migración aplicada no se edita; la base remota no se toca a mano. **`schema.sql` pasa a ser un snapshot generado** (revisa ADR-037): hoy recibió su última edición a mano y el día que se cree la base pasa a ser la migración base. Descartados el esquema declarativo `pg-delta` (experimental y sin las particiones de `pg_partman`), sqitch/Flyway y los scripts a mano. Regla nueva en `CLAUDE.md` §4 para migraciones de las dos computadoras.
- **ADR-046 — identidad de las series (cierra CP-29).** **La zancada es una entidad** (`strides`) numerada en el borde: `stride_seq` (plantilla, por pie) y `cycle_seq` (cintura, ciclo bilateral), desde `arm()`. Eventos, vectores y scores se identifican con esos números y se vinculan con **FK reales**; toda fila de las series lleva `patient_id` e inicio de sesión garantizados por una FK compuesta a `sessions`. **Ingesta idempotente** por *upsert*. Suma `flags` (SPEC-01/02 los emitían y la base no tenía dónde guardarlos). Dos efectos: **CP-30** suma la restricción de no reiniciar los contadores si se retoma una sesión; y un **modelo global no puede dejar scores** (la FK de ADR-043 se aplica siempre — se anotó la precisión en ADR-043).
- **ADR-047 — exposición por la Data API.** Supabase dejó de dar grants automáticos a las tablas nuevas (proyectos nuevos desde el 30/05/2026; todos desde el 30/10/2026), y `schema.sql` no tenía ningún `GRANT`: el host y el worker, que usan `supabase-py`, hubieran fallado en la primera escritura. Ahora: matriz de **grants explícitos** (`anon` nada, `authenticated` no borra, `service_role` todo), **RLS en todas las tablas** —incluidas `devices`, `model_deployments` y `firmware_images`, que no tenían y dejaban escribir imágenes de OTA a cualquier autenticado—, **particiones cerradas** (`private.secure_partitions()`), la función de las políticas en el esquema **`private`** (antes `public.has_patient_access()`, invocable por la API) y una **suite mínima de pgTAP** en CI. Extiende ADR-032.
- **`src/db/schema.sql` reescrito** con todo lo anterior (todavía sin correr contra una base: se valida al crear la migración base). **ER** rehecho: suma `strides`, `patient_access` y `feedback_config`, y corrige restos viejos (`mode` de dos valores, eventos sin MS, clases sin H, `inference_target` con `micro`).
- **Firmware:** SPEC-01 (el evento sale con `stride_seq`), SPEC-02 (definición de la zancada y su número), SPEC-05 (`cycle_seq` en la cintura), SPEC-11 (`arm()` reinicia los contadores; restricción si se re-arma la misma sesión).
- **De paso, restos viejos corregidos:** `src/README.md` decía PyTorch (descartado por ADR-022) y clases `L/E/W`; `stack_tecnologico.md` y `README.md` todavía presentaban `imufusion` como necesario para re-extraer features (ADR-042 lo dejó sin ese uso); `diagrama_arquitectura.mermaid` decía que el worker entrena E/W (es E/H/W); el §16 del maestro listaba "7 abiertas" del 2026-08-18 (con CP-08, ya resuelta): se reemplazó por un puntero.
- **Cuestiones:** CP-23, CP-26 y CP-29 → Resueltas; **CP-32** nueva (archivo en frío de las series, máxima); CP-30 actualizada. Quedan **12 abiertas** y **20 resueltas**.
- **Requisito operativo verificado:** en la computadora de Juan hay Docker pero no la CLI de Supabase. **Falta crear la base** (`supabase init`, migración base, suite pgTAP, script del snapshot, workflow de CI) **antes de la primera captura**.
- **Archivos:** `bitacora_decisiones.md` (ADR-044 a 047 + índice; notas en ADR-007, 031, 037 y 043) · `src/db/schema.sql` · `src/db/README.md` · `src/README.md` · `esquema_base_de_datos.mermaid` · `componentes_backend_app.mermaid` · `diagrama_arquitectura.mermaid` · `vistas/4_vista_backend_app.md` (§1, §1.1, §1.2, §1.5-§1.7 nuevas, §2, §4.1) · `vistas/1_vista_sistema.md` (§2, §4, §6) · `vistas/2_vista_firmware.md` (§3) · `vistas/2_specs_algoritmos_firmware.md` (SPEC-01, 02, 05, 11) · `Arquitectura_Sistema_Marcha.md` (§3, §10, §11, §12, §15, §16) · `stack_tecnologico.md` · `cuestiones_pendientes.md` · `CLAUDE.md` · `README.md` · `memory.md` · `changelog.md`.

## 2026-10-11 — Cabos sueltos: `filesClaude/` duplicada, CP-27 cerrada y el paquete es de 39 B, no de 35

- **`filesClaude/` es una copia exacta** de `docs/investigacion/papers/`: los 23 archivos (22 notas + índice) son **idénticos byte a byte** (SHA-256) a los que están en el repo desde el 2026-07-16. Entró en el commit `2c4c121` ("changes"). Se borra; no se pierde nada. Para que no se repita, la nota de `docs/investigacion/00_INDICE.md` —que decía *"si no están presentes en `papers/`, pueden subirse manualmente"*— ahora dice que **están ahí**.
- **CP-27 pasa a Resueltas.** `t_device` en `uint64` estaba decidido desde la revisión del 2026-08-22 (Vista 1 §4, changelog, `CLAUDE.md`), pero la fila seguía en Abiertas, describiendo el problema como si no tuviera solución. Abiertas: **15 → 14**; Resueltas: **16 → 17**.
- **ADR-042 no registraba esa decisión.** `CLAUDE.md`, el changelog y el mensaje del commit `d727425` la atribuían a ADR-042, pero el texto del ADR no mencionaba `t_device`. Se agrega como **punto 6**, con la fecha de agregado.
- **El paquete es de 39 B, no de 35.** Los 35 B incluían la orientación (+6) pero **no** el `uint64` (+4): `device_id` 1 + `seq` 4 + `t_device` 8 + `lin_accel` 6 + giro 6 + orientación 6 + FSR 8 = **39 B** → **~7,8 KB/s** las dos plantillas y **~6,7 GB/mes** a 8 h/día (~20 GB a 24 h). La entrada del 2026-08-22 de este changelog decía *"29 → 35 B (+6 orientación, +4 reloj)"*: la suma de esa frase da 39. Se corrigió en Vista 1 §4, Vista 4 §1.4, maestro §9 y `CLAUDE.md`. En la bitácora, como es un registro, se **anotó** la corrección (fila del índice de ADR-042 y nota de ADR-008) sin reescribir el texto original. BLE lo sigue absorbiendo; no cambia ninguna decisión.
- **`memory.md`:** decía en dos lugares que el maestro *"mantiene la vista general completa (duplicación buscada)"*, lo contrario de ADR-039; y rotulaba SPEC-11 como *"#11"*, que en el backlog es footprint/latencia. Corregido. Se registra además el **orden acordado con Juan**: primero **CP-23 + CP-26 + CP-29** (base de datos); CP-21 y CP-25 (banco) después.
- **Archivos:** `cuestiones_pendientes.md` · `bitacora_decisiones.md` (ADR-042 punto 6, fila del índice, nota de ADR-008) · `vistas/1_vista_sistema.md` · `vistas/4_vista_backend_app.md` · `Arquitectura_Sistema_Marcha.md` · `investigacion/00_INDICE.md` · `CLAUDE.md` · `README.md` · `memory.md` · `changelog.md` · **borrado** `filesClaude/` (23 archivos).

## 2026-10-11 — `CLAUDE.md`: reglas de git para trabajar desde dos computadoras

- **Sección nueva "Git y sincronización entre computadoras"** en `CLAUDE.md`, a pedido de Juan. La tesis se trabaja desde la computadora de Juan y la de Tobías, cada una con sus agentes, y la prioridad es que `origin/master` esté siempre al día.
- **Los commits y los push los hacen los autores**, con la cuenta de git de su computadora. El agente sólo lee el estado (`status`, `diff`, `log`…) y entrega un *paquete de commit*: archivos uno por uno, mensaje y comandos listos para copiar. Excepción: commit local si el autor lo pide y git corre nativo; el push, nunca.
- **Por qué el agente tampoco commitea:** desde la VM, sobre el mount de Windows, git crea `.lock` en `.git/` y no puede borrarlos. Los commits de agentes del 2026-08-18/19 dejaron `index.lock`, `HEAD.lock.*` y `master.lock.*` huérfanos, que bloquean el próximo commit del autor.
- **Flujo:** arranque con `git pull --rebase` confirmado antes de editar · durante, diffs mínimos e IDs tomados del archivo recién actualizado · cierre con push en el día · reglas para conflictos en los archivos calientes (changelog: quedan las dos entradas; ID duplicado: conserva el número lo que ya está en `origin`) · cómo limpiar locks huérfanos.
- **Archivos:** `CLAUDE.md` (aviso al inicio, paso 7 del flujo, sección nueva) · `memoria/changelog.md`.

## 2026-08-22 — Revisión de consistencia de las vistas: definición de "crudo" (ADR-042) y ciclo de vida de la sesión (ADR-043)

Revisión cruzada de las 4 vistas contra los 42 ADRs, las 10 SPECs y `schema.sql`, a pedido de Juan. La mayoría de lo que quedaba de la auditoría del 2026-08-18 ya estaba resuelto; lo que sobrevivió se cerró acá.

- **ADR-042 — definición de "crudo" y frontera del IMU.** La palabra se usaba en ADR-005 rev c, ADR-008, Vista 4 §1.4 y el mermaid del ciclo de vida **sin estar definida en ninguno**, y SPEC-04 daba a entender que el crudo era *anterior* al AHRS (el worker "debe reproducir exactamente lo que hace Fusion"). Se fija: **crudo = post-AHRS** — `lin_accel` sin gravedad + giro calibrado + **orientación** + FSR, a 100 Hz. El worker **consume y no re-procesa IMU**; `imufusion` deja de ser necesario para re-extraer features del IMU y la paridad de ADR-018 se acota a las features.
- **El dato técnico que decidió el ADR:** la gravedad **no** se saca con un offset fijo —el pie rota decenas de grados por paso y el residuo es del tamaño de la señal—, así que remover gravedad exige orientación instantánea. Simétricamente, **una vez removida, la orientación no se puede reconstruir**: por eso `pitch/roll/yaw` **tienen que viajar** en el paquete (el bloque F #26-29 y SPEC-03 los necesitan para el cálculo off-device de la fase exploratoria). Apéndice conceptual en el ADR.
- **Riesgo aceptado explícitamente:** guardar post-AHRS **congela Madgwick y su `β`** para los datos ya capturados; cambiar de filtro exigiría recapturar. Mitigación: fijar `β` con una captura piloto corta antes de la formal.
- **Bug encontrado en SPEC-03.** Restaba `g` sobre un dato que ya no la tiene: sesgo constante de −9,81 m/s² **integrado dos veces** = **~4,9 m** de desplazamiento espurio por zancada contra un `stride_length` real de ~1 m. Inutilizaba #6 y #7 (stride length y speed), dos features del top-3 de Brasiliano. **Paso eliminado.**
- **`t_device` pasa a `uint64` (CP-27).** En `uint32` de µs daba la vuelta a los **71,6 min** y ADR-035 deja el equipo despierto ~10 h (~8 vueltas): desordenaba el emparejado entre pies y rompía la regresión de drift de ADR-004. No estaba mencionado en ninguna vista, ADR ni spec. El `seq` en `uint32` está bien (497 días).
- **Paquete: 29 → 35 B** (+6 orientación, +4 reloj) ≈ **7 KB/s** las dos plantillas. Mismo orden de costo que los slots de FSR de ADR-041.

- **ADR-043 — ciclo de vida de la sesión.** Cierra tres problemas convergentes: **(1)** Vista 3 §2 declaraba que la clase L "se auto-actualiza" y no usa OTA, mientras Vista 3 §6 y Vista 4 §6 afirmaban que **todo** modelo se respalda y se recupera de la DB — falso para L, que tenía camino de bajada pero **ninguno de subida**; **(2)** ADR-011 definía la taxonomía sobre **dos ejes** (dónde infiere × dónde reentrena) y faltaba el tercero, **dónde vive la copia autoritativa del estado** — invisible para E/H/W, determinante para L; **(3)** en la mínima **las plantillas rotan entre pacientes** y sobre reasignación el repo tenía una sola línea (*"borrar bonds + datos"*) sin mecanismo, con el factory-reset diferido a la máxima.
- **Tres fallas concretas que eso habilitaba:** el par A/B —que existe para *rollback de versión*— se **contaminaba** al rotar pacientes (un rollback cargaba el baseline de otra persona); **nada impedía abrir una sesión con el modelo del paciente anterior** y grabar scores de B calculados contra el baseline de A (la base los aceptaba: `anomaly_scores` tenía `patient_id` y `model_id` sin restricción de que concordaran); y el ring buffer de crudo quedaba con marcha del paciente anterior.
- **Decisión: la sesión es una transacción de 8 fases orquestada por la interfaz** — encendido → conexión → configuración → *provisioning* → gate térmico → calibración → **verificación** → sesión → check-in. Diagrama nuevo: `docs/arquitectura/pipeline_sesion.mermaid`. Definición canónica en **Vista 4 §4.1**; contrato del firmware en **SPEC-11**.
- **`adaptation_enabled` por sesión** (requisito de Juan): poder correr el modelo **sin** adaptación online. No es un flag de config, es **el experimento** — sin adaptación la sesión corre congelada y no produce versión; con adaptación produce **exactamente una** (`parent_version` = la de arranque). De ahí salen la comparación pareada con/sin adaptación y la **trayectoria del baseline** del paciente como serie consultable.
- **El warm-up del IMU corre en paralelo al setup, y el gate es por temperatura.** El reloj térmico arranca al **encender**, no al abrir sesión, así que conexión, configuración y provisioning se descuentan. El gate se destraba por **temperatura estable** del MPU-6050 (sensor integrado), no por temporizador — sustituye un número heredado de la literatura por una medición del equipo real.
- **Invariante: la DB manda.** El estado adaptado vive en **RAM** durante la sesión, sube en el check-in y se **re-flashea desde la DB** en la siguiente. El flash es una **copia de trabajo descartable**, cuya única función es que un **reset a mitad de sesión** recargue el modelo sin depender del host. *Costo aceptado:* si la subida del cierre falla, esa sesión pierde su adaptación. Mismo criterio que ADR-037 (esquema) y ADR-039 (decisiones).
- **Dos guardas contra el cruce de pacientes:** estampa de `patient_id` + versión en la cabecera del slot de flash (la cintura **se niega a scorear** si no coincide), y FK compuesta `anomaly_scores (model_id, patient_id) → models (id, patient_id)` del lado de la base.
- **Canal de estado, separado del stream** (1-2 s): batería, **temperatura de los 3 IMU**, **uptime**, pérdida de paquetes derivada del `seq` y error de sincronización. Es lo que alimenta el panel y **la evidencia para validar la coexistencia y la sincronización** — hoy el sistema producía esos números y nadie los consumía.

- **Correcciones de consistencia detectadas en la revisión.** Vista 1 §5 y §7 describían el beacon de sync como *"sync app-layer BLE"* y *"portable a BLE"* cuando el enlace que hay que alinear a nivel de muestra es **WiFi** (plantillas↔cintura) y el mermaid de la Vista 2 ya decía `beacon (WiFi)`. Vista 3 §6 decía *"clase **E/W** en el worker"*, omitiendo la **H**, contra sus propias §2 y §3 y contra Vista 4 §3. La fila del índice de ADR-041 decía que *"el 3º/4º"* obligan a mux, cuando la resolución de CP-08 y Vista 1 §1 dicen que es **el 4º**. La cifra de retención (*~4 GB/mes*) no declaraba supuesto y quedó obsoleta con el paquete nuevo: recalculada a **~6 GB/mes** con el supuesto (~8 h/día, sin comprimir) escrito.
- **`CLAUDE.md`:** la tabla de cuestiones pendientes **duplicaba** el registro vivo y decía "8 abiertas" cuando ya eran 16 — la misma enfermedad que ADR-037 y ADR-039 diagnosticaron. Reemplazada por un puntero, conservando sólo las alertas de onboarding (CP-21, y CP-23/CP-26 con fecha límite).

- **Cuestiones nuevas (CP-24 a CP-31)** y **CP-24 resuelta** por ADR-043 rev. **CP-25** (warm-up) actualizada con la literatura: **5-10 min** en guías de calibración de fábrica, **10-15 min** para que el offset del giro pase de frío a régimen, **1-30 min** para MEMS en general — contra los **2-3 min** de SPEC-04, que hay que corregir o justificar con una medición de banco. **CP-26** (TimescaleDB deprecado en Supabase, con `continuous aggregates` sin equivalente en `pg_partman`) y **CP-23** comparten fecha límite: antes de la primera captura.
- **CP-01 corregida:** decía que el 3º/4º FSR van a "ADC2/GP28 (+ otro)"; se escribió antes que ADR-041 y no mencionaba que el mux es **requisito firme**.

- **Archivos:** `bitacora_decisiones.md` (ADR-042, ADR-043 + rev, índice) · `cuestiones_pendientes.md` (CP-24 a CP-31; CP-24 → Resueltas; CP-01 y CP-25 corregidas) · **nuevo** `arquitectura/pipeline_sesion.mermaid` · `vistas/1_vista_sistema.md` (§1 canales, §4 paquete, §5 y §7 beacon, §6 tabla) · `vistas/2_vista_firmware.md` (§4 canal de estado, §7 borrado, §8 estampa) · `vistas/2_specs_algoritmos_firmware.md` (SPEC-03 corregida, SPEC-04 frontera, **SPEC-11 nueva**) · `vistas/3_vista_datos_ml.md` (§5 adaptación conmutable, §6 respaldo y clase H) · `vistas/4_vista_backend_app.md` (**§4.1 ciclo de vida**, **§4.2 canal de estado**, §4 UI como orquestador, §1.4 retención, §6 respaldo) · `Arquitectura_Sistema_Marcha.md` (§10 respaldo, §9 retención) · `src/db/schema.sql` (`adaptation_enabled`, FK compuesta, índice único, aviso de CP-26) · `CLAUDE.md` (estado, crudo, sesión, CPs).

## 2026-08-19 — Alcance de FSR hasta 4 (ADR-041); README y CLAUDE.md reescritos; cierre de la auditoría

- **ADR-041 — máximo de diseño: 4 FSR por plantilla** (decisión de Juan). La mínima sigue con **2** (punta + talón); el 3º y 4º entran en la próxima revisión del PCB. **Cierra CP-08.**
- **La consecuencia que se hizo explícita:** con **GP29 midiendo VSYS** quedan sólo **3 canales ADC libres**, así que el cuarto FSR **obliga a mux analógico** — deja de ser una opción a evaluar y pasa a **requisito firme** de esa revisión. Se descartó la alternativa de sacrificar GP29/VSYS: choca con el **corte por baja tensión** que ADR-035 rev volvió importante (sin gestión de energía, un equipo encendido consume hasta agotar la celda).
- **Por qué no quedarse en 3 FSR:** con punta y talón sobre la línea media, un tercer sensor lateral da un COP_ML *crudo*. El riesgo es de método: con una geometría pobre, **un resultado negativo del bloque E sería ambiguo** —no se sabría si la feature no sirve o si la medición era mala—, que es el peor tipo de resultado para una tesis. Además 4 FSR habilitan la **#18** (ratio M/L), ligada a la inversión del pie parético (Ma 2018). La placa hay que rediseñarla igual por el cargador de corriente limitada (CP-09).
- **Formato de paquete fijado en 4 slots** (`fsr1..fsr4`, no poblados en cero; el set activo del catálogo declara cuáles valen). Cuesta **400 B/s por pie** sobre ~5 KB/s totales, y evita versionar el protocolo con plantillas **ya selladas** — donde el BOOTSEL ya no está disponible y todo depende del OTA.
- **Corregidos los últimos restos de "3 FSR":** mermaid de la Vista 1 y del maestro a **2 FSR** (el hardware real), formato de paquete a 4 slots, y el ítem 2 del checklist del PCB pasa de *"decidir si se van a 4"* a **"se va a 4 — sumar mux"**.
- **`README.md` y `CLAUDE.md` reescritos a fondo.** Estaban en **ADR-000 a 018** y **a 028** respectivamente, con listas de CPs donde siete de nueve ya estaban resueltas, y el README arrastraba un **quinto PyTorch** (en "Requisitos") que se había escapado del barrido. Ahora: estado real (ADR-000 a 041, SPEC-01 a 10), las **tres reglas de fuente única** en una tabla (vistas > maestro · bitácora = única lista de decisiones · `schema.sql` = único esquema), eventos IC/TO/MS, catálogo de 47 con el set activo y los dos motivos de apagado, y el aviso operativo del mount.
- **Agregado al flujo de trabajo de `CLAUDE.md`:** *"explicá de verdad"* — cuando Juan pregunta qué es algo, la respuesta va desde cero y con contexto, y si la explicación tiene valor durable se deja escrita como **apéndice conceptual en llano** en el ADR, o como **documento de fundamento** en `docs/investigacion/` si necesita desarrollo matemático.
- **Dos cuestiones nuevas registradas:** **CP-22** (dónde se computan WBA/PSV, Jung, Z-scores y heatmaps: worker que persiste vs dashboard al vuelo — *decisión de Juan: se resuelve con datos*) y **CP-23** (herramienta de migraciones — **hoy los cambios de esquema son gratis; después de la primera captura dejan de serlo**).
- **Cierra la auditoría de consistencia del 2026-08-18.** De 14 conflictos y 7 huecos: todos resueltos, con **6 ADRs nuevos** (036 a 041), el maestro de 579 a 301 líneas, el esquema escrito, y dos documentos de fundamento nuevos. Quedan **8 CPs abiertas**, ninguna bloqueante.
- **Archivos:** `bitacora_decisiones.md` (ADR-041 + índice), `1_vista_sistema.md` (§1 mermaid, §4 formato de paquete), `Arquitectura_Sistema_Marcha.md` (§3, §4), `esquema_alimentacion.md` (§7 ítem 2), `cuestiones_pendientes.md` (CP-08 → Resueltas; CP-22 y CP-23 nuevas), **`README.md` y `CLAUDE.md` reescritos**, `memory.md`, `changelog.md`.

## 2026-08-19 — Documento de fundamento matemático: de la DFT al IHR

- **Nuevo: `docs/investigacion/fundamento_dft_ihr.md`** (a pedido de Juan). Desarrollo completo desde la formulación de la DFT hasta el Improved Harmonic Ratio, con demostraciones. Punto de partida asumido: sólo que la transformada lleva N muestras del dominio del tiempo al de la frecuencia.
- **Contenido:** §2 la DFT leída pieza por pieza y **por qué la unidad de `k` es *ciclos por ventana*, no Hz** · §3 **ortogonalidad de la base, con demostración** (suma geométrica: `r^N = 1` porque `k−m` es entero → la suma se anula) y las dos consecuencias: cada bin mide sólo lo suyo, y la transformada es invertible · §4 **Parseval**, que es lo que hace del IHR una *fracción real de la energía* y no un cociente arbitrario · §5 periodicidad implícita y **leakage** con el núcleo de Dirichlet · §6 por qué se corta la ventana con los eventos IC y el remuestreo como **cambio de variable de tiempo a % del ciclo de marcha** · §7 **el teorema de simetría de media onda** · §8 el IHR · §9 consecuencias prácticas · §10 tests de verificación.
- **El resultado central (§7):** partiendo la suma de la DFT en dos mitades, el desfasaje de media ventana introduce un factor `(−1)^k`. Si la segunda mitad **repite** la primera (vertical, AP), queda el factor `1+(−1)^k` → **los impares son exactamente cero**. Si la segunda mitad es la primera **cambiada de signo** (medio-lateral), queda `1−(−1)^k` → **los pares son exactamente cero**. Es una identidad algebraica: **la asignación intrínseco/extrínseco es un teorema, no una calibración por paciente** — lo que varía entre pacientes es cuánta energía se fuga al conjunto que debería estar vacío, y esa fuga *es* la medición.
- **Dos hallazgos técnicos nuevos que bajaron a SPEC-10:**
  - **No se aplica ventana de Hann** al segmento enganchado a la zancada. Contraintuitivo viniendo de SPEC-07 (donde la Hann es obligatoria), pero acá la ventana ya es un período exacto: enventanar derramaría energía a los bins vecinos, **que son de paridad opuesta**, sesgando el IHR hacia 0,5 en todos los sujetos. A verificar numéricamente al implementar.
  - **Restar la media** antes de transformar: el bin 0 es **par**, así que un offset residual de aceleración contamina directamente el conjunto par.
  - (Menor) los bins altos son artefacto del remuestreo 100→256 muestras: no leer significado por encima del armónico ~50.
- **Por qué el leakage es letal para el IHR y no para el bloque H:** los bins vecinos son de paridad opuesta, así que un IC mal detectado no degrada el IHR — lo **falsea en la dirección de la asimetría**. Confirma que descartar zancadas con IC de baja confianza es una **condición de validez**, no una precaución de higiene.
- **§10 aporta *golden vectors* exactos** para los tests de paridad C↔Python del CI (ADR-018/021): señales sintéticas con IHR analíticamente conocido (1,00 / 0,00 / 0,80), invariancia a la cadencia, y un test de sensibilidad al corte que cuantifica cuánta imprecisión de IC es tolerable.
- **Enlazado desde:** apéndice de **ADR-040**, encabezado y sección del IHR de **SPEC-10**, y el índice de `docs/investigacion/00_INDICE.md` (que suma una tabla de "documentos de fundamento", distinta de la bibliografía).
- **Archivos:** **nuevo** `docs/investigacion/fundamento_dft_ihr.md`; `bitacora_decisiones.md` (puntero en ADR-040), `2_specs_algoritmos_firmware.md` (SPEC-10: puntero + tres reglas nuevas), `00_INDICE.md`, `changelog.md`, `memory.md`.

## 2026-08-18 — Bloque I ubicado y diferido (ADR-040 + SPEC-10); apéndices conceptuales en ADR-038 y ADR-040

- **Decisión de Juan: dejar el bloque de tronco disponible para más adelante, pero con las recomendaciones escritas.** Las tres features se renumeran **I1/I2/I3 → #45/#46/#47** (numeración uniforme #1-#47, condición para el archivo declarativo de ADR-021), se **ubican formalmente** como cómputo del **core 1 de la cintura** en la Vista 2, y quedan **OFF en el set activo**. Se prenden con un `feature_set_version` nuevo, sin reescritura.
- **Principio que Juan explicitó y quedó registrado (ADR-040):** *"quizá no todos los features los vaya a usar desde el día uno"*. El **catálogo es una biblioteca de features disponibles, no una lista de obligaciones**; el **set activo** es lo que efectivamente se calcula. El mecanismo ya existía (ADR-021) y ya se había usado por hardware (ADR-023, ADR-029); lo nuevo es apagar algo **por alcance**. La Vista 3 ahora distingue los dos motivos: **(a) por hardware** (bloque E, #18, #42) y **(b) por alcance** (bloque I).
- **Cierra el hueco B1 de la auditoría:** el bloque I estaba definido en V3 y no existía en V2, siendo —según ADR-030— la justificación de que la cintura exista como nodo. Ahora el rol está asignado aunque la feature no se calcule todavía.
- **SPEC-10 (nueva, marcada DIFERIDA):** segmentación por zancada con los eventos IC; **remuestreo a largo fijo (256, potencia de 2 para CMSIS-DSP) y prohibición explícita de zero-padding**; tabla de asignación intrínseco/extrínseco por eje; los tres parámetros a fijar (`N_armonicos`, `L_remuestreo`, método de remuestreo) con su recomendación; la **velocidad de marcha como confusor conocido**; y qué verificar contra Brasiliano antes de codificar. Incluye #46 (RMS, sin incógnitas) y #47 (LDLJ de tronco, **sobre la zancada completa** — a diferencia del bloque G del pie, que va sólo en swing, porque en el tronco la cadena cinemática ya filtra los impactos).
- **Dependencia dura que quedó documentada:** el IHR depende críticamente de la calidad del IC. Si la zancada se corta mal, la ventana deja de ser un período exacto y la energía se desparrama entre bins (*spectral leakage*) → **se lee como asimetría aunque no la haya**. SPEC-10 exige descartar o marcar las zancadas con IC de baja confianza.
- **Apéndices conceptuales (a pedido de Juan, siguiendo la convención de ADR-019/020/022/027/028):**
  - **ADR-040** — qué es un armónico; **cómo se fija el fundamental: no se busca en el espectro, se impone con la ventana**. Ampliado con el porqué: las funciones base de la FFT son `e^(−j2πkn/N)`, así que **su unidad nativa es *ciclos por ventana*, no Hz** — el bin *k* es la onda que entra *k* veces. Si la ventana es una zancada, *ciclos por ventana* = *ciclos por zancada* y "bin k = armónico k" es una tautología; además el índice del bin queda **independiente de la frecuencia absoluta** (el remuestreo es un cambio de variable de tiempo a % del ciclo). La FFT sólo puede usar ondas que **cierran en los bordes**, y de ahí sale el leakage cuando el IC viene mal; por qué los pares repiten en la segunda mitad de la zancada y los impares vienen dados vuelta; **la tabla intrínseco/extrínseco por eje y por qué no depende del paciente**; por qué en ML es al revés; qué sí depende de decisiones; y por qué la personalización one-class absorbe casi todo salvo la velocidad.
  - **ADR-038** — qué es mid-stance, el diagrama del ciclo, por qué el cruce de carga con 2 FSR, el déficit de push-off como hallazgo característico, la honestidad terminológica frente a la definición cinemática de Perry, y el caso `no_crossover`.
- **Figura de apoyo nueva:** `docs/investigacion/ihr_armonicos_explicacion.html` — los tres pasos del razonamiento (qué hace cada armónico en las dos mitades · qué hace el tronco en marcha simétrica · el espectro ML simétrico vs asimétrico). Referenciada desde ADR-040 y SPEC-10.
- **Archivos:** `bitacora_decisiones.md` (ADR-040 + apéndice de ADR-038 + índice), **nueva** `SPEC-10` en `2_specs_algoritmos_firmware.md`, `2_vista_firmware.md` (§3, §9, índice de specs), `3_analisis_features_y_algoritmos.md` (bloque I renumerado + set activo), `3_vista_datos_ml.md` (§1), **nueva** `docs/investigacion/ihr_armonicos_explicacion.html`, `memory.md`, `changelog.md`.

## 2026-08-18 — El maestro pasa a índice + overview (ADR-039); CP-21 marcada para validación temprana

- **Decisión de Juan: opción A.** `Arquitectura_Sistema_Marcha.md` conserva la foto completa del sistema pero **deja de replicar el detalle de las cuatro vistas**. Cada sección que duplicaba una vista queda en uno o dos párrafos + puntero. **579 → 301 líneas.**
- **El dato que ordenó la decisión:** de los **14 conflictos** de la auditoría, **9 vivían en el maestro**. Y el flujo de trabajo de `CLAUDE.md` ya pedía por escrito propagar cada decisión al §15 — **se saltó en las últimas diez seguidas** (ADR-029 a 038). Cuando una regla de proceso falla diez veces consecutivas, el problema no es la disciplina sino la estructura.
- **Las dos peores no estaban desactualizadas, contradecían invariantes:** el §16 mandaba los modelos pesados a la **clase W (worker)** cuando el escalón es el **host** (el worker nunca infiere en tiempo real, ADR-011 rev/ADR-013), y proponía el **IC como fallback de sincronización** cuando el IC no sincroniza ni compensa drift (ADR-004, aclarado el 19/07 a pedido de Juan). Ya corregidas.
- **§15 "Resumen de decisiones" eliminado.** Se reemplaza por **§14 Decisiones = puntero al índice de la bitácora**, que tiene la misma información (tema, decisión, estado) mantenida en el archivo donde la decisión se escribe, y por lo tanto siempre al día. Mismo criterio que ADR-037 con el DDL: una fuente, varios consumidores. Se sacó del `CLAUDE.md` el paso que pedía mantener las dos listas.
- **Estructura nueva (§0–§16):** §1-§2 alcance y resumen · §3-§13 overview + puntero por dominio · **§11 mapa de entidades** de la base (apunta a `schema.sql`) · **§14 Decisiones** (puntero) · §15 Riesgos · §16 Cuestiones abiertas (instantánea con fecha, no registro paralelo). En §0 se agregó la **regla de desempate: si una sección del maestro y una vista discrepan, manda la vista.**
- **Referencias cruzadas:** al renumerarse las secciones se actualizaron las cuatro vistas (encabezados de estado, punteros a Riesgos, `§8.3`/`§10.2` en los títulos de V2, registry de V3, DDL de V4).
- **Corregido de paso:** el mermaid del maestro decía `IMU+3FSR` — son **2 FSR** (ADR-023). El mismo resto sigue en el mermaid de la Vista 1 y en el formato de paquete, pendiente de decisión.
- **CP-21** pasa de "abierta" a **"abierta — validar temprano"**: primer ítem de banco al arrancar `src/`, antes de escribir firmware que dependa de SPEC-08 (decisión de Juan).
- **Archivos:** `Arquitectura_Sistema_Marcha.md` (reescrito §0, §3–§16), las 4 vistas (referencias), `bitacora_decisiones.md` (ADR-039 + índice), `cuestiones_pendientes.md` (CP-21), `CLAUDE.md` (paso 2 del flujo), `memory.md`, `changelog.md`.
- **Sigue pendiente:** **bloque I / IHR de tronco** (sin lugar en la Vista 2 ni SPEC) — Juan pidió entender primero cómo se separan los armónicos intrínsecos de los extrínsecos y si eso depende del paciente. Menor: `CLAUDE.md` y `README.md` siguen con conteos viejos (ADR-000 a 018 / a 028) y listas de CP superadas.

## 2026-08-18 — Barrido de restos derogados + CP-21 (riesgo `pico-tflmicro` en RP2350)

- **El problema, en general:** cuando una decisión cambia, el ADR nuevo se escribe pero **la frase vieja no se borra sola** de los documentos anteriores. El repo terminaba conteniendo la decisión nueva y la vieja **afirmadas las dos como ciertas**, en archivos distintos, sin marca de cuál está muerta. Como `CLAUDE.md` declara que el repo está pensado para que un agente lo clone y trabaje desde los docs, eso no son typos: son **instrucciones vigentes que llevan a hacer lo contrario de lo decidido**.
- **PyTorch (4 lugares → corregidos).** ADR-022 eligió TF/Keras y **descartó PyTorch** porque llegar a TFLite Micro exige un export extra (ONNX→TF). Sobrevivía en maestro §10.1, en el paso 1 del pipeline de **SPEC-08** y en dos filas de la tabla de algoritmos del satélite de V3. Quien fuera a implementar el entrenamiento arrancaba en PyTorch y caía justo en el pozo que ADR-022 evitó.
- **Objetivo "<50 ms" (2 lugares → corregidos).** Era del diseño original, con feedback **correctivo en vivo**. ADR-027 lo cambió a **monitoreo + alerta terminal por ventana de zancadas**: no hay lazo de 50 ms. Seguía en el backlog #11 de la Vista 2 y en el párrafo de latencia de SPEC-01. **Criterio nuevo en SPEC-01:** el evento debe estar disponible **dentro de la misma zancada** porque lo consumen ZUPT (SPEC-03), buffer de zancadas (SPEC-05) y la fusión bilateral — no es latencia de lazo cerrado.
- **SST-AD / SVR / Random Forest (2 lugares → corregidos).** V3 y su satélite los listaban como *"candidatos que entran declarando su clase"* remitiendo a **CP-11**, que ya estaba cerrada — y el ADR que la cerró (**ADR-030**) los **descartó**: SST-AD no está definido en ninguna fuente del corpus y SVR/RF eran referencias bibliográficas, no elecciones.
- **CP-05** figuraba como pendiente en la Vista 3 pese a estar resuelta por ADR-031; se reemplazó por el puntero a **CP-20**. **#42 (sway density)** faltaba en el set OFF de V3 §1, aunque depende de los mismos FSR M/L que el bloque E.
- **`stack_tecnologico.md`:** salió de "andamiaje"; **Fusion** pasa de `candidato` a `decidido` (ADR-017); **bleak** a `decidido` (ADR-033) y se agregó la fila faltante de **FastAPI** (UI de control, ADR-033); la fila de migraciones apunta al DDL único (ADR-037).
- **§16 Riesgos del maestro — dos filas que no estaban desactualizadas sino que contradecían invariantes:** (1) *"modelos pesados en clase W (worker)"* → el escalón cuando un modelo no entra es **clase H (host)** con runtime espejo; **nunca el worker para tiempo real** (ADR-011 rev / ADR-013). (2) *"fallback a emparejado por IC"* ante fallo de sync → **el IC no sincroniza ni compensa drift** (ADR-004, aclaración del 19/07); la mitigación es validar empíricamente la precisión del backbone. Un lector que confiara en ese cuadro construía lo contrario de lo decidido.
- **CP-21 (nueva) — el port de `pico-tflmicro` a RP2350 no está mergeado.** ADR-020 eligió TFLM + CMSIS-NN vía `pico-tflmicro`, cuyo soporte oficial es para **RP2040**; para el **RP2350** hay patch/fork comunitario. El propio ADR lo marcó como *"riesgo a validar temprano"* con fallback **CMSIS-NN directo**, pero **no estaba registrado ni en `cuestiones_pendientes.md` ni en §16** — los dos lugares que existen para que lo abierto no se pierda se perdían **el único ítem capaz de invalidar una decisión ya tomada**. Ahora está en ambos. Se descarta con una prueba de banco aislada, sin depender del firmware del proyecto.
- **Nota operativa:** el puente con la máquina se cayó a mitad del trabajo; el parche se preparó y se validó en seco contra un snapshot antes de aplicarlo, y se aplicó completo al reconectar (18 reemplazos).
- **Archivos:** maestro (§10.1, §16), `vistas/2_vista_firmware.md`, `vistas/2_specs_algoritmos_firmware.md` (SPEC-01 latencia, SPEC-08 pipeline), `vistas/3_vista_datos_ml.md`, `vistas/3_analisis_features_y_algoritmos.md`, `stack_tecnologico.md`, `cuestiones_pendientes.md` (CP-21), `memory.md`, `changelog.md`.
- **Sigue pendiente de decisión:** (1) **bloque I / IHR de tronco** — sin lugar en la Vista 2 ni SPEC, siendo la justificación del nodo cintura; (2) **estructura del maestro** — nueve conflictos vivían ahí por la duplicación con las vistas, y el §15 sigue en ADR-028 (faltan 10 filas).

## 2026-08-18 — Mid-stance adoptado (ADR-038): tercer evento, sub-fases del apoyo y 2 features nuevas

- **Resuelve la contradicción ADR-029 ↔ SPEC-02.** ADR-029 había agregado mid-stance como evento de segmentación, pero SPEC-02 seguía listándolo entre las sub-fases *"diferidas, no las requiere el feature set actual"* y `gait_events.type` sólo admitía `IC`/`TO`. **Decisión de Juan: adoptarlo completo.**
- **Por qué adoptarlo y no diferirlo.** El consumidor que ADR-029 mencionaba (COP intra-apoyo) sí está bloqueado por el bloque E, pero **no es el único ni el más importante**: (1) con los **2 FSR actuales** MS ya es detectable como el cruce de las curvas punta/talón; (2) el **déficit de push-off es el hallazgo más característico del cuadro** en la propia bibliografía del proyecto — Kang 2025 (paper #20), Sanghan 2014, marco teórico §"déficit de propulsión"; (3) hoy el bloque C se calcula sobre el apoyo **completo, como un solo número**, y la firma parética típica (apoya, se queda en el talón, despega sin empujar) **se promedia y se pierde**. Partido en dos, es visible.
- **Definición elegida: de carga, no cinemática.** MS = primer instante en `[IC,TO]` con `F_ante ≥ F_post`, confirmado por el **pie-plano del IMU**. Se descartó la definición cinemática de Perry como primaria (invierte la jerarquía de SPEC-01: el IMU es menos preciso en el instante, RMSE ~50-61 ms vs ~14 ms) y la geométrica al 50 % del stance (no es un evento). **Queda documentado el matiz terminológico**: lo que se detecta es la transferencia de carga, que en marcha hemipléjica puede divergir del mid-stance clásico — y esa divergencia queda como candidata de feature.
- **Caso patológico previsto:** si el paciente **nunca transfiere la carga**, no hay cruce → se emite MS en el máximo de `F_ante/F_post` con baja confianza y flag **`no_crossover`**, *que es señal de anomalía, no error*. Mismo criterio que SPEC-01 ya usaba para IC/TO ("en patología conviene no perder eventos").
- **Cambios concretos:** **SPEC-01** pasa a IC/TO/**MS** (detección, robustez, parámetros `h_ms` y mapeo FSR→región, nota sobre la definición). **SPEC-02** parte el apoyo en **carga `[IC,MS]`** y **propulsión `[MS,TO]`**, con degradación explícita si MS llega marcado. **Bloque C:** #12/#13/#14 se instancian **por FSR × sub-fase** (instanciación, no entradas nuevas); #16 gana dominio explícito en la carga. **Dos features nuevas:** **#43 push-off time ratio** (bloque A) y **#44 propulsive impulse ratio** (bloque D, contraparte **temporal** de #19 que es **espacial**) — catálogo **45 → 47**, ambas adimensionales y **activas con 2 FSR**. **Esquema:** `gait_events.type ∈ {IC,TO,MS}`.
- **Archivos:** `vistas/2_specs_algoritmos_firmware.md` (SPEC-01 y SPEC-02 reescritas), `vistas/2_vista_firmware.md` (§3 + índice de specs con SPEC-09), `vistas/3_analisis_features_y_algoritmos.md` (Parte A: bloques A/C/D, nota de conteo, nota del evento), `vistas/3_vista_datos_ml.md` (§1), `vistas/4_vista_backend_app.md` y maestro §11.3 (`gait_events`), `src/db/schema.sql`, `bitacora_decisiones.md` (ADR-038 + índice), `memory.md`, `changelog.md`.
- **Nota:** en SPEC-01 se corrigió "3 FSR" → "2 FSR (punta/talón), N configurable" porque la definición de MS lo exige; el resto de los restos de "3 FSR" (mermaid de V1 y maestro, nota del bloque C, formato de paquete) **sigue pendiente**, igual que el objetivo derogado "<50 ms" y el §15 del maestro.

## 2026-08-18 — Auditoría de consistencia entre vistas + esquema al día (ADR-036 / ADR-037)

- **Auditoría de consistencia** de las 4 vistas, satélites, stack, maestro y DDL contra la bitácora: **14 conflictos reales + 7 huecos entre vistas + 4 cuestiones abiertas sin registrar**. Diagnóstico: no hay desacuerdos de diseño — son **restos de versiones anteriores** de decisiones que después cambiaron, concentrados en la tanda **ADR-029 a ADR-035** (todas del 21/07), que se escribieron en la bitácora y en su vista pero **no bajaron** al maestro, a las SPECs ni al DDL. Informe con archivo y línea de cada hallazgo.
- **Aviso operativo:** el mount de Windows devolvió **contenido desactualizado** en la primera lectura de varios archivos (`memory.md`, `changelog.md`, Vista 4). Confirma la lección del 16/07 y la amplía a las **lecturas**: verificar por `wc -c`/`md5` antes de trabajar sobre un archivo grande.
- **ADR-036 — Fase de captura y origen de las features en el esquema.** `sessions.mode` pasa a **tres** valores (`exploratory`/`operational`/`edge`) reflejando ADR-005 rev c; y `feature_vectors` suma **`features_source ∈ {device, offline}`**. Motivo del segundo campo: en la fase **operativa** conviven **dos vectores para la misma zancada** (el del micro, que entrena skew-free por ADR-018, y el recalculado off-device, que valida la paridad) — el modo a nivel sesión no alcanza para distinguirlos. Descartadas: sólo-tres-valores (deja la paridad sin discriminante) y `mode` + `capture_phase` (dos campos redundantes que hay que mantener coherentes).
- **ADR-037 — Fuente única del esquema.** El DDL estaba escrito **dos veces** (maestro §11.3 y `src/db/schema.sql`) y **ya habían divergido** (orden de tablas, comentarios, acentos). `schema.sql` pasa a ser la única fuente; el maestro §11.3 se convierte en **mapa de entidades + puntero** (pierde ~150 líneas de DDL). Es la misma regla de layering que el repo ya aplica a las features. Descartadas: maestro-manda (el `.sql` es el que se ejecuta) y doble copia con test de CI (infra para un problema que se resuelve no duplicando).
- **`src/db/schema.sql` puesto al día** con lo ya decidido y nunca escrito: **RLS estricto** + tabla `patient_access` + función `has_patient_access()` + políticas por tabla (**ADR-032**), **`sessions.host_type`** + versión de app (**ADR-034**), **tabla `feedback_config`** per-paciente —`feedback_source`, bandas T1/T2/T3, N de ventana, intensidad, refractario, histéresis— (**ADR-027/SPEC-09**), y el comentario del registry corregido a **L/E/H/W**. **No requiere migración:** todavía no hay datos capturados.
- **Nueva CP-20 — columnas generadas sobre `features`** (ADR-031): es lo único del esquema que **no se puede decidir todavía**, porque depende de congelar el `feature_set_version` (#12) y de saber qué grafica el dashboard (diferido a la máxima).
- **Archivos:** `src/db/schema.sql` (reescrito), `Arquitectura_Sistema_Marcha.md` (§11.3), `vistas/4_vista_backend_app.md` (§1.1/§1.2/§1.3 + pendientes), `decisiones/bitacora_decisiones.md` (ADR-036/037 + índice), `cuestiones_pendientes.md` (CP-20), `memory.md`, `changelog.md`. **Queda del backup:** `src/db/schema.sql.bak` (borrable, el original está en git).
- **Sigue (de la auditoría, pendiente de decisión):** §15 del maestro se quedó en ADR-028 (faltan 9 filas) · mid-stance (ADR-029 vs SPEC-02) · bloque I de tronco sin lugar en la Vista 2 · restos de PyTorch y del objetivo "<50 ms" · punteros y recuentos varios.

## 2026-07-21 — Vista 4 consolidada; las 4 vistas completas

- **`vistas/4_vista_backend_app.md` consolidada:** pasa de andamiaje a **vista consolidada** con la definición canónica del backend/app. Contenido: **persistencia Supabase** (modelo en 3 capas: relacional / hypertables Timescale / object storage; inventario de tablas), **`feature_vectors` = jsonb + columnas generadas** (ADR-031), **trazabilidad de sesión** (modo, `feature_set_version`, `host_type` — ADR-034), **retención tiered** (ADR-008), **seguridad y RLS** con `patient_access` y worker en `service_role` (ADR-032; formal → CP-18), **worker de reentrenamiento** con orquestación por `retrain_jobs` y cuantización int8 (ADR-009/022), **app host + UI de control** y config de feedback per-paciente (ADR-033, ADR-027/SPEC-09), **dashboard clínico** diferido a la máxima (ADR-033) y **OTA lado backend** (ADR-012). Sin cambios de decisión: sólo consolidación.
- **Diagrama nuevo `componentes_backend_app.mermaid`:** componentes y flujos fuera de los micros (cintura → host → Supabase → worker → OTA de vuelta; dashboard de solo lectura con RLS). Era el diagrama que la V4 marcaba "a crear".
- **Gap detectado y registrado:** `src/db/schema.sql` ya existe y usa `features jsonb`, pero **le faltan** RLS + `patient_access` (ADR-032), las **columnas generadas** (ADR-031), **`sessions.host_type`** (ADR-034) y la **tabla de config de feedback** (ADR-027). Anotado en el backlog de la V4.
- **Estado de consolidación: las 4 vistas quedan consolidadas.** El maestro sigue intacto (mantiene la vista general completa, por decisión de Juan).
- **Archivos:** `vistas/4_vista_backend_app.md` (reescrita), **nuevo** `componentes_backend_app.mermaid`, `memory.md`, `changelog.md`.

## 2026-07-21 — ADR-035 rev: sin gestión de energía en la mínima (el switch es el on/off)

- **Planteo de Juan:** el wake-on-motion por unidad es frágil; propuso que la cintura coordine y que no haya detección de movimiento en las plantillas. **Se revisó ADR-035.**
- **Análisis:** (1) los **umbrales de movimiento son poco confiables en marcha hemipléjica** (paciente lento, débil, arrastra el pie); (2) el auto-sleep **hace perder los primeros pasos** tras estar sentado — y la transición sentado-a-parado es de lo más valioso clínicamente; (3) **despertar por radio no ahorra energía** (para escuchar, la radio tiene que estar encendida, y el CYW43 es el consumo dominante; además re-asociar WiFi es lento y caro), así que la propuesta equivale a **no tener gestión de energía**; (4) **la autonomía no lo exige**: ~10 h contra el objetivo de ≥8 h.
- **Decisión (rev):** **sin gestión de energía en la mínima** — el **switch físico es el encendido/apagado**, todo despierto mientras esté encendido. **Wake-on-motion y WiFi power-save quedan documentados como opciones para la máxima**, fuera del alcance de la placa nueva. **Traza INT del IMU:** se mantiene por el fallback DATA_READY (ADR-026) pero **deja de ser crítica**. **Heartbeat** cintura→plantillas: se conserva como función de **salud del enlace**, no de energía.
- **Consecuencia:** se simplifica la placa nueva; quedan **sin efecto** el auto-sleep por modo, el indicador por pulso del motor y la secuencia de wake cintura↔plantillas. **Gana importancia el corte por baja tensión en firmware** (sin dormant, un equipo encendido consume hasta agotar la celda). El corte **diferenciado** (switch en cintura / JST accesible en plantilla) se mantiene para la próxima rev.
- **Archivos:** `bitacora_decisiones.md` (ADR-035 rev + índice), `esquema_alimentacion.md` (encabezado + §7), `cuestiones_pendientes.md` (CP-19), `memory.md`, `changelog.md`.

## 2026-07-21 — Encendido/apagado (ADR-035); CP-19 resuelta; checklist de la rev del PCB

- **ADR-035 — Soft-off por software + wake-on-motion, en dos fases.** Apagado operativo = **DORMANT + CYW43 apagado**; encendido = **interrupción de movimiento del MPU-6050**. **Sin corte por hardware**: con 1000 mAh y ~800 µA de reposo hay **>50 días**, así que el latch sobre 3V3_EN optimizaría un problema inexistente (el consumo que importa es el activo → CP-09). Queda **habilitado** por el cambio a VSYS directo (con el boost, el dormant era imposible).
  - **Fase 1 (vigente, decisión de Juan):** cableado **puenteado** sobre la placa actual + **switch físico en las tres placas**; el switch **es** el encendido/apagado y **todavía no hay wake-on-motion** (falta la traza INT). Permite empezar a probar sin esperar la placa nueva. *Sugerencia registrada:* si el IMU tiene el pin INT expuesto, un cable volante permite validar el wake-on-motion ya en esta fase.
  - **Fase 2 (rev del PCB, diferida):** criterio **diferenciado** — **cintura** con slide switch (+ reset opcional sobre RUN); **plantilla sin actuador mecánico** (fina, sellada, bajo carga, con impactos → un reed switch rebotaría), corte por **JST/header accesible**. Más traza INT, auto-sleep por modo, indicador por pulso del motor y corte por baja tensión en firmware.
- **CP-19 → Resuelta** (ref. ADR-035).
- **`esquema_alimentacion.md` ampliado:** encabezado con las dos fases y **§7 convertida en checklist consolidado de la próxima rev del PCB** (9 ítems de placa + 4 de firmware), para que el rediseño sea **una sola vuelta**: cargador con corriente limitada, FSR medial/lateral (decidir si hace falta mux), traza INT, alimentación nueva, señal CHRG, corte diferenciado, celda y su alojamiento, reset en RUN, tensión del motor. **Aviso registrado:** al sellar la plantilla se pierde el BOOTSEL → el **OTA debe estar probado antes**.
- **Archivos:** `bitacora_decisiones.md` (ADR-035 + índice), `esquema_alimentacion.md` (fases + checklist), `cuestiones_pendientes.md` (CP-19 → Resueltas), `memory.md`, `changelog.md`.

## 2026-07-21 — Esquema de alimentación (guía de cableado) + hallazgos de banco (CP-19)

- **Nuevo documento `docs/arquitectura/esquema_alimentacion.md` + `esquema_alimentacion.mermaid`:** guía de cableado del subsistema de alimentación (diagrama, tabla de conexiones potencia/señales, cambios respecto del cableado actual, checklist de verificación y pendientes de hardware). Es guía de banco, no ADR.
- **Hallazgo de banco (Juan):** con el cableado inicial (celda → módulo → boost 5 V → **VBUS pin 40**), el equipo **no arranca al conectar la batería** y, andando, **se apaga solo tras quitar el USB**. Diagnóstico: el boost del módulo de carga/descarga **arranca deshabilitado** (necesita alimentación de entrada como disparador) y **corta por baja carga**. Eso hace **imposible** el dormant + *wake-on-motion* de CP-19 colgado de esa salida.
- **Estado objetivo definido:** **celda directo a VSYS (pin 39)** — documentado por el fabricante para celdas de litio; el **RT6150 buck-boost** sostiene 3,3 V de 4,2 a 3,0 V. **Sensores (IMU + divisores FSR) desde 3V3 OUT (pin 36)** → medición **ratiométrica** con el ADC y nodo del divisor acotado a 3,3 V por construcción (antes, excitados a 5 V, podían salirse de rango). **Motor desde VSYS** vía NPN, fuera del riel de sensores. **VBUS sin conexión** (con el módulo en VBUS quedaban dos fuentes de 5 V unidas al enchufar el USB de la laptop). Beneficio: se elimina una conversión + la caída de D1 → **~20 % de autonomía**.
- **Números de energía (primera cuantificación, alimenta CP-09):** ~**10 h** a 100 mA con VSYS directo (cumple el objetivo blando de ≥8 h; por el boost se caía a ~7 h); **>50 días** en dormant a 800 µA → **el reposo no es el problema, el consumo activo sí**. Confirma que **no hace falta corte por hardware** (3V3_EN/latch) para el apagado.
- **Pendientes de hardware registrados:** (1) **corriente de carga 2,4 A vs 0,2C/0,5C de la celda — prioridad de seguridad**; (2) switch de servicio; (3) traza INT del IMU; (4) espesor de la celda (10 mm no entra bajo el pie); (5) alojamiento mecánico de la celda; (6) tensión nominal del motor; (7) corte por baja tensión en firmware.
- **Archivos:** **nuevos** `docs/arquitectura/esquema_alimentacion.md` y `esquema_alimentacion.mermaid`; `cuestiones_pendientes.md` (CP-19); `changelog.md`.

## 2026-07-21 — Switch mínima↔máxima (ADR-034); CP-16 resuelta; nueva CP-19 (encendido sin botón)

- **ADR-034 — El micro es agnóstico al tipo de host (CP-16).** No detecta compu vs celu (las heurísticas BLE —MTU, connection params, `Appearance`— son frágiles y **no harían falta: el micro no cambiaría nada si lo supiera**). **El flujo lo determina el host** (laptop→worker local / celu→worker nube); el **modo** (exploratoria/operativa/edge) es **comando explícito** por el canal de control (ADR-033), nunca inferencia. **Variante elegida por Juan:** el host **declara su tipo** en `sessions.host_type` (+ versión de app) para **trazabilidad del dataset**, sin efecto en el comportamiento. Confirma el principio rector §2.3 y el invariante de reutilización del firmware.
- **CP-16 → Resuelta** (ref. ADR-034). Reflejado en Vista 1 §7.
- **CP-19 (nueva, en análisis) — Encendido/apagado sin botón.** Batería soldada permanente, sin botón: soft-off por software (DORMANT + CYW43 apagado + **wake-on-motion** del MPU-6050 por la traza INT ya planificada en CP-01) vs. off real por hardware (3V3_EN / load switch + reed-switch o cargador como wake). Incluye protección de descarga profunda y la secuencia de wake cintura↔plantillas. *Evidencia inicial verificada:* **<800 µA en dormant en Pico 2 W** (powman + CYW43 apagado por GPIO23); el **CYW43 domina** el consumo. Deps: CP-01, CP-08, CP-09.
- **Archivos:** `decisiones/bitacora_decisiones.md` (ADR-034 + índice), `vistas/1_vista_sistema.md` (§7), `cuestiones_pendientes.md` (CP-16 → Resueltas; CP-19 nueva), `memory.md`, `changelog.md`.

## 2026-07-21 — Interfaces UI/dashboard (ADR-033); CP-15 resuelta

- **ADR-033 — Interfaces (CP-15).** Dos UIs separadas por rol: **(a) UI de control/operador** = app local Python + UI web (FastAPI sobre el host `bleak`) para elegir paciente, abrir sesión, **cambiar el modo de las zapatillas**, ver estado y disparar OTA; en la máxima → app móvil nativa (mismo firmware BLE). **(b) Dashboard clínico** = web de solo-lectura sobre Supabase con RLS, **diferido a la máxima** (en la exploración alcanzan notebooks; tecnología Streamlit/React a decidir entonces). No controla las zapatillas.
- **CP-15 → Resuelta** (ref. ADR-033). Reflejado en la Vista 4 (app host + dashboard).
- **Archivos:** `decisiones/bitacora_decisiones.md` (ADR-033 + índice), `vistas/4_vista_backend_app.md`, `cuestiones_pendientes.md` (CP-15 → Resueltas), `memory.md`, `changelog.md`.

## 2026-07-21 — Seguridad / RLS (ADR-032); CP-04 resuelta a nivel técnico; nueva CP-18

- **ADR-032 — Seguridad y aislamiento de datos: RLS estricto por paciente.** Aislamiento con **RLS de Supabase** en todas las tablas con `patient_id` + **tabla de pertenencia `patient_access`** (user→patient→rol); **worker con service-role** (saltea RLS); cifrado en tránsito (TLS/BLE-LESC/WPA2) y reposo (plataforma); `external_code` anónimo + PII mínima; borrado de bonds+datos al reasignar la cintura. En la mínima un solo owner (investigador); la máxima suma clínico/paciente **sin reescritura**. Confirma §13; el maestro no se toca.
- **CP-04 → Resuelta a nivel técnico** (ref. ADR-032). El **nivel formal** (consentimiento/anonimización/auditoría/passkey de ADR-028) queda como **CP-18 (nueva, abierta)**: ratificación con el comité de ética de ITBA.
- **Archivos:** `decisiones/bitacora_decisiones.md` (ADR-032 + índice), `vistas/4_vista_backend_app.md` (seguridad), `cuestiones_pendientes.md` (CP-04 → Resueltas, CP-18 nueva), `memory.md`, `changelog.md`.

## 2026-07-21 — Motivo del IMU ratificado (MPU-6050); actualiza ADR-030 / CP-09

- **Motivo del cambio BMI270→MPU-6050 (ratificado, Juan):** **disponibilidad actual + presupuesto**; en una **próxima iteración de hardware** podría actualizarse a un IMU superior. Se actualiza **ADR-030** (ya no "a ratificar") y se anota en **CP-09** (el MPU-6050 consume más que el BMI270). Archivos: `bitacora_decisiones.md`, `cuestiones_pendientes.md`, `changelog.md`.

## 2026-07-21 — Esquema de feature_vectors (ADR-031); CP-05 resuelta

- **ADR-031 — Esquema de `feature_vectors` = `jsonb` + columnas generadas.** El vector por zancada se guarda como **jsonb** (una fila = un vector + `feature_set_version`), con **columnas generadas `STORED` / índices de expresión** para las features calientes del dashboard, **continuous aggregates** de Timescale para series agregadas, y **puerta de salida a *wide*** cuando el `feature_set_version` operativo se congele. Motivo: el feature set aún cambia (flexibilidad > rendimiento) y el volumen es bajo (~1 vector/s por pie). Descartadas: columnas fijas (migración ante cada cambio del set) y long/narrow (complica el ML por el pivot). **No cambia el DDL del maestro §11.3** (ya usa `features jsonb`): lo confirma y extiende.
- **CP-05 → Resuelta** (ref. ADR-031). Reflejado en la Vista 4 (persistencia).
- **Archivos:** `decisiones/bitacora_decisiones.md` (ADR-031 + índice), `vistas/4_vista_backend_app.md` (nota de esquema), `cuestiones_pendientes.md` (CP-05 → Resueltas), `memory.md`, `changelog.md`.

## 2026-07-21 — Reconciliación anteproyecto/marco (ADR-030); CP-11 resuelta

- **ADR-030 — Reconciliación documental** del anteproyecto + marco teórico con la arquitectura real. Registra el *delta* (sin tocar el anteproyecto, que es histórico): topología solo-plantilla→**cintura-hub** (ADR-005), **BMI270→MPU-6050 + IMU de cintura**, **bloque I** de tronco (ADR-029; recupera el IHR ML top-1 de Brasiliano que el marco daba por perdido), algoritmos **§4.3** (no §6 — SST-AD/SVR/RF descartados), feedback on-device (ADR-027).
- **CP-11 → Resuelta** (reconciliación documental; ref. ADR-030). **Sub-punto derivado:** ratificar el motivo del cambio **BMI270→MPU-6050** y su impacto de energía → **CP-09**.
- **Pendiente (sujeto a OK de Juan):** nota-puntero al inicio del **marco teórico** apuntando a ADR-030 (el marco es documento de trabajo; el anteproyecto no se toca).
- **Archivos:** `decisiones/bitacora_decisiones.md` (ADR-030 + índice), `cuestiones_pendientes.md` (CP-11 → Resueltas), `memory.md`, `changelog.md`.

## 2026-07-21 — Auditoría de alineación (features/algoritmos) + ADR-029

- **Auditoría (5 subagentes):** se verificó la alineación del catálogo de features y del stack de algoritmos contra el marco teórico, el doc de features, el anteproyecto y los 22 papers. Informe: **`docs/investigacion/alineacion_features_algoritmos.md`** (guardado en el repo). Veredicto: núcleo (bloques A–G + 4 algoritmos + filosofía) fuertemente alineado; discrepancia estructural = **la cintura + el bloque I no están en el marco/anteproyecto** (es CP-11; el bloque I recupera el IHR ML top-1 de Brasiliano que el marco daba por perdido).
- **ADR-029 (features + algoritmos):**
  - **+4 features** (Vista 3 Parte A, ADR-021): #39 single support (A), #40 symmetry angle (D), #41 avg zero-crossings (H, Fase 4), #42 sway density del COP (E, **diferida**). **+ evento mid-stance** (segmentación). Catálogo **41→45**.
  - **Diferidas/descartadas por hardware:** contact area (necesita matriz de presión), foot progression angle (MPU-6050 sin magnetómetro), stride width (sin referencia M/L común).
  - **+3 algoritmos candidatos** al registry (model-agnostic): **OC-SVM** (E/W, benchmark offline — mejor evidencia, Toth AUC 0,967), **GMM/z-score** (L/E), **VAE** (E/H). **Sustitución OC-SVM→Mahalanobis** documentada (detector RT = Mahalanobis por costo edge). RSF/COX/SHAP = pronóstico (otra tarea); LASSO → #12; SST-AD/SVR/RF → CP-11.
  - **Estrategia progresiva** (Vista 3 §7.1): Mahalanobis→IF→AE denso→LSTM AE, escalando sólo si el anterior no alcanza; OC-SVM/GMM/VAE como benchmark. Alimenta el roadmap.
- **Advertencias de validez** (del informe, para la fase de dataset): validez de plantillas a baja velocidad (loading-time no validado); eventos IC/TO validados en running sano → re-validar en marcha hemipléjica; **stride time NO asimétrico en ACV** (evitarlo como feature de simetría); precedentes de feedback son correctivos, no monitoreo.
- **Archivos:** `vistas/3_vista_datos_ml.md` (§1 + §7 + §7.1), `vistas/3_analisis_features_y_algoritmos.md` (Parte A +4 features/mid-stance, Parte C candidatos/notas), `decisiones/bitacora_decisiones.md` (ADR-029 + índice), **nuevo** `docs/investigacion/alineacion_features_algoritmos.md`, `memory.md`, `changelog.md`.
- **Pendiente de sync (maestro intacto por decisión de Juan):** maestro §8.4 y `resumen_investigacion.md` siguen con "41 / 8 bloques" (y el resumen, taxonomía "L/E/W").
- **Sigue:** reconciliación **CP-11** (elegida por Juan, próximo paso).

## 2026-07-21 — Consolidación de la Vista 3 (datos/ML); #11 pospuesto a implementación

- **Rumbo (con Juan):** el backlog **#11 (validación de footprint/latencia)** se **pospone a la fase de implementación** — valida sobre firmware ya escrito; como spec pura sólo daría presupuestos/estimaciones (la mitad floja del ítem). En su lugar se avanza con la **consolidación de vistas** (paso previsto "al cerrar el firmware"). **Alcance decidido: solo Vista 3.** **Organización: satélite** (como la V2). **Sin cambios de decisión de arquitectura — sólo coherencia.**
- **Vista 3 consolidada:** `vistas/3_vista_datos_ml.md` pasa de andamiaje a **vista consolidada** con la **definición canónica** de datos/ML (features/referencia + modularidad; taxonomía L/E/H/W + registry/ruteo model-agnostic; Mahalanobis detector+drift; personalización; calibración/baseline; ciclo de vida; tabla de algoritmos). `3_analisis_features_y_algoritmos.md` queda como **documento satélite de detalle** (catálogo Parte A, modularidad B, algoritmos C, backlog D) — relación análoga a `2_specs_algoritmos_firmware.md` con la V2.
- **Satélite al día (Parte D):** marcados **#1–#10 resueltos** con su ADR/SPEC (faltaban #1–#6 y #9); **#11 reescrito** sin el objetivo obsoleto *"feedback <50 ms"* (ADR-027 lo cambió a alerta terminal por ventana → el criterio es margen por-zancada, no latencia de bucle) y aclarado que requiere firmware; **#12** requiere dataset. **Parte C:** header de footprint/latencia marcado como estimación a validar en #11; fila del LSTM AE a **E/H/W** (coherencia con ADR-011 rev).
- **Diagrama nuevo:** `calibracion_baseline.mermaid` — protocolo de calibración/baseline por paciente (preparación física FSR/IMU → sesión ~100 zancadas como captura operativa skew-free → ajuste μ/Σ + baseline + umbral χ² → registro/despliegue; recalibración por drift). Referenciado por V3 §5 y V2.
- **Maestro:** **sin tocar** (decisión de Juan: mantiene toda la data + la vista general; la duplicación con la V3 es la esperada, como con la V2). *(Nota — incoherencias menores del maestro por si se limpian más adelante, no tocadas: §17 "CP-01 a CP-12", §8.4 "8 bloques" sin el bloque I, §9.1 "profiling §16" vs #11.)*
- **Archivos:** `vistas/3_vista_datos_ml.md` (reescrito); `vistas/3_analisis_features_y_algoritmos.md` (Partes C/D); **nuevo** `calibracion_baseline.mermaid`; `memory.md`; `changelog.md`.
- **Sigue:** consolidar **V4** (backend/DB/seguridad); luego **roadmap de implementación** e iniciar `src/`. #11/#12 al llegar a implementación/dataset.

## 2026-07-20 — Consolidación / reconciliación de punteros globales

- Sincronizados índices y punteros con las decisiones de la sesión (ADR-026/027/028; CP-07/17/10/14 resueltas), **sin cambios de decisión — sólo coherencia:** **CLAUDE.md** (estado → SPEC-01 a 09, ADR-000 a 028; cuestiones abiertas/resueltas al día), **memory.md** (puntero ADR-000 a 028), **maestro** §5.3 (pairing → ADR-028) y §15 (fila ADR-028), **stack_tecnologico** (BTstack + Security Manager/pairing).

## 2026-07-20 — Emparejamiento BLE sin botón (ADR-028); cierre de CP-14

- **ADR-028 — Pairing cintura↔host BLE, sin botón (mecanismo v1).** Los micros son tipo auriculares BLE; plantilla↔cintura es de fábrica. **Entrar en pairing:** auto-advertise sin bond (primer uso) + **gesto multi-IMU** — la cintura entra si su IMU ve una **sacudida marcada ~5 s** *y* las **plantillas están quietas** (evita falsos disparos por bailar/marcar el paso; aprovecha que la cintura es el hub de fusión), con ventana temporal. **Autenticación:** **passkey fijo impreso** (BTstack SM, Passkey Entry / LE Secure Connections; Just Works descartado por ser datos de salud). **Bond list multi-host N≈4** (configurable), reconexión **iniciada por el host** (una a la vez, primero en llegar; cambiar = el conectado suelta), evicción **LRU** o forget explícito. **Diferido a máxima:** borrar-todo/factory-reset (privacidad al reasignar la cintura), pantalla (passkey por sesión), OOB. **Apéndice en llano** completo (periférico/central, pairing vs bonding, gesto, passkey, **conexión/desconexión con uno o varios hosts**, olvidar). **Deps:** CP-04 (seguridad), CP-15 (UX app).
- **Cuestiones:** **CP-14 → Resuelta** (nivel mecanismo, ADR-028). Nota agregada en **CP-04** (ratificar nivel de pairing + borrar bonds/datos al reasignar).
- **Archivos:** `bitacora_decisiones.md` (ADR-028 + índice); `cuestiones_pendientes.md` (CP-14 → Resueltas; nota CP-04); Vista 1 §3.3; Vista 2 §10 + pendientes + ADRs; `memory.md`.

## 2026-07-20 — Diseño del feedback vibrotáctil (ADR-027 / SPEC-09); cierre de CP-10

- **ADR-027 — Feedback vibrotáctil = monitoreo + alerta, no corrección.** El sistema **detecta anomalía y avisa**; qué hace el paciente (corregir, descansar, ignorar) es su decisión (coherente con el título de la tesis). Consume un **score designado** (`feedback_source` en el registry, **model-agnostic** — Mahalanobis/AE/IF/ensemble; ADR-011 rev) **evaluado sobre una ventana de zancadas** (no la última): se prioriza **eficacia** (anomalía **sostenida** → menos falsos positivos). **Timing event-locked/terminal, no concurrente** (además, el score es por-zancada → naturalmente terminal). Severidad = **3 bandas por umbral per-paciente** (leve/marcada/riesgo), "riesgo" **co-anclado a caída** (asimetría/sway — Jung). Entrega: **3 patrones por ritmo** (ERM/PWM), **ambos pies** (sin localización por-pie en v1), con **histéresis + refractario** (feedback escaso, Iwata). Modelo, ventana, agregación y umbrales = **empíricos** (exploratorio). Apéndice en llano.
- **SPEC-09 — Patrones de feedback + lógica de disparo:** entrada (score `feedback_source` + ventana SPEC-05 + indicadores de caída), lógica (evaluar ventana → banda → filtro de escasez → comando a la plantilla), patrones por ritmo, parámetros per-paciente en DB, calibración, hardware ERM.
- **Evidencia (papers):** patrones > alertas simples (Sanchez-Morillo 2025); carga cognitiva real → escaso (Iwata 2019); umbral/inmediato funciona pero con otro propósito (Ma 2018); riesgo de caída = asimetría/sway (Jung 2017).
- **Cuestión:** **CP-10 → Resuelta** (ADR-027/SPEC-09).
- **Archivos:** `bitacora_decisiones.md` (ADR-027 + índice); `2_specs_algoritmos_firmware.md` (SPEC-09); `cuestiones_pendientes.md` (CP-10 → Resueltas); Vista 2 §6 + pendientes + ADRs; Vista 4 (config de feedback); maestro §8.3 + §15; `memory.md`.

## 2026-07-20 — Muestreo/lectura del IMU (ADR-026) + reparto uniforme de cores (ADR-024 rev); cierre de CP-07 y CP-17

- **ADR-026 — Estrategia de muestreo y lectura del IMU:** **tick maestro (polling 100 Hz) + lectura por DMA**, con el IMU a **ODR interno alto (~1 kHz) + DLPF** (sobremuestreo anti-alias) y **un timestamp por tupla FSR+IMU**. **DATA_READY** queda como **fallback** (requiere rutear la traza INT→GPIO en la próxima rev del PCB — CP-01/CP-08); **FIFO descartada** (rompe el timestamp único y el modelo de sync). Aplica a las tres unidades; la **cintura a 100 Hz + DMA**, con **50 Hz** como fallback validable en #11. Con la lectura por DMA + IRQ, la llegada de muestras no compite con la inferencia del core 1 de la cintura. Complementa ADR-014. **Cierra CP-07** y la parte abierta de **CP-17**. Incluye apéndice conceptual en llano (polling/beating, DLPF, DMA, IRQ).
- **ADR-024 (rev 2026-07-20) — reparto uniforme de cores:** la **plantilla** pasa a aislar el **radio** (como la cintura), no la adquisición. Queda un **invariante uniforme en los 3 micros: core 0 = radio, core 1 = procesamiento**. Plantilla: **core 0 = WiFi-STA + TX + motor; core 1 = adquisición + eventos IC/TO + features por-pie**. Motivo (planteo de Juan): las features por-pie son livianas (ráfaga ~1 Hz + AHRS de µs) y con DMA+IRQ la adquisición se autoprotege; el verdadero inquilino de latencia impredecible es el **WiFi**, así que conviene aislarlo. Beneficios: data locality (el crudo a 100 Hz no cruza de core), código compartido uniforme. **Aclaración:** en la plantilla se calculan sólo las **features por-pie**; las **bilaterales** (simetría bloque D, double support) siguen en la **cintura** (ADR-005). El reparto exacto se confirma en #11.
- **Cuestiones:** **CP-07 → Resuelta** (ADR-026). **CP-17 registrada y → Resuelta** (RTOS bare-metal por ADR-025; rate del IMU de la cintura por ADR-026); no estaba en el registro pese a ser referenciada por ADR-024/025.
- **Reconciliación de coherencia:** se sincronizaron punteros viejos — `memory.md` (decía "ADR-000 a 018", sin ADR-024/025/CP-17) y, en la Vista 2, el resumen de stack y el backlog pendiente (RTOS "a definir" / "FreeRTOS cintura"). Se completó la tabla §15 del maestro (faltaban filas ADR-023/024/025/026).
- **Archivos:** `bitacora_decisiones.md` (ADR-026 + ADR-024 rev + índice); `cuestiones_pendientes.md` (CP-07/CP-17 → Resueltas; nota en CP-01); Vista 2 §2/§9 + pendientes; maestro §8.6 + §15; `stack_tecnologico.md`; `memory.md`.

## 2026-07-19 — Aclaración de sincronización: el IC no sincroniza relojes (ADR-004)

- **Planteo de Juan:** había ambigüedad — se decía que el emparejado por IC era "red de seguridad si el reloj driftea" y a la vez que el IC no sincroniza relojes. **Se deja claro:** el **backbone de reloj (beacon + corrección de drift) es el único mecanismo de sincronización**; el **emparejado de zancadas usa el reloj ya sincronizado** (con los relojes sincronizados se emparejan las zancadas por IC) y **no** sincroniza ni compensa drift. Corregido en Vista 1 §5, ADR-004 y maestro §7.2.

## 2026-07-19 — Corrección del modelo de conectividad + nuevas cuestiones (CP-14/15/16)

- **Corrección (planteada por Juan):** se elimina la idea de *provisioning a WiFi de infraestructura (casa/clínica)* que venía del maestro §5.3 — **era incorrecta** (la arrastré sin cuestionar). Los micros funcionan como **auriculares BLE**: nunca se conectan a WiFi de internet; el único WiFi es el enlace privado plantillas↔cintura (cintura=AP), y la cintura habla con su host (compu/celu) sólo por BLE (con OTA por BLE). Corregido en Vista 1 §3.3 y maestro §5.3.
- **Nuevas cuestiones (registradas, a analizar después — implican cambios grandes):** **CP-14** (modo de búsqueda/emparejamiento BLE sin botón físico), **CP-15** (dos interfaces desde la mínima: UI de usuario para modos de las zapatillas —que pasa a app de celu— y dashboard clínico web alimentado desde la DB), **CP-16** (detección compu vs celu y switch de pipeline mínima↔máxima, o si el flujo lo determina el host y no el micro).
- **Archivos:** Vista 1 §3.3; maestro §5.3; `cuestiones_pendientes.md` (CP-14/15/16); `CLAUDE.md` y `memory.md` (índice de cuestiones).

## 2026-07-19 — ADR-023: alcance inicial de features (hardware con 2 FSR: punta + talón)

- **Contexto (aporte de Juan):** hoy hay **2 FSR conectados** (ADC0/GP26 **punta**, ADC1/GP27 **talón**); el 3º/4º (**medial/lateral**, para COP_ML) vienen en una etapa posterior de la placa.
- **Decisión (ADR-023):** los primeros modelos se entrenan con un **set activo "2-FSR"** que **excluye** las features de fuerza medial-lateral — **bloque E (#22-25 COP_ML) + #18 (ratio M/L)** —, que quedan **definidas** en el catálogo pero **desactivadas**. Se **activan** al sumar los FSR ML (nuevo `feature_set_version`), sin reescritura. Es aplicación directa de la modularidad de ADR-021. El resto del catálogo FSR (bloque C, #19 AP) funciona con punta+talón.
- **Archivos:** ADR-023 + índice en la bitácora; Vista 1 §1 (hardware 2 FSR); Vista 3 (bloque E + #18 marcados diferidos + nota de set activo 2-FSR); SPEC-06 (diferida); maestro §3 (hardware); CP-01 (aclarada) y CP-08 (instancia); `memory.md`.

## 2026-07-19 — Backlog #10: framework de entrenamiento + cuantización (ADR-022)

- **ADR-022:** **TensorFlow/Keras** para entrenar los modelos neuronales (AE denso; LSTM si se persigue) y **PTQ (post-training quantization) a int8** con **representative dataset**; **QAT como fallback** medido. Pipeline: TF/Keras → conversor TFLite/LiteRT (full-int8) → flatbuffer → OTA (ADR-012) → TFLite Micro (ADR-020). Mahalanobis (numpy/CMSIS-DSP) e IF (scikit-learn) no usan TF.
- **Coherencia:** una sola cadena TF→conversor→TFLite Micro (sin export intermedio como requeriría PyTorch); el representative dataset sale de las features del micro (ADR-018). Naming verificado: TFLite→**LiteRT** (sep 2024), TFLM = LiteRT for Microcontrollers.
- **Apéndice conceptual (en llano)** al final de ADR-022: qué es cuantizar (float32→int8, 256 niveles), representative dataset (calibración de rangos), PTQ vs QAT (analogía del telegrama), por qué PTQ acá, int8 de punta a punta.
- **Archivos:** ADR-022 + índice; maestro §15 (fila 23); `stack_tecnologico` (Deep learning + Cuantización → decididos); backlog #10 en Vista 3 §D; `memory.md`. **Sigue:** #11 validación de footprint/latencia.

## 2026-07-19 — Backlog #9: catálogo de features compartido + paridad (ADR-021)

- **ADR-021:** el catálogo de features es un **archivo de datos declarativo** (JSON/TOML) en `src/firmware/shared/` (metadata + set activo + `feature_set_version`), y la paridad C↔Python se mantiene con **dos implementaciones + tests de paridad (golden vectors)** con tolerancia por-feature. **Codegen y C-único-bindeado descartados** (este último por decisión de Juan, ni como escalación); la escalación ante drift es disciplina numérica + tolerancias.
- **Encaja con** el fasado (exploración Python-first, ADR-005 rev c) y ADR-018 pto 2 (el training usa las features del micro → la paridad es un **guard**, no una dependencia dura). **Refina ADR-018** (pt 4) y **resuelve CP-12** (mecanismo de modularidad; la selección data-driven de qué se prende sigue en #12).
- **Archivos:** ADR-021 + índice en la bitácora; ADR-018 pt4; Vista 3 Parte B; maestro §15 (fila 22); `stack_tecnologico` (Vista 2); CP-12 → Resueltas; `CLAUDE.md`; `memory.md`. **Sigue:** #10 frameworks de entrenamiento.

## 2026-07-19 — ADR-011 rev: ruteo de inferencia model-agnostic + reclasificación de Isolation Forest

- **Política (confirmada por Juan):** la **inferencia en tiempo real** corre en el **micro (hub) si entra**; si no, en el **host** (compu/celu); **nunca** en el worker/nube. Vale para cualquier modelo. Pasar de micro a host debe ser un **switch de config** (`inference_target`), sin reescritura → el **host aloja un runtime de inferencia espejo** y el decisor de feedback es agnóstico al origen del score. **Reentrenamiento** siempre en el worker (disparado por drift), salvo los detectores triviales (Mahalanobis, clase L) que se reentrenan en el micro.
- **Reclasificación:** **Isolation Forest W→E** (infiere en la cintura por recorrido de árboles; reentrena en el worker). La clase **W** queda para lo estrictamente offline; el **LSTM AE** es E/H/W según dónde entre (profiling #11).
- **Aplicado como revisión de ADR-011 (rev 2026-07-19)** + nota en ADR-013; se sacó el "pendiente" de ADR-020/SPEC-08. Propagado a maestro (§9 y §15 fila 12), `CLAUDE.md`, Vista 3 (Parte C), CP-11 (parte de IF reconciliada) y `memory.md`.

## 2026-07-19 — Backlog #8: runtime de inferencia int8 (ADR-020 / SPEC-08)

- **ADR-020 / SPEC-08:** runtime de inferencia on-device = **TFLite Micro (TFLM) + CMSIS-NN** (vía `pico-tflmicro`) para las **redes neuronales int8** en la cintura (autoencoder denso; LSTM si entra). **Mahalanobis** sigue en CMSIS-DSP; **Isolation Forest** por recorrido de árboles en C (no NN). Es decisión de **inferencia**, no de reentrenamiento.
- **Por qué A:** calza con lo ya decidido — pipeline TFLite→int8 (stack) y OTA de flatbuffers (ADR-012) — y da **paridad train↔serve** por construcción (TFLM = misma spec de cuantización que el converter). Fallback documentado: **CMSIS-NN directo** (opción C). Riesgo a validar temprano: el port RP2350 de `pico-tflmicro` no está mergeado (hay patch/fork comunitario).
- **Apéndice conceptual (en llano)** al final de ADR-020: qué es TinyML, TFLM (intérprete), CMSIS-NN (kernels), `pico-tflmicro`, int8, la analogía de la banda, y por qué lo elegimos.
- **Pendiente detectado (a confirmar con Juan):** la clase de **Isolation Forest** en ADR-011 quedó como W (infiere en worker), pero su inferencia es liviana y va **on-device** (coincide con `descripcion_proyecto.md`). Reconciliar a "infiere en cintura / reentrena en worker" — ligado a **CP-11**.
- **Archivos:** ADR-020 + índice en la bitácora; SPEC-08 en specs firmware; §15 (fila 21) del maestro; `stack_tecnologico` (Inferencia int8 → decidido); backlog #8 en Vista 3 §D; `memory.md`. **Sigue:** #9 catálogo de features compartido (paridad).

## 2026-07-19 — Backlog #7: FFT/DSP on-device (ADR-019 / SPEC-07)

- **ADR-019 / SPEC-07:** se elige **CMSIS-DSP (float32)** como backbone de DSP del firmware (FFT real `arm_rfft_fast_f32` + PSD, filtros/decimación FIR, álgebra de Mahalanobis), resolviendo la fila "DSP" del stack y la ambigüedad "CMSIS-DSP o kernels propios" de SPEC-01/03/06. Descarta kernels propios (reinventar FFT probada) y deja fixed-point q15 como fallback.
- **Fundamento HW:** el RP2350 (Cortex-M33) tiene **FPU FPv5-SP + DSP/SIMD** por hardware → FFT en float sin emulación. Costo despreciable: peor caso ~4,3 ms (N=256) en M0+ sin FPU; el M33 con FPU es más rápido, y el bloque H corre a ~1 Hz (<0,5 % duty). No es camino crítico (feedback = Mahalanobis <100 µs).
- **Bloque H parametrizado:** PSD de accel con ventana **Hann**, **ventana deslizante N=256 (2,56 s, Δf≈0,39 Hz) por defecto** (resuelve la banda <0,5 Hz); bandas fijas <0,5 / 0,5–2 / >2 Hz; spectral entropy, dominant frequency, power en bandas; sample entropy (36) aparte (O(n²), sin FFT). **Paridad (ADR-018):** float32 de ambos lados + tolerancias más laxas para el bloque H.
- **Archivos:** ADR-019 + índice en la bitácora; SPEC-07 en specs firmware; §15 del maestro; `stack_tecnologico` (DSP → decidido); backlog #7 en Vista 3 §D; `memory.md`. **Sigue:** #8 runtime de inferencia int8.
- **Nota conceptual (a pedido de Juan):** se agregó al final de ADR-019 una explicación en lenguaje llano de los conceptos (FFT, ventana/Hann, float32 vs fixed-point q15, FPU, DSP/SIMD, CMSIS-DSP como librería, duty cycle/camino crítico). También se registró la regla de trabajo "explicar y consultar antes de decidir" en `CLAUDE.md` y `memory.md`.

## 2026-07-19 — Captura por fases (ADR-005 rev c) y aclaración de paridad (ADR-018)

- **Problema (planteado por Juan):** calcular features en el micro en el **modo captura** desde el inicio no tiene sentido: antes del análisis exploratorio no están definidos qué features, qué tamaños de ventana ni qué algoritmos usar. La paridad micro↔PC tampoco tiene qué testear si la feature aún no está congelada.
- **Decisión:** **captura por fases.** *Exploratoria* = **crudo-solo** (features off-device en Python, para ingeniería/selección de features y barrido de ventanas/algoritmos). *Operativa* (post-congelamiento del `feature_set_version`; incluye la **calibración/baseline por paciente**) = el micro **sí** calcula features + crudo → entrena skew-free y valida paridad **sobre ese set operativo nuevo, sin reprocesar el crudo exploratorio**. *Edge* sin cambios.
- **Se descartó** reprocesar/replay del crudo exploratorio (más difícil e innecesario): la paridad/skew-free se corroboran sobre datos capturados **después**, ya con el micro calculando.
- **Archivos:** ADR-005 (rev c) y ADR-018 (acl.) en la bitácora; §8.1 (nuevo §8.1.1), §8.5 y §15 del maestro; Vista 1 (modos) y Vista 3 (Parte B/C); `CLAUDE.md`; nueva **CP-13** (resuelta) en cuestiones pendientes; `memory.md`.

## 2026-07-16 — Reparación de truncación en disco (re-flush de fuentes de verdad)

- Se detectó que el sync del mount de Windows **truncaba las escrituras grandes**: `memory.md`, `changelog.md`, `cuestiones_pendientes.md`, `bitacora_decisiones.md`, `Arquitectura_Sistema_Marcha.md` y `README.md` habían quedado cortados a mitad en disco (aunque completos en la cache de la sesión). Se **re-escribieron completos por bash** (que persiste íntegro) y se verificaron por `tail`/conteo. **Método a usar de acá en adelante para archivos grandes: escribir/verificar por bash.**

## 2026-07-16 — Memoria comprimida

- `memoria/memory.md` reescrita como snapshot **denso** (índice + estado), sin duplicar lo que ya vive en bitácora/cuestiones/changelog; se agregó la sección "Arquitectura — dónde está".

## 2026-07-16 — Backlog #6: COP_ML / MLPI (SPEC-06) + consolidación de registro

- **SPEC-06 — COP_ML (centro de presión medio-lateral 1D):** `COP_ML = Σ(Fᵢ·xᵢ)/Σ(Fᵢ)`; se reporta como **MLPI** (distancia perpendicular a la **línea media** talón→2º dedo, **normalizada por ancho de pie**; + lateral / − medial). **Dos configs:** posiciones de FSR desde CAD (por hardware → modularidad CP-08) y línea media + ancho (por-paciente → calibración). Derivadas: range, velocity, zero-crossings de la velocidad (origen-independientes). Sin ADR (definición).
- Consolidación de registro: verificada la currency de `memory.md`, `CLAUDE.md` (CP-03 resuelta) y `README.md` (fase de diseño detallado). Specs firmware: SPEC-01 a SPEC-06.

## 2026-07-16 — Distinción explícita de los dos modos (captura vs edge)

- Aclarado en Arq. §8.1/§8.5 + Vista 1: en **ambos** modos el micro calcula features; *captura* guarda **crudo + features-del-micro juntos** (entrenar skew-free con las del micro + validar paridad desde el crudo), *edge* transmite features/scores en vivo + crudo por anomalía. Ligado a ADR-005/018.

## 2026-07-16 — Paridad de features / anti train-serve skew (ADR-018)

- **ADR-018:** estrategia por capas — (1) **tests de paridad C↔Python en CI** (gate por `feature_set_version`, tolerancia por-feature); (2) **entrenar los modelos desplegables con las features del MICRO** (skew-free por construcción); la re-extracción off-device es sólo para prototipar; (3) disciplina numérica (fixed-point/int8, transcendentales). Refuerza el invariante de definición única y CP-12.

## 2026-07-16 — Backlog #5: módulo IMU + calibración (ADR-017 / SPEC-04)

- **ADR-017 / SPEC-04:** módulo IMU compartido reutilizable que expone accel calibrado, orientación y **aceleración lineal sin gravedad**; orientación por **Madgwick** vía la librería **Fusion (C) + `imufusion` (Python)** → paridad firmware↔worker. Calibración: estática "dejar quieto" + **re-zero de giro en stance (FSR)** + alineación anatómica pie-plano. Desbloquea el ZUPT (#3). `imufusion` en el worker es condicional (sólo re-extracción desde crudo).

## 2026-07-16 — Backlog #4: buffer de zancadas (SPEC-05)

- **SPEC-05:** ring buffer de N≥10 (per-pie en plantilla + bilateral en cintura) para variabilidad (CoV, bloque B) y simetría (features 20-21). Ventana deslizante; CoV incremental por Welford; flag de warm-up. Sin ADR (definición directa). N versionado con `feature_set_version`.

## 2026-07-16 — Backlog #3: stride length por ZUPT (ADR-016 / SPEC-03)

- **ADR-016 / SPEC-03:** stride length = doble integración de la accel (frame global) + **ZUPT disparado por el stance del FSR**, por zancada; ZUPT simple como base, EKF/MSDI futuro. Define features 6/7. Dependencia: #5 (orientación) pasa a prerequisito.

## 2026-07-16 — Backlog #2: segmentación de fases (SPEC-02)

- **SPEC-02:** stance = [IC,TO], swing = [TO,IC⁺]; deriva directa de SPEC-01/ADR-015 (sin ADR). Alimenta ZUPT (stance) y LDLJ/ang.vel (swing); double support = solapamiento bilateral en la cintura.

## 2026-07-16 — Backlog #1: detección de eventos IC/TO (ADR-015, resuelve CP-03)

- **ADR-015 / SPEC-01:** detección por **fusión FSR-primario + confirmación IMU**, en la **plantilla (per-pie)**; el evento va a la cintura para fusión/sync/feedback. IC = onset de carga de cualquier región (robusto a patología). **Resuelve CP-03.** Convención establecida: cada ítem del backlog → ADR + spec de algoritmo (`vistas/2_specs_algoritmos_firmware.md`).

## 2026-07-16 — Análisis de definición: features y algoritmos (Vista 3)

- Nuevo `vistas/3_analisis_features_y_algoritmos.md`: catálogo de las ~41 features (cálculo/entrada/placement/fase), **bloque I nuevo** (features de tronco del IMU de cintura), mecanismo de modularidad (CP-12), clasificación de algoritmos (L/E/H/W), y **backlog de investigación** ordenado.

## 2026-07-16 — Reorganización en vistas + anteproyecto + revisión vs fuentes

- **Anteproyecto** (`docs/Anteproyecto_Tesis.pdf`) y **marco teórico real** incorporados; arquitectura revisada contra ambos (el núcleo coincide).
- **Documentación reorganizada en 4 vistas** (`docs/arquitectura/vistas/`) + `stack_tecnologico.md`; el maestro pasa a índice/overview (§0). Migración de detalle: incremental.
- Hardware confirmado: **MPU-6050** (anteproyecto decía BMI270 → CP-11); **3 FSR modular**; la **cintura entra** (topología estrella + simetría + IMU de tronco).
- Nuevas cuestiones **CP-08 a CP-12**. Descartado por ahora: sync con gold-standard/MoCap.

## 2026-07-16 — Features distribuidas + adquisición determinística

- **ADR-005 (rev):** cómputo de features **distribuido** (por-pie en plantillas; cintura fusiona) — resuelve **CP-02**.
- **Clase H** e **inferencia RT en hub/host, nunca en la nube** (**ADR-013**); `inference_target ∈ {hub, host, worker}`.
- **Adquisición determinística** (**ADR-014**): ADC HW + DMA, sobremuestreo ~1 kHz → decimación a 100 Hz; IMU en tick maestro.

## 2026-07-16 — Registro de cuestiones pendientes separado

- Nuevo `docs/cuestiones_pendientes.md` (única fuente de verdad); la arquitectura y la bitácora apuntan a él. `CLAUDE.md` con la regla de flujo para agregar/resolver cuestiones.

## 2026-07-16 — Estructura inicial del repo + arquitectura v1.0

- Repositorio estructurado (`docs/`, `src/` scaffolding, `memoria/`, `CLAUDE.md`, `README.md`).
- Arquitectura informática v1.0 (spec + diagramas Mermaid: topología, ER, ciclo de vida) y bitácora de decisiones (ADR-000 a 012).
- Investigación previa incorporada; objetivos consolidados.
