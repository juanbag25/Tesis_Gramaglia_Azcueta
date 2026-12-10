# Hardware — placas en KiCad

Acá van los proyectos de KiCad de la placa v2 (CP-39). **Qué lleva cada placa** (piezas, conexiones, lista de materiales con códigos de LCSC, reglas de layout y de JLCPCB) está en `docs/arquitectura/placa_v2.md`: ese documento manda y el esquemático se dibuja a partir de él. Si al dibujar algo cambia, se corrige primero ese documento.

| Carpeta | Qué es |
|---|---|
| `placa_v2_simple/` | Placa base para el Pico 2 W (versión simple) |
| `placa_v2_sofisticada/` | Placa con RP2350B y radio RM2 (versión sofisticada) |
| `bibliotecas/` | Símbolos y huellas que no trae KiCad (Pico 2 W, RM2, USB-C, ICM-45686…) |

Las carpetas se crean al dibujar el PCB (`placa_v2.md` §10).

## Convenciones

- **KiCad 10.** Un proyecto por placa: `<placa>.kicad_pro`, `.kicad_sch` y `.kicad_pcb`.
- **Código de LCSC** de cada pieza en el campo `LCSC` del símbolo: de ahí sale la BOM para JLCPCB.
- **Salidas para el pedido** en `<placa>/fabricacion/`: los Gerber y los agujeros en un zip, la BOM y las posiciones (CPL) en CSV. Se versionan: son lo que se mandó a fabricar.
- **No se versionan** los respaldos, la caché ni los archivos locales de KiCad (`.gitignore`).
