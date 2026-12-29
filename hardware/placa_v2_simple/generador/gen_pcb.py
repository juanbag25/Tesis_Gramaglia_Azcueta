"""Genera el PCB de la placa v2 simple (corre con el python de KiCad): ubica, rutea, rellena y guarda.

Coordenadas locales (mm, origen arriba a la izquierda, y hacia abajo); en el archivo se suman OX, OY.
Las redes salen del netlist del esquemático. 2 capas: F.Cu y B.Cu, las dos con relleno de masa.
"""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pcbnew
import sexp
import modelo as M
from router import Router

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = M.REPO
OUT = os.path.join(REPO, "hardware", M.PROYECTO)
KIFP = os.path.join(M.KICAD, "share", "kicad", "footprints")
BIBFP = os.path.join(REPO, "hardware", "bibliotecas", "placa_v2.pretty")
NETLIST = M.NETLIST
OX, OY = 100.0, 100.0
W, H = 55.5, 42.0
SLOT = (0.0, 4.7, 9.0, 18.9)
SHY = H - 3.075
PITCH = 6.7

PLACE = {
    "M1": (25.5, 11.8, 270),
    "H1": (3.0, 26.0, 0),      # los otros dos agujeros están en la huella del Pico
    # Borde izquierdo: motor. Borde de abajo: 4 FSR, interruptor, batería y USB-C en la esquina
    "J7": (3.85, 31.6, 270),
    "J3": (3.6, SHY, 0), "J4": (10.3, SHY, 0), "J5": (17.0, SHY, 0), "J6": (23.7, SHY, 0), "J8": (30.4, SHY, 0),
    "J2": (38.95, H - 4.9, 0), "J1": (50.3, H - 3.65, 0),
    "JP1": (7.4, 24.75, 0), "TP2": (24.0, 25.2, 0), "TP1": (32.4, 31.6, 0),
    # Motor: llave y diodo al lado de su conector
    "D2": (8.45, 31.4, 270), "Q2": (12.05, 31.4, 270), "R5": (13.0, 28.0, 270),
    # IMU debajo de SDA, SCL e INT
    "U2": (17.6, 26.8, 0), "R10": (14.4, 25.3, 270), "R11": (20.6, 25.3, 270), "C3": (20.4, 27.7, 0), "C4": (17.1, 29.4, 0),
    # FSR: divisor y filtro debajo de sus pines del ADC, con AGND al lado
    "R1": (26.0, 25.6, 270), "C6": (27.2, 25.6, 270), "R2": (28.4, 25.6, 270), "C7": (29.6, 25.6, 270),
    "R3": (26.0, 28.6, 270), "C8": (27.2, 28.6, 270), "R4": (28.4, 28.6, 270), "C9": (29.6, 28.6, 270),
    "U3": (32.6, 26.6, 90), "C5": (32.6, 29.7, 0), "C10": (33.6, 34.6, 90),
    # Carga y alimentación
    "LED1": (37.6, 25.3, 180), "R7": (35.6, 27.1, 90), "Q3": (37.95, 29.9, 270),
    "U1": (42.0, 26.3, 0), "C2": (40.6, 29.9, 270), "C1": (43.0, 29.9, 270), "R6": (44.95, 27.2, 270),
    "Q1": (47.6, 25.5, 270), "D1": (50.6, 28.0, 270), "R8": (48.9, 31.6, 90), "R9": (53.6, 31.6, 90),
}

WIDTH = {"/VBUS_USB": 0.4, "/VBUS_PICO": 0.4, "/VSYS": 0.4, "/VBAT": 0.4, "/BAT+": 0.4, "/MOT_N": 0.4,
         "/AGND": 0.25}
W_SEÑAL = 0.2      # señales y 3V3: los pads del IMU y del USB-C van cada 0,5 mm
SEP_VIA_PAD = 0.2  # del cobre de una vía al de un pad: las vías van al lado de los pads, nunca adentro
SEP_VIAS = 0.85    # entre centros de dos vías de masa (0,5 mm entre agujeros de 0,3 mm, con margen de grilla)
ORDER = ["/USB_DP", "/USB_DM", "/CC1", "/CC2", "/VBUS_USB", "/VBUS_PICO", "/VSYS", "/VBAT", "/BAT+",
         "/STAT", "/LED1_A", "/PROG", "/MOT_B", "/MOT_N", "/MOT_PWM", "/LADO", "/RUN",
         "/I2C_SCL", "/I2C_SDA", "/IMU_INT", "/FSR_MUX", "/FSR_PUNTA", "/FSR_TALON", "/FSR_MED", "/FSR_LAT", "/AGND",
         "/3V3", "/MUX_SEL", "/EN", "/BOOT"]
