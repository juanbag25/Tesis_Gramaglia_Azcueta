"""Modelo único de la placa v2 sofisticada (RP2350B + RM2): piezas, huellas, códigos de LCSC y redes.

De acá salen el esquemático y el PCB, así coinciden por construcción. La fuente de diseño es
docs/arquitectura/placa_v2.md §3 y §5; el núcleo del RP2350B copia el diseño mínimo de Raspberry Pi.
"""
import os
import uuid

PROYECTO = "placa_v2_sofisticada"

# Rutas: como en la simple (raíz del repo tres carpetas arriba, o TESIS_REPO; KiCad en KICAD_DIR).
_RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
REPO = _RAIZ if os.path.isdir(os.path.join(_RAIZ, "hardware", "bibliotecas")) else \
    os.environ.get("TESIS_REPO", r"C:\Repos\github\Tesis_Gramaglia_Azcueta")
KICAD = os.environ.get("KICAD_DIR", r"C:\Program Files\KiCad\10.0")
CLI = os.path.join(KICAD, "bin", "kicad-cli.exe")
NETLIST = os.path.join(os.environ.get("TEMP", "."), PROYECTO + ".net")   # kicad-cli sch export netlist -o NETLIST

_NS = uuid.UUID("9a3e51c2-7d40-4f1e-b6a2-3c8d0e5f7b21")


def uid(*partes):
    """UUID estable: el mismo símbolo y su huella comparten el mismo identificador en cada corrida."""
    return str(uuid.uuid5(_NS, "/".join(str(p) for p in partes)))


ROOT_UUID = uid("hoja-raiz")

R0402 = "Resistor_SMD:R_0402_1005Metric"
C0402 = "Capacitor_SMD:C_0402_1005Metric"
C0603 = "Capacitor_SMD:C_0603_1608Metric"
C0402_ANCHO = "placa_v2:C_0402_ancho_RPi"   # la del diseño mínimo para los capacitores del regulador (pads más separados)
SH = "Connector_JST:JST_SH_SM02B-SRSS-TB_1x02-1MP_P1.00mm_Horizontal"
PH = "Connector_JST:JST_PH_S2B-PH-SM4-TB_1x02-1MP_P2.00mm_Horizontal"
DS_RP2350 = "https://datasheets.raspberrypi.com/rp2350/rp2350-datasheet.pdf"


def P(ref, sym, value, fp, lcsc, pins, mpn="", desc="", ds="", extra=None):
    d = dict(ref=ref, sym=sym, value=value, fp=fp, lcsc=lcsc, pins=pins, mpn=mpn, desc=desc, ds=ds)
    if extra:
        d.update(extra)
    return d


# --- RP2350B: número de pin -> red (None = sin conectar) ---
U1 = {str(i): None for i in range(1, 82)}
for n in (5, 15, 24, 29, 41, 50, 60, 76):
    U1[str(n)] = "3V3"                      # IOVDD
for n in (10, 32, 51):
    U1[str(n)] = "1V1"                      # DVDD
U1.update({
    "59": "ADC_AVDD", "61": "VREG_AVDD", "62": "GND", "63": "VREG_LX", "64": "3V3", "65": "1V1",
    "66": "USB_DM_U", "67": "USB_DP_U", "68": "3V3", "69": "3V3",
    "70": "QSPI_SD3", "71": "QSPI_SCLK", "72": "QSPI_SD0", "73": "QSPI_SD2", "74": "QSPI_SD1", "75": "QSPI_SS",
    "30": "XIN", "31": "XOUT", "33": "SWCLK", "34": "SWDIO", "35": "RUN",
    "17": "LADO", "18": "MOT_PWM", "20": "I2C_SDA", "21": "I2C_SCL", "22": "IMU_INT",
    "23": "WL_ON", "25": "WL_D", "26": "WL_CS", "37": "WL_CLK",
    "49": "FSR_PUNTA", "52": "FSR_TALON", "53": "FSR_MED", "54": "FSR_LAT", "55": "VBAT_S",
    "81": "GND",
})

