"""DOHC PRO · banner 2560x1440 a partir de la imagen que generó el propietario con Gemini (1344x768).
Reordena las piezas para respetar la zona segura de YouTube (1546x423 centrada): el emblema cabe
entero en la franja que se ve en móvil y ordenador; los paneles laterales llenan el ancho."""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logos as L

W, H = 2560, 1440
SEG = (507, 508, 2053, 931)
src = Image.open("referencias/banner_gemini_propietario.jpg").convert("RGB")
sw, sh = src.size
fx, fy = sw / 1344, sh / 768

def caja(x0, y0, x1, y1):
    return (int(x0 * fx), int(y0 * fy), int(x1 * fx), int(y1 * fy))

def fundido(w, h, izq, der, arr, aba):
    m = Image.new("L", (w, h), 255); d = ImageDraw.Draw(m)
    for i in range(izq): d.line([(i, 0), (i, h)], fill=int(255 * (i / izq) ** 1.5))
    for i in range(der): d.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=int(255 * (i / der) ** 1.5))
    m2 = Image.new("L", (w, h), 255); d2 = ImageDraw.Draw(m2)
    for i in range(arr): d2.line([(0, i), (w, i)], fill=int(255 * (i / arr)))
    for i in range(aba): d2.line([(0, h - 1 - i), (w, h - 1 - i)], fill=int(255 * (i / aba)))
    from PIL import ImageChops
    return ImageChops.multiply(m, m2)

def fondo():
    im = Image.new("RGB", (W, H), (9, 9, 11))
    g = Image.new("L", (W, H), 0)
    ImageDraw.Draw(g).ellipse([W * 0.15, H * 0.15, W * 0.85, H * 0.85], fill=60)
    g = g.filter(ImageFilter.GaussianBlur(250))
    return Image.composite(Image.new("RGB", (W, H), (40, 12, 14)), im, g)

def banner(diam, eslogan):
    b = fondo()
    cy = H // 2 - (28 if eslogan else 0)
    # paneles laterales
    s = 1.9
    for lado in ("izq", "der"):
        c = caja(0, 188, 445, 562) if lado == "izq" else caja(900, 188, 1344, 562)
        p = src.crop(c); p = p.resize((int(p.width * s / fx), int(p.height * s / fy)), Image.LANCZOS)
        p = ImageEnhance.Brightness(p).enhance(0.9)
        if lado == "izq":
            m = fundido(p.width, p.height, 320, 60, 90, 90); x = W // 2 - diam // 2 + 40 - p.width
        else:
            m = fundido(p.width, p.height, 60, 320, 90, 90); x = W // 2 + diam // 2 - 40
        b.paste(p, (x, H // 2 - p.height // 2), m)
    # emblema circular
    ex, ey, er = 672, 382, 262
    e = src.crop(caja(ex - er, ey - er, ex + er, ey + er)).resize((diam, diam), Image.LANCZOS)
    m = Image.new("L", (diam, diam), 0)
    ImageDraw.Draw(m).ellipse([6, 6, diam - 6, diam - 6], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(5))
    # sombra para separarlo de los paneles
    sombra = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sombra).ellipse([W // 2 - diam // 2 - 25, cy - diam // 2 - 25, W // 2 + diam // 2 + 25, cy + diam // 2 + 25], fill=200)
    sombra = sombra.filter(ImageFilter.GaussianBlur(30))
    b = Image.composite(Image.new("RGB", (W, H), (0, 0, 0)), b, sombra)
    b.paste(e, (W // 2 - diam // 2, cy - diam // 2), m)
    if eslogan:
        d = ImageDraw.Draw(b)
        f = ImageFont.truetype(L.F("ChakraPetch-Bold.ttf"), 40)
        t = "MÁQUINAS.  POTENCIA.  ADRENALINA."
        y = cy + diam // 2 + 10
        tw = d.textlength(t, font=f)
        d.rectangle([W // 2 - tw / 2 - 30, y - 4, W // 2 + tw / 2 + 30, y + 50], fill=(8, 8, 10))
        d.line([W // 2 - tw / 2 - 30, y - 4, W // 2 + tw / 2 + 30, y - 4], fill=L.ROJO, width=3)
        d.text((W // 2, y + 23), t, font=f, fill=L.BLANCO, anchor="mm")
    return b

def vistas(b, nombre):
    tv = b.resize((640, 360))
    pc = b.crop((0, SEG[1], W, SEG[3])).resize((1280, 212))
    movil = b.crop(SEG).resize((640, 175))
    hoja = Image.new("RGB", (1320, 670), (245, 245, 245)); d = ImageDraw.Draw(hoja)
    f = ImageFont.truetype(L.F("ChakraPetch-Bold.ttf"), 26)
    d.text((20, 6), "TELE (imagen completa)", font=f, fill=(0, 0, 0)); hoja.paste(tv, (20, 40))
    d.text((680, 6), "MÓVIL (zona segura)", font=f, fill=(0, 0, 0)); hoja.paste(movil, (680, 40))
    d.text((20, 404), "ORDENADOR (franja central)", font=f, fill=(0, 0, 0)); hoja.paste(pc, (20, 438))
    hoja.save(f"final/{nombre}_vistas.png")

if __name__ == "__main__":
    for nombre, diam, esl in (("banner_A_emblema", 440, False), ("banner_B_eslogan", 350, True)):
        b = banner(diam, esl)
        b.save(f"final/{nombre}.jpg", quality=92)
        vistas(b, nombre)
    print("ok")