LAYERS = {0: pcbnew.F_Cu, 2: pcbnew.B_Cu}


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(x + OX), mm(y + OY))


def L(v):
    return pcbnew.ToMM(v)


DS, DESC = {}, {}   # campos Datasheet y Description de cada símbolo, para que la paridad con el esquemático dé igual


def load_netlist():
    t = sexp.parse(open(NETLIST, encoding="utf-8").read())
    for c in sexp.find(sexp.first(t, "components"), "comp"):
        d = sexp.first(c, "datasheet")
        DS[sexp.first(c, "ref")[1]] = d[1] if d else "~"
        e = sexp.first(c, "description")
        DESC[sexp.first(c, "ref")[1]] = e[1] if e else ""
    pads = {}
    for n in sexp.find(sexp.first(t, "nets"), "net"):
        name = sexp.first(n, "name")[1]
        for nd in sexp.find(n, "node"):
            pads[(sexp.first(nd, "ref")[1], sexp.first(nd, "pin")[1])] = name
    return pads


def fp_load(lib_id):
    nick, name = lib_id.split(":")
    path = BIBFP if nick == "placa_v2" else os.path.join(KIFP, nick + ".pretty")
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        raise SystemExit("no encuentro la huella " + lib_id)
    fp.SetFPID(pcbnew.LIB_ID(nick, name))
    return fp


def outline_pts():
    x0, y0, x1, y1 = SLOT
    return [(0, 0), (W, 0), (W, H), (0, H), (0, y1), (x1, y1), (x1, y0), (0, y0)]


def caja(ref, x0, y0, x1, y1):
    """Rectángulo en coordenadas de la huella 'ref' (sin girar) -> rectángulo en la placa (giros de 90°)."""
    x, y, rot = PLACE[ref]
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[rot % 360]
    xs = [px * c + py * s for px, py in ((x0, y0), (x1, y1))]
    ys = [-px * s + py * c for px, py in ((x0, y0), (x1, y1))]
    return (x + min(xs), y + min(ys), x + max(xs), y + max(ys))


def pico(x0, y0, x1, y1):
    """Rectángulo en las coordenadas de la figura 5 del datasheet del Pico 2 W (origen abajo a la izquierda, USB
    arriba) -> rectángulo en la placa. La huella tiene el origen en el centro: (10,5; 25,5) del datasheet."""
    return caja("M1", x0 - 10.5, 25.5 - y0, x1 - 10.5, 25.5 - y1)


# Zonas sin cobre: (nombre, capa, pistas, vías, relleno, rectángulo); True = prohibido. El ruteador las esquiva y en la
# placa quedan como áreas de regla, así el relleno y el DRC de KiCad también las respetan.
SIN_COBRE = [
    # IMU (cuerpo de 3 x 2,5 mm): nada de cobre arriba entre sus filas de pads, y abajo sólo el relleno de masa
    ("IMU: sin cobre debajo", "F", True, True, True, caja("U2", -0.875, -0.625, 0.875, 0.625)),
    ("IMU: sin pistas debajo", "B", True, True, False, caja("U2", -1.5, -1.25, 1.5, 1.25)),
    # Pads del Pico que quedan a la vista por abajo y no se usan (datasheet §2.2): TP4, TP5 y los tres de SWD,
    # con 0,25 mm de margen
    ("Pico TP4 y TP5: sin cobre debajo", "F", True, True, True, pico(7.0, 38.0, 9.0, 42.5)),
    ("Pico SWD: sin cobre debajo", "F", True, True, True, pico(10.05, 18.76, 17.2, 20.84)),
]


