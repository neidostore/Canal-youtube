"""DOHC PRO · plantillas de miniaturas (1280x720) y portada de Shorts (1080x1920).

Uso desde la producción:
  from miniaturas import ranking_coches, ranking_motos, comparativa, short
  ranking_coches("foto.jpg", "LOS MÁS", "POTENTES", "TOP 10", "salida.jpg")

Reglas: 2-4 palabras grandes, vehículo protagonista grande, alto contraste, logo siempre en la misma esquina.
`python3 dohc-pro/marca/miniaturas.py` genera ejemplos en marca/plantillas/.
"""
import os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance, ImageOps

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import logos as L

LOGO = os.path.join(AQUI, "final", "logo_dohc_pro_transparente.png")
F_GRANDE = "Kanit-BlackItalic.ttf"
F_PEQ = "ChakraPetch-Bold.ttf"


def fuente(n, t):
    return ImageFont.truetype(L.F(n), t)


def cubrir(im, w, h, foco_x=0.5):
    im = ImageOps.exif_transpose(im).convert("RGB")
    k = max(w / im.width, h / im.height)
    im = im.resize((int(im.width * k + 1), int(im.height * k + 1)), Image.LANCZOS)
    x = int((im.width - w) * foco_x)
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def realzar(im):
    im = ImageEnhance.Contrast(im).enhance(1.15)
    return ImageEnhance.Color(im).enhance(1.1)


def texto_borde(d, xy, t, f, relleno, borde=(0, 0, 0), grosor=6, anchor="la"):
    d.text(xy, t, font=f, fill=relleno, anchor=anchor, stroke_width=grosor, stroke_fill=borde)


def ajustar(d, t, nombre, max_w, t0):
    tam = t0
    while tam > 30 and d.textlength(t, font=fuente(nombre, tam)) > max_w:
        tam -= 4
    return fuente(nombre, tam)


def poner_logo(c, ancho, xy):
    lg = Image.open(LOGO).convert("RGBA")
    lg = lg.resize((ancho, int(lg.height * ancho / lg.width)), Image.LANCZOS)
    c.alpha_composite(lg, xy)


def degradado_h(w, h, desde_izq=True, ini=0.0, fin=0.62):
    m = Image.new("L", (w, h), 0); d = ImageDraw.Draw(m)
    for x in range(w):
        t = x / w if desde_izq else 1 - x / w
        v = 255 if t < ini else (0 if t > fin else int(255 * (1 - (t - ini) / (fin - ini)) ** 1.3))
        d.line([(x, 0), (x, h)], fill=v)
    return m


def etiqueta(d, x, y, t, f, color=L.ROJO, txt=L.BLANCO, k=18, pad=22):
    w = d.textlength(t, font=f); bb = f.getbbox(t); h = bb[3] - bb[1] + pad
    d.polygon([(x + k, y), (x + w + 2 * pad + k, y), (x + w + 2 * pad, y + h), (x, y + h)], fill=color)
    d.text((x + pad + k / 2, y + h / 2), t, font=f, fill=txt, anchor="lm")
    return w + 2 * pad + k, h


# ---------- 1 · Ranking de coches: foto a la derecha, texto a la izquierda, número en rojo
def ranking_coches(foto, linea1, linea2, etiqueta_txt, salida, foco_x=0.5):
    W, H = 1280, 720
    c = Image.new("RGBA", (W, H), L.NEGRO + (255,))
    f = realzar(cubrir(Image.open(foto), 900, H, foco_x))
    c.paste(f, (W - 900, 0))
    negro = Image.new("RGBA", (W, H), L.NEGRO + (255,))
    c = Image.composite(negro, c, degradado_h(W, H, True, 0.30, 0.62))
    d = ImageDraw.Draw(c)
    # barra roja diagonal (firma visual)
    d.polygon([(700, 0), (740, 0), (610, H), (570, H)], fill=L.ROJO + (230,))
    d.polygon([(750, 0), (762, 0), (632, H), (620, H)], fill=L.BLANCO + (160,))
    etiqueta(d, 40, 150, etiqueta_txt, fuente(F_GRANDE, 64))
    f1 = ajustar(d, linea1, F_GRANDE, 560, 120); f2 = ajustar(d, linea2, F_GRANDE, 600, 150)
    texto_borde(d, (40, 260), linea1, f1, L.BLANCO, grosor=7)
    texto_borde(d, (40, 390), linea2, f2, L.ROJO, borde=(0, 0, 0), grosor=8)
    poner_logo(c, 230, (W - 250, 18))
    c.convert("RGB").save(salida, quality=93)


