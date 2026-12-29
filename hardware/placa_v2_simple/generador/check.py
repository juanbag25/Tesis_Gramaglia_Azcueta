"""Corre el DRC de KiCad (con paridad contra el esquemático) y resume las violaciones."""
import collections, json, os, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modelo as M
CLI = M.CLI
PCB = os.path.join(M.REPO, "hardware", M.PROYECTO, M.PROYECTO + ".kicad_pcb")
OUT = os.path.join(os.environ.get("TEMP", "."), "drc.json")
OX, OY = 100.0, 100.0

if os.path.exists(OUT):
    os.remove(OUT)          # que no se lea el informe de una corrida anterior si kicad-cli no llega a escribir uno
r = subprocess.run([CLI, "pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", OUT, PCB],
                   capture_output=True, text=True)
if r.returncode != 0 or r.stderr.strip():       # p. ej. un error en las reglas propias (.kicad_dru): que se vea
    print(r.stdout.strip(), r.stderr.strip(), sep="\n")
d = json.load(open(OUT, encoding="utf-8"))
viol = d.get("violations", [])
unc = d.get("unconnected_items", [])
par = d.get("schematic_parity", [])
cnt = collections.Counter((v["severity"], v["type"]) for v in viol)
print("violaciones:", len(viol), "· sin conectar:", len(unc), "· paridad:", len(par))
for (sev, t), n in sorted(cnt.items()):
    print(f"  {sev:8s} {t:32s} {n}")
detalle = sys.argv[1:] or []
for v in viol + unc + par:
    if not detalle or v["type"] in detalle or "todo" in detalle:
        its = "; ".join(f'{i["description"][:70]} @({i["pos"]["x"] - OX:.2f},{i["pos"]["y"] - OY:.2f})' for i in v.get("items", []))
        print(f'- {v["type"]}: {its}')