def zonas_sin_cobre(board):
    """Áreas de regla de SIN_COBRE. Va antes de rutear: si el nombre de un método cambió en esta versión de KiCad,
    que falle acá y no después de varios minutos de ruteo."""
    for (nombre, capa, pistas, vias, relleno, (x0, y0, x1, y1)) in SIN_COBRE:
        z = pcbnew.ZONE(board)
        z.SetIsRuleArea(True)
        z.SetLayer(pcbnew.F_Cu if capa == "F" else pcbnew.B_Cu)
        z.SetDoNotAllowTracks(pistas)
        z.SetDoNotAllowVias(vias)
        z.SetDoNotAllowPads(False)
        z.SetDoNotAllowFootprints(False)
        sin_relleno = getattr(z, "SetDoNotAllowZoneFills", None) or getattr(z, "SetDoNotAllowCopperPour", None)
        if sin_relleno is None:
            raise SystemExit("este KiCad no tiene SetDoNotAllowZoneFills ni SetDoNotAllowCopperPour (áreas de regla)")
        sin_relleno(relleno)
        if hasattr(z, "SetZoneName"):
            z.SetZoneName(nombre)
        ol = z.Outline()
        ol.NewOutline()
        for (x, y) in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            ol.Append(mm(x + OX), mm(y + OY))
        board.Add(z)


def build():
    pads_net = load_netlist()
    board = pcbnew.CreateEmptyBoard()
    board.SetCopperLayerCount(2)
    nets = {}

    def net(name):
        if name not in nets:
            ni = pcbnew.NETINFO_ITEM(board, name)
            board.Add(ni)
            nets[name] = ni
        return nets[name]

    pts = outline_pts()
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetStart(P(*a)); s.SetEnd(P(*b))
        s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(mm(0.1))
        board.Add(s)
    for p in M.PARTES:
        x, y, rot = PLACE[p["ref"]]
        fp = fp_load(p["fp"])
        fp.SetReference(p["ref"]); fp.SetValue(p["value"])
        fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH("/" + p["uuid"]))
        if p["lcsc"]:
            fp.SetField("LCSC", p["lcsc"])
        if p.get("mpn"):
            fp.SetField("MPN", p["mpn"])
        fp.SetField("Datasheet", DS.get(p["ref"], "~"))
        fp.SetField("Description", DESC.get(p["ref"], ""))
        if p.get("no_bom"):
            fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
        if p["ref"] == "U2":
            fp.SetLocalClearance(mm(0.15))   # pads cada 0,5 mm: entre ellos quedan 0,15 mm
        board.Add(fp)
        for pad in fp.Pads():
            key = (p["ref"], pad.GetNumber())
            if key in pads_net:
                pad.SetNet(net(pads_net[key]))
    return board, nets


def pad_layers(pad):
    if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
        return [0, 1, 2]
    return [0] if pad.IsOnLayer(pcbnew.F_Cu) else []


def pad_rect(pad):
    bb = pad.GetBoundingBox()
    return (L(bb.GetX()) - OX, L(bb.GetY()) - OY, L(bb.GetRight()) - OX, L(bb.GetBottom()) - OY)


def pad_cells(R, pad, w=0.25):
    """Celdas donde una pista de ancho w puede terminar quedando entera dentro del pad."""
    bb = pad.GetBoundingBox()
    x0, y0, x1, y1 = L(bb.GetX()) - OX, L(bb.GetY()) - OY, L(bb.GetRight()) - OX, L(bb.GetBottom()) - OY
    h = w / 2 * 0.99
    cells = []
    for j in range(int(math.floor(y0 / R.s)), int(math.ceil(y1 / R.s)) + 1):
        for i in range(int(math.floor(x0 / R.s)), int(math.ceil(x1 / R.s)) + 1):
            x, y = i * R.s, j * R.s
            if all(pad.HitTest(P(x + dx, y + dy)) for dx, dy in ((0, 0), (h, 0), (-h, 0), (0, h), (0, -h))):
                cells.append((i, j))
    if not cells:
        c = pad.GetPosition()
        cells = [R.ij(L(c.x) - OX, L(c.y) - OY)]
    return cells


def setup_router(board):
    R = Router(W, H)
    R.sep_via_pad = SEP_VIA_PAD
    R.set_board(outline_pts())
    R.add_keepout_rect(0, 0, 0.5, 33.0)
    R.layer_off(1)                 # zona de la antena más allá del Pico (regla de su huella)
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                c = pad.GetPosition()
                R.add_hole(L(c.x) - OX, L(c.y) - OY, L(pad.GetDrillSize().x) / 2)
                continue
            lay = pad_layers(pad)
            if not lay:
                if pad.IsOnLayer(pcbnew.F_Paste):
                    # Pad de pasta sola (la pasta agrandada de los bordes del Pico): sin cobre, pero la regla de las
                    # vías del DRC lo cuenta como pad SMD, así que las vías también se quedan a sep_via_pad de él.
                    R.add_pad(*pad_rect(pad))
                continue
            rect = pad_rect(pad)
            R.add_rect(pad.GetNetname() or None, lay, *rect)
            R.add_pad(*rect)              # ninguna vía encima ni pegada a un pad
    for (_nombre, capa, sin_pistas, sin_vias, _relleno, rect) in SIN_COBRE:
        if sin_pistas:
            R.add_rect(None, [0 if capa == "F" else 2], *rect)      # como cobre ajeno: pistas y vías lo esquivan
        elif sin_vias:
            R.add_pad(*rect)                                        # como un pad: las vías se quedan afuera
    return R


