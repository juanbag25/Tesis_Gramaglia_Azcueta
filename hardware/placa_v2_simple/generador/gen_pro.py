"""Archivos del proyecto: .kicad_pro (reglas para JLCPCB y clases de red) y tablas de bibliotecas."""
import json, os, sys, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modelo as M

REPO = M.REPO
OUT = os.path.join(REPO, "hardware", M.PROYECTO)
BASE = os.path.join(M.KICAD, "share", "kicad", "demos", "pic_programmer", "pic_programmer.kicad_pro")

POTENCIA = ["VBUS_USB", "VBUS_PICO", "VSYS", "VBAT", "BAT+", "MOT_N", "GND"]
# Regla propia del DRC: el agujero de una vía queda a 0,2 mm o más del cobre de cualquier pad de montaje superficial.
# Es la que controla que las vías están al lado de los pads y no adentro (al soldar, el estaño se iría por el agujero).
REGLA_VIAS = ('(rule "Vias fuera de los pads: el estano no se escurre por el agujero"\n'
              '  (constraint physical_hole_clearance (min 0.2mm))\n'
              '  (condition "A.Type == \'Via\' && B.Pad_Type == \'SMD\'"))\n')


def main(exclusiones=None):
    os.makedirs(OUT, exist_ok=True)
    d = json.load(open(BASE, encoding="utf-8"))
    d["meta"]["filename"] = M.PROYECTO + ".kicad_pro"
    ds = d["board"]["design_settings"]
    ds["rules"].update({
        "min_clearance": 0.15, "min_track_width": 0.15, "min_via_diameter": 0.6, "min_via_annular_width": 0.15,
        "min_through_hole_diameter": 0.3, "min_hole_to_hole": 0.5, "min_copper_edge_clearance": 0.3,
        "min_hole_clearance": 0.25, "min_silk_clearance": 0.0, "min_text_height": 0.8, "min_text_thickness": 0.15,
        "min_connection": 0.0, "solder_mask_to_copper_clearance": 0.0,
    })
    ds["track_widths"] = [0.0, 0.2, 0.25, 0.3, 0.5, 0.8]
    ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.6, "drill": 0.3}]
    ds["drc_exclusions"] = exclusiones or []
    cls = d["net_settings"]["classes"]
    base = copy.deepcopy(cls[0])
    base.update({"name": "Default", "clearance": 0.2, "track_width": 0.25, "via_diameter": 0.6, "via_drill": 0.3,
                 "diff_pair_gap": 0.2, "diff_pair_width": 0.25, "diff_pair_via_gap": 0.25})
    pot = copy.deepcopy(base)
    pot.update({"name": "Potencia", "track_width": 0.5, "priority": 0})
    d["net_settings"]["classes"] = [base, pot]
    d["net_settings"]["netclass_patterns"] = [{"netclass": "Potencia", "pattern": n} for n in POTENCIA]
    d["net_settings"]["netclass_assignments"] = None
    d["sheets"] = [[M.ROOT_UUID, "Root"]]
    d["text_variables"] = {}
    d["boards"] = []
    with open(os.path.join(OUT, M.PROYECTO + ".kicad_pro"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
        f.write("\n")
    with open(os.path.join(OUT, M.PROYECTO + ".kicad_dru"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(version 1)\n' + REGLA_VIAS)
    with open(os.path.join(OUT, "sym-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(sym_lib_table\n  (version 7)\n  (lib (name "placa_v2")(type "KiCad")'
                '(uri "${KIPRJMOD}/../bibliotecas/placa_v2.kicad_sym")(options "")(descr "Símbolos propios de la placa v2"))\n)\n')
    with open(os.path.join(OUT, "fp-lib-table"), "w", encoding="utf-8", newline="\n") as f:
        f.write('(fp_lib_table\n  (version 7)\n  (lib (name "placa_v2")(type "KiCad")'
                '(uri "${KIPRJMOD}/../bibliotecas/placa_v2.pretty")(options "")(descr "Huellas propias de la placa v2"))\n)\n')
    print("proyecto ok")


if __name__ == "__main__":
    main()
