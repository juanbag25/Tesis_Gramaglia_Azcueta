#!/bin/bash
# Renders de la placa para revisar y para la página: 3D arriba y abajo, y las capas de cobre en SVG.
K="${KICAD_CLI:-/c/Program Files/KiCad/10.0/bin/kicad-cli.exe}"
PCB="${PCB:-$(cd "$(dirname "$0")/.." && pwd)/placa_v2_sofisticada.kicad_pcb}"
O="${RENDER_DIR:-${TEMP:-/tmp}/placa_v2_sofisticada_render}"
mkdir -p "$O"
"$K" pcb render -o "$O/top.png" --side top --width 1600 --height 1300 --quality high --background opaque --zoom 1.0 "$PCB" >/dev/null 2>&1
"$K" pcb render -o "$O/iso.png" --side top --width 1600 --height 1200 --quality high --background opaque --rotate "-35,0,20" --perspective --zoom 0.9 "$PCB" >/dev/null 2>&1
"$K" pcb render -o "$O/bottom.png" --side bottom --width 1600 --height 1300 --quality basic --background opaque "$PCB" >/dev/null 2>&1
for L in F.Cu In1.Cu In2.Cu B.Cu; do
  "$K" pcb export svg -o "$O/$L.svg" --layers "$L,Edge.Cuts" --page-size-mode 2 --exclude-drawing-sheet "$PCB" >/dev/null 2>&1
done
ls -la "$O"