def pads_of(board, netname):
    out = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == netname and pad_layers(pad):
                out.append((fp.GetReference(), pad))
    return out


def route_net(R, board, netname, log):
    w = WIDTH.get(netname, W_SEÑAL)
    pl = pads_of(board, netname)
    if len(pl) < 2:
        return True
    term = [(ref, pad, [(l, i, j) for (i, j) in pad_cells(R, pad, w) for l in pad_layers(pad)]) for ref, pad in pl]
    tree = list(term[0][2])
    pending = term[1:]
    ok = True
    masks = R.prepare(netname, w, 0.6)
    t0 = time.time()
    while pending:
        targets = [c for _, _, cells in pending for c in cells]
        path = R.route(netname, tree, targets, w=w, masks=masks, window=6.0, max_exp=600_000, allow_layers=(0, 2))
        if not path:
            path = R.route(netname, tree, targets, w=w, masks=masks, max_exp=1_500_000, allow_layers=(0, 2))
        if not path:
            log.append(f"FALLA {netname}: no llega a {[r + '.' + p.GetNumber() for r, p, _ in pending]}")
            ok = False
            break
        R.commit(netname, path, w, 0.6)
        end = path[-1]
        hit = next(k for k, (_, _, cells) in enumerate(pending) if end in cells)
        tree += path + pending[hit][2]
        pending.pop(hit)
    print(f"  {netname}: {'ok' if ok else 'FALLA'} ({time.time() - t0:.1f} s)", flush=True)
    return ok


# Pads de masa que quedan encerrados entre pads a 0,5 mm: se unen a su capacitor antes de rutear lo demás.
GND_ANTES = [(("U2", "6"), ("C4", "2")), (("U3", "2"), ("C5", "2"))]


def gnd_primero(R, board, log, w=0.25):
    pads = {(r, p.GetNumber()): p for r, p in pads_of(board, "/GND")}
    masks = R.prepare("/GND", w, 0.6)
    for a, b in GND_ANTES:
        src = [(0, i, j) for (i, j) in pad_cells(R, pads[a], w)]
        dst = [(0, i, j) for (i, j) in pad_cells(R, pads[b], w)]
        path = R.route("/GND", src, dst, w=w, masks=masks, allow_layers=(0,), max_exp=200_000)
        if not path:
            log.append(f"FALLA masa: {a[0]}.{a[1]} no llega a {b[0]}.{b[1]}")
            continue
        R.commit("/GND", path, w, 0.6)
        print(f"  masa: {a[0]}.{a[1]} → {b[0]}.{b[1]}", flush=True)


def gnd_vias(R, board, log):
    """Cada pad SMD de masa, con una pista corta a una vía que une los dos rellenos. La vía va al lado del pad.
    Se corre antes de rutear las señales: después no queda lugar al lado de los pads encerrados."""
    sin_via, con_via = [], []
    blocked, via_ok = R.prepare("/GND", 0.3, 0.6)
    masks = (blocked, via_ok)        # via_ok se va achicando: dos vías de masa no quedan con los agujeros pegados
    for ref, pad in pads_of(board, "/GND"):
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        src = [(0, i, j) for (i, j) in pad_cells(R, pad, 0.3)] or [(0, i, j) for (i, j) in pad_cells(R, pad, 0.2)]
        path = R.route("/GND", src, [], w=0.3, to_via=True, allow_layers=(0,), max_exp=400_000, masks=masks)
        if not path:
            sin_via.append((ref, pad))
            continue
        con_via.append((ref, pad))
        segs, _ = R.commit("/GND", path, 0.3, 0.6)
        l, i, j = path[-1]
        x, y = R.xy(i, j)
        R.add_via("/GND", x, y, 0.6)
        R.out_vias.append(("/GND", x, y, 0.6))
        R.apartar(via_ok, x, y, SEP_VIAS)
    # Los que quedaron encerrados (entre pads a 0,5 mm), con una pista al pad de masa más cercano.
    for ref, pad in sin_via:
        m2 = R.prepare("/GND", 0.25, 0.6)
        m2 = (m2[0], m2[1] & via_ok)
        src = [(0, i, j) for (i, j) in pad_cells(R, pad, 0.25)]
        # destino: un pad de masa que ya tiene su vía (los proxies de KiCad no sirven para comparar con "is")
        otros = [(0, i, j) for r2, p2 in con_via for (i, j) in pad_cells(R, p2, 0.25)]
        path = R.route("/GND", src, otros, w=0.25, allow_layers=(0, 2), max_exp=600_000, masks=m2)
        if not path:
            log.append(f"FALLA masa: {ref}.{pad.GetNumber()} no llega a otro pad de masa")
            continue
        R.commit("/GND", path, 0.25, 0.6)
        con_via.append((ref, pad))
        log.append(f"masa por pista: {ref}.{pad.GetNumber()}")


