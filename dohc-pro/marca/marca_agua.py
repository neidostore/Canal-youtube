"""DOHC PRO · marca de agua (PNG transparente). YouTube recomienda 150x150 px, < 1 MB.
Versión simplificada del logo F: sin tacómetro ni números para que se lea en pequeño."""
import os, sys
import numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logos as L

def matte(**kw):
    """Transparencia exacta: el mismo logo sobre negro y sobre blanco (alfa = 1 - diferencia)."""
    n = np.asarray(L.logo_F(1600, 900, con_fondo=False, color_fondo=(0, 0, 0), guardar_png=False, **kw)).astype(np.float32)
    b = np.asarray(L.logo_F(1600, 900, con_fondo=False, color_fondo=(255, 255, 255), guardar_png=False, **kw)).astype(np.float32)
    alfa = np.clip(255 - (b - n).mean(axis=2), 0, 255)
    rgb = np.where(alfa[..., None] > 0, n * 255 / np.maximum(alfa[..., None], 1), 0)
    return Image.fromarray(np.dstack([rgb, alfa]).clip(0, 255).astype(np.uint8), "RGBA")

def transparente(im):
    """Logo dibujado sobre negro -> RGBA (alfa = brillo; el color se 'desmultiplica')."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    a = np.clip(a - 10, 0, 255)  # quitar el negro de fondo
    alfa = a.max(axis=2)
    rgb = np.where(alfa[..., None] > 0, a * 255 / np.maximum(alfa[..., None], 1), 0)
    out = np.dstack([rgb, alfa]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")

if __name__ == "__main__":
    t = matte(tacometro=False)
    t = t.crop(t.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox())
    for lado, nombre in ((150, "marca_agua_150.png"), (600, "marca_agua_600.png")):
        c = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
        k = lado * 0.96 / t.width
        r = t.resize((int(t.width * k), int(t.height * k)), Image.LANCZOS)
        c.alpha_composite(r, ((lado - r.width) // 2, (lado - r.height) // 2))
        c.save(os.path.join("final", nombre))
    # logo principal también en transparente (para miniaturas, intro, etc.)
    tt = matte()
    tt.crop(tt.getchannel("A").point(lambda v: 255 if v > 8 else 0).getbbox()).save("final/logo_dohc_pro_transparente.png")
    # comprobación: sobre un fotograma claro y otro oscuro
    prueba = Image.new("RGB", (600, 300), (200, 200, 205)); prueba.paste((40, 40, 45), (300, 0, 600, 300))
    w = Image.open("final/marca_agua_150.png")
    prueba.paste(w, (75, 75), w); prueba.paste(w, (375, 75), w)
    prueba.save("final/marca_agua_prueba.png")
    print("ok")
