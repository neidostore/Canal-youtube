#!/usr/bin/env python3
"""Dibuja las 6 bocas de dibujos animados (X A B C O E) sobre la cara del personaje, sin GPU.

1) Borra la boca original rellenando la zona con el color de piel de alrededor (inpainting de OpenCV).
2) Dibuja cada boca con formas claras (labios, interior oscuro, dientes, lengua) y un poco de sombra
   para que no parezca pegatina.

Uso: python bocas_dibujadas.py base.png x,y,w,h salida_dir [color_labio=#B0182A]
     (x,y,w,h = caja de la boca original en la imagen base)
"""
import os, sys
import cv2
import numpy as np


def hexbgr(h):
    h = h.lstrip("#"); return (int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16))


def borrar_boca(img, x, y, w, h):
    """Tapa la boca original con piel: ajusta un degradado suave (cuadrático) a los colores del
    anillo de piel que la rodea y rellena con él. Queda limpio en caras 3D de colores lisos."""
    H, W = img.shape[:2]
    m = np.zeros((H, W), np.uint8)
    c = (x + w // 2, y + h // 2 + int(h * 0.05))
    cv2.ellipse(m, c, (int(w * 0.60), int(h * 0.62)), 0, 0, 360, 255, -1)
    anillo = cv2.dilate(m, np.ones((int(h * 0.5),) * 2, np.uint8)) & ~m
    ys, xs = np.nonzero(anillo)
    def base(xx, yy):
        u, v = (xx - c[0]) / w, (yy - c[1]) / h
        return np.stack([np.ones_like(u), u, v, u * u, v * v, u * v], 1)
    coef, *_ = np.linalg.lstsq(base(xs.astype(float), ys.astype(float)), img[ys, xs].astype(float), rcond=None)
    yy, xx = np.mgrid[0:H, 0:W]
    relleno = np.clip(base(xx.ravel().astype(float), yy.ravel().astype(float)) @ coef, 0, 255).reshape(H, W, 3)
    mf = cv2.GaussianBlur(m.astype(np.float32) / 255, (0, 0), max(3, w * 0.06))[..., None]
    return (img * (1 - mf) + relleno * mf).astype(np.uint8)


def dibujar(lienzo, letra, cx, cy, w, labio):
    """Dibuja a 4x de resolución para bordes suaves. w = ancho de la boca."""
    S = 4
    H, W = lienzo.shape[:2]
    capa = np.zeros((H * S, W * S, 3), np.uint8); alfa = np.zeros((H * S, W * S), np.uint8)
    cx, cy, w = cx * S, cy * S, w * S
    oscuro, diente, lengua = (40, 18, 60), (245, 245, 250), (90, 80, 220)
    grosor = max(2, int(w * 0.07))

    def forma(pts, color, a=255):
        pts = np.array(pts, np.int32)
        cv2.fillPoly(capa, [pts], color, cv2.LINE_AA); cv2.fillPoly(alfa, [pts], a, cv2.LINE_AA)

    def elipse(c, ejes, color, ang=0, a1=0, a2=360):
        cv2.ellipse(capa, c, ejes, ang, a1, a2, color, -1, cv2.LINE_AA); cv2.ellipse(alfa, c, ejes, ang, a1, a2, 255, -1, cv2.LINE_AA)

    def boca_abierta(ancho, alto, dientes_arriba=0.0, dientes_abajo=0.0, con_lengua=True):
        a, b = int(ancho / 2), int(alto / 2)
        elipse((cx, cy), (a + grosor, b + grosor), labio)              # labios (borde)
        elipse((cx, cy), (a, b), oscuro)                                # interior
        if con_lengua and alto > w * 0.18:
            elipse((cx, cy + int(b * 0.55)), (int(a * 0.6), int(b * 0.45)), lengua)
        # recortar lo que se salga del interior: se repinta el borde de labios después
        if dientes_arriba:
            cv2.ellipse(capa, (cx, cy), (a, b), 0, 0, 360, oscuro, 0)
            m = np.zeros_like(alfa); cv2.ellipse(m, (cx, cy), (a, b), 0, 0, 360, 255, -1)
            t = np.zeros_like(alfa); cv2.rectangle(t, (cx - a, cy - b), (cx + a, cy - b + int(2 * b * dientes_arriba)), 255, -1)
            capa[(m > 0) & (t > 0)] = diente
        if dientes_abajo:
            m = np.zeros_like(alfa); cv2.ellipse(m, (cx, cy), (a, b), 0, 0, 360, 255, -1)
            t = np.zeros_like(alfa); cv2.rectangle(t, (cx - a, cy + b - int(2 * b * dientes_abajo)), (cx + a, cy + b), 255, -1)
            capa[(m > 0) & (t > 0)] = diente
        cv2.ellipse(capa, (cx, cy), (a + grosor // 2, b + grosor // 2), 0, 0, 360, labio, grosor, cv2.LINE_AA)

    if letra == "X":      # cerrada: sonrisa ligera de labios
        a = int(w * 0.42)
        pts = [(cx - a, cy - int(w * 0.02))]
        for t in np.linspace(-1, 1, 30):
            pts.append((cx + int(a * t), cy + int(w * 0.07 * (1 - t * t)) + grosor // 2))
        for t in np.linspace(1, -1, 30):
            pts.append((cx + int(a * t), cy + int(w * 0.03 * (1 - t * t)) - grosor // 2))
        forma(pts, labio)
        cv2.polylines(capa, [np.array([(cx + int(a * t), cy + int(w * 0.05 * (1 - t * t))) for t in np.linspace(-1, 1, 30)], np.int32)],
                      False, (60, 10, 40), max(2, grosor // 2), cv2.LINE_AA)
    elif letra == "A":    # entreabierta
        boca_abierta(w * 0.62, w * 0.16, dientes_arriba=0.35, con_lengua=False)
    elif letra == "B":    # abierta normal, dientes arriba
        boca_abierta(w * 0.72, w * 0.32, dientes_arriba=0.3)
    elif letra == "C":    # muy abierta "aaa"
        boca_abierta(w * 0.80, w * 0.55, dientes_arriba=0.18)
    elif letra == "O":    # redonda "ooo"
        boca_abierta(w * 0.38, w * 0.44, con_lengua=True)
    elif letra == "E":    # estirada con dientes "eee"
        boca_abierta(w * 0.90, w * 0.22, dientes_arriba=0.5, dientes_abajo=0.35, con_lengua=False)

    capa = cv2.resize(capa, (W, H), interpolation=cv2.INTER_AREA)
    alfa = cv2.resize(alfa, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255
    # sombra suave debajo para integrarla en el render 3D
    sombra = cv2.GaussianBlur(alfa[..., 0], (0, 0), max(2, w / S * 0.05))[..., None]
    sombra = np.roll(sombra, int(w / S * 0.03), axis=0)
    out = lienzo.astype(np.float32) * (1 - 0.25 * sombra)
    out = out * (1 - alfa) + capa.astype(np.float32) * alfa
    return out.astype(np.uint8)


if __name__ == "__main__":
    base, caja, salida = sys.argv[1], sys.argv[2], sys.argv[3]
    labio = hexbgr(sys.argv[4]) if len(sys.argv) > 4 else hexbgr("#B0182A")
    x, y, w, h = [int(v) for v in caja.split(",")]
    img = cv2.imread(base)
    limpio = borrar_boca(img, x, y, w, h)
    os.makedirs(salida, exist_ok=True)
    tiras = []
    for letra in "XABCOE":
        im = dibujar(limpio.copy(), letra, x + w // 2, y + h // 2, w, labio)
        cv2.imwrite(os.path.join(salida, f"{letra}.png"), im)
        pad = int(w * 0.8)
        tiras.append(cv2.resize(im[max(0, y - pad):y + h + pad, max(0, x - pad):x + w + pad], (220, 220)))
    cv2.imwrite(os.path.join(salida, "tira.jpg"), np.hstack(tiras))
    print("ok", salida)
