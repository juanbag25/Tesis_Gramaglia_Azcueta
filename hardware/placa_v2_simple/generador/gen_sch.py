"""Genera el esquemático de la placa v2 simple desde modelo.py (formato KiCad 10)."""
import os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sexp
from sexp import Sym as S
import modelo as M

REPO = M.REPO
OUT = os.path.join(REPO, "hardware", M.PROYECTO)
KI = os.path.join(M.KICAD, "share", "kicad", "symbols")
BIB = os.path.join(REPO, "hardware", "bibliotecas", "placa_v2.kicad_sym")

_libs = {}


def lib(nick):
    if nick not in _libs:
        path = BIB if nick == "placa_v2" else os.path.join(KI, nick + ".kicad_sym")
        _libs[nick] = sexp.load_symbol_lib(path)
    return _libs[nick]


def sym_def(lib_id):
    nick, name = lib_id.split(":")
    s = sexp.flatten(name, lib(nick))
    s[1] = lib_id
    return s


def eff(size=1.27, justify=None, hide=False):
    e = [S("effects"), [S("font"), [S("size"), size, size]]]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify])
    return e


def prop(name, value, x, y, ang=0, hide=False, size=1.27):
    p = [S("property"), name, value, [S("at"), x, y, ang], [S("show_name"), S("no")], [S("do_not_autoplace"), S("no")]]
    if hide:
        p.append([S("hide"), S("yes")])
    p.append(eff(size))
    return p


def g(v):
    return round(v / 1.27) * 1.27


# Posiciones del esquemático (mm, hoja A3). Agrupado por bloque; las redes se unen por etiquetas.
POS = {
    # Alimentación y carga
    "J1": (40.64, 63.5), "R8": (68.58, 88.9), "R9": (78.74, 88.9), "D1": (101.6, 50.8), "C1": (68.58, 50.8),
    "U1": (129.54, 63.5), "R6": (149.86, 81.28), "R7": (99.06, 71.12), "LED1": (99.06, 86.36), "C2": (162.56, 50.8),
    "J2": (40.64, 121.92), "Q3": (73.66, 121.92), "Q1": (106.68, 121.92),
    # Encendido y programación
    "J8": (147.32, 116.84), "C10": (165.1, 121.92), "JP1": (149.86, 144.78), "TP1": (172.72, 144.78), "TP2": (190.5, 144.78),
    # Pico
    "M1": (248.92, 101.6),
    # IMU
    "U2": (330.2, 63.5), "C3": (360.68, 45.72), "C4": (370.84, 45.72), "R10": (309.88, 38.1), "R11": (299.72, 38.1),
    # FSR
    "J3": (309.88, 132.08), "J4": (309.88, 152.4), "J5": (309.88, 172.72), "J6": (309.88, 193.04),
    "R1": (337.82, 134.62), "C6": (350.52, 134.62), "R2": (337.82, 154.94), "C7": (350.52, 154.94),
    "R3": (337.82, 175.26), "C8": (350.52, 175.26), "R4": (337.82, 195.58), "C9": (350.52, 195.58),
    "U3": (383.54, 182.88), "C5": (396.24, 165.1),
    # Motor
    "J7": (40.64, 182.88), "D2": (73.66, 175.26), "Q2": (93.98, 190.5), "R5": (78.74, 203.2),
    # Agujeros
    "H1": (195.58, 220.98),
}
FLAGS = {"VBUS_USB": (50.8, 35.56), "VSYS": (124.46, 109.22), "BAT+": (55.88, 139.7)}

TEXTOS = [
    ((25.4, 25.4), "Carga y alimentación: USB-C, cargador MCP73831, llave de batería (Q1) y protección contra batería invertida (Q3)"),
    ((137.16, 106.68), "Encendido (J8 a 3V3_EN), lado (JP1) y pads BOOT y RUN"),
    ((223.52, 25.4), "Pico 2 W soldado plano (TP2/TP3 = USB, TP6 = BOOTSEL)"),
    ((289.56, 25.4), "IMU ICM-45686 por I²C (0x68), INT1 a GP22"),
    ((289.56, 116.84), "FSR: divisor de 10 kΩ + filtro de 100 nF por canal; medial y lateral por la llave U3 (GP19 elige)"),
    ((25.4, 165.1), "Motor: NPN en GP18 con diodo flyback, alimentado de VSYS"),
    ((25.4, 228.6), "Placa v2, versión simple (CP-39). Fuente del diseño: docs/arquitectura/placa_v2.md §3–§4."),
]


def pin_point(X, Y, p):
    return (round(X + p["x"], 4), round(Y - p["y"], 4))


LABEL_ANG = {0: 180, 180: 0, 90: 270, 270: 90}
JUST = {0: ["left", "bottom"], 90: ["left", "bottom"], 180: ["right", "bottom"], 270: ["right", "bottom"]}