# ---------- 2 · Ranking de motos: espejo (foto a la izquierda), franja de cuadros
def ranking_motos(foto, linea1, linea2, etiqueta_txt, salida, foco_x=0.5):
    W, H = 1280, 720
    c = Image.new("RGBA", (W, H), L.NEGRO + (255,))
    f = realzar(cubrir(Image.open(foto), 900, H, foco_x))
    c.paste(f, (0, 0))
    negro = Image.new("RGBA", (W, H), L.NEGRO + (255,))
    c = Image.composite(negro, c, degradado_h(W, H, False, 0.30, 0.62))
    d = ImageDraw.Draw(c)
    # cuadros de bandera en diagonal
    q = 34
    for fila in range(3):
        for col in range(14):
            if (fila + col) % 2 == 0:
                x = 700 + col * q - fila * 12; y = H - 3 * q + fila * q
                d.polygon([(x + 12, y), (x + q + 12, y), (x + q, y + q), (x, y + q)], fill=L.BLANCO + (210,))
    d.polygon([(690, 0), (730, 0), (850, H), (810, H)], fill=L.ROJO + (230,))
    xt = 760
    w, h = etiqueta(d, xt, 200, etiqueta_txt, fuente(F_GRANDE, 64))
    f1 = ajustar(d, linea1, F_GRANDE, W - xt - 60, 120); f2 = ajustar(d, linea2, F_GRANDE, W - xt - 60, 150)
    texto_borde(d, (xt, 300), linea1, f1, L.BLANCO, grosor=7)
    texto_borde(d, (xt, 420), linea2, f2, L.ROJO, grosor=8)
    poner_logo(c, 230, (W - 250, 18))
    c.convert("RGB").save(salida, quality=93)


# ---------- 3 · Comparativa: dos fotos partidas en diagonal + escudo VS
def comparativa(foto_a, foto_b, nombre_a, nombre_b, pregunta, salida):
    W, H = 1280, 720
    a = realzar(cubrir(Image.open(foto_a), W, H)); b = realzar(cubrir(Image.open(foto_b), W, H))
    m = Image.new("L", (W, H), 0); ImageDraw.Draw(m).polygon([(0, 0), (700, 0), (580, H), (0, H)], fill=255)
    c = Image.composite(a, b, m).convert("RGBA")
    d = ImageDraw.Draw(c)
    d.line([(700, 0), (580, H)], fill=L.ROJO, width=16)
    d.line([(722, 0), (602, H)], fill=L.BLANCO, width=5)
    # oscurecer abajo para los nombres
    sombra = Image.new("L", (W, H), 0); ds = ImageDraw.Draw(sombra)
    for y in range(H - 230, H): ds.line([(0, y), (W, y)], fill=int(220 * (y - (H - 230)) / 230))
    c = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), c, sombra)
    d = ImageDraw.Draw(c)
    fn = fuente(F_GRANDE, 62)
    texto_borde(d, (40, H - 40), nombre_a, ajustar(d, nombre_a, F_GRANDE, 520, 62), L.BLANCO, grosor=5, anchor="ls")
    texto_borde(d, (W - 40, H - 40), nombre_b, ajustar(d, nombre_b, F_GRANDE, 520, 62), L.BLANCO, grosor=5, anchor="rs")
    # escudo VS
    cx, cy, r = 640, 330, 105
    d.ellipse([cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10], fill=L.BLANCO)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=L.ROJO)
    texto_borde(d, (cx + 4, cy + 6), "VS", fuente(F_GRANDE, 130), L.BLANCO, grosor=4, anchor="mm")
    if pregunta:
        fp = ajustar(d, pregunta, F_GRANDE, 760, 84)
        texto_borde(d, (40, 30), pregunta, fp, L.BLANCO, grosor=7, anchor="lt")
    poner_logo(c, 230, (W - 250, 18))
    c.convert("RGB").save(salida, quality=93)


