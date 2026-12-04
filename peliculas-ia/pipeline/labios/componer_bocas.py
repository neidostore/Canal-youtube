#!/usr/bin/env python3
"""Pega bocas de dibujos animados sobre un plano animado, al ritmo de la voz.

Entradas:
  --video   plano animado (su primer fotograma es la imagen base)
  --bocas   carpeta con X.png A.png B.png C.png O.png E.png: la imagen base con cada boca
            (mismo tamaño que la base; solo cambia la zona de la boca)
  --caja    x,y,ancho,alto de la boca en coordenadas de la imagen base
  --voz     wav de la frase;  --inicio segundos en que empieza a hablar dentro del plano
  --salida  mp4 resultante (con la voz)
La cara se sigue fotograma a fotograma (búsqueda de plantilla alrededor de la boca), así la boca
acompaña al personaje aunque se mueva un poco.
"""
import argparse, json, os, subprocess, sys, tempfile
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from visemas import visemas

ap = argparse.ArgumentParser()
ap.add_argument("--video", required=True); ap.add_argument("--bocas", required=True)
ap.add_argument("--caja", required=True); ap.add_argument("--voz", required=True)
ap.add_argument("--inicio", type=float, default=0.25); ap.add_argument("--salida", required=True)
ap.add_argument("--margen", type=float, default=0.35)
a = ap.parse_args()

cap = cv2.VideoCapture(a.video); fps = cap.get(cv2.CAP_PROP_FPS) or 24
frames = []
while True:
    ok, f = cap.read()
    if not ok: break
    frames.append(f)
H, W = frames[0].shape[:2]
base = cv2.imread(os.path.join(a.bocas, "X.png")); bh, bw = base.shape[:2]
sx, sy = W / bw, H / bh
x, y, w, h = [float(v) for v in a.caja.split(",")]
# caja de la boca con margen, en coordenadas del vídeo
mx, my = w * a.margen, h * a.margen
X0, Y0 = int((x - mx) * sx), int((y - my) * sy); X1, Y1 = int((x + w + mx) * sx), int((y + h + my) * sy)
pw, ph = X1 - X0, Y1 - Y0
parches = {}
for letra in "XABCOE":
    im = cv2.imread(os.path.join(a.bocas, f"{letra}.png"))
    im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
    parches[letra] = im[Y0:Y1, X0:X1].astype(np.float32)
# máscara elíptica difuminada
m = np.zeros((ph, pw), np.float32)
cv2.ellipse(m, (pw // 2, ph // 2), (int(pw * 0.36), int(ph * 0.32)), 0, 0, 360, 1.0, -1)
m = cv2.GaussianBlur(m, (0, 0), max(1.5, min(pw, ph) * 0.05))[..., None]   # llega a 0 antes del borde del parche

# seguimiento: plantilla de la cara (zona más grande alrededor de la boca) en el primer fotograma
fx0, fy0 = max(0, X0 - pw // 2), max(0, Y0 - ph)
fx1, fy1 = min(W, X1 + pw // 2), min(H, Y1 + ph // 3)
plantilla = cv2.cvtColor(frames[0][fy0:fy1, fx0:fx1], cv2.COLOR_BGR2GRAY)
desp = [(0.0, 0.0)]; ux, uy = 0.0, 0.0; busca = int(max(W, H) * 0.08)
for f in frames[1:]:
    g = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
    ax0, ay0 = max(0, int(fx0 + ux) - busca), max(0, int(fy0 + uy) - busca)
    ax1, ay1 = min(W, int(fx1 + ux) + busca), min(H, int(fy1 + uy) + busca)
    zona = g[ay0:ay1, ax0:ax1]
    if zona.shape[0] < plantilla.shape[0] or zona.shape[1] < plantilla.shape[1]:
        desp.append((ux, uy)); continue
    r = cv2.matchTemplate(zona, plantilla, cv2.TM_CCOEFF_NORMED); _, val, _, p = cv2.minMaxLoc(r)
    if val > 0.4:
        nx, ny = ax0 + p[0] - fx0, ay0 + p[1] - fy0
        ux, uy = 0.6 * ux + 0.4 * nx, 0.6 * uy + 0.4 * ny      # suavizado
    desp.append((ux, uy))

letras = visemas(a.voz, int(round(fps)))
ini = int(round(a.inicio * fps))
tmp = tempfile.mkdtemp()
vw = cv2.VideoWriter(f"{tmp}/v.mp4", cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
n_total = max(len(frames), ini + len(letras))
for i in range(n_total):
    f = frames[min(i, len(frames) - 1)].copy() if i < len(frames) else frames[-1 - (i - len(frames)) % len(frames)].copy()
    j = i - ini; letra = letras[j] if 0 <= j < len(letras) else "X"
    dx, dy = desp[min(i, len(desp) - 1)]
    px, py = int(round(X0 + dx)), int(round(Y0 + dy))
    if 0 <= px and 0 <= py and px + pw <= W and py + ph <= H:
        zona = f[py:py + ph, px:px + pw].astype(np.float32)
        f[py:py + ph, px:px + pw] = (zona * (1 - m) + parches[letra] * m).astype(np.uint8)
    vw.write(f)
vw.release()
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", f"{tmp}/v.mp4", "-itsoffset", str(a.inicio), "-i", a.voz,
                "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-c:a", "aac",
                a.salida], check=True)
print(json.dumps({"fotogramas": n_total, "bocas": "".join(letras)}))
