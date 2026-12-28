"""DOHC PRO · banner de YouTube 2560x1440 (imágenes IA de fondo + textos puestos por programa, sin errores).

python3 dohc-pro/marca/banner.py <coche.jpg> <moto.jpg> <salida.png> [estilo_logo A|B|C|D]
Zona segura de YouTube (visible en todos los dispositivos): 1546x423 centrada.
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logos as L

W, H = 2560, 1440
SEG = (507, 508, 2053, 931)  # zona segura


def lado(img_path, izquierda):
    im = Image.open(img_path).convert("RGB")
    im = ImageEnhance.Contrast(im).enhance(1.08)
    # escalar para cubrir 1440 de alto
    k = H / im.height * 1.0
    im = im.resize((int(im.width * k), H), Image.LANCZOS)
    ancho = 1250
    if izquierda:
        im = im.crop((max(0, im.width - ancho - 120), 0, max(0, im.width - ancho - 120) + ancho, H))
    else:
        im = im.crop((120, 0, 120 + ancho, H))
    # máscara: se funde a negro hacia el centro
    m = Image.new("L", (ancho, H), 255)
    d = ImageDraw.Draw(m)
    for x in range(ancho):
        t = x / ancho if izquierda else 1 - x / ancho
        v = 255 if t < 0.55 else int(255 * max(0, 1 - (t - 0.55) / 0.45) ** 1.6)
        d.line([(x, 0), (x, H)], fill=v)
    return im, m


def main(coche, moto, salida, estilo="A"):
    base = Image.new("RGB", (W, H), L.NEGRO)
    ci, cm = lado(coche, True)
    mi, mm = lado(moto, False)
    base.paste(ci, (0, 0), cm)
    base.paste(mi, (W - mi.width, 0), mm)
    d = ImageDraw.Draw(base, "RGBA")
    # líneas de velocidad rojas finas cruzando el centro
    for i, (y, l, a) in enumerate([(560, 900, 180), (600, 600, 120), (880, 760, 150), (915, 500, 100)]):
        x0 = W // 2 - l // 2 + (i % 2) * 60
        d.line([(x0, y), (x0 + l, y)], fill=L.ROJO + (a,), width=4 if i % 2 == 0 else 2)
    # logo en el centro, dentro de la zona segura
    logo = {"A": L.logo_A, "B": L.logo_B, "C": L.logo_C, "D": L.logo_D}[estilo]
    lg = logo()  # imagen con fondo de carbono: recortamos el texto sobre un fondo transparente aproximado
    lg = lg.convert("RGBA")
    # quitar el fondo oscuro del logo (luminancia baja -> transparente)
    lum = lg.convert("L").point(lambda v: 0 if v < 34 else min(255, (v - 34) * 4))
    r, g, b, _ = lg.split()
    lg = Image.merge("RGBA", (r, g, b, lum))
    lg = lg.crop(lum.getbbox())
    alto_max = 300
    k = min(alto_max / lg.height, 1100 / lg.width)
    lg = lg.resize((int(lg.width * k), int(lg.height * k)), Image.LANCZOS)
    cx = W // 2
    ytop = SEG[1] + 20
    base.paste(lg, (cx - lg.width // 2, ytop), lg)
    # eslogan
    f = ImageFont.truetype(L.F("ChakraPetch-Bold.ttf"), 52)
    eslogan = "MÁQUINAS.  POTENCIA.  ADRENALINA."
    y = ytop + lg.height + 40
    d.text((cx + 2, y + 2), eslogan, font=f, fill=(0, 0, 0, 200), anchor="mt")
    d.text((cx, y), eslogan, font=f, fill=L.BLANCO, anchor="mt")
    base.save(salida)
    # vista de comprobación con la zona segura marcada
    v = base.copy(); dv = ImageDraw.Draw(v)
    dv.rectangle(SEG, outline=(0, 255, 0), width=4)
    v.resize((1280, 720)).save(salida.replace(".png", "_zona_segura.png"))
    print("ok", salida)


if __name__ == "__main__":
    main(*sys.argv[1:4], *(sys.argv[4:5] or ["A"]))
