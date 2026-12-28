"""DOHC PRO · propuestas de logo (vectorial con PIL, sin IA: tipografía nítida y sin errores).

python3 dohc-pro/marca/logos.py  ->  dohc-pro/marca/propuestas/logo_{A,B,C,D}.png + hoja_logos.png
"""
import math, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

AQUI = os.path.dirname(os.path.abspath(__file__))
F = lambda n: os.path.join(AQUI, "fuentes", n)
OUT = os.path.join(AQUI, "propuestas")
os.makedirs(OUT, exist_ok=True)

NEGRO = (10, 10, 12)
ROJO = (225, 18, 30)
ROJO_OSC = (140, 8, 16)
BLANCO = (238, 240, 243)
TITANIO = (128, 132, 138)
S = 2  # supermuestreo


def fuente(n, t):
    return ImageFont.truetype(F(n), t * S)


def metal(mask, alto_ini=0, alto_fin=None, c1=(255, 255, 255), c2=(150, 154, 160), c3=(235, 237, 240)):
    """Rellena una máscara con degradado metálico vertical (blanco-gris-blanco)."""
    w, h = mask.size
    y0, y1 = mask.getbbox()[1], mask.getbbox()[3]
    g = Image.new("RGB", (1, h))
    for y in range(h):
        t = min(1, max(0, (y - y0) / max(1, y1 - y0)))
        if t < 0.55:
            k = t / 0.55
            c = tuple(int(c1[i] + (c2[i] - c1[i]) * k) for i in range(3))
        else:
            k = (t - 0.55) / 0.45
            c = tuple(int(c2[i] + (c3[i] - c2[i]) * k) for i in range(3))
        g.putpixel((0, y), c)
    g = g.resize((w, h))
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    capa.paste(g, (0, 0), mask)
    return capa


def texto_mask(size, xy, txt, fnt, anchor="la", stroke=0):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).text(xy, txt, font=fnt, fill=255, anchor=anchor, stroke_width=stroke, stroke_fill=255)
    return m


def inclinar(img, k=-0.18):
    """Cursiva extra (shear) para dar sensación de velocidad."""
    w, h = img.size
    return img.transform((w, h), Image.AFFINE, (1, k, -k * h / 2, 0, 1, 0), resample=Image.BICUBIC)


