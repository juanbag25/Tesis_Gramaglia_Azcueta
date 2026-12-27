"""BOM y posiciones de las dos placas v2 en el formato genérico que piden PCBWay y NextPCB (llave en mano).

    python hardware/fab_pcbway_nextpcb.py

Lee los archivos de JLCPCB de cada placa (`<placa>/fabricacion/<placa>_bom.csv` y `_cpl.csv`, que genera
`generador/fab.py`) y escribe en `<placa>/fabricacion/pcbway_nextpcb/`:
- `<placa>_bom.csv`: Designator, Qty, Manufacturer, Mfg Part #, Description, Package, Type, Notes.
  Esas fábricas compran cada pieza por fabricante y número de parte, no por código de LCSC.
- `<placa>_posiciones.csv`: la posición y la rotación de cada pieza (centroid / pick and place), en mm.
  Las rotaciones son las de KiCad, sin la corrección de JLCPCB (`fab.py` tampoco la aplica).
Los Gerber son los mismos que para JLCPCB (`<placa>_gerber.zip`). Si cambia una pieza, se corre
`fab.py` y después este script.
"""

from __future__ import annotations

import csv
from pathlib import Path

HW = Path(__file__).resolve().parent
PLACAS = ("placa_v2_simple", "placa_v2_sofisticada")

EXACTA = "Exact part only, no substitution."
EQUIV = "Equivalent OK: same value, package and dielectric/tolerance, equal or higher voltage rating."

# MPN -> (fabricante, descripción, nota). El MPN manda; la descripción es para quien revisa la BOM.
PIEZAS = {
    "CL10A475KO8NNNC": ("Samsung Electro-Mechanics", "Capacitor 4.7uF X5R 0603", EQUIV),
    "CL05B104KO5NNNC": ("Samsung Electro-Mechanics", "Capacitor 100nF X7R 0402", EQUIV),
    "CL05A475MP5NRNC": ("Samsung Electro-Mechanics", "Capacitor 4.7uF X5R 0402", EQUIV),
    "CL05A225MQ5NSNC": ("Samsung Electro-Mechanics", "Capacitor 2.2uF X5R 0402", EQUIV),
    "CL10A106KP8NNNC": ("Samsung Electro-Mechanics", "Capacitor 10uF X5R 0603", EQUIV),
    "CL05A105KA5NQNC": ("Samsung Electro-Mechanics", "Capacitor 1uF X5R 0402", EQUIV),
    "0402CG150J500NT": ("FH (Guangdong Fenghua)", "Capacitor 15pF C0G 0402", EQUIV),
    "B5819W": ("CJ (Jiangsu Changjing)", "Schottky diode 40V 1A SOD-123", "Equivalent OK: B5819W, same package."),
    "TYPE-C-31-M-12": ("Korean Hroparts Elec (HRO)", "USB-C receptacle 16-pin SMD", EXACTA),
    "XY-S2B-PH-SM4-TB": ("XKB / equivalent", "JST PH 2-pin 2.0mm SMD right-angle header (battery)",
                         "JST S2B-PH-SM4-TB(LF)(SN) or pin-compatible equivalent. Mind pin 1 = +."),
    "SM02B-SRSS-TB": ("JST", "JST SH 2-pin 1.0mm SMD right-angle header", "JST original SM02B-SRSS-TB(LF)(SN)."),
    "KT-0603R": ("Hubei KENTO", "LED red 0603", "Equivalent OK: red LED 0603."),
    "KT-0603YG": ("Hubei KENTO", "LED green 0603", "Equivalent OK: green LED 0603."),
    "SC1633": ("Raspberry Pi", "Raspberry Pi Pico 2 W, WITHOUT headers, soldered flat as SMD module",
               EXACTA + " Castellated module placed flat on its pads."),
    "DMG2305UX-7": ("Diodes Incorporated", "P-MOSFET -20V SOT-23", EXACTA),
    "MMBT2222A": ("CJ (Jiangsu Changjing)", "NPN transistor SOT-23", "Equivalent OK: MMBT2222A, SOT-23."),
    "MCP73831T-2ACI/OT": ("Microchip", "Li-Po charger 4.20V SOT-23-5", EXACTA),
    "ICM-45686": ("TDK InvenSense", "6-axis IMU, LGA-14 3x2.5mm", EXACTA),
    "SN74LVC1G3157DBVR (UMW)": ("UMW or Texas Instruments", "SPDT analog switch SOT-23-6",
                                "SN74LVC1G3157DBVR from TI or UMW."),
    "AOTA-B201610S3R3-101-T": ("Abracon", "Inductor 3.3uH 2016", EXACTA),
    "RP2350B": ("Raspberry Pi", "Microcontroller RP2350B, QFN-80 10x10mm", EXACTA),
    "W25Q128JVPIQ": ("Winbond", "QSPI flash 128Mbit WSON-8 6x5mm", EXACTA),
    "SC1169 (RMC20452T)": ("Raspberry Pi", "Raspberry Pi Radio Module 2 (RM2), RMC20452T", EXACTA),
    "AP2112K-3.3TRG1": ("Diodes Incorporated", "LDO 3.3V 600mA SOT-23-5", EXACTA),
    "ABM8-272-T3": ("Abracon", "Crystal 12MHz 3225", EXACTA),
}


