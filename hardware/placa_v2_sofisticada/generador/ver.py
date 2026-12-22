"""Dibuja la placa para planificar: contorno, huellas, pads con su red, pistas y vías (sale un PNG)."""
import json, sys, os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
S = 24                     # píxeles por mm
M = 20                     # margen en px
import re
_g = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_pcb.py"), encoding="utf-8").read()
W, H = (float(v) for v in re.search(r"^W, H = ([\d.]+), ([\d.]+)", _g, re.M).groups())
COL = {}
PAL = [(230, 25, 75), (60, 180, 75), (0, 130, 200), (245, 130, 48), (145, 30, 180), (70, 190, 190), (240, 50, 230),
       (150, 150, 0), (0, 128, 128), (170, 110, 40), (128, 0, 0), (0, 0, 128), (128, 128, 0), (200, 80, 80),
       (80, 80, 200), (0, 160, 90), (190, 0, 120), (100, 60, 160)]


def color(net):
    if net in ("/GND",):
        return (120, 120, 120)
    if net == "/AGND":
        return (90, 140, 90)
    if not net or net.startswith("unconnected"):
        return (200, 200, 200)
    if net not in COL:
        COL[net] = PAL[len(COL) % len(PAL)]
    return COL[net]


def px(x, y):
    return (M + x * S, M + y * S)


def main(out, region=None):
    pads = json.load(open(os.path.join(HERE, "pads.json")))
    tracks = json.load(open(os.path.join(HERE, "tracks.json"))) if os.path.exists(os.path.join(HERE, "tracks.json")) else []
    img = Image.new("RGB", (int(2 * M + W * S), int(2 * M + H * S)), (250, 250, 245))
    d = ImageDraw.Draw(img)
    try:
        f = ImageFont.truetype("arial.ttf", 11)
        fb = ImageFont.truetype("arialbd.ttf", 13)
    except Exception:
        f = fb = ImageFont.load_default()
    # grilla de 1 mm
    for i in range(int(W) + 1):
        d.line([px(i, 0), px(i, H)], fill=(235, 235, 228) if i % 5 else (215, 215, 205))
    for j in range(int(H) + 1):
        d.line([px(0, j), px(W, j)], fill=(235, 235, 228) if j % 5 else (215, 215, 205))
    # contorno
    d.rectangle([px(0, 0), px(W, H)], outline=(0, 0, 0), width=2)
    for p in pads:
        if p["pad"] == "__fp__":
            if p["ref"] not in ("M1",):
                d.rectangle([px(p["x0"], p["y0"]), px(p["x1"], p["y1"])], outline=(190, 190, 160))
                d.text(px(p["x0"], p["y0"] - 0.45), p["ref"], fill=(110, 110, 80), font=f)
    for t in tracks:
        c = color(t["net"])
        if t["kind"] == "seg":
            c2 = c if t["layer"] == "F" else tuple(int(v * 0.55 + 110) for v in c)
            d.line([px(t["x0"], t["y0"]), px(t["x1"], t["y1"])], fill=c2, width=max(2, int(t["w"] * S)))
        else:
            r = t["d"] / 2
            d.ellipse([px(t["x"] - r, t["y"] - r), px(t["x"] + r, t["y"] + r)], fill=c, outline=(0, 0, 0))
    for p in pads:
        if p["pad"] == "__fp__":
            continue
        c = color(p["net"])
        d.rectangle([px(p["x0"], p["y0"]), px(p["x1"], p["y1"])], fill=c if p["smd"] or p["net"] else (255, 255, 255),
                    outline=(0, 0, 0))
    for p in pads:
        if p["pad"] == "__fp__" or not p["net"] or p["net"].startswith("unconnected"):
            continue
        d.text(px(p["x"] + 0.15, p["y"] - 0.2), p["net"].lstrip("/")[:9], fill=(0, 0, 0), font=f)
    if region:
        x0, y0, x1, y1 = region
        img = img.crop((int(M + x0 * S), int(M + y0 * S), int(M + x1 * S), int(M + y1 * S)))
        img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
    img.save(out)
    print("imagen:", out, img.size)


if __name__ == "__main__":
    reg = tuple(float(v) for v in sys.argv[2].split(",")) if len(sys.argv) > 2 else None
    main(sys.argv[1], reg)
