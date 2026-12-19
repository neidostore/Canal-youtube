#!/usr/bin/env python3
"""Compone el logo (800x800) y el banner de YouTube (2560x1440) a partir de las imágenes de marca_cine.py.
Uso: python3 marca_componer.py <logo_N> <banner_N>  → explicado/marca/{logo,banner,vista_movil}.png"""
import sys
from pathlib import Path
import cairo
from PIL import Image

M = Path(__file__).resolve().parents[2] / "explicado" / "marca"
AMARILLO, TINTA = (1, 0.824, 0.247), (0.10, 0.08, 0.16)


def superficie(img):
    img = img.convert("RGB"); w, h = img.size
    datos = bytearray(Image.merge("RGBA", (*img.split()[::-1], Image.new("L", img.size, 255))).tobytes())
    return cairo.ImageSurface.create_for_data(datos, cairo.FORMAT_ARGB32, w, h, w * 4), datos


def cubrir(ctx, ruta, W, H, cx=0.5, cy=0.5):
    img = Image.open(ruta); w, h = img.size
    k = max(W / w, H / h); img = img.resize((round(w * k), round(h * k)), Image.LANCZOS)
    s, _buf = superficie(img)
    ctx.set_source_surface(s, -(img.size[0] - W) * cx, -(img.size[1] - H) * cy); ctx.paint()
    return _buf


def texto(ctx, t, x, y, tam, color=(1, 1, 1), borde=0.16, centro=True):
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(tam)
    e = ctx.text_extents(t)
    x0 = x - e.x_advance / 2 if centro else x
    ctx.move_to(x0, y); ctx.text_path(t)
    ctx.set_source_rgb(*TINTA); ctx.set_line_width(tam * borde); ctx.set_line_join(cairo.LINE_JOIN_ROUND); ctx.stroke_preserve()
    ctx.set_source_rgb(*color); ctx.fill()


def main():
    logo_src, banner_src = sys.argv[1], sys.argv[2]
    # --- logo 800x800 (YouTube lo recorta en círculo) ---
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 800, 800); c = cairo.Context(s)
    b = cubrir(c, M / "cine" / f"{logo_src}.jpg", 800, 800, 0.5, 0.35)
    g = cairo.LinearGradient(0, 520, 0, 800); g.add_color_stop_rgba(0, 0, 0, 0, 0); g.add_color_stop_rgba(1, 0, 0, 0, 0.7)
    c.rectangle(0, 0, 800, 800); c.set_source(g); c.fill()
    texto(c, "NEIDO", 400, 690, 132, AMARILLO, 0.14)
    s.write_to_png(str(M / "logo.png"))
    # --- banner 2560x1440 (zona segura en todos los dispositivos: 1546x423 en el centro) ---
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2560, 1440); c = cairo.Context(s)
    b2 = cubrir(c, M / "cine" / f"{banner_src}.jpg", 2560, 1440)
    g = cairo.RadialGradient(1280, 720, 100, 1280, 720, 900)
    g.add_color_stop_rgba(0, 0, 0, 0, 0.55); g.add_color_stop_rgba(1, 0, 0, 0, 0)
    c.rectangle(0, 0, 2560, 1440); c.set_source(g); c.fill()
    texto(c, "NEIDO STUDIO", 1280, 700, 150, (1, 1, 1), 0.13)
    texto(c, "¿Qué pasa en tu cuerpo si…?", 1280, 800, 82, AMARILLO, 0.16)
    texto(c, "NUEVO VÍDEO: LUNES · MIÉRCOLES · VIERNES", 1280, 880, 46, (1, 1, 1), 0.18)
    s.write_to_png(str(M / "banner.png"))
    # vista aproximada en móvil (franja central 1546x423)
    Image.open(M / "banner.png").crop((507, 508, 2053, 931)).save(M / "vista_movil.png")
    del b, b2
    print("ok")


if __name__ == "__main__":
    main()
