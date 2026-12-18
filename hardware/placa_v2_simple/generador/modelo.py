"""Modelo único de la placa v2 simple: piezas, huellas, códigos de LCSC y redes.

De acá salen el esquemático y el PCB, así coinciden por construcción. La fuente de diseño es
docs/arquitectura/placa_v2.md §3 y §4 (con J1 = HRO TYPE-C-31-M-12, ver notas).
"""
import os
import uuid

PROYECTO = "placa_v2_simple"

# Rutas. Si los scripts están en hardware/placa_v2_simple/generador, la raíz del repo está tres carpetas arriba;
# si no, se toma de la variable TESIS_REPO (o la ruta de la computadora de Tobías). KiCad, de KICAD_DIR.
_RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
REPO = _RAIZ if os.path.isdir(os.path.join(_RAIZ, "hardware", "bibliotecas")) else \
    os.environ.get("TESIS_REPO", r"C:\Repos\github\Tesis_Gramaglia_Azcueta")
KICAD = os.environ.get("KICAD_DIR", r"C:\Program Files\KiCad\10.0")
CLI = os.path.join(KICAD, "bin", "kicad-cli.exe")
NETLIST = os.path.join(os.environ.get("TEMP", "."), PROYECTO + ".net")   # kicad-cli sch export netlist -o NETLIST
_NS = uuid.UUID("6c1d3f4e-2b7a-4c55-9a51-0f2e8d6b7a10")


def uid(*partes):
    """UUID estable: el mismo símbolo y su huella comparten el mismo identificador en cada corrida."""
    return str(uuid.uuid5(_NS, "/".join(str(p) for p in partes)))


ROOT_UUID = uid("hoja-raiz")

# Pines del Pico 2 W: número -> red (None = sin conectar).
PICO = {i: None for i in range(1, 41)}
for g in (3, 8, 13, 18, 23, 28, 38):
    PICO[g] = "GND"
PICO.update({22: "LADO", 24: "MOT_PWM", 25: "MUX_SEL", 26: "I2C_SDA", 27: "I2C_SCL", 29: "IMU_INT", 30: "RUN",
             31: "FSR_PUNTA", 32: "FSR_TALON", 33: "AGND", 34: "FSR_MUX", 36: "3V3", 37: "EN", 39: "VSYS", 40: "VBUS_PICO"})
PICO_PINS = {str(k): v for k, v in PICO.items()}
PICO_PINS.update({"TP1": "GND", "TP2": "USB_DM", "TP3": "USB_DP", "TP6": "BOOT"})

R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
SH = "Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal"
PH = "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"

DS_PICO = "https://pip-assets.raspberrypi.com/categories/1088-raspberry-pi-pico-2-w/documents/RP-008304-DS-2-pico-2-w-datasheet.pdf"


def P(ref, sym, value, fp, lcsc, pins, mpn="", desc="", ds="", extra=None):
    d = dict(ref=ref, sym=sym, value=value, fp=fp, lcsc=lcsc, pins=pins, mpn=mpn, desc=desc, ds=ds)
    if extra:
        d.update(extra)
    return d


