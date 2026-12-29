"""Genera el PCB de la placa v2 sofisticada (corre con el Python de KiCad): ubica, copia el núcleo, rutea y rellena.

4 capas, 1,0 mm: F.Cu (piezas y pistas), In1.Cu (plano de masa), In2.Cu (plano de 3V3), B.Cu (pistas).
El regulador del núcleo, el USB y el capacitor de QSPI/OTP se copian del diseño mínimo de Raspberry Pi
(nucleo_minimo.json, relativo al pin del regulador): las piezas, sus zonas de cobre, sus pistas y sus vías.
Coordenadas locales en mm, origen arriba a la izquierda; en el archivo se suman OX, OY.

Uso: gen_pcb.py [--sin-rutas] [--desde-json]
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
NUCLEO = json.load(open(os.path.join(HERE, "nucleo_minimo.json"), encoding="utf-8"))
OX, OY = 100.0, 100.0
W, H = 42.0, 48.0
UX, UY = 21.0, 20.5                 # centro del RP2350B
CL = 0.15                          # separación de cobre (reglas de 4 capas de JLCPCB, con margen)
VIA = 0.45                         # vías de 0,45/0,2 mm
SEP_VIA_PAD = 0.2                  # del cobre de una vía al de un pad: las vías van al lado de los pads, nunca adentro

PLACE = {
    "U1": (UX, UY, 0),
    # Arriba: USB-C, sus resistencias de CC y la memoria a la izquierda de los pines de QSPI
    "J1": (21.4, 3.65, 180), "R8": (24.6, 10.0, 0), "R9": (19.0, 10.0, 0),
    # memoria a la izquierda de los pines de QSPI: SD0, SCLK y SD3 llegan en diagonal a su columna derecha
    "U2": (12.5, 12.0, 0), "C19": (18.8, 11.6, 90), "C21": (17.0, 10.2, 90),
    "H1": (3.0, 3.0, 0), "H2": (3.0, 16.4, 0), "H3": (39.0, 3.0, 0),
    # Carga y power path arriba a la derecha; la batería en el borde derecho
    "J2": (36.86, 16.0, 90), "U4": (29.4, 3.0, 0), "C1": (33.6, 1.8, 0), "C2": (33.6, 5.0, 0), "R6": (29.4, 5.6, 0),
    "R7": (33.6, 6.9, 0), "LED1": (36.6, 6.9, 0), "R20": (32.6, 10.3, 90), "D1": (36.0, 9.0, 0),
    "R24": (40.4, 8.0, 90), "R25": (40.4, 10.2, 90),            # aviso de USB: el divisor, junto al VBUS
    "Q1": (29.4, 9.2, 0), "Q3": (29.4, 12.9, 0),
    # ADC_AVDD y medición de la batería, junto a sus pines
    "R19": (27.8, 15.4, 0), "C22": (27.8, 16.5, 0), "R22": (30.4, 15.4, 0), "R23": (30.4, 16.5, 0), "C28": (30.4, 17.6, 0),
    # Regulador de 3,3 V y encendido, a la izquierda junto al interruptor
    "J8": (3.4, 9.6, 270), "U5": (9.0, 16.9, 0), "C25": (9.0, 19.6, 0), "C26": (12.2, 19.6, 90), "C27": (12.2, 16.9, 90),
    "R21": (7.95, 13.6, 90), "C29": (7.95, 11.2, 90), "R16": (8.4, 7.0, 0),
    # Motor
    "J7": (3.4, 22.6, 270), "D2": (8.0, 23.0, 90), "Q2": (11.4, 23.4, 0), "R5": (14.4, 24.4, 90),
    # Lado e IMU
    "JP1": (3.6, 27.6, 0), "U6": (11.6, 27.8, 0), "R10": (14.8, 28.0, 90), "R11": (16.0, 28.0, 90),
    "C30": (8.2, 27.2, 90), "C31": (11.6, 30.4, 0),
    # Cristal, debajo de XIN y XOUT
    # (como en el diseño mínimo: la resistencia justo debajo de XOUT, los capacitores a los lados y el cristal abajo)
    "R13": (21.2, 28.0, 270), "C3": (19.8, 30.0, 270), "C4": (23.0, 30.0, 270), "Y1": (21.4, 32.8, 0),
    # Pads de programación, a la derecha de la radio
    "TP1": (21.0, 38.5, 0), "TP2": (23.4, 38.5, 0), "TP3": (25.8, 38.5, 0), "TP4": (28.2, 38.5, 0), "TP5": (7.0, 4.0, 0),
    # Radio RM2 abajo a la izquierda, con la antena hacia el borde de abajo
    "U3": (10.0, H - 8.25, 180), "C23": (3.6, 30.2, 0), "C24": (7.0, 30.4, 0),
    "R17": (18.4, 36.0, 90), "R18": (18.3, 28.8, 90),
    "R26": (24.8, 33.6, 90), "LED2": (27.0, 33.6, 90),
    # FSR: conectores en el borde derecho (lateral arriba, punta abajo, como los pines del ADC) y su divisor
    "J6": (38.675, 24.4, 90), "J5": (38.675, 30.7, 90), "J4": (38.675, 37.0, 90), "J3": (38.675, 43.3, 90),
    # (en escalera, en el mismo orden que los pines del ADC y los conectores: ninguna pista cruza a otra;
    #  el pad de la señal arriba y el de masa abajo)
    "R4": (33.0, 21.7, 270), "C35": (34.2, 21.7, 270), "R3": (31.5, 24.0, 270), "C34": (32.7, 24.0, 270),
    "R2": (30.0, 26.4, 270), "C33": (31.2, 26.4, 270), "R1": (28.5, 28.8, 270), "C32": (29.7, 28.8, 270),
    # Desacople del RP2350B (los pines van por vías a los planos; estos capacitores, cerca)
    "C8": (14.4, 18.3, 0), "C16": (14.4, 20.3, 0), "C9": (14.4, 22.3, 0),
    "C10": (17.2, 27.4, 90), "C11": (18.4, 33.6, 90), "C17": (25.8, 27.6, 90),
    "C12": (27.4, 27.6, 90), "C13": (27.4, 23.2, 90), "C18": (27.4, 25.4, 90), "C14": (27.8, 17.6, 0), "C15": (14.2, 16.4, 0),
}

WIDTH = {"/VBUS_USB": 0.4, "/VSYS": 0.4, "/VBAT": 0.4, "/BAT+": 0.4, "/MOT_N": 0.4, "/1V1": 0.3,
         "/USB_DP": 0.2, "/USB_DM": 0.2}
W_SEÑAL = 0.15
SIN_RUTEO = {"/VREG_LX", "/VREG_AVDD", "/USB_DP_U", "/USB_DM_U", "/GND", "/3V3"}   # copiados o por planos
ORDER = ["/USB_DP", "/USB_DM", "/CC1", "/CC2", "/VBUS_USB", "/VBAT", "/BAT+", "/VSYS", "/1V1",
         "/QSPI_SS", "/QSPI_SD1", "/QSPI_SD2", "/QSPI_SD0", "/QSPI_SCLK", "/QSPI_SD3",
         "/XIN", "/XOUT", "/XOUT_R", "/SWCLK", "/SWDIO", "/RUN",
         "/FSR_PUNTA", "/FSR_TALON", "/FSR_MED", "/FSR_LAT", "/ADC_AVDD", "/VBAT_S",   # de adentro hacia afuera
         "/WL_ON", "/WL_CS", "/WL_IRQ", "/WL_D", "/WL_DO", "/WL_CLK",   # WL_IRQ antes que WL_D: si no, R18 queda encerrada
         "/I2C_SCL", "/I2C_SDA", "/IMU_INT", "/LADO", "/MOT_PWM", "/MOT_B", "/MOT_N", "/EN",
         "/STAT", "/LED1_A", "/PROG", "/LED_ON", "/LED2_A", "/VBUS_S", "/BOOT"]
# Piezas cuyas vías a los planos se ponen antes de rutear las señales: el desacople del RP2350B y de la memoria, los
# capacitores del cristal y el regulador. Si van al final, las pistas ya no les dejan lugar al lado del pad.
PRIMERO_AL_PLANO = {"C8", "C9", "C10", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C18", "C19", "C21",
                    "C3", "C4", "U5"}
# Pads del IMU que no llevan vía propia: bajan a los planos por una pista hasta su capacitor o su resistencia (ANTES),
# así no queda ninguna vía pegada al sensor.
IMU_POR_ENLACE = {("U6", "1"), ("U6", "5"), ("U6", "6"), ("U6", "8"), ("U6", "12")}
LAYERS = {0: pcbnew.F_Cu, 1: pcbnew.In2_Cu, 2: pcbnew.B_Cu}
CAPA = {"F.Cu": 0, "B.Cu": 2}


def mm(v):
    return pcbnew.FromMM(v)


def P(x, y):
    return pcbnew.VECTOR2I(mm(x + OX), mm(y + OY))


def L(v):
    return pcbnew.ToMM(v)


DS, DESC = {}, {}
FIJAS = set()      # vías fijas (copiadas o de los pines de alimentación), para saber si el ruteo las usó


def load_netlist():
    t = sexp.parse(open(NETLIST, encoding="utf-8").read())
    for c in sexp.find(sexp.first(t, "components"), "comp"):
        ref = sexp.first(c, "ref")[1]
        d = sexp.first(c, "datasheet")
        DS[ref] = d[1] if d else "~"
        e = sexp.first(c, "description")
        DESC[ref] = e[1] if e else ""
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
    return [(0, 0), (W, 0), (W, H), (0, H)]


def caja(ref, x0, y0, x1, y1):
    """Rectángulo en coordenadas de la huella 'ref' (sin girar) -> rectángulo en la placa (giros de 90°)."""
    x, y, rot = PLACE[ref]
    c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[rot % 360]
    xs = [px * c + py * s for px, py in ((x0, y0), (x1, y1))]
    ys = [-px * s + py * c for px, py in ((x0, y0), (x1, y1))]
    return (x + min(xs), y + min(ys), x + max(xs), y + max(ys))


# Zonas sin cobre: (nombre, capa, pistas, vías, relleno, rectángulo); True = prohibido. El ruteador las esquiva y en la
# placa quedan como áreas de regla, así el relleno y el DRC de KiCad también las respetan.
SIN_COBRE = [
    # IMU (cuerpo de 3 x 2,5 mm): nada de cobre arriba entre sus filas de pads, y ninguna vía bajo el cuerpo.
    # Debajo quedan los planos de masa y de 3V3.
    ("IMU: sin cobre debajo", "F", True, True, True, caja("U6", -0.875, -0.625, 0.875, 0.625)),
    ("IMU: sin vías debajo", "F", False, True, False, caja("U6", -1.5, -1.25, 1.5, 1.25)),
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


def pin61(board):
    u = board.FindFootprintByReference("U1")
    p = [pd for pd in u.Pads() if pd.GetNumber() == "61"][0].GetPosition()
    return L(p.x) - OX, L(p.y) - OY


def build():
    pads_net = load_netlist()
    board = pcbnew.CreateEmptyBoard()
    board.SetCopperLayerCount(4)
    board.GetDesignSettings().SetBoardThickness(mm(1.0))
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
    place = dict(PLACE)
    # U1 primero, para ubicar el núcleo respecto de su pin 61
    partes = sorted(M.PARTES, key=lambda p: p["ref"] != "U1")
    for p in partes:
        ref = p["ref"]
        if ref not in place:
            if ref not in NUCLEO["piezas"]:
                raise SystemExit("sin posición: " + ref)
            x61, y61 = pin61(board)
            c = NUCLEO["piezas"][ref]
            place[ref] = (x61 + c["x"], y61 + c["y"], c["rot"])
        x, y, rot = place[ref]
        fp = fp_load(p["fp"])
        fp.SetReference(ref); fp.SetValue(p["value"])
        fp.SetPosition(P(x, y)); fp.SetOrientationDegrees(rot)
        fp.SetPath(pcbnew.KIID_PATH("/" + p["uuid"]))
        if p["lcsc"]:
            fp.SetField("LCSC", p["lcsc"])
        if p.get("mpn"):
            fp.SetField("MPN", p["mpn"])
        fp.SetField("Datasheet", DS.get(ref, "~"))
        fp.SetField("Description", DESC.get(ref, ""))
        if p.get("no_bom"):
            fp.SetExcludedFromBOM(True); fp.SetExcludedFromPosFiles(True)
        if ref in ("U6",):
            fp.SetLocalClearance(mm(0.15))
        board.Add(fp)
        for pad in fp.Pads():
            key = (ref, pad.GetNumber())
            if key in pads_net:
                pad.SetNet(net(pads_net[key]))
    for n in ("/GND", "/3V3", "/1V1"):
        net(n)
    return board, nets


# ---------- cobre copiado del diseño mínimo y vías de alimentación del RP2350B ----------
def cobre_fijo(board, nets):
    """Devuelve zonas, pistas y vías ya puestas (en coordenadas locales) para el ruteador y las agrega a la placa."""
    x61, y61 = pin61(board)
    zonas, pistas, vias, terminales = [], [], [], {}
    for z in NUCLEO["zonas"]:
        pts = [(x61 + a, y61 + b) for a, b in z["puntos"]]
        zonas.append(("/" + z["red"], pts, z))
    for t in NUCLEO["pistas"]:
        pistas.append(("/" + t["red"], CAPA[t["capa"]], x61 + t["a"][0], y61 + t["a"][1], x61 + t["b"][0], y61 + t["b"][1], t["ancho"]))
    for v in NUCLEO["vias"]:
        vias.append(("/" + v["red"], x61 + v["x"], y61 + v["y"], v["d"], v["taladro"]))
    # VREG_VIN (pin 64): la zona chica de 3V3 baja hasta adentro del anillo de pads; ahí va una vía al plano de 3V3.
    vx, vy = x61 - 1.2, y61 + 1.6
    pistas.append(("/3V3", 0, vx, y61 + 0.7, vx, vy, 0.2))
    vias.append(("/3V3", vx, vy, VIA, 0.2))
    # Pines de alimentación del RP2350B: pista corta hacia adentro y vía (IOVDD al plano de 3V3; DVDD a la red 1V1).
    u = board.FindFootprintByReference("U1")
    alim = {}
    for pd in u.Pads():
        n = pd.GetNumber()
        if not n.isdigit() or int(n) > 80:
            continue
        red = pd.GetNetname()
        if red in ("/3V3", "/1V1") and n not in ("64", "65", "68", "69"):
            alim[int(n)] = (pd, red)
    for n, (pd, red) in alim.items():
        c = pd.GetPosition()
        px, py = L(c.x) - OX, L(c.y) - OY
        dx, dy = UX - px, UY - py
        if abs(dx) > abs(dy):
            ux, uy = (1 if dx > 0 else -1), 0
        else:
            ux, uy = 0, (1 if dy > 0 else -1)
        lado = (n - 1) // 20
        antes = (n - 1 in alim) and (n - 2) // 20 == lado
        despues = (n + 1 in alim) and n // 20 == lado
        # a lo largo del lado: el número de pin crece en la dirección (sx, sy)
        sx, sy = ((0, 1), (1, 0), (0, -1), (-1, 0))[lado]
        corr = 0.3 if antes else (-0.3 if despues else 0.0)
        mx, my = px + ux * 0.6, py + uy * 0.6                  # pasando el extremo de los pads
        ex, ey = mx + ux * 0.4 + sx * corr, my + uy * 0.4 + sy * corr
        pistas.append((red, 0, px, py, mx, my, 0.2, red == "/3V3"))
        pistas.append((red, 0, mx, my, ex, ey, 0.2, red == "/3V3"))
        vias.append((red, ex, ey, VIA, 0.2, red == "/3V3"))
        if red == "/1V1":
            terminales.setdefault(red, []).append((ex, ey, "U1", str(n)))
    for (red, pts, z) in zonas:
        zz = pcbnew.ZONE(board)
        zz.SetLayer(pcbnew.F_Cu)
        zz.SetNet(nets[red])
        zz.SetAssignedPriority(10 + z["prioridad"])
        zz.SetLocalClearance(mm(max(z["separacion"], CL)))
        zz.SetMinThickness(mm(z["ancho_min"]))
        zz.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if z["conexion"] == 2 else pcbnew.ZONE_CONNECTION_THERMAL)
        ol = zz.Outline()
        ol.NewOutline()
        for (x, y) in pts:
            ol.Append(mm(x + OX), mm(y + OY))
        board.Add(zz)
    return zonas, pistas, vias, terminales


def pad_layers(pad):
    if pad.GetAttribute() in (pcbnew.PAD_ATTRIB_PTH, pcbnew.PAD_ATTRIB_NPTH):
        return [0, 1, 2]
    return [0] if pad.IsOnLayer(pcbnew.F_Cu) else []


def pad_cells(R, pad, w=0.2):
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


def keepouts_rf(board):
    """Rectángulos (locales) de las zonas sin cobre de las huellas (la antena del RM2)."""
    out = []
    for fp in board.GetFootprints():
        for z in fp.Zones():
            if z.GetIsRuleArea() and z.GetDoNotAllowTracks():
                b = z.GetBoundingBox()
                out.append((L(b.GetX()) - OX, L(b.GetY()) - OY, L(b.GetRight()) - OX, L(b.GetBottom()) - OY))
    return out


def setup_router(board, zonas, pistas, vias):
    R = Router(W, H, clearance=CL, edge_clear=0.3, hole_clear=0.2)
    R.margen = 0.04
    R.sep_via_pad = SEP_VIA_PAD
    R.set_board(outline_pts())
    for (x0, y0, x1, y1) in keepouts_rf(board):
        R.add_keepout_rect(max(0, x0), max(0, y0), min(W, x1), min(H, y1))
    R.layer_off(1)                   # In2 es el plano de 3V3: no se rutea por ahí
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
                c = pad.GetPosition()
                R.add_hole(L(c.x) - OX, L(c.y) - OY, L(pad.GetDrillSize().x) / 2)
                continue
            lay = pad_layers(pad)
            if not lay:
                continue
            bb = pad.GetBoundingBox()
            rect = (L(bb.GetX()) - OX, L(bb.GetY()) - OY, L(bb.GetRight()) - OX, L(bb.GetBottom()) - OY)
            R.add_rect(pad.GetNetname() or None, lay, *rect)
            R.add_pad(*rect)              # ninguna vía encima ni pegada a un pad
    for (_nombre, capa, sin_pistas, sin_vias, _relleno, rect) in SIN_COBRE:
        if sin_pistas:
            R.add_rect(None, [0 if capa == "F" else 2], *rect)      # como cobre ajeno: pistas y vías lo esquivan
        elif sin_vias:
            R.add_pad(*rect)                                        # como un pad: las vías se quedan afuera
    semilla = {}
    for (red, pts, z) in zonas:
        m = R.add_poly(red, [0], pts)
        semilla.setdefault(red, []).extend((0, int(i), int(j)) for j, i in zip(*m.nonzero()))
    for (red, l, x0, y0, x1, y1, w, *sem) in pistas:
        R.add_seg(red, l, x0, y0, x1, y1, w)
        R.out_segs.append((red, l, x0, y0, x1, y1, w))
        if sem and not sem[0]:
            continue
        a, b = R.ij(x0, y0), R.ij(x1, y1)
        semilla.setdefault(red, []).extend([(l, a[0], a[1]), (l, b[0], b[1])])
    for (red, x, y, d, t, *sem) in vias:
        R.add_via(red, x, y, d)
        R.out_vias.append((red, x, y, d))
        FIJAS.add((red, round(x, 2), round(y, 2)))
        if sem and not sem[0]:
            continue
        i, j = R.ij(x, y)
        semilla.setdefault(red, []).extend([(l, i, j) for l in (0, 2)])
    return R, semilla


def pads_of(board, netname):
    out = []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNetname() == netname and pad_layers(pad):
                out.append((fp.GetReference(), pad))
    return out


def route_net(R, board, netname, log, semilla=None, extra=()):
    w = WIDTH.get(netname, W_SEÑAL)
    pl = pads_of(board, netname)
    term = [(ref, pad, [(l, i, j) for (i, j) in pad_cells(R, pad, w) for l in pad_layers(pad)]) for ref, pad in pl]
    if semilla:
        tree = list(semilla)
        conj = set(tree)
        pending = [t for t in term if not any(c in conj for c in t[2])]
        for (x, y, ref, num) in extra:      # vías ya puestas que hay que unir al árbol (su pad ya está unido a ella)
            pending = [t for t in pending if not (t[0] == ref and t[1] is not None and t[1].GetNumber() == num)]
            i, j = R.ij(x, y)
            celdas = [(l, i + di, j + dj) for l in (0, 2) for di in (-1, 0, 1) for dj in (-1, 0, 1)]
            pending = [t for t in pending if not any(c in celdas for c in t[2])]
            pending.append(("vía", None, celdas))
    else:
        if len(pl) < 2:
            return True
        tree = list(term[0][2])
        pending = term[1:]
    ok = True
    masks = R.prepare(netname, w, VIA)
    t0 = time.time()
    while pending:
        targets = [c for _, _, cells in pending for c in cells]
        path = R.route(netname, tree, targets, w=w, via_d=VIA, masks=masks, window=6.0, max_exp=600_000, allow_layers=(0, 2))
        if not path:
            path = R.route(netname, tree, targets, w=w, via_d=VIA, masks=masks, max_exp=2_000_000, allow_layers=(0, 2))
        if not path:
            log.append(f"FALLA {netname}: no llega a {[r + '.' + (p.GetNumber() if p else '') for r, p, _ in pending]}")
            ok = False
            break
        R.commit(netname, path, w, VIA)
        end = path[-1]
        hit = next(k for k, (_, _, cells) in enumerate(pending) if end in cells)
        tree += path + pending[hit][2]
        pending.pop(hit)
    print(f"  {netname}: {'ok' if ok else 'FALLA'} ({time.time() - t0:.1f} s)", flush=True)
    return ok


# Pads de alimentación del IMU: se unen a un vecino de su red antes de rutear lo demás (quedan encerrados entre pads
# a 0,5 mm, y así bajan a los planos por las vías de sus capacitores y resistencias, no por una vía propia).
ANTES = [(("U6", "6"), ("C31", "2")), (("U6", "5"), ("C31", "1")), (("U6", "12"), ("R10", "2")),
         (("U6", "1"), ("C30", "2")), (("U6", "8"), ("R10", "2"))]


def enlaces_primero(R, board, log, w=0.15):
    pads = {(fp.GetReference(), pd.GetNumber()): pd for fp in board.GetFootprints() for pd in fp.Pads()}
    for a, b in ANTES:
        red = pads[a].GetNetname()
        assert red == pads[b].GetNetname(), (a, b)
        src = [(0, i, j) for (i, j) in pad_cells(R, pads[a], w)]
        dst = [(0, i, j) for (i, j) in pad_cells(R, pads[b], w)]
        path = R.route(red, src, dst, w=w, via_d=VIA, masks=R.prepare(red, w, VIA), allow_layers=(0,), max_exp=200_000)
        if not path:
            log.append(f"FALLA enlace {a} -> {b}")
            continue
        R.commit(red, path, w, VIA)
        print(f"  enlace {a[0]}.{a[1]} -> {b[0]}.{b[1]}", flush=True)


CON_VIA = {}      # red -> pads que ya bajaron al plano (por su vía o por una pista a un vecino que la tiene)


def vias_a_plano(R, board, netname, log, excluir=(), solo=None):
    """Cada pad SMD de la red baja con una vía al plano (GND en In1, 3V3 en In2); si no entra, pista al vecino.

    La vía va al lado del pad, con una pista corta: nunca adentro (Router.sep_via_pad). Se llama dos veces: antes de
    las señales, con 'solo' = las piezas que después quedarían encerradas, y al final, para los pads que falten."""
    sin, con = [], CON_VIA.setdefault(netname, [])
    hechos = {(r, p.GetNumber()) for r, p in con}
    masks = R.prepare(netname, 0.25, VIA)
    blocked, via_ok = masks
    via_ok = via_ok.copy()
    masks = (blocked, via_ok)

    def apartar(x, y, r=0.6):
        R.apartar(via_ok, x, y, r)
    for (n, x, y, d) in R.out_vias:
        if n == netname:
            apartar(x, y)
    for ref, pad in pads_of(board, netname):
        clave = (ref, pad.GetNumber())
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or clave in excluir or clave in hechos:
            continue
        if solo is not None and ref not in solo:
            continue
        src = [(0, i, j) for (i, j) in pad_cells(R, pad, 0.25)] or [(0, i, j) for (i, j) in pad_cells(R, pad, 0.15)]
        path = R.route(netname, src, [], w=0.25, via_d=VIA, to_via=True, allow_layers=(0,), max_exp=300_000, masks=masks)
        if not path:
            sin.append((ref, pad))
            continue
        con.append((ref, pad))
        R.commit(netname, path, 0.25, VIA)
        l, i, j = path[-1]
        x, y = R.xy(i, j)
        R.add_via(netname, x, y, VIA)
        R.out_vias.append((netname, x, y, VIA))
        apartar(x, y)
    for ref, pad in sin:
        m2 = R.prepare(netname, 0.15, VIA)
        src = [(0, i, j) for (i, j) in pad_cells(R, pad, 0.15)]
        otros = [(0, i, j) for r2, p2 in con for (i, j) in pad_cells(R, p2, 0.15)]
        path = R.route(netname, src, otros, w=0.15, via_d=VIA, allow_layers=(0, 2), max_exp=600_000, masks=m2)
        if not path:
            log.append(f"FALLA {netname}: {ref}.{pad.GetNumber()} sin vía ni vecino")
            continue
        R.commit(netname, path, 0.15, VIA)
        con.append((ref, pad))
    print(f"  {netname}: {len(con)} pads al plano" + (" (primera pasada)" if solo is not None else ""), flush=True)


def to_board(board, nets, R):
    for (netname, l, x0, y0, x1, y1, w) in R.out_segs:
        if (x0, y0) == (x1, y1):
            continue
        t = pcbnew.PCB_TRACK(board)
        t.SetStart(P(x0, y0)); t.SetEnd(P(x1, y1)); t.SetWidth(mm(w)); t.SetLayer(LAYERS[l])
        t.SetNet(nets[netname]); board.Add(t)
    capas_en = {}
    for (netname, l, x0, y0, x1, y1, w) in R.out_segs:
        for (x, y) in ((x0, y0), (x1, y1)):
            capas_en.setdefault((netname, round(x, 2), round(y, 2)), set()).add(l)

    def capas_via(netname, x, y, d):
        out = set()
        for (n, px, py), ls in capas_en.items():
            if n == netname and math.hypot(px - x, py - y) <= d / 2:
                out |= ls
        return out
    puestas = []
    for (netname, x, y, d) in R.out_vias:
        # Una vía fija (del núcleo o de un pin de alimentación) que el ruteo no usó por abajo no une nada: afuera.
        if (netname, round(x, 2), round(y, 2)) in FIJAS and netname not in ("/GND", "/3V3") \
                and 2 not in capas_via(netname, x, y, d):
            continue
        if any(n == netname and math.hypot(x - px, y - py) < 0.25 for (n, px, py) in puestas):
            continue
        puestas.append((netname, x, y))
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(P(x, y)); v.SetWidth(mm(d)); v.SetDrill(mm(0.25 if d >= 0.6 else 0.2)); v.SetNet(nets[netname])
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        board.Add(v)


def zones(board, nets):
    pts = outline_pts()
    for layer, red in ((pcbnew.F_Cu, "/GND"), (pcbnew.In1_Cu, "/GND"), (pcbnew.In2_Cu, "/3V3"), (pcbnew.B_Cu, "/GND")):
        z = pcbnew.ZONE(board)
        z.SetLayer(layer)
        z.SetNet(nets[red])
        z.SetAssignedPriority(0)
        z.SetLocalClearance(mm(0.2))
        z.SetMinThickness(mm(0.2))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
        z.SetThermalReliefGap(mm(0.2)); z.SetThermalReliefSpokeWidth(mm(0.25))
        ol = z.Outline()
        ol.NewOutline()
        for (x, y) in pts:
            ol.Append(mm(x + OX), mm(y + OY))
        board.Add(z)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())


TEXTOS = [        # (texto, x, y, ángulo, alto) arriba; 1 mm de alto, el mínimo que pide JLCPCB
    ("LATERAL", 34.95, 25.6, 90, 1.0), ("MEDIAL", 34.95, 31.4, 90, 1.0), ("TALÓN", 34.95, 37.0, 90, 1.0),
    ("PUNTA", 34.95, 43.3, 90, 1.0), ("BAT", 36.0, 10.9, 0, 1.0), ("+", 32.9, 18.4, 0, 1.0),
    ("IO", 21.0, 40.1, 0, 1.0), ("CK", 23.4, 36.9, 0, 1.0), ("GND", 25.8, 40.1, 0, 1.0), ("RUN", 28.2, 36.9, 0, 1.0),
    ("BOOT", 9.8, 4.0, 0, 1.0),
    # los dos conectores del borde izquierdo son iguales: el interruptor enchufado en el del motor puede dañar Q2
    ("ON/OFF", 3.4, 5.6, 0, 1.0), ("MOTOR", 3.5, 19.0, 0, 1.0), ("+", 6.3, 20.7, 0, 1.0), ("LADO", 1.2, 27.6, 90, 1.0),
]
TEXTOS_ABAJO = [   # dorso, sobre la franja sin cobre de la antena (ahí no hay vías ni pistas)
    ("PLACA V2 SOFISTICADA A 2026-12", 13.8, 43.8, 0, 0.8),
    ("J3 punta J4 talón J5 medial J6 lat", 13.8, 45.2, 0, 0.8),
    ("J7 motor J8 on/off J2 bat JP1 lado", 13.8, 46.6, 0, 0.8),
]


def serigrafia(board):
    for fp in board.GetFootprints():
        for f in fp.GetFields():
            f.SetVisible(False)
        for g in fp.GraphicalItems():
            if g.GetClass() in ("PCB_TEXT", "FP_TEXT") and g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS):
                g.SetVisible(False)
    for (txt, x, y, ang, alto, dorso) in [t + (False,) for t in TEXTOS] + [t + (True,) for t in TEXTOS_ABAJO]:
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
    zonas, pistas, vias, terminales = cobre_fijo(board, nets)
    R, semilla = setup_router(board, zonas, pistas, vias)
    log = []
    if from_json:
        R.out_segs, R.out_vias = [], []
        for t in json.load(open(os.path.join(HERE, "tracks.json"))):
            if t["kind"] == "seg":
                R.out_segs.append((t["net"], "FIB".index(t["layer"]), t["x0"], t["y0"], t["x1"], t["y1"], t["w"]))
            else:
                R.out_vias.append((t["net"], t["x"], t["y"], t["d"]))
    elif route:
        u1 = {(r, p.GetNumber()) for r, p in pads_of(board, "/3V3") + pads_of(board, "/1V1") if r == "U1"}
        enlaces_primero(R, board, log)
        sin_3v3 = u1 | {("C5", "1")} | IMU_POR_ENLACE
        sin_gnd = {("U1", "81"), ("U1", "62"), ("C5", "2"), ("C6", "2"), ("C7", "2")} | IMU_POR_ENLACE
        # Las vías a los planos necesitan lugar al lado de su pad. Las de PRIMERO_AL_PLANO van antes que las señales
        # (si no, las pistas las encierran); las demás, al final, para no taparles la salida a los pads de paso fino.
        vias_a_plano(R, board, "/3V3", log, excluir=sin_3v3, solo=PRIMERO_AL_PLANO)
        vias_a_plano(R, board, "/GND", log, excluir=sin_gnd, solo=PRIMERO_AL_PLANO)
        for n in ORDER:
            route_net(R, board, n, log, semilla.get(n) if n == "/1V1" else None, terminales.get(n, ()))
        vias_a_plano(R, board, "/3V3", log, excluir=sin_3v3)
        vias_a_plano(R, board, "/GND", log, excluir=sin_gnd)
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