def fondo(w, h, carbono=True):
    im = Image.new("RGB", (w, h), NEGRO)
    if carbono:
        d = ImageDraw.Draw(im)
        p = 14 * S
        for y in range(0, h, p):
            for x in range(0, w, p):
                a = ((x // p) + (y // p)) % 2
                c = (18, 18, 21) if a else (13, 13, 15)
                d.rectangle([x, y, x + p - 1, y + p - 1], fill=c)
                d.line([x, y + p - 1, x + p - 1, y], fill=(22, 22, 26) if a else (16, 16, 18), width=S)
    # viñeta
    v = Image.new("L", (w, h), 0)
    ImageDraw.Draw(v).ellipse([-w * 0.2, -h * 0.3, w * 1.2, h * 1.3], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(w // 6))
    return Image.composite(im, Image.new("RGB", (w, h), (3, 3, 4)), v)


def brillo(capa, color, radio):
    a = capa.split()[3].filter(ImageFilter.GaussianBlur(radio))
    g = Image.new("RGBA", capa.size, color + (0,))
    g.putalpha(a.point(lambda v: int(v * 0.8)))
    return g


def guardar(im, nombre):
    im = im.resize((im.width // S, im.height // S), Image.LANCZOS)
    im.save(os.path.join(OUT, nombre))
    return im


# ---------- A · "Velocidad": DOHC cursiva metálica + PRO en placa roja + líneas de velocidad
def logo_A(w=1600, h=900):
    W, H = w * S, h * S
    im = fondo(W, H).convert("RGBA")
    f = fuente("Kanit-BlackItalic.ttf", 330)
    m = texto_mask((W, H), (W // 2, H // 2 - 40 * S), "DOHC", f, "mm")
    capa = metal(m)
    im.alpha_composite(brillo(capa, ROJO, 30 * S))
    # perfil rojo fino bajo el metal
    sombra = Image.new("RGBA", (W, H), ROJO + (0,)); sombra.putalpha(ImageChops.offset(m, 6 * S, 6 * S))
    im.alpha_composite(sombra); im.alpha_composite(capa)
    bb = m.getbbox()
    # líneas de velocidad a la izquierda
    d = ImageDraw.Draw(im)
    for i, (l, gr) in enumerate([(380, 10), (300, 7), (220, 5), (150, 4)]):
        y = bb[1] + (bb[3] - bb[1]) * (0.25 + i * 0.17)
        x1 = bb[0] - 30 * S
        d.line([x1 - l * S, y, x1, y], fill=ROJO if i % 2 == 0 else BLANCO, width=gr * S)
    # placa PRO (paralelogramo)
    fp = fuente("Kanit-BlackItalic.ttf", 120)
    px1, py1 = bb[2] - 470 * S, bb[3] + 25 * S
    px2, py2 = bb[2] + 10 * S, py1 + 150 * S
    k = 40 * S
    d.polygon([(px1 + k, py1), (px2 + k, py1), (px2 - k, py2), (px1 - k, py2)], fill=ROJO)
    d.text(((px1 + px2) / 2, (py1 + py2) / 2 + 4 * S), "PRO", font=fp, fill=BLANCO, anchor="mm")
    return guardar(im.convert("RGB"), "logo_A.png")


# ---------- B · "Tacómetro": arco de cuentavueltas con zona roja y aguja
def logo_B(w=1600, h=900):
    W, H = w * S, h * S
    im = fondo(W, H).convert("RGBA")
    d = ImageDraw.Draw(im)
    cx, cy, r = W // 2, H // 2 + 170 * S, 600 * S
    a0, a1, roja = 200, 340, 300
    for i in range(0, 29):
        a = math.radians(a0 + (a1 - a0) * i / 28)
        largo = 60 * S if i % 4 == 0 else 32 * S
        col = ROJO if a0 + (a1 - a0) * i / 28 >= roja else TITANIO
        gr = 9 * S if i % 4 == 0 else 5 * S
        d.line([cx + (r - largo) * math.cos(a), cy + (r - largo) * math.sin(a), cx + r * math.cos(a), cy + r * math.sin(a)], fill=col, width=gr)
    d.arc([cx - r - 14 * S, cy - r - 14 * S, cx + r + 14 * S, cy + r + 14 * S], roja, a1, fill=ROJO, width=14 * S)
    d.arc([cx - r - 14 * S, cy - r - 14 * S, cx + r + 14 * S, cy + r + 14 * S], a0, roja, fill=(60, 62, 66), width=6 * S)
    f = fuente("RussoOne-Regular.ttf", 290)
    m = texto_mask((W, H), (cx, cy - 150 * S), "DOHC", f, "mm")
    capa = metal(m)
    im.alpha_composite(brillo(capa, (255, 255, 255), 18 * S)); im.alpha_composite(capa)
    fp = fuente("Michroma-Regular.ttf", 78)
    d = ImageDraw.Draw(im)
    d.text((cx, cy + 40 * S), "P R O", font=fp, fill=ROJO, anchor="mm")
    # aguja hacia la zona roja
    return guardar(im.convert("RGB"), "logo_B.png")


# ---------- C · "Doble árbol de levas": dos barras rojas paralelas sobre DOHC (DOHC = doble árbol de levas en cabeza)
def logo_C(w=1600, h=900):
    W, H = w * S, h * S
    im = fondo(W, H).convert("RGBA")
    f = fuente("SairaExtraCondensed-Black.ttf", 420)
    m = texto_mask((W, H), (W // 2, H // 2 + 10 * S), "DOHC", f, "mm")
    m = inclinar(m, -0.22)
    capa = metal(m)
    bb = m.getbbox()
    d = ImageDraw.Draw(im)
    k = 30 * S
    for j in range(2):  # los dos árboles de levas
        y1 = bb[1] - (100 - j * 40) * S
        y2 = y1 + 24 * S
        x1, x2 = bb[0] + 40 * S, bb[2] - 10 * S
        d.polygon([(x1 + k, y1), (x2 + k, y1), (x2, y2), (x1, y2)], fill=ROJO)
        for l in range(6):  # levas
            lx = x1 + 60 * S + l * (x2 - x1 - 120 * S) / 5
            d.ellipse([lx, y1 - 6 * S, lx + 26 * S, y2 + 6 * S], fill=ROJO)
    im.alpha_composite(capa)
    fp = fuente("Michroma-Regular.ttf", 92)
    d = ImageDraw.Draw(im)
    py = bb[3] + 70 * S
    d.line([bb[0] + 20 * S, py, W // 2 - 190 * S, py], fill=TITANIO, width=5 * S)
    d.line([W // 2 + 190 * S, py, bb[2] - 20 * S, py], fill=TITANIO, width=5 * S)
    d.text((W // 2, py), "PRO", font=fp, fill=BLANCO, anchor="mm")
    return guardar(im.convert("RGB"), "logo_C.png")


# ---------- D · "Escudo": emblema hexagonal con monograma D + PRO (pensado para la foto de perfil)
def logo_D(w=1000, h=1000):
    W, H = w * S, h * S
    im = fondo(W, H).convert("RGBA")
    d = ImageDraw.Draw(im)
    cx, cy, r = W // 2, H // 2, 400 * S
    hexa = [(cx + r * math.cos(math.radians(60 * i + 30)), cy + r * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    d.polygon(hexa, fill=(22, 22, 26), outline=None)
    d.polygon(hexa, outline=ROJO, width=22 * S)
    ri = r - 50 * S
    hexi = [(cx + ri * math.cos(math.radians(60 * i + 30)), cy + ri * math.sin(math.radians(60 * i + 30))) for i in range(6)]
    d.polygon(hexi, outline=(70, 72, 78), width=5 * S)
    f = fuente("RussoOne-Regular.ttf", 190)
    m = texto_mask((W, H), (cx, cy - 50 * S), "DOHC", f, "mm")
    capa = metal(m)
    im.alpha_composite(capa)
    d = ImageDraw.Draw(im)
    fp = fuente("Kanit-BlackItalic.ttf", 120)
    bw, bh = 300 * S, 130 * S
    k = 28 * S
    y1 = cy + 90 * S
    d.polygon([(cx - bw / 2 + k, y1), (cx + bw / 2 + k, y1), (cx + bw / 2 - k, y1 + bh), (cx - bw / 2 - k, y1 + bh)], fill=ROJO)
    d.text((cx, y1 + bh / 2 + 4 * S), "PRO", font=fp, fill=BLANCO, anchor="mm")
    return guardar(im.convert("RGB"), "logo_D.png")


if __name__ == "__main__":
    ims = [logo_A(), logo_B(), logo_C(), logo_D()]
    # hoja de comparación con letra y vista en círculo pequeño
    hoja = Image.new("RGB", (1700, 1900), (30, 30, 34))
    d = ImageDraw.Draw(hoja)
    lf = ImageFont.truetype(F("ChakraPetch-Bold.ttf"), 60)
    pos = [(25, 25), (865, 25), (25, 960), (865, 960)]
    for (x, y), im, letra in zip(pos, ims, "ABCD"):
        t = im.copy(); t.thumbnail((810, 810))
        hoja.paste(t, (x, y + 80))
        d.text((x, y), letra, font=lf, fill=(255, 255, 255))
        # mini avatar 88 px en círculo
        a = im.copy(); s = min(a.size); a = a.crop(((a.width - s) // 2, (a.height - s) // 2, (a.width + s) // 2, (a.height + s) // 2)).resize((120, 120), Image.LANCZOS)
        mk = Image.new("L", (120, 120), 0); ImageDraw.Draw(mk).ellipse([0, 0, 119, 119], fill=255)
        hoja.paste(a, (x + 690, y - 10), mk)
    hoja.save(os.path.join(OUT, "hoja_logos.png"))
    print("ok")


# ---------- E · Emblema tacómetro (lo que pidió el propietario: tacómetro + DOHC PRO, carbono, rojo y plata)
def logo_E(w=1000, h=1000):
    W, H = w * S, h * S
    im = Image.new("RGBA", (W, H), NEGRO + (255,))
    cx, cy, R = W // 2, H // 2, 460 * S
    # disco de carbono con aro plateado
    disco = fondo(W, H).convert("RGBA")
    mk = Image.new("L", (W, H), 0); ImageDraw.Draw(mk).ellipse([cx - R, cy - R, cx + R, cy + R], fill=255)
    im.paste(disco, (0, 0), mk)
    aro = Image.new("L", (W, H), 0); da = ImageDraw.Draw(aro)
    da.ellipse([cx - R, cy - R, cx + R, cy + R], outline=255, width=26 * S)
    im.alpha_composite(metal(aro))
    d = ImageDraw.Draw(im)
    r = R - 55 * S
    a0, a1, roja = 140, 400, 330
    for i in range(0, 41):
        ang = a0 + (a1 - a0) * i / 40
        a = math.radians(ang)
        mayor = i % 5 == 0
        largo = (55 if mayor else 28) * S
        col = ROJO if ang >= roja else (205, 208, 214)
        d.line([cx + (r - largo) * math.cos(a), cy + (r - largo) * math.sin(a), cx + r * math.cos(a), cy + r * math.sin(a)],
               fill=col, width=(9 if mayor else 4) * S)
    d.arc([cx - r - 12 * S, cy - r - 12 * S, cx + r + 12 * S, cy + r + 12 * S], roja, a1, fill=ROJO, width=12 * S)
    # números 1-8
    fn = fuente("ChakraPetch-Bold.ttf", 40)
    for k in range(1, 8):
        ang = math.radians(a0 + (a1 - a0) * k / 8)
        rn = r - 95 * S
        d.text((cx + rn * math.cos(ang), cy + rn * math.sin(ang)), str(k), font=fn,
               fill=ROJO if a0 + (a1 - a0) * k / 8 >= roja else (190, 194, 200), anchor="mm")
    # aguja roja con brillo apuntando a la zona roja
    ang = math.radians(352)
    capa = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dc = ImageDraw.Draw(capa)
    px, py = cx + (r - 40 * S) * math.cos(ang), cy + (r - 40 * S) * math.sin(ang)
    perp = ang + math.pi / 2
    dc.polygon([(px, py), (cx + 16 * S * math.cos(perp), cy + 16 * S * math.sin(perp)),
                (cx - 16 * S * math.cos(perp), cy - 16 * S * math.sin(perp))], fill=ROJO + (255,))
    im.alpha_composite(brillo(capa, ROJO, 14 * S)); im.alpha_composite(capa)
    d = ImageDraw.Draw(im)
    d.ellipse([cx - 40 * S, cy - 40 * S, cx + 40 * S, cy + 40 * S], fill=(25, 25, 28), outline=(150, 154, 160), width=6 * S)
    # DOHC plateado + placa PRO roja, en la mitad inferior (como la pantalla de un cuadro)
    f = fuente("RussoOne-Regular.ttf", 165)
    m = texto_mask((W, H), (cx, cy + 165 * S), "DOHC", f, "mm")
    c = metal(m)
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sombra.putalpha(ImageChops.offset(m, 5 * S, 7 * S).point(lambda v: v * 0.9))
    im.alpha_composite(sombra); im.alpha_composite(c)
    d = ImageDraw.Draw(im)
    fp = fuente("Kanit-BlackItalic.ttf", 80)
    bw, bh, k = 210 * S, 86 * S, 20 * S
    y1 = cy + 255 * S
    d.polygon([(cx - bw / 2 + k, y1), (cx + bw / 2 + k, y1), (cx + bw / 2 - k, y1 + bh), (cx - bw / 2 - k, y1 + bh)], fill=ROJO)
    d.text((cx, y1 + bh / 2 + 3 * S), "PRO", font=fp, fill=BLANCO, anchor="mm")
    return guardar(im.convert("RGB"), "logo_E.png")


def asfalto(W, H, semilla=3):
    """Fondo de asfalto oscuro con grano (generado por programa)."""
    import random
    random.seed(semilla)
    ruido = Image.effect_noise((W // 2, H // 2), 40).resize((W, H), Image.BICUBIC)
    base = Image.new("RGB", (W, H), (14, 14, 16))
    tex = Image.merge("RGB", [ruido.point(lambda v: int(v * 0.16))] * 3)
    im = ImageChops.add(base, tex)
    fino = Image.effect_noise((W, H), 60).point(lambda v: int(v * 0.06))
    im = ImageChops.add(im, Image.merge("RGB", [fino] * 3))
    v = Image.new("L", (W, H), 0)
    ImageDraw.Draw(v).ellipse([-W * 0.15, -H * 0.4, W * 1.15, H * 1.4], fill=255)
    v = v.filter(ImageFilter.GaussianBlur(W // 7))
    return Image.composite(im, Image.new("RGB", (W, H), (4, 4, 5)), v)


def rojo_bisel(mask):
    """Rojo con degradado y bisel (claro arriba, oscuro abajo) + filo plateado."""
    w, h = mask.size
    x0, y0, x1, y1 = mask.getbbox()
    g = Image.new("RGB", (1, h))
    for y in range(h):
        t = min(1, max(0, (y - y0) / max(1, y1 - y0)))
        if t < 0.48:
            c = (int(255 - 20 * t), int(70 - 90 * t), int(70 - 80 * t))
        else:
            k = (t - 0.48) / 0.52
            c = (int(200 - 60 * k), int(18 - 10 * k), int(26 - 12 * k))
        g.putpixel((0, y), tuple(max(0, v) for v in c))
    g = g.resize((w, h))
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0)); capa.paste(g, (0, 0), mask)
    # brillo diagonal (reflejo)
    ref = Image.new("L", (w, h), 0)
    ImageDraw.Draw(ref).polygon([(x0, y0), (x0 + (x1 - x0) * 0.55, y0), (x0 + (x1 - x0) * 0.35, y0 + (y1 - y0) * 0.42), (x0, y0 + (y1 - y0) * 0.42)], fill=60)
    ref = ImageChops.multiply(ref, mask)
    blanco = Image.new("RGBA", (w, h), (255, 255, 255, 0)); blanco.putalpha(ref)
    capa.alpha_composite(blanco)
    return capa


# ---------- F · Racing (inspirado en la referencia del propietario: rótulo rojo biselado + franja de cuadros + barra blanca)
def logo_F(w=1600, h=900, con_fondo=True, tacometro=True, color_fondo=NEGRO, guardar_png=True):
    W, H = w * S, h * S
    im = (asfalto(W, H) if con_fondo else Image.new("RGB", (W, H), color_fondo)).convert("RGBA")
    f = fuente("Kanit-BlackItalic.ttf", 300)
    m = texto_mask((W, H), (W // 2 + 20 * S, H // 2 + 10 * S), "DOHC", f, "mm")
    m = inclinar(m, -0.12)
    filo = m.filter(ImageFilter.MaxFilter(9))  # contorno plateado
    if tacometro:
        tb = filo.getbbox()
        cx, cy = (tb[0] + tb[2]) / 2, tb[3] - 10 * S
        r = (tb[2] - tb[0]) / 2 + 70 * S
        d0 = ImageDraw.Draw(im)
        a0, a1, roja = 190, 350, 300
        n = 32
        for i in range(n + 1):
            ang = a0 + (a1 - a0) * i / n
            a = math.radians(ang)
            mayor = i % 4 == 0
            largo = (62 if mayor else 30) * S
            col = ROJO if ang >= roja else (175, 179, 186)
            d0.line([cx + (r - largo) * math.cos(a), cy + (r - largo) * math.sin(a), cx + r * math.cos(a), cy + r * math.sin(a)],
                    fill=col, width=(10 if mayor else 5) * S)
        caja = [cx - r - 16 * S, cy - r - 16 * S, cx + r + 16 * S, cy + r + 16 * S]
        d0.arc(caja, a0, roja, fill=(90, 92, 98), width=7 * S)
        d0.arc(caja, roja, a1, fill=ROJO, width=16 * S)
        fn = fuente("ChakraPetch-Bold.ttf", 44)
        for k in range(1, 9):
            ang = a0 + (a1 - a0) * k / 8
            if k in (1, 7, 8): continue
            rn = r - 105 * S
            d0.text((cx + rn * math.cos(math.radians(ang)), cy + rn * math.sin(math.radians(ang))), str(k), font=fn,
                    fill=ROJO if ang >= roja else (175, 179, 186), anchor="mm")
        # aguja roja con brillo hacia la zona roja (queda detrás del rótulo)
        ang = math.radians(322)
        ag = Image.new("RGBA", (W, H), (0, 0, 0, 0)); da = ImageDraw.Draw(ag)
        px, py = cx + (r - 30 * S) * math.cos(ang), cy + (r - 30 * S) * math.sin(ang)
        pp = ang + math.pi / 2
        da.polygon([(px, py), (cx + 26 * S * math.cos(pp), cy + 26 * S * math.sin(pp)), (cx - 26 * S * math.cos(pp), cy - 26 * S * math.sin(pp))], fill=ROJO + (255,))
        im.alpha_composite(brillo(ag, ROJO, 16 * S)); im.alpha_composite(ag)
    im.alpha_composite(brillo(metal(filo), ROJO, 26 * S))
    sombra = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sombra.putalpha(ImageChops.offset(filo, 8 * S, 10 * S).point(lambda v: int(v * .85)))
    im.alpha_composite(sombra)
    im.alpha_composite(metal(filo))
    im.alpha_composite(rojo_bisel(m))
    bb = filo.getbbox()
    d = ImageDraw.Draw(im)
    # franja: cuadros a la izquierda que se convierten en barra blanca inclinada con PRO
    y1 = bb[3] + 22 * S; y2 = y1 + 110 * S; k = 30 * S
    xa, xb = bb[0] - 10 * S, bb[2] - 20 * S
    cuad = 55 * S
    xc = xa
    fila = 0
    ncol = 5
    for c in range(ncol):
        for r in range(2):
            if (c + r) % 2 == 0:
                yy1 = y1 + r * cuad; yy2 = yy1 + cuad
                sx1 = xc + c * cuad + k * (1 - (yy1 - y1) / (y2 - y1)); sx2 = sx1 + cuad
                d.polygon([(sx1, yy1), (sx2, yy1), (sx2 - k * cuad / (y2 - y1), yy2), (sx1 - k * cuad / (y2 - y1), yy2)], fill=BLANCO)
    xbar = xa + ncol * cuad + 25 * S
    d.polygon([(xbar + k, y1), (xb + k, y1), (xb, y2), (xbar, y2)], fill=BLANCO)
    d.polygon([(xb + k + 18 * S, y1), (xb + k + 40 * S, y1), (xb + 22 * S, y2), (xb + 0 * S, y2)], fill=ROJO)
    fp = fuente("Michroma-Regular.ttf", 78)
    d.text(((xbar + xb + k) / 2, (y1 + y2) / 2 + 2 * S), "P R O", font=fp, fill=NEGRO, anchor="mm")
    if not guardar_png:
        return im.convert("RGB").resize((W // S, H // S), Image.LANCZOS)
    return guardar(im.convert("RGB"), "logo_F.png")
