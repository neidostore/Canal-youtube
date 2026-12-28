"""DOHC PRO · foto de perfil 800x800 a partir del logo F (cerrado el 28/12/2026)."""
import os, sys
from PIL import Image, ImageDraw, ImageChops
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import logos as L

def contenido():
    lg = L.logo_F(1600, 900, con_fondo=False)
    lum = lg.convert("L").point(lambda v: 255 if v > 22 else 0)
    return lg, lum.getbbox()

if __name__ == "__main__":
    lg, bb = contenido()
    pad = 30
    lg = lg.crop((bb[0] - pad, bb[1] - pad, bb[2] + pad, bb[3] + pad))
    T = 1600  # se trabaja al doble y se reduce
    fondo = L.asfalto(T, T).convert("RGB")
    # el logo sobre negro: se mezcla con "aclarar" para conservar el brillo rojo sobre el asfalto
    ancho = int(T * 0.86)
    lg2 = lg.resize((ancho, int(lg.height * ancho / lg.width)), Image.LANCZOS)
    capa = Image.new("RGB", (T, T), (0, 0, 0))
    capa.paste(lg2, ((T - lg2.width) // 2, (T - lg2.height) // 2 - 20))
    final = ImageChops.lighter(fondo, capa)
    final = final.resize((800, 800), Image.LANCZOS)
    os.makedirs("final", exist_ok=True)
    final.save("final/perfil_800.png")
    # vistas de comprobación: círculo grande y pequeño (como en YouTube)
    hoja = Image.new("RGB", (1100, 560), (255, 255, 255))
    for tam, x in ((500, 20), (176, 560), (88, 780), (40, 920)):
        a = final.resize((tam, tam), Image.LANCZOS)
        m = Image.new("L", (tam, tam), 0); ImageDraw.Draw(m).ellipse([0, 0, tam - 1, tam - 1], fill=255)
        hoja.paste(a, (x, 30), m)
    hoja.save("final/perfil_vista_circulo.png")
    print("ok")