def main():
    os.makedirs(OUT, exist_ok=True)
    defs = {}
    for p in M.PARTES:
        defs.setdefault(p["sym"], sym_def(p["sym"]))
    defs["power:PWR_FLAG"] = sym_def("power:PWR_FLAG")

    body = []
    labels, ncs = [], []
    seen_points = {}

    def put_labels(ref, X, Y, sdef, pinmap):
        pins = [pp for pp in sexp.pins_of(sdef) if pp["unit"] in (0, 1)]
        by_pt = {}
        for pp in pins:
            by_pt.setdefault(pin_point(X, Y, pp), []).append(pp)
        for pt, group in by_pt.items():
            nets = {pinmap.get(pp["num"]) for pp in group}
            if len(nets) > 1:
                raise SystemExit(f"{ref}: pines apilados con redes distintas {nets}")
            net = nets.pop()
            if pt in seen_points and seen_points[pt] != (ref, net):
                raise SystemExit(f"{ref}: punto {pt} ya usado por {seen_points[pt]}")
            seen_points[pt] = (ref, net)
            ang = int(group[0]["ang"]) % 360
            if net is None:
                ncs.append([S("no_connect"), [S("at"), pt[0], pt[1]], [S("uuid"), M.uid("nc", ref, group[0]["num"])]])
            else:
                la = LABEL_ANG[ang]
                labels.append([S("label"), net, [S("at"), pt[0], pt[1], la], [S("fields_autoplaced"), S("yes")],
                               eff(1.27, JUST[la]), [S("uuid"), M.uid("lbl", ref, group[0]["num"])]])

    for p in M.PARTES:
        X, Y = POS[p["ref"]]
        sdef = defs[p["sym"]]
        in_bom = not p.get("no_bom")
        inst = [S("symbol"), [S("lib_id"), p["sym"]], [S("at"), X, Y, 0], [S("unit"), 1], [S("body_style"), 1],
                [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes") if in_bom else S("no")], [S("on_board"), S("yes")],
                [S("in_pos_files"), S("yes") if in_bom else S("no")], [S("dnp"), S("no")], [S("uuid"), p["uuid"]]]
        # Referencia y valor al costado del símbolo (KiCad los reacomoda al editar).
        inst.append(prop("Reference", p["ref"], X + 2.54, Y - 5.08))
        inst.append(prop("Value", p["value"], X + 2.54, Y + 5.08))
        inst.append(prop("Footprint", p["fp"], X, Y, hide=True))
        inst.append(prop("Datasheet", p.get("ds") or "~", X, Y, hide=True))
        inst.append(prop("Description", p.get("desc", ""), X, Y, hide=True))
        if p["lcsc"]:
            inst.append(prop("LCSC", p["lcsc"], X, Y, hide=True))
        if p.get("mpn"):
            inst.append(prop("MPN", p["mpn"], X, Y, hide=True))
        for pp in sexp.pins_of(sdef):
            if pp["unit"] in (0, 1):
                inst.append([S("pin"), pp["num"], [S("uuid"), M.uid("pin", p["ref"], pp["num"])]])
        inst.append([S("instances"), [S("project"), M.PROYECTO, [S("path"), "/" + M.ROOT_UUID,
                                                                   [S("reference"), p["ref"]], [S("unit"), 1]]]])
        body.append(inst)
        put_labels(p["ref"], X, Y, sdef, p["pins"])

    for i, (net, (X, Y)) in enumerate(FLAGS.items(), 1):
        ref = f"#FLG{i:02d}"
        sdef = defs["power:PWR_FLAG"]
        inst = [S("symbol"), [S("lib_id"), "power:PWR_FLAG"], [S("at"), X, Y, 0], [S("unit"), 1], [S("body_style"), 1],
                [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
                [S("in_pos_files"), S("yes")], [S("dnp"), S("no")], [S("uuid"), M.uid("flag", net)],
                prop("Reference", ref, X, Y - 2.54, hide=True), prop("Value", "PWR_FLAG", X, Y - 3.81),
                prop("Footprint", "", X, Y, hide=True), prop("Datasheet", "~", X, Y, hide=True),
                prop("Description", "", X, Y, hide=True)]
        for pp in sexp.pins_of(sdef):
            inst.append([S("pin"), pp["num"], [S("uuid"), M.uid("flagpin", net, pp["num"])]])
        inst.append([S("instances"), [S("project"), M.PROYECTO, [S("path"), "/" + M.ROOT_UUID,
                                                                   [S("reference"), ref], [S("unit"), 1]]]])
        body.append(inst)
        put_labels(ref, X, Y, sdef, {pp["num"]: net for pp in sexp.pins_of(sdef)})

    textos = [[S("text"), t, [S("exclude_from_sim"), S("no")], [S("at"), x, y, 0], eff(1.524, ["left", "bottom"]),
               [S("uuid"), M.uid("txt", t)]] for (x, y), t in TEXTOS]

    sch = [S("kicad_sch"), [S("version"), 20260101], [S("generator"), "eeschema"], [S("generator_version"), "10.0"],
           [S("uuid"), M.ROOT_UUID], [S("paper"), "A3"],
           [S("title_block"), [S("title"), "Placa v2 — versión simple (Pico 2 W + placa base)"], [S("date"), "2026-12-18"],
            [S("rev"), "A"], [S("company"), "Tesis Gramaglia–Azcueta · Bioingeniería ITBA"],
            [S("comment"), 1, "Diseño: docs/arquitectura/placa_v2.md (CP-39). Generado desde el modelo de la placa."],
            [S("comment"), 2, "Aprobada por Tobías y Juan (2026-12-18)."]],
           [S("lib_symbols")] + list(defs.values())] + textos + labels + ncs + body + \
          [[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]], [S("embedded_fonts"), S("no")]]
    path = os.path.join(OUT, M.PROYECTO + ".kicad_sch")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(sch) + "\n")
    print("esquemático:", path, "·", len(M.PARTES), "piezas,", len(labels), "etiquetas,", len(ncs), "sin conectar")


if __name__ == "__main__":
    main()