PARTES = [
    P("M1", "placa_v2:Pico_2_W", "Pico 2 W", "placa_v2:RaspberryPi_Pico_2_W_SMD", "C42394205", PICO_PINS,
      mpn="SC1633", desc="Raspberry Pi Pico 2 W soldado plano (compra global de JLCPCB)", ds=DS_PICO),
    P("J1", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948",
      {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "A4": "VBUS_USB", "A9": "VBUS_USB", "B4": "VBUS_USB", "B9": "VBUS_USB",
       "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM", "A8": None, "B8": None, "SH": "GND"},
      mpn="TYPE-C-31-M-12", desc="USB-C para cargar y programar"),
    P("J2", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "Batería", PH, "C54582899",
      {"1": "BAT+", "2": "GND", "MP": "GND"}, mpn="XY-S2B-PH-SM4-TB", desc="Batería (JST-PH, clon pin a pin de S2B-PH-SM4-TB)"),
    P("J3", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "FSR punta", SH, "C160402",
      {"1": "3V3", "2": "FSR_PUNTA", "MP": "GND"}, mpn="SM02B-SRSS-TB"),
    P("J4", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "FSR talón", SH, "C160402",
      {"1": "3V3", "2": "FSR_TALON", "MP": "GND"}, mpn="SM02B-SRSS-TB"),
    P("J5", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "FSR medial", SH, "C160402",
      {"1": "3V3", "2": "FSR_MED", "MP": "GND"}, mpn="SM02B-SRSS-TB"),
    P("J6", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "FSR lateral", SH, "C160402",
      {"1": "3V3", "2": "FSR_LAT", "MP": "GND"}, mpn="SM02B-SRSS-TB"),
    P("J7", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "Motor", SH, "C160402",
      {"1": "VSYS", "2": "MOT_N", "MP": "GND"}, mpn="SM02B-SRSS-TB", desc="Motor vibrador de moneda (ERM)"),
    P("J8", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "Interruptor", SH, "C160402",
      {"1": "EN", "2": "GND", "MP": "GND"}, mpn="SM02B-SRSS-TB"),
    P("U1", "Battery_Management:MCP73831-2-OT", "MCP73831T-2ACI/OT", "Package_TO_SOT_SMD:SOT-23-5", "C424093",
      {"1": "STAT", "2": "GND", "3": "VBAT", "4": "VBUS_USB", "5": "PROG"}, mpn="MCP73831T-2ACI/OT", desc="Cargador LiPo, 4,20 V"),
    P("U2", "placa_v2:ICM-45686", "ICM-45686", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "C22459454",
      {"1": "GND", "2": None, "3": None, "4": "IMU_INT", "5": "3V3", "6": "GND", "7": None, "8": "3V3", "9": None,
       "10": None, "11": None, "12": "3V3", "13": "I2C_SCL", "14": "I2C_SDA"}, mpn="ICM-45686", desc="IMU por I²C, dirección 0x68"),
    P("U3", "placa_v2:SN74LVC1G3157", "SN74LVC1G3157", "Package_TO_SOT_SMD:SOT-23-6", "C3040658",
      {"1": "FSR_LAT", "2": "GND", "3": "FSR_MED", "4": "FSR_MUX", "5": "3V3", "6": "MUX_SEL"},
      mpn="SN74LVC1G3157DBVR (UMW)", desc="Llave del 4º FSR (ADR-041)"),
    P("Q1", "Transistor_FET:Q_PMOS_GSD", "DMG2305UX", "Package_TO_SOT_SMD:SOT-23", "C150470",
      {"1": "VBUS_PICO", "2": "VSYS", "3": "VBAT"}, mpn="DMG2305UX-7", desc="Llave de la batería (figura 10 del datasheet del Pico 2 W)"),
    P("Q3", "Transistor_FET:Q_PMOS_GSD", "DMG2305UX", "Package_TO_SOT_SMD:SOT-23", "C150470",
      {"1": "GND", "2": "VBAT", "3": "BAT+"}, mpn="DMG2305UX-7", desc="Protección contra batería invertida"),
    P("Q2", "Transistor_BJT:MMBT2222A", "MMBT2222A", "Package_TO_SOT_SMD:SOT-23", "C8512",
      {"1": "MOT_B", "2": "GND", "3": "MOT_N"}, mpn="MMBT2222A", desc="Llave del motor"),
    P("D1", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598",
      {"1": "VBUS_PICO", "2": "VBUS_USB"}, mpn="B5819W", desc="USB-C -> VBUS del Pico"),
    P("D2", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598",
      {"1": "VSYS", "2": "MOT_N"}, mpn="B5819W", desc="Diodo flyback del motor"),
    P("LED1", "Device:LED", "Rojo", "LED_SMD:LED_0603_1608Metric", "C2286",
      {"1": "STAT", "2": "LED1_A"}, mpn="KT-0603R", desc="Luz de carga"),
]

