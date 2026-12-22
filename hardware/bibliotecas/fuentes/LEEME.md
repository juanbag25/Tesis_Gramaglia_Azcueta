# Fuentes de la biblioteca

Archivos de terceros tal como se bajaron. `generador/gen_lib.py` (en `hardware/placa_v2_simple/`) los lee para armar `placa_v2.kicad_sym` y `placa_v2.pretty`; no se editan a mano.

| Archivo | Qué es | De dónde | Licencia |
|---|---|---|---|
| `RPI_RMC20452T.kicad_sym`, `rpi_rmc20452t.kicad_mod` | Símbolo y huella de la radio Raspberry Pi RM2 (RMC20452T) | Raspberry Pi, *Radio Module 2 KiCAD Symbol and Footprint* (RP-008966-DP-1), bajado el 2026-12-18 de pip.raspberrypi.com | Archivos de diseño que publica Raspberry Pi para usar el módulo |
| `abracon_aota-b201610s3r3-101-t.kicad_mod` | Huella de la bobina del regulador del RP2350, con el punto de polaridad | Diseño mínimo del RP2350 de Raspberry Pi (`Minimal-KiCAD.zip`, RPI-RP2350A-MINIMAL R4), bajado el 2026-12-18 de datasheets.raspberrypi.com; se sacó sólo esta huella | MIT (Copyright (c) 2026 Raspberry Pi Ltd) |
| `generic_capc1005x50_wide.kicad_mod` | Capacitor 0402 con los pads más separados (C5 y C6 del regulador): entre sus pads pasa el cobre de VREG_LX | El mismo diseño mínimo (2026-12-22) | MIT (Copyright (c) 2026 Raspberry Pi Ltd) |

La huella del RM2 se controló contra la figura 6 del datasheet del RM2 (RP-008943-DS-7): pads de 2 × 1 mm cada 1,5 mm, 0,5 mm afuera del módulo. Su zona sin cobre (35,5 × 20 mm) es 1,5 mm más alta que la del datasheet (18,5 mm), del lado seguro.