def unir_masa(R, board, log, w=0.25):
    """Último paso del ruteo: que ningún pad de masa dependa de un relleno que no le llega.

    Las dos capas llevan relleno de masa, pero las pistas lo cortan en islas, y una vía de masa que cae en una isla
    no une nada. Acá se mira qué pads de masa quedan unidos entre sí por pistas, vías o relleno (Router.alcanzable) y,
    si alguno queda aparte de la masa principal, se lo une con una pista."""
    pads = pads_of(board, "/GND")
    celdas = [[(l, i, j) for (i, j) in pad_cells(R, pad, 0.2) for l in pad_layers(pad)] for _, pad in pads]
    anillos = [pad_rect(pad) for _, pad in pads if pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD]
    propio = R.owner == R.nid("/GND")
    blocked, via_ok = R.prepare("/GND", w, 0.6)
    for (n, x, y, d) in R.out_vias:
        if n == "/GND":
            R.apartar(via_ok, x, y, SEP_VIAS)
    sin_unir = set()
    while True:
        grupos, quedan = [], list(range(len(pads)))
        while quedan:
            m = R.alcanzable("/GND", celdas[quedan[0]], w, anillos)
            juntos = [k for k in quedan if any(m[c] for c in ((l, j, i) for (l, i, j) in celdas[k]))]
            grupos.append((juntos, m))
            quedan = [k for k in quedan if k not in juntos]
        grupos.sort(key=lambda g: -len(g[0]))
        aparte = [g for g in grupos[1:] if g[0][0] not in sin_unir]
        if not aparte:
            break
        (juntos, m), principal = aparte[0], grupos[0][1]
        nombre = ", ".join(pads[k][0] + "." + pads[k][1].GetNumber() for k in juntos)
        src = [(int(l), int(i), int(j)) for l, j, i in zip(*(m & propio).nonzero())]
        dst = [(int(l), int(i), int(j)) for l, j, i in zip(*(principal & propio).nonzero())]
        path = R.route("/GND", src, dst, w=w, allow_layers=(0, 2), max_exp=1_500_000, masks=(blocked, via_ok))
        if not path:
            log.append(f"FALLA masa: {nombre} queda aparte de la masa principal")
            sin_unir.add(juntos[0])
            continue
        _, vias = R.commit("/GND", path, w, 0.6)
        for (x, y) in vias:
            R.apartar(via_ok, x, y, SEP_VIAS)
        propio = R.owner == R.nid("/GND")
        log.append(f"masa unida por pista: {nombre}")
    print(f"  masa: {len(pads)} pads unidos" + (f", {len(sin_unir)} grupos aparte" if sin_unir else ""), flush=True)


def to_board(board, nets, R):
    for (netname, l, x0, y0, x1, y1, w) in R.out_segs:
        if (x0, y0) == (x1, y1):
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1)); t.SetWidth(mm(w)); t.SetLayer(LAYERS[l])
        t.SetNet(nets[netname]); board.Add(t)
    puestas = []   # vías de una misma red casi encimadas (dos pads de masa que eligieron el mismo lugar): una sola
    for (netname, x, y, d) in R.out_vias:
        if any(n == netname and math.hypot(x - px, y - py) < 0.3 for (n, px, py) in puestas):
            continue      # la pista que llegaba a la otra termina adentro del cobre de esta
        puestas.append((netname, x, y))
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(0.3)); v.SetNet(nets[netname])
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        board.Add(v)