_RC = [
    ("R1", "10k", "FSR_PUNTA", "AGND", "C25744", "0402WGF1002TCE"),
    ("R2", "10k", "FSR_TALON", "AGND", "C25744", "0402WGF1002TCE"),
    ("R3", "10k", "FSR_MED", "AGND", "C25744", "0402WGF1002TCE"),
    ("R4", "10k", "FSR_LAT", "AGND", "C25744", "0402WGF1002TCE"),
    ("R5", "1k", "MOT_PWM", "MOT_B", "C11702", "0402WGF1001TCE"),
    ("R6", "4.7k", "PROG", "GND", "C25900", "0402WGF4701TCE"),
    ("R7", "1k", "VBUS_USB", "LED1_A", "C11702", "0402WGF1001TCE"),
    ("R8", "5.1k", "CC1", "GND", "C25905", "0402WGF5101TCE"),
    ("R9", "5.1k", "CC2", "GND", "C25905", "0402WGF5101TCE"),
    ("R10", "4.7k", "I2C_SDA", "3V3", "C25900", "0402WGF4701TCE"),
    ("R11", "4.7k", "I2C_SCL", "3V3", "C25900", "0402WGF4701TCE"),
]
for ref, val, a, b, lcsc, mpn in _RC:
    PARTES.append(P(ref, "Device:R", val, R0402, lcsc, {"1": a, "2": b}, mpn=mpn))

_CC = [
    ("C1", "4.7uF", "VBUS_USB", "GND", C0603, "C19666", "CL10A475KO8NNNC"),
    ("C2", "4.7uF", "VBAT", "GND", C0603, "C19666", "CL10A475KO8NNNC"),
    ("C3", "100nF", "3V3", "GND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C4", "100nF", "3V3", "GND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C5", "100nF", "3V3", "GND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C6", "100nF", "FSR_PUNTA", "AGND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C7", "100nF", "FSR_TALON", "AGND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C8", "100nF", "FSR_MED", "AGND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C9", "100nF", "FSR_LAT", "AGND", C0402, "C1525", "CL05B104KO5NNNC"),
    ("C10", "100nF", "EN", "GND", C0402, "C1525", "CL05B104KO5NNNC"),
]
for ref, val, a, b, fp, lcsc, mpn in _CC:
    PARTES.append(P(ref, "Device:C", val, fp, lcsc, {"1": a, "2": b}, mpn=mpn))

PARTES += [
    P("JP1", "Jumper:SolderJumper_2_Open", "Lado", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", "",
      {"1": "LADO", "2": "GND"}, desc="Lado de la plantilla (CP-40)", extra=dict(no_bom=True)),
    P("TP1", "Connector:TestPoint", "BOOT", "TestPoint:TestPoint_Pad_D1.5mm", "", {"1": "BOOT"},
      desc="A GND al arrancar: modo de carga de firmware", extra=dict(no_bom=True)),
    P("TP2", "Connector:TestPoint", "RUN", "TestPoint:TestPoint_Pad_D1.5mm", "", {"1": "RUN"},
      desc="A GND: reinicia el Pico", extra=dict(no_bom=True)),
]
# Tercer agujero de montaje, en la esquina de la antena. Los otros dos están en la huella del Pico (sus agujeros del
# lado del USB); los del lado de la antena caen sobre el recorte.
PARTES.append(P("H1", "Mechanical:MountingHole", "M2", "MountingHole:MountingHole_2.2mm_M2", "", {},
                extra=dict(no_bom=True)))

# Redes de alimentación que necesitan bandera de alimentación para el ERC (ninguna salida de potencia las maneja).
BANDERAS = ["VBUS_USB", "VSYS", "GND", "BAT+"]

NETS = sorted({n for p in PARTES for n in p["pins"].values() if n})
for p in PARTES:
    p["uuid"] = uid("simbolo", p["ref"])
