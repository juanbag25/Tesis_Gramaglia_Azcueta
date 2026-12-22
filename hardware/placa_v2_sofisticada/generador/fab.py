"""Salidas para JLCPCB: Gerber + taladros en zip, BOM y CPL (posiciones) en el formato que pide JLCPCB."""
import csv, io, os, shutil, subprocess, sys, unicodedata, zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modelo as M
REPO = M.REPO
PROY = M.PROYECTO
D = os.path.join(REPO, "hardware", PROY)
FAB = os.path.join(D, "fabricacion")
TMP = os.path.join(os.environ.get("TEMP", "."), "fab_" + PROY)
CLI = M.CLI
PCB = os.path.join(D, PROY + ".kicad_pcb")
SCH = os.path.join(D, PROY + ".kicad_sch")


def sin_acentos(t):
    """La BOM va sin acentos: el lector de JLCPCB no siempre los toma bien."""
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


def run(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit("falló: " + " ".join(args[:3]))
    return r.stdout


def main():
    shutil.rmtree(TMP, ignore_errors=True)
    os.makedirs(TMP)
    os.makedirs(FAB, exist_ok=True)
    gdir = os.path.join(TMP, "gerber")
    os.makedirs(gdir)
    capas = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,Edge.Cuts"   # 4 capas
    run("pcb", "export", "gerbers", "--output", gdir + os.sep, "--layers", capas, "--subtract-soldermask", PCB)
    run("pcb", "export", "drill", "--output", gdir + os.sep, "--format", "excellon", "--drill-origin", "absolute",
        "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", PCB)
    zpath = os.path.join(FAB, PROY + "_gerber.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(os.listdir(gdir)):
            z.write(os.path.join(gdir, f), f)
    # Posiciones (CPL)
    pos = os.path.join(TMP, "pos.csv")
    run("pcb", "export", "pos", "--output", pos, "--format", "csv", "--units", "mm", "--side", "front",
        "--exclude-dnp", PCB)
    rows = list(csv.DictReader(open(pos, encoding="utf-8")))
    with open(os.path.join(FAB, PROY + "_cpl.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Designator", "Mid X", "Mid Y", "Layer", "Rotation"])
        for r in rows:
            w.writerow([r["Ref"], r["PosX"] + "mm", r["PosY"] + "mm", "Top", r["Rot"]])
    # BOM agrupada por valor, huella y código de LCSC
    bom = os.path.join(TMP, "bom.csv")
    run("sch", "export", "bom", "--output", bom, "--fields", "Reference,Value,Footprint,LCSC,MPN,${QUANTITY}",
        "--labels", "Reference,Value,Footprint,LCSC,MPN,Qty", "--group-by", "Value,Footprint,LCSC",
        "--exclude-dnp", "--ref-range-delimiter", "", SCH)
    rows = list(csv.DictReader(open(bom, encoding="utf-8")))
    with open(os.path.join(FAB, PROY + "_bom.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Comment", "Designator", "Footprint", "LCSC Part #", "MPN", "Qty"])
        for r in rows:
            if not r["LCSC"] and not r["MPN"]:
                continue      # (el RM2 no tiene código de LCSC: va con su número de fabricante, por compra global)
            w.writerow([sin_acentos(r["Value"]), r["Reference"], r["Footprint"].split(":")[-1], r["LCSC"], r["MPN"], r["Qty"]])
    print("listo:", os.listdir(FAB))


if __name__ == "__main__":
    main()