def zones(board, nets):
    pts = outline_pts()
    for layer, prio in ((pcbnew.F_Cu, 0), (pcbnew.B_Cu, 0)):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(nets["/GND"])
        z.SetAssignedPriority(prio)
        z.SetLocalClearance(mm(0.2))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.25)); z.SetThermalReliefSpokeWidth(mm(0.3))
        ol = z.Outline()
        ol.NewOutline()
        for (x, y) in pts:
            ol.Append(mm(x + OX), mm(y + OY))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


TEXTOS = [         # (texto, x, y, ángulo, alto) en la serigrafía de arriba; 1 mm de alto, el mínimo que pide JLCPCB
    ("MOTOR", 4.25, 28.2, 0, 1.0), ("+", 6.65, 29.7, 0, 1.0),
    ("PUNTA", 3.6, 34.95, 0, 1.0), ("TALÓN", 10.3, 34.95, 0, 1.0), ("MEDIAL", 17.0, 34.95, 0, 1.0),
    ("LATERAL", 23.7, 34.95, 0, 1.0), ("ON/OFF", 30.0, 35.05, 0, 1.0),
    ("BAT", 42.0, 32.85, 0, 1.0), ("+", 36.4, 33.0, 0, 1.0),
    ("BOOT", 31.2, 33.4, 0, 1.0), ("RUN", 24.0, 27.0, 0, 1.0), ("LADO", 7.4, 26.6, 0, 1.0),
]
TEXTOS_ABAJO = [   # serigrafía del dorso (sin piezas): título y referencia rápida de conectores
    ("PLACA V2 · SIMPLE · A · 2026-12", 27.0, 6.5, 0, 1.2),
    ("Tesis Gramaglia-Azcueta · ITBA", 27.0, 8.6, 0, 0.9),
    ("J8 interruptor: cerrado = apagado", 27.0, 12.2, 0, 0.9),
    ("J3 punta · J4 talón · J5 medial · J6 lateral", 27.0, 14.2, 0, 0.9),
    ("J7 motor · J2 batería: pin 1 = +", 27.0, 16.2, 0, 0.9),
    ("JP1 cerrado: GP17 a GND (CP-40)", 27.0, 18.2, 0, 0.9),
]


LIMPIAR = False   # quitar trazos de las huellas que pisen cobre o rótulos (modifica las huellas)


def _bb(item, crecer=0.0):
    b = item.GetBoundingBox()
    return (L(b.GetX()) - crecer, L(b.GetY()) - crecer, L(b.GetRight()) + crecer, L(b.GetBottom()) + crecer)