# --- RM2 (pads según la tabla 2 de su datasheet) ---
U3 = {"1": "GND", "2": None, "3": "WL_CLK", "4": "GND", "5": "WL_D", "6": "WL_DO", "7": "GND", "8": "LED_ON",
      "9": "WL_CS", "10": "WL_IRQ", "11": "GND", "12": "WL_ON", "13": "WL_ON", "14": "3V3", "15": "GND",
      "16": "3V3", "17": "VBUS_S", "18": None, "19": None, "20": None, "21": "GND"}

PARTES = [
    P("U1", "MCU_RaspberryPi:RP2350B", "RP2350B", "Package_DFN_QFN:QFN-80-1EP_10x10mm_P0.4mm_EP3.4x3.4mm_ThermalVias",
      "C42415655", U1, mpn="RP2350B", desc="Micro RP2350B (QFN-80)", ds=DS_RP2350),
    P("U2", "Memory_Flash:W25Q128JVP", "W25Q128JVPIQ", "Package_SON:WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm", "C190862",
      {"1": "QSPI_SS", "2": "QSPI_SD1", "3": "QSPI_SD2", "4": "GND", "5": "QSPI_SD0", "6": "QSPI_SCLK",
       "7": "QSPI_SD3", "8": "3V3", "9": "GND"}, mpn="W25Q128JVPIQ", desc="Memoria flash QSPI de 16 MB"),
    P("U3", "placa_v2:RM2", "RM2", "placa_v2:RaspberryPi_RM2", "", U3, mpn="SC1169 (RMC20452T)",
      desc="Radio Wi-Fi y Bluetooth (compra global de JLCPCB)"),
    P("U4", "Battery_Management:MCP73831-2-OT", "MCP73831T-2ACI/OT", "Package_TO_SOT_SMD:SOT-23-5", "C424093",
      {"1": "STAT", "2": "GND", "3": "VBAT", "4": "VBUS_USB", "5": "PROG"}, mpn="MCP73831T-2ACI/OT",
      desc="Cargador LiPo, 4,20 V"),
    P("U5", "Regulator_Linear:AP2112K-3.3", "AP2112K-3.3TRG1", "Package_TO_SOT_SMD:SOT-23-5", "C51118",
      {"1": "VSYS", "2": "GND", "3": "EN", "4": None, "5": "3V3"}, mpn="AP2112K-3.3TRG1",
      desc="Regulador de 3,3 V y 600 mA; EN es el encendido"),
    P("U6", "placa_v2:ICM-45686", "ICM-45686", "Package_LGA:LGA-14_3x2.5mm_P0.5mm_LayoutBorder3x4y", "C22459454",
      {"1": "GND", "2": None, "3": None, "4": "IMU_INT", "5": "3V3", "6": "GND", "7": None, "8": "3V3", "9": None,
       "10": None, "11": None, "12": "3V3", "13": "I2C_SCL", "14": "I2C_SDA"}, mpn="ICM-45686",
      desc="IMU por I²C, dirección 0x68"),
    P("Y1", "Device:Crystal_GND24", "12MHz", "Crystal:Crystal_SMD_3225-4Pin_3.2x2.5mm", "C20625731",
      {"1": "XIN", "2": "GND", "3": "XOUT_R", "4": "GND"}, mpn="ABM8-272-T3", desc="Cristal de 12 MHz (el del diseño mínimo)"),
    P("L1", "Device:L", "3.3uH", "placa_v2:L_Abracon_AOTA-B201610", "C42411119",
      {"1": "1V1", "2": "VREG_LX"}, mpn="AOTA-B201610S3R3-101-T",
      desc="Bobina del regulador del núcleo: el punto (pin 1) va del lado de 1V1"),
    P("Q1", "Transistor_FET:Q_PMOS_GSD", "DMG2305UX", "Package_TO_SOT_SMD:SOT-23", "C150470",
      {"1": "VBUS_USB", "2": "VSYS", "3": "VBAT"}, mpn="DMG2305UX-7", desc="Llave de la batería (power path)"),
    P("Q3", "Transistor_FET:Q_PMOS_GSD", "DMG2305UX", "Package_TO_SOT_SMD:SOT-23", "C150470",
      {"1": "GND", "2": "VBAT", "3": "BAT+"}, mpn="DMG2305UX-7", desc="Protección contra batería invertida"),
    P("Q2", "Transistor_BJT:MMBT2222A", "MMBT2222A", "Package_TO_SOT_SMD:SOT-23", "C8512",
      {"1": "MOT_B", "2": "GND", "3": "MOT_N"}, mpn="MMBT2222A", desc="Llave del motor"),
    P("D1", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598",
      {"1": "VSYS", "2": "VBUS_USB"}, mpn="B5819W", desc="USB-C -> VSYS"),
    P("D2", "Device:D_Schottky", "B5819W", "Diode_SMD:D_SOD-123", "C8598",
      {"1": "VSYS", "2": "MOT_N"}, mpn="B5819W", desc="Diodo flyback del motor"),
    P("LED1", "Device:LED", "Rojo", "LED_SMD:LED_0603_1608Metric", "C2286",
      {"1": "STAT", "2": "LED1_A"}, mpn="KT-0603R", desc="Luz de carga"),
    P("LED2", "Device:LED", "Verde", "LED_SMD:LED_0603_1608Metric", "C2289",
      {"1": "GND", "2": "LED2_A"}, mpn="KT-0603YG", desc="Luz de encendido (GPIO0 del RM2)"),
    P("J1", "Connector:USB_C_Receptacle_USB2.0_16P", "USB-C", "Connector_USB:USB_C_Receptacle_HRO_TYPE-C-31-M-12",
      "C165948",
      {"A1": "GND", "A12": "GND", "B1": "GND", "B12": "GND", "A4": "VBUS_USB", "A9": "VBUS_USB", "B4": "VBUS_USB",
       "B9": "VBUS_USB", "A5": "CC1", "B5": "CC2", "A6": "USB_DP", "B6": "USB_DP", "A7": "USB_DM", "B7": "USB_DM",
       "A8": None, "B8": None, "SH": "GND"}, mpn="TYPE-C-31-M-12", desc="USB-C para cargar y programar"),
    P("J2", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "Batería", PH, "C54582899",
      {"1": "BAT+", "2": "GND", "MP": "GND"}, mpn="XY-S2B-PH-SM4-TB", desc="Batería (JST-PH)"),
]
for ref, nombre, red in (("J3", "FSR punta", "FSR_PUNTA"), ("J4", "FSR talón", "FSR_TALON"),
                         ("J5", "FSR medial", "FSR_MED"), ("J6", "FSR lateral", "FSR_LAT")):
    PARTES.append(P(ref, "Connector_Generic_MountingPin:Conn_01x02_MountingPin", nombre, SH, "C160402",
                    {"1": "3V3", "2": red, "MP": "GND"}, mpn="SM02B-SRSS-TB"))