def resistencia(mpn: str, valor: str):
    if mpn.startswith("0402WGF"):
        return ("UNI-ROYAL", f"Resistor {valor} ohm 1% 0402",
                "Equivalent OK: same value, 0402, 1% or better.")
    return None


def main() -> None:
    for placa in PLACAS:
        fab = HW / placa / "fabricacion"
        salida = fab / "pcbway_nextpcb"
        salida.mkdir(exist_ok=True)
        with open(fab / f"{placa}_bom.csv", encoding="utf-8") as f:
            bom = list(csv.DictReader(f))
        with open(fab / f"{placa}_cpl.csv", encoding="utf-8") as f:
            cpl = list(csv.DictReader(f))

        filas, faltan, valores = [], [], {}
        for r in bom:
            mpn = r["MPN"].strip()
            datos = PIEZAS.get(mpn) or resistencia(mpn, r["Comment"])
            if datos is None:
                faltan.append(mpn)
                continue
            fabricante, desc, nota = datos
            mpn_limpio = mpn.split(" (")[0]
            refs = [d.strip() for d in r["Designator"].split(",")]
            for d in refs:
                valores[d] = (r["Comment"], r["Footprint"])
            filas.append([", ".join(refs), len(refs), fabricante, mpn_limpio, desc, r["Footprint"], "SMD", nota])
        if faltan:
            raise SystemExit(f"{placa}: faltan datos de {faltan}")

        # Excel abre bien el CSV con BOM de UTF-8.
        with open(salida / f"{placa}_bom.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Item #", "Designator", "Qty", "Manufacturer", "Mfg Part #", "Description / Value",
                        "Package / Footprint", "Type", "Notes"])
            for i, fila in enumerate(filas, 1):
                w.writerow([i, *fila])

        sin_bom = [c["Designator"] for c in cpl if c["Designator"] not in valores]
        if sin_bom:
            raise SystemExit(f"{placa}: posiciones sin BOM: {sin_bom}")
        with open(salida / f"{placa}_posiciones.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(["Designator", "Value", "Footprint", "Mid X (mm)", "Mid Y (mm)", "Layer", "Rotation"])
            for c in cpl:
                valor, huella = valores[c["Designator"]]
                w.writerow([c["Designator"], valor, huella, c["Mid X"].removesuffix("mm"),
                            c["Mid Y"].removesuffix("mm"), c["Layer"], c["Rotation"]])

        total = sum(f[1] for f in filas)
        print(f"{placa}: {len(filas)} líneas de BOM, {total} piezas, {len(cpl)} posiciones -> {salida}")


if __name__ == "__main__":
    main()
