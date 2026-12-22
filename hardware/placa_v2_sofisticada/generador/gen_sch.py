"""Genera el esquemático de la placa v2 sofisticada desde modelo.py (formato KiCad 10).

Cada pin lleva una etiqueta con su red: dos pines con la misma etiqueta están unidos, igual que con un cable.
Las piezas se acomodan solas, por bloques (alimentación, micro, radio, sensores), sin superponerse.
"""
import os, sys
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


BLOQUES = [   # (título, piezas) en el orden en que se acomodan
    ("Alimentación y carga: USB-C, cargador MCP73831, llave de batería (Q1), protección (Q3), regulador AP2112K y encendido",
     ["J1", "R8", "R9", "R20", "C1", "D1", "Q1", "C25", "U4", "R6", "R7", "LED1", "C2", "J2", "Q3", "U5", "C26", "C27",
      "R21", "C29", "J8", "R22", "R23", "C28", "R24", "R25"]),
    ("Micro RP2350B (núcleo copiado del diseño mínimo de Raspberry Pi), memoria QSPI, cristal y pads de programación",
     ["U1", "U2", "C21", "R16", "TP5", "Y1", "C3", "C4", "R13", "R14", "R15", "L1", "C5", "C6", "C7", "R12", "R19", "C22",
      "C8", "C9", "C10", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19", "C20", "TP1", "TP2", "TP3", "TP4"]),
    ("Radio RM2 en los pines de radio del Pico 2 W (GP23, GP24, GP25, GP29); luz de encendido y aviso de USB",
     ["U3", "R17", "R18", "C23", "C24", "R26", "LED2"]),
    ("IMU ICM-45686 (I²C, INT1 en GP22), 4 FSR directos a GP40–GP43, motor en GP18, lado (JP1) y agujeros",
     ["U6", "R10", "R11", "C30", "C31", "J3", "R1", "C32", "J4", "R2", "C33", "J5", "R3", "C34", "J6", "R4", "C35",
      "J7", "D2", "Q2", "R5", "JP1", "H1", "H2", "H3"]),
]
ANCHO = 560.0          # ancho útil de la hoja (A1: 841 mm)
CHAR = 1.15            # ancho aproximado de un carácter de etiqueta (mm)


def caja(sdef, pinmap):
    """Caja de la pieza con sus etiquetas: (izq, arriba, der, abajo) relativa al origen, en coordenadas de hoja."""
    pins = [pp for pp in sexp.pins_of(sdef) if pp["unit"] in (0, 1)]
    if not pins:
        return (-5.08, -5.08, 5.08, 5.08)
    x0 = y0 = 1e9
    x1 = y1 = -1e9
    for pp in pins:
        x, y = pp["x"], -pp["y"]
        largo = CHAR * len(pinmap.get(pp["num"]) or "") + 2.54
        ang = int(pp["ang"]) % 360
        dx = {0: -largo, 180: largo}.get(ang, 0)
        dy = {270: -largo, 90: largo}.get(ang, 0)
        x0, x1 = min(x0, x, x + dx), max(x1, x, x + dx)
        y0, y1 = min(y0, y, y + dy), max(y1, y, y + dy)
    return (x0 - 2.54, y0 - 2.54, x1 + 2.54, y1 + 2.54)


def acomodar(defs):
    pos, textos = {}, []
    partes = {p["ref"]: p for p in M.PARTES}
    y = 30.48
    for titulo, refs in BLOQUES:
        textos.append(((25.4, y), titulo))
        y += 7.62
        x, fila = 25.4, 0.0
        for ref in refs:
            p = partes[ref]
            b = caja(defs[p["sym"]], p["pins"])
            w, h = b[2] - b[0], b[3] - b[1]
            if x + w > 25.4 + ANCHO and x > 25.4:
                y += fila + 5.08
                x, fila = 25.4, 0.0
            pos[ref] = (g(x - b[0]), g(y - b[1]))
            x += w + 5.08
            fila = max(fila, h)
        y += fila + 15.24
    return pos, textos, y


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
    POS, TEXTOS, y_fin = acomodar(defs)
    FLAGS = {net: (g(25.4 + 25.4 * i), g(y_fin + 10.16)) for i, net in enumerate(M.BANDERAS)}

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

    TEXTOS.append(((25.4, g(y_fin + 22.86)), "Placa v2, versión sofisticada (ADR-066). Fuente del diseño: docs/arquitectura/placa_v2.md §3 y §5. "
                                             "Las redes se unen por etiquetas: misma etiqueta = mismo cable."))
    textos = [[S("text"), t, [S("exclude_from_sim"), S("no")], [S("at"), x, y, 0], eff(1.905, ["left", "bottom"]),
               [S("uuid"), M.uid("txt", t)]] for (x, y), t in TEXTOS]

    sch = [S("kicad_sch"), [S("version"), 20260101], [S("generator"), "eeschema"], [S("generator_version"), "10.0"],
           [S("uuid"), M.ROOT_UUID], [S("paper"), "A1"],
           [S("title_block"), [S("title"), "Placa v2 — versión sofisticada (RP2350B + RM2)"], [S("date"), "2026-12-18"],
            [S("rev"), "A"], [S("company"), "Tesis Gramaglia–Azcueta · Bioingeniería ITBA"],
            [S("comment"), 1, "Diseño: docs/arquitectura/placa_v2.md (ADR-066). Generado desde el modelo de la placa."],
            [S("comment"), 2, "Núcleo del RP2350B según el diseño mínimo de Raspberry Pi (MIT)."]],
           [S("lib_symbols")] + list(defs.values())] + textos + labels + ncs + body + \
          [[S("sheet_instances"), [S("path"), "/", [S("page"), "1"]]], [S("embedded_fonts"), S("no")]]
    path = os.path.join(OUT, M.PROYECTO + ".kicad_sch")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(sch) + "\n")
    print("esquemático:", path, "·", len(M.PARTES), "piezas,", len(labels), "etiquetas,", len(ncs), "sin conectar,",
          f"alto usado {y_fin:.0f} mm")


if __name__ == "__main__":
    main()