PARTES += [
    P("J7", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "Motor", SH, "C160402",
      {"1": "VSYS", "2": "MOT_N", "MP": "GND"}, mpn="SM02B-SRSS-TB", desc="Motor vibrador de moneda (ERM)"),
    P("J8", "Connector_Generic_MountingPin:Conn_01x02_MountingPin", "Interruptor", SH, "C160402",
      {"1": "EN", "2": "GND", "MP": "GND"}, mpn="SM02B-SRSS-TB"),
]

_RC = [   # (ref, valor, red 1, red 2, LCSC, MPN)
    ("R1", "10k", "FSR_PUNTA", "GND", "C25744", "0402WGF1002TCE"),
    ("R2", "10k", "FSR_TALON", "GND", "C25744", "0402WGF1002TCE"),
    ("R3", "10k", "FSR_MED", "GND", "C25744", "0402WGF1002TCE"),
    ("R4", "10k", "FSR_LAT", "GND", "C25744", "0402WGF1002TCE"),
    ("R5", "1k", "MOT_PWM", "MOT_B", "C11702", "0402WGF1001TCE"),
    ("R6", "4.7k", "PROG", "GND", "C25900", "0402WGF4701TCE"),
    ("R7", "1k", "VBUS_USB", "LED1_A", "C11702", "0402WGF1001TCE"),
    ("R8", "5.1k", "CC1", "GND", "C25905", "0402WGF5101TCE"),
    ("R9", "5.1k", "CC2", "GND", "C25905", "0402WGF5101TCE"),
    ("R10", "4.7k", "I2C_SDA", "3V3", "C25900", "0402WGF4701TCE"),
    ("R11", "4.7k", "I2C_SCL", "3V3", "C25900", "0402WGF4701TCE"),
    ("R12", "33", "3V3", "VREG_AVDD", "C25105", "0402WGF330JTCE"),
    ("R13", "1k", "XOUT", "XOUT_R", "C11702", "0402WGF1001TCE"),
    ("R14", "27", "USB_DP", "USB_DP_U", "C25100", "0402WGF270JTCE"),
    ("R15", "27", "USB_DM", "USB_DM_U", "C25100", "0402WGF270JTCE"),
    ("R16", "1k", "QSPI_SS", "BOOT", "C11702", "0402WGF1001TCE"),
    ("R17", "470", "WL_D", "WL_DO", "C25117", "0402WGF4700TCE"),
    ("R18", "10k", "WL_D", "WL_IRQ", "C25744", "0402WGF1002TCE"),
    ("R19", "200", "3V3", "ADC_AVDD", "C25087", "0402WGF2000TCE"),
    ("R20", "100k", "VBUS_USB", "GND", "C25741", "0402WGF1003TCE"),
    ("R21", "100k", "EN", "VSYS", "C25741", "0402WGF1003TCE"),
    ("R22", "200k", "VBAT", "VBAT_S", "C25764", "0402WGF2003TCE"),
    ("R23", "100k", "VBAT_S", "GND", "C25741", "0402WGF1003TCE"),
    ("R24", "10k", "VBUS_USB", "VBUS_S", "C25744", "0402WGF1002TCE"),
    ("R25", "10k", "VBUS_S", "GND", "C25744", "0402WGF1002TCE"),
    ("R26", "1k", "LED_ON", "LED2_A", "C11702", "0402WGF1001TCE"),
]
for ref, val, a, b, lcsc, mpn in _RC:
    PARTES.append(P(ref, "Device:R", val, R0402, lcsc, {"1": a, "2": b}, mpn=mpn))

