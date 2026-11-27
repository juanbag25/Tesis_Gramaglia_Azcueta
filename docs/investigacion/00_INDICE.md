# Bibliografía de tesis — Índice general

Carpeta con notas de los papers solicitados. Cada archivo contiene: cita completa, abstract resumido, resultados clave y relevancia para la tesis. Los links directos al PDF de cada paper están incluidos al inicio de cada archivo cuando son de acceso abierto.

> **Nota de repositorio:** las notas detalladas de cada paper (archivos `01_…md` a `22_…md`) provienen del chat de recopilación bibliográfica del proyecto y **están en `docs/investigacion/papers/`** desde el 2026-07-16, junto con su índice original (`papers/00_INDICE.md`). No hace falta volver a subirlas. Este índice y `resumen_investigacion.md` resumen lo esencial.

## Documentos de fundamento (no bibliografía)

| Archivo | Qué contiene |
|---|---|
| `fundamento_dft_ihr.md` | **De la DFT al Improved Harmonic Ratio.** Desarrollo matemático completo: formulación de la DFT, ortogonalidad de la base (con demostración), por qué el bin *k* es el armónico *k* de la zancada, teorema de simetría de media onda que fundamenta la separación par/impar, análisis del *spectral leakage*, y consecuencias prácticas para el firmware. Base de **ADR-040** y **SPEC-10**. |
| `ihr_armonicos_explicacion.html` | Figura de apoyo del anterior (abrir en el navegador). |
| `alineacion_features_algoritmos.md` | Informe de auditoría de alineación features/algoritmos contra el corpus (2026-07-21). **Histórico:** sus acciones se resolvieron en ADR-029, 030 y 038. |
| `features_anomaly_detection_stroke.md` | Catálogo de features derivado de la bibliografía (el vigente está en la Vista 3). |
| `pinout_pico2.md` | Pinout de referencia del Pico 2 W. |

## Estado de extracción

| # | Archivo | Tema central | Fuente | Acceso |
|---|---------|-------------|--------|--------|
| 01 | OpenCap Smartphone Gait Review | Markerless MoCap smartphone | MDPI Biomechanics 2025 | ✅ Open |
| 02 | Smart Foot Orthosis Vibrotactile | Plantilla + muleta + feedback | MDPI Technologies 2025 | ✅ Open |
| 03 | IMU Position Foot Running | Dónde colocar IMU en el zapato | MDPI Sensors 2020 | ✅ Open |
| 04 | Individualized Gait Deviation Pediatric | Z-scores per-paciente con OpenCap | MDPI Applied Sciences 2026 | ✅ Open |
| 05 | Personalized Gait Neuroprosthetics | Visión estratégica edge AI | Frontiers Neurorobotics 2021 | ✅ Open |
| 06 | MFD-GED Running IMU | Algoritmo fusión sensor con ZUPT | Frontiers Bioeng 2026 | ✅ Open |
| 07 | Drift-Free Foot Orientation IMU | MSDI vs ZUPT en running | Frontiers Bioeng 2020 | ✅ Open |
| 08 | Remote Monitoring MS | Modelos personalizados en MS | Frontiers Neurology 2018 | ✅ Open |
| 09 | Vibrotactile Biofeedback Older | Carga cognitiva en adultos mayores | Frontiers Psychology 2019 | ✅ Open |
| 10 | Ma Vibrotactile Biofeedback Stroke | Plantilla + vibrador en stroke | Taylor & Francis/RG 2017 | ⚠️ Manuscript open |
| 11 | Riglet DSPro IMU Insoles Validation | Validación de smart insoles | MDPI Sensors 2023 | ✅ Open |
| 12 | GAD Realtime Anomaly Detection | LSTM online learning | arXiv/ResearchGate 2024 | ✅ Open |
| 13 | PMC ML Gait Recovery Stroke | Random Survival Forest predicción | JNER/Springer 2025 | ✅ Open |
| 14 | PMC Online Adaptation Exoskeleton | Adaptación <1 min para stroke | IEEE Trans Robotics 2025 | ⚠️ IEEE pay |
| 15 | JMIR Wearable Remote Rehab Stroke | RCT pilot remote rehab | JMIR mHealth 2023 | ✅ Open |
| 16 | Zenodo EdgeSense Realtime Anomaly | Edge AI fusion <20ms latencia | Zenodo/IJERT 2025 | ✅ Open |
| 17 | ARM Post-stroke Falls Prediction | Modelo cuantitativo WBA+PSV | Ann Rehabil Med 2017 | ✅ Open |
| 18 | ACS On-Foot Gait Lab Piezo+IMU | Plantilla piezocapacitiva PVAc-grafeno | ACS Appl Eng Mat 2025 | 🔒 Paywall |
| 19 | CORDIS WI-SHOE Project | Proyecto FP7 calzado wireless | CORDIS EU | ✅ Open ficha |
| 20 | JMST Gait Plantar Elderly Stroke | 7 regiones plantar en marcha hemipléjica | JMST 2025 | ✅ Open |
| 21 | PTRS Smart Insoles vs GaitRite | Validación ICC=0.97 stride time | PTRS 2025 | ✅ Open |
| 22 | IEEE Xplore NO ACCESIBLE | Bloqueado por IEEE | IEEE Xplore | ❌ No accesible |

## Cobertura por temática

### Hardware / plantillas inteligentes
- #02 Smart Foot Orthosis Vibrotactile
- #03 IMU Position Foot Running (dónde colocar el IMU)
- #10 Ma Vibrotactile Biofeedback Stroke (sistema referencia <70g)
- #11 Riglet DSPro IMU Insoles (validación comercial)
- #18 ACS On-Foot Gait Lab Piezo+IMU (sensor novedoso)
- #19 CORDIS WI-SHOE (proyecto europeo)
- #21 PTRS Smart Insoles vs GaitRite

### Algoritmos / ML / Edge AI
- #06 MFD-GED Running IMU (fusión sensor)
- #07 Drift-Free Foot Orientation IMU (corrección de drift)
- #12 GAD Realtime Anomaly Detection (LSTM online)
- #13 PMC ML Gait Recovery Stroke (Random Survival Forest)
- #14 PMC Online Adaptation Exoskeleton (adaptación <1 min)
- #16 Zenodo EdgeSense (Transformer + VAE en edge)

### Validación contra gold standard (MoCap/GaitRite)
- #01 OpenCap Smartphone Review
- #04 Individualized Gait Deviation Pediatric
- #11 Riglet DSPro Validation
- #21 PTRS Smart Insoles vs GaitRite

### Aplicaciones clínicas (stroke, MS, falls)
- #08 Remote Monitoring MS (modelos personalizados)
- #10 Ma Vibrotactile Stroke
- #13 PMC ML Gait Recovery Stroke
- #14 PMC Online Adaptation Stroke
- #15 JMIR Wearable Remote Rehab Stroke
- #17 ARM Post-stroke Falls Prediction
- #20 JMST Gait Plantar Elderly Stroke

### Biofeedback y feedback diseño
- #02 Smart Foot Orthosis Vibrotactile
- #09 Vibrotactile Biofeedback Older (carga cognitiva)
- #10 Ma Vibrotactile Stroke

### Marco conceptual / strategic
- #05 Personalized Gait Neuroprosthetics
- #19 CORDIS WI-SHOE

## Fuentes no recuperables
- **#22 IEEE Xplore:** bloqueado por IEEE. Necesita acceso institucional.
- **#18 ACS (10.1021/acsaenm.5c00834):** abstract recuperable, texto completo tras paywall.
