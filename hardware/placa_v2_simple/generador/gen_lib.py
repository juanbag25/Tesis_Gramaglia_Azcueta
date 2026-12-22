"""Genera la biblioteca propia del proyecto (corre con el python de KiCad): símbolos del Pico 2 W, el ICM-45686, la
llave y el RM2; huellas del Pico 2 W, del RM2 y de la bobina del RP2350 (estas dos, de `fuentes/`)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sexp
from sexp import Sym as S

import modelo as M
REPO = M.REPO
BIB = os.path.join(REPO, "hardware", "bibliotecas")
KI = os.path.join(M.KICAD, "share", "kicad")


def eff(size=1.27, hide=False, justify=None):
    e = [S("effects"), [S("font"), [S("size"), size, size]]]
    if justify:
        e.append([S("justify")] + [S(j) for j in justify])
    return e


def prop(name, value, x=0.0, y=0.0, ang=0, hide=False):
    p = [S("property"), name, value, [S("at"), x, y, ang], [S("show_name"), S("no")], [S("do_not_autoplace"), S("no")]]
    if hide:
        p.append([S("hide"), S("yes")])
    p.append(eff())
    return p


def pin(etype, x, y, ang, length, name, num):
    return [S("pin"), S(etype), S("line"), [S("at"), x, y, ang], [S("length"), length],
            [S("name"), name, eff()], [S("number"), num, eff()]]


def rect(x1, y1, x2, y2):
    return [S("rectangle"), [S("start"), x1, y1], [S("end"), x2, y2],
            [S("stroke"), [S("width"), 0.254], [S("type"), S("default")]], [S("fill"), [S("type"), S("background")]]]


def symbol(name, ref, value, fp, ds, desc, body, pins, ref_at, val_at, keywords=""):
    s = [S("symbol"), name, [S("exclude_from_sim"), S("no")], [S("in_bom"), S("yes")], [S("on_board"), S("yes")],
         [S("in_pos_files"), S("yes")], [S("duplicate_pin_numbers_are_jumpers"), S("no")],
         prop("Reference", ref, *ref_at), prop("Value", value, *val_at),
         prop("Footprint", fp, hide=True), prop("Datasheet", ds, hide=True), prop("Description", desc, hide=True)]
    if keywords:
        s.append(prop("ki_keywords", keywords, hide=True))
    s.append([S("symbol"), name + "_0_1", body])
    s.append([S("symbol"), name + "_1_1"] + pins)
    s.append([S("embedded_fonts"), S("no")])
    return s


def pico():
    base = sexp.flatten("RaspberryPi_Pico_W", sexp.load_symbol_lib(os.path.join(KI, "symbols", "MCU_Module.kicad_sym")))
    tipos = {p["num"]: (p["name"], p["etype"]) for p in sexp.pins_of(base)}
    pins = []
    for i in range(1, 21):
        n, t = tipos[str(i)]
        pins.append(pin(t, -17.78, 24.13 - (i - 1) * 2.54, 0, 5.08, n, str(i)))
    for i in range(21, 41):
        n, t = tipos[str(i)]
        pins.append(pin(t, 17.78, -24.13 + (i - 21) * 2.54, 180, 5.08, n, str(i)))
    for x, num, name, t in ((-7.62, "TP1", "TP1_GND", "passive"), (-2.54, "TP2", "TP2_USB_DM", "bidirectional"),
                            (2.54, "TP3", "TP3_USB_DP", "bidirectional"), (7.62, "TP6", "TP6_BOOTSEL", "input")):
        pins.append(pin(t, x, -33.02, 90, 5.08, name, num))
    return symbol("Pico_2_W", "M", "Pico 2 W", "placa_v2:RaspberryPi_Pico_2_W_SMD",
                  "https://pip-assets.raspberrypi.com/categories/1088-raspberry-pi-pico-2-w/documents/RP-008304-DS-2-pico-2-w-datasheet.pdf",
                  "Raspberry Pi Pico 2 W como módulo de montaje superficial, con los puntos de prueba TP1, TP2, TP3 y TP6",
                  rect(-12.7, 26.67, 12.7, -27.94), pins, (0, 27.94, 0), (0, -36.83, 0), "RP2350 CYW43439 pico module")


def icm():
    pins = [pin("power_in", -2.54, 12.7, 270, 2.54, "VDD", "8"), pin("power_in", 2.54, 12.7, 270, 2.54, "VDDIO", "5"),
            pin("power_in", 0, -12.7, 90, 2.54, "GND", "6"),
            pin("bidirectional", -12.7, 5.08, 0, 2.54, "AP_SDA", "14"), pin("input", -12.7, 2.54, 0, 2.54, "AP_SCL", "13"),
            pin("input", -12.7, 0, 0, 2.54, "AP_CS", "12"), pin("input", -12.7, -2.54, 0, 2.54, "AP_AD0", "1"),
            pin("output", -12.7, -5.08, 0, 2.54, "INT1", "4"), pin("output", 12.7, 5.08, 180, 2.54, "INT2", "9")]
    for k, y in zip(("2", "3", "7", "10", "11"), (2.54, 0, -2.54, -5.08, -7.62)):
        pins.append(pin("passive", 12.7, y, 180, 2.54, "RESV", k))
    return symbol("ICM-45686", "U", "ICM-45686", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y",
                  "https://invensense.tdk.com/products/motion-tracking/6-axis/icm-45686/",
                  "IMU de 6 ejes TDK ICM-45686, LGA-14 2,5 x 3 mm (DS-000577)",
                  rect(-10.16, 10.16, 10.16, -10.16), pins, (0, 15.24, 0), (0, -15.24, 0), "imu accelerometer gyroscope")


def mux():
    pins = [pin("passive", -10.16, 2.54, 0, 2.54, "B1", "3"), pin("passive", -10.16, 0, 0, 2.54, "B2", "1"),
            pin("input", -10.16, -2.54, 0, 2.54, "S", "6"), pin("passive", 10.16, 0, 180, 2.54, "A", "4"),
            pin("power_in", 0, 7.62, 270, 2.54, "VCC", "5"), pin("power_in", 0, -7.62, 90, 2.54, "GND", "2")]
    return symbol("SN74LVC1G3157", "U", "SN74LVC1G3157", "Package_TO_SOT_SMD:SOT-23-6",
                  "https://www.ti.com/lit/ds/symlink/sn74lvc1g3157.pdf",
                  "Llave analógica SPDT de un canal (S=0: B1-A; S=1: B2-A), SOT-23-6",
                  rect(-7.62, 5.08, 7.62, -5.08), pins, (0, 10.16, 0), (0, -10.16, 0), "analog switch spdt mux")


def escribir_simbolos():
    os.makedirs(BIB, exist_ok=True)
    lib = [S("kicad_symbol_lib"), [S("version"), 20251024], [S("generator"), "placa_v2"], [S("generator_version"), "10.0"],
           pico(), icm(), mux(), rm2()]
    with open(os.path.join(BIB, "placa_v2.kicad_sym"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(lib) + "\n")


FUENTES = os.path.join(BIB, "fuentes")
DS_RM2 = ("https://pip-assets.raspberrypi.com/categories/1216-raspberry-pi-radio-module-2/documents/"
          "RP-008943-DS-7-Radio%20Module%202%20Datasheet.pdf")
CAPAS_COBRE = ["F.Cu", "B.Cu"] + ["In%d.Cu" % i for i in range(1, 31)]


def rm2():
    """Símbolo del RM2: el que publica Raspberry Pi (RP-008966-DP-1), con nombre, huella y datasheet propios."""
    s = sexp.flatten("RPI_RMC20452T", sexp.load_symbol_lib(os.path.join(FUENTES, "RPI_RMC20452T.kicad_sym")))
    s[1] = "RM2"
    valores = {"Reference": "U", "Value": "RM2", "Footprint": "placa_v2:RaspberryPi_RM2", "Datasheet": DS_RM2,
               "Description": "Radio Raspberry Pi RM2 (RMC20452T, CYW43439): Wi-Fi y Bluetooth con antena propia",
               "ki_fp_filters": "*RM2*"}
    for x in s:
        if isinstance(x, list) and x and x[0] == "property" and x[1] in valores:
            x[2] = valores[x[1]]
        if isinstance(x, list) and x and x[0] == "symbol":
            x[1] = x[1].replace("RPI_RMC20452T_", "RM2_", 1)
    return s


def _descr(fp, texto):
    for x in fp:
        if isinstance(x, list) and x and x[0] == "descr":
            x[1] = texto
            return
    fp.insert(2, [S("descr"), texto])


def escribir_huellas_extra():
    """RM2 con su zona sin cobre como regla (en el original es sólo un dibujo) y la bobina del diseño mínimo."""
    pretty = os.path.join(BIB, "placa_v2.pretty")
    fp = sexp.parse(open(os.path.join(FUENTES, "rpi_rmc20452t.kicad_mod"), encoding="utf-8").read())
    fp[1] = "RaspberryPi_RM2"
    _descr(fp, "Radio Raspberry Pi RM2 (RMC20452T). Huella de Raspberry Pi (RP-008966-DP-1), controlada contra la "
               "figura 6 de su datasheet (RP-008943-DS-7). Se le agregó la zona sin cobre de la antena como regla: "
               "35,5 x 20 mm, sobre los pads 1 y 21.")
    zona = [S("zone"), [S("layers")] + CAPAS_COBRE, [S("name"), "RF Keep Out RM2"], [S("hatch"), S("full"), 0.5],
            [S("connect_pads"), [S("clearance"), 0]], [S("min_thickness"), 0.254],
            [S("keepout"), [S("tracks"), S("not_allowed")], [S("vias"), S("not_allowed")],
             [S("pads"), S("not_allowed")], [S("copperpour"), S("not_allowed")], [S("footprints"), S("not_allowed")]],
            [S("placement"), [S("enabled"), S("no")], [S("sheetname"), ""]],
            [S("fill"), [S("thermal_gap"), 0.508], [S("thermal_bridge_width"), 0.508], [S("island_removal_mode"), 0]],
            [S("polygon"), [S("pts"), [S("xy"), -17.75, -23.25], [S("xy"), 17.75, -23.25], [S("xy"), 17.75, -3.25],
                                    [S("xy"), -17.75, -3.25]]]]
    k = max(i for i, x in enumerate(fp) if isinstance(x, list) and x and x[0] == "pad")
    fp.insert(k + 1, zona)
    # el texto "REF**" de la serigrafía repite la referencia (y es más fino que lo que acepta JLCPCB): afuera
    fp = [x for x in fp if not (isinstance(x, list) and x and x[0] == "fp_text" and len(x) > 2 and x[2] == "REF**")]
    with open(os.path.join(pretty, "RaspberryPi_RM2.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(fp) + "\n")

    fp = sexp.parse(open(os.path.join(FUENTES, "abracon_aota-b201610s3r3-101-t.kicad_mod"), encoding="utf-8").read())
    fp[1] = "L_Abracon_AOTA-B201610"
    dejar = {"Reference", "Value", "Datasheet", "Description"}
    fp = [x for x in fp if not (isinstance(x, list) and x and (
        (x[0] == "property" and x[1] not in dejar) or x[0] == "model"))]
    for x in fp:
        if isinstance(x, list) and x and x[0] == "property":
            if x[1] == "Reference":
                x[2] = "REF**"
            elif x[1] == "Value":
                x[2] = "L_Abracon_AOTA-B201610"
            elif x[1] == "Datasheet":
                x[2] = ""
    _descr(fp, "Bobina Abracon AOTA-B201610S3R3-101-T (2 x 1,6 mm) para el regulador del núcleo del RP2350. Huella del "
               "diseño mínimo del RP2350 de Raspberry Pi (MIT). El punto de la serigrafía marca el pin 1: va del lado "
               "de DVDD (1V1); el pin 2, a VREG_LX.")
    with open(os.path.join(pretty, "L_Abracon_AOTA-B201610.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(fp) + "\n")

    # 0402 "ancho" del diseño mínimo: pads más separados, para que entre el cobre de VREG_LX entre C5 y C6
    fp = sexp.parse(open(os.path.join(FUENTES, "generic_capc1005x50_wide.kicad_mod"), encoding="utf-8").read())
    fp[1] = "C_0402_ancho_RPi"
    fp = [x for x in fp if not (isinstance(x, list) and x and (
        (x[0] == "property" and x[1] not in dejar) or x[0] == "model"))]
    for x in fp:
        if isinstance(x, list) and x and x[0] == "property":
            if x[1] == "Reference":
                x[2] = "REF**"
            elif x[1] == "Value":
                x[2] = "C_0402_ancho_RPi"
            elif x[1] == "Datasheet":
                x[2] = ""
    _descr(fp, "Capacitor 0402 con los pads más separados (generic_capc1005x50_wide del diseño mínimo del RP2350, MIT). "
               "Se usa en los capacitores del regulador del núcleo (C5 y C6), como en ese diseño.")
    with open(os.path.join(pretty, "C_0402_ancho_RPi.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(fp) + "\n")


def escribir_huella():
    """Copia la huella de KiCad editando el archivo .kicad_mod: saca TP4, TP5 y los pads SWD (D1-D3)."""
    src = os.path.join(KI, "footprints", "Module.pretty", "RaspberryPi_Pico_W_SMD.kicad_mod")
    fp = sexp.parse(open(src, encoding="utf-8").read())
    quitar = {"TP4", "TP5", "D1", "D2", "D3"}
    out = []
    for x in fp:
        if isinstance(x, list) and x and x[0] == "pad" and x[1] in quitar:
            continue
        if isinstance(x, list) and x and x[0] in ("fp_text", "property") and len(x) > 2 and isinstance(x[2], str) \
                and x[2].strip() in quitar:
            continue
        out.append(x)
    out[1] = "RaspberryPi_Pico_2_W_SMD"
    # Las zonas sin cobre de la antena no tienen por qué incluir la pasta: si la incluyen, el DRC marca las
    # aperturas de pasta de los pines 20 y 21 como "items_not_allowed".
    for x in out:
        if isinstance(x, list) and x and x[0] == "zone":
            for y in x:
                if isinstance(y, list) and y and y[0] == "layers":
                    y[:] = [v for v in y if v not in ("F.Paste", "B.Paste")]
    # Los dos agujeros de montaje del Pico del lado del USB (a 2 mm del borde corto y 11,4 mm entre sí), sin cobre:
    # por ahí pasan los tornillos M2. Van en la huella y no como piezas aparte porque caen dentro del courtyard del Pico.
    from sexp import Sym as S
    agujeros = [[S("pad"), "", S("np_thru_hole"), S("circle"), [S("at"), x, -23.5], [S("size"), 2.2, 2.2], [S("drill"), 2.2],
                 [S("layers"), "*.Cu", "*.Mask"]] for x in (-5.7, 5.7)]
    k = max(i for i, x in enumerate(out) if isinstance(x, list) and x and x[0] == "pad")
    out[k + 1:k + 1] = agujeros
    for x in out:
        if isinstance(x, list) and x and x[0] == "descr":
            x[1] = ("Raspberry Pi Pico 2 W soldado como módulo (reflow). Copia de Module:RaspberryPi_Pico_W_SMD de KiCad 10, "
                    "verificada contra la figura 5 del datasheet del Pico 2 W; sin TP4, TP5 ni los pads SWD, que no se usan "
                    "(el datasheet permite dejarlos sin cobre, §2.2), y con los dos agujeros de montaje del lado del USB "
                    "(2,2 mm, sin cobre) para tornillos M2.")
        if isinstance(x, list) and x and x[0] == "property" and x[1] == "Description":
            x[2] = "Raspberry Pi Pico 2 W como módulo SMD, con TP1, TP2, TP3 y TP6"
    pretty = os.path.join(BIB, "placa_v2.pretty")
    os.makedirs(pretty, exist_ok=True)
    with open(os.path.join(pretty, "RaspberryPi_Pico_2_W_SMD.kicad_mod"), "w", encoding="utf-8", newline="\n") as f:
        f.write(sexp.dump(out) + "\n")
    pads = sorted({x[1] for x in out if isinstance(x, list) and x and x[0] == "pad" and x[1]}, key=lambda s: (len(s), s))
    print("pads:", pads)


if __name__ == "__main__":
    escribir_simbolos()
    escribir_huella()
    escribir_huellas_extra()
    print("ok")