# ---------- 4 · Short (portada 1080x1920): foto arriba, bloque de texto grande, logo
def short(foto, linea1, linea2, salida, foco_x=0.5):
    W, H = 1080, 1920
    c = Image.new("RGBA", (W, H), L.NEGRO + (255,))
    f = realzar(cubrir(Image.open(foto), W, 1250, foco_x))
    c.paste(f, (0, 250))
    m = Image.new("L", (W, H), 0); dm = ImageDraw.Draw(m)
    for y in range(H):
        v = 0
        if y < 420: v = int(255 * (1 - (y - 250) / 170)) if y > 250 else 255
        elif y > 1150: v = min(255, int(255 * (y - 1150) / 300))
        dm.line([(0, y), (W, y)], fill=max(0, v))
    c = Image.composite(Image.new("RGBA", (W, H), L.NEGRO + (255,)), c, m)
    d = ImageDraw.Draw(c)
    poner_logo(c, 360, (W // 2 - 180, 90))
    d.polygon([(0, 1330), (W, 1270), (W, 1290), (0, 1350)], fill=L.ROJO + (255,))
    f1 = ajustar(d, linea1, F_GRANDE, 980, 150); f2 = ajustar(d, linea2, F_GRANDE, 1000, 190)
    texto_borde(d, (W // 2, 1420), linea1, f1, L.BLANCO, grosor=9, anchor="mt")
    texto_borde(d, (W // 2, 1600), linea2, f2, L.ROJO, grosor=10, anchor="mt")
    # zona inferior libre: ahí van los botones de YouTube y el título
    c.convert("RGB").save(salida, quality=93)


if __name__ == "__main__":
    out = os.path.join(AQUI, "plantillas"); os.makedirs(out, exist_ok=True)
    ref = Image.open(os.path.join(AQUI, "referencias", "banner_gemini_propietario.jpg")).convert("RGB")
    # imágenes de EJEMPLO (recortes del banner); en producción irá la foto real con licencia de cada vídeo
    sw, sh = ref.size
    motor = ref.crop((0, int(sh * .25), int(sw * .33), int(sh * .73))); motor.save(os.path.join(out, "_ej_motor.jpg"))
    relojes = ref.crop((int(sw * .68), int(sh * .25), sw, int(sh * .73))); relojes.save(os.path.join(out, "_ej_relojes.jpg"))
    ranking_coches(os.path.join(out, "_ej_motor.jpg"), "LOS MOTORES", "MÁS BESTIAS", "TOP 10", os.path.join(out, "1_ranking_coches.jpg"))
    ranking_motos(os.path.join(out, "_ej_relojes.jpg"), "LAS MOTOS", "MÁS RÁPIDAS", "TOP 7", os.path.join(out, "2_ranking_motos.jpg"))
    comparativa(os.path.join(out, "_ej_motor.jpg"), os.path.join(out, "_ej_relojes.jpg"), "SUPERDEPORTIVO", "SUPERBIKE", "¿QUIÉN GANA?", os.path.join(out, "3_comparativa.jpg"))
    short(os.path.join(out, "_ej_motor.jpg"), "ESTE MOTOR", "NO SE ROMPE", os.path.join(out, "4_short.jpg"))
    # hoja resumen
    hoja = Image.new("RGB", (1840, 1060), (235, 235, 238))
    dh = ImageDraw.Draw(hoja); ft = fuente(F_PEQ, 30)
    for i, (n, t) in enumerate([("1_ranking_coches.jpg", "1 · Ranking de coches"), ("2_ranking_motos.jpg", "2 · Ranking de motos"), ("3_comparativa.jpg", "3 · Comparativa")]):
        im = Image.open(os.path.join(out, n)).resize((640, 360), Image.LANCZOS)
        x, y = (20 + (i % 2) * 660, 50 + (i // 2) * 420)
        dh.text((x, y - 40), t, font=ft, fill=(0, 0, 0)); hoja.paste(im, (x, y))
    s = Image.open(os.path.join(out, "4_short.jpg")).resize((450, 800), Image.LANCZOS)
    dh.text((1360, 10), "4 · Short", font=ft, fill=(0, 0, 0)); hoja.paste(s, (1360, 50))
    hoja.save(os.path.join(out, "hoja_miniaturas.jpg"), quality=90)
    print("ok")