def _toca(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def serigrafia(board):
    """Rótulos propios (conectores, polaridad, pads) y el dibujo de las huellas sin nada encima de cobre expuesto.

    Se oculta la referencia y el valor de cada huella. Del dibujo de las huellas se saca: el de los pasivos y pads, y
    cualquier trazo que caiga sobre un pad, sobre un rótulo propio o sobre el dibujo de otra huella ya conservado
    (se recorre de la más grande a la más chica, así queda el contorno del Pico y de los conectores).
    """
    for fp in board.GetFootprints():
        for f in fp.GetFields():          # referencia, valor, LCSC, MPN...: ninguno a la vista
            f.SetVisible(False)
    rotulos = []
    abajo = [(t, x, y, a, h, True) for (t, x, y, a, h) in TEXTOS_ABAJO]
    for (txt, x, y, ang, alto, *rest) in [tuple(t) + (False,) for t in TEXTOS] + abajo:
        dorso = rest[-1] if rest else False
        t = pcbnew.PCB_TEXT(board)
        t.SetText(txt)
        t.SetLayer(pcbnew.B_SilkS if dorso else pcbnew.F_SilkS)
        t.SetPosition(P(x, y))
        t.SetTextAngleDegrees(ang)
        t.SetTextSize(pcbnew.VECTOR2I(mm(alto), mm(alto)))
        t.SetTextThickness(mm(0.15))
        if dorso:
            t.SetMirrored(True)
        board.Add(t)
        if not dorso:
            rotulos.append((txt, t))
    cobre = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.IsOnLayer(pcbnew.F_Mask) or pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                cobre.append((fp.GetReference() + "." + pad.GetNumber(), _bb(pad, 0.1)))
    for txt, t in rotulos:
        for nombre, b in cobre:
            if _toca(_bb(t), b):
                print(f"  aviso: el rótulo {txt!r} pisa {nombre}")
    ocupado = [_bb(t, 0.1) for _, t in rotulos]
    quitados = 0
    fps = sorted(board.GetFootprints(), key=lambda f: -(_bb(f)[2] - _bb(f)[0]) * (_bb(f)[3] - _bb(f)[1]))
    for fp in fps:
        ref = fp.GetReference()
        propios = []
        for g in [g for g in fp.GraphicalItems() if g.GetLayer() == pcbnew.F_SilkS]:
            if g.GetClass() in ("PCB_TEXT", "FP_TEXT") and not g.IsVisible():
                continue
            b = _bb(g)
            if LIMPIAR and (any(_toca(b, c) for _, c in cobre) or any(_toca(b, o) for o in ocupado)):
                fp.Remove(g)
                quitados += 1
            else:
                propios.append(_bb(g, 0.05))
        ocupado += propios
    print(f"  serigrafía: {len(rotulos)} rótulos arriba, {len(TEXTOS_ABAJO)} abajo; {quitados} trazos de huellas quitados")


def dump_json(board, R):
    pads = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if not pad_layers(pad) and pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                continue
            c = pad.GetPosition(); bb = pad.GetBoundingBox()
            pads.append(dict(ref=fp.GetReference(), pad=pad.GetNumber(), net=pad.GetNetname(),
                             x=round(L(c.x) - OX, 3), y=round(L(c.y) - OY, 3),
                             x0=round(L(bb.GetX()) - OX, 3), y0=round(L(bb.GetY()) - OY, 3),
                             x1=round(L(bb.GetRight()) - OX, 3), y1=round(L(bb.GetBottom()) - OY, 3),
                             smd=pad.GetAttribute() == pcbnew.PAD_ATTRIB_SMD))
        cyp = fp.GetCourtyard(pcbnew.F_CrtYd)
        if cyp.OutlineCount() == 0:
            continue
        cy = cyp.BBox()
        pads.append(dict(ref=fp.GetReference(), pad="__fp__", net="", x=0, y=0,
                         x0=round(L(cy.GetX()) - OX, 3), y0=round(L(cy.GetY()) - OY, 3),
                         x1=round(L(cy.GetRight()) - OX, 3), y1=round(L(cy.GetBottom()) - OY, 3), smd=False))
    json.dump(pads, open(os.path.join(HERE, "pads.json"), "w"), indent=0)
    tr = [dict(kind="seg", net=n, layer="FIB"[l], x0=x0, y0=y0, x1=x1, y1=y1, w=w) for (n, l, x0, y0, x1, y1, w) in R.out_segs]
    tr += [dict(kind="via", net=n, x=x, y=y, d=d) for (n, x, y, d) in R.out_vias]
    json.dump(tr, open(os.path.join(HERE, "tracks.json"), "w"), indent=0)


def main(route=True, from_json=False):
    t0 = time.time()
    board, nets = build()
    zonas_sin_cobre(board)
    R = setup_router(board)
    log = []
    if from_json:
        # Reusa el ruteo guardado: sirve para retocar serigrafía y zonas sin volver a rutear.
        for t in json.load(open(os.path.join(HERE, "tracks.json"))):
            if t["kind"] == "seg":
                R.out_segs.append((t["net"], "FIB".index(t["layer"]), t["x0"], t["y0"], t["x1"], t["y1"], t["w"]))
            else:
                R.out_vias.append((t["net"], t["x"], t["y"], t["d"]))
    elif route:
        gnd_primero(R, board, log)
        gnd_vias(R, board, log)
        for n in ORDER:
            route_net(R, board, n, log)
        unir_masa(R, board, log)
        dump_json(board, R)
    if route or from_json:
        to_board(board, nets, R)
        serigrafia(board)
        zones(board, nets)
    if not from_json:
        dump_json(board, R)
    os.makedirs(OUT, exist_ok=True)
    pcbnew.SaveBoard(os.path.join(OUT, M.PROYECTO + ".kicad_pcb"), board, True)
    print("\n".join(log) if log else "todas las redes ruteadas")
    print(f"pistas {len(R.out_segs)} · vías {len(R.out_vias)} · {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(route="--sin-rutas" not in sys.argv, from_json="--desde-json" in sys.argv)