_CC = [   # (ref, valor, red, huella, LCSC, MPN, para qué)
    ("C1", "4.7uF", "VBUS_USB", C0603, "C19666", "CL10A475KO8NNNC", "entrada del cargador"),
    ("C2", "4.7uF", "VBAT", C0603, "C19666", "CL10A475KO8NNNC", "salida del cargador"),
    ("C3", "15pF", "XIN", C0402, "C1548", "0402CG150J500NT", "cristal"),
    ("C4", "15pF", "XOUT_R", C0402, "C1548", "0402CG150J500NT", "cristal"),
    ("C5", "4.7uF", "3V3", C0402_ANCHO, "C23733", "CL05A475MP5NRNC", "VREG_VIN"),
    ("C6", "4.7uF", "1V1", C0402_ANCHO, "C23733", "CL05A475MP5NRNC", "salida del regulador del núcleo"),
    ("C7", "4.7uF", "VREG_AVDD", C0402, "C23733", "CL05A475MP5NRNC", "filtro de VREG_AVDD"),
]
_CC += [(f"C{8 + i}", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", f"IOVDD ({p})")
        for i, p in enumerate((5, 15, 24, 29, 41, 50, 60, 76))]
_CC += [(f"C{16 + i}", "100nF", "1V1", C0402, "C1525", "CL05B104KO5NNNC", f"DVDD ({p})") for i, p in enumerate((10, 32, 51))]
_CC += [
    ("C19", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", "QSPI_IOVDD"),
    ("C20", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", "USB_OTP_VDD"),
    ("C21", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", "memoria"),
    ("C22", "2.2uF", "ADC_AVDD", C0402, "C12530", "CL05A225MQ5NSNC", "ADC_AVDD"),
    ("C23", "10uF", "3V3", C0603, "C19702", "CL10A106KP8NNNC", "radio"),
    ("C24", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", "radio"),
    ("C25", "10uF", "VSYS", C0603, "C19702", "CL10A106KP8NNNC", "entrada de U5"),
    ("C26", "1uF", "3V3", C0402, "C52923", "CL05A105KA5NQNC", "salida de U5"),
    ("C27", "10uF", "3V3", C0603, "C19702", "CL10A106KP8NNNC", "salida de U5"),
    ("C28", "100nF", "VBAT_S", C0402, "C1525", "CL05B104KO5NNNC", "medición de la batería"),
    ("C29", "100nF", "EN", C0402, "C1525", "CL05B104KO5NNNC", "EN"),
    ("C30", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", "IMU VDD"),
    ("C31", "100nF", "3V3", C0402, "C1525", "CL05B104KO5NNNC", "IMU VDDIO"),
    ("C32", "100nF", "FSR_PUNTA", C0402, "C1525", "CL05B104KO5NNNC", "FSR punta"),
    ("C33", "100nF", "FSR_TALON", C0402, "C1525", "CL05B104KO5NNNC", "FSR talón"),
    ("C34", "100nF", "FSR_MED", C0402, "C1525", "CL05B104KO5NNNC", "FSR medial"),
    ("C35", "100nF", "FSR_LAT", C0402, "C1525", "CL05B104KO5NNNC", "FSR lateral"),
]
for ref, val, red, fp, lcsc, mpn, para in _CC:
    PARTES.append(P(ref, "Device:C", val, fp, lcsc, {"1": red, "2": "GND"}, mpn=mpn, desc="Capacitor: " + para))

PARTES += [
    P("TP1", "Connector:TestPoint", "SWDIO", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "SWDIO"},
      desc="Depuración (SWD)", extra=dict(no_bom=True)),
    P("TP2", "Connector:TestPoint", "SWCLK", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "SWCLK"},
      desc="Depuración (SWD)", extra=dict(no_bom=True)),
    P("TP3", "Connector:TestPoint", "GND", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "GND"},
      desc="Masa para la depuración", extra=dict(no_bom=True)),
    P("TP4", "Connector:TestPoint", "RUN", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "RUN"},
      desc="A GND: reinicia el micro", extra=dict(no_bom=True)),
    P("TP5", "Connector:TestPoint", "BOOT", "TestPoint:TestPoint_Pad_D1.0mm", "", {"1": "BOOT"},
      desc="A GND al arrancar: modo de carga de firmware", extra=dict(no_bom=True)),
    P("JP1", "Jumper:SolderJumper_2_Open", "Lado", "Jumper:SolderJumper-2_P1.3mm_Open_RoundedPad1.0x1.5mm", "",
      {"1": "LADO", "2": "GND"}, desc="Lado de la plantilla (CP-40)", extra=dict(no_bom=True)),
]
for i in range(1, 4):   # tres agujeros: con la zona de la antena del RM2 no entra un cuarto
    PARTES.append(P(f"H{i}", "Mechanical:MountingHole", "M2", "MountingHole:MountingHole_2.2mm_M2", "", {},
                    extra=dict(no_bom=True)))

# Redes de alimentación que necesitan bandera para el ERC (las maneja una pieza pasiva o nadie).
BANDERAS = ["VBUS_USB", "VSYS", "GND", "BAT+", "1V1", "VREG_AVDD", "ADC_AVDD"]

NETS = sorted({n for p in PARTES for n in p["pins"].values() if n})
for p in PARTES:
    p["uuid"] = uid("simbolo", p["ref"])
