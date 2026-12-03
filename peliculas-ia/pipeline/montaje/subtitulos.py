#!/usr/bin/env python3
"""Subtítulos palabra a palabra (estilo frutinovela): grupos de 2-3 palabras grandes abajo,
la palabra que se está diciendo en amarillo.

Los tiempos de cada palabra salen de la propia voz: se mide dónde hay sonido y se reparte
el texto (por número de letras) solo sobre los tramos con voz, así las pausas se respetan.

Uso:
  python subtitulos.py frases.json salida.ass [ancho=1080] [alto=1920]
  frases.json = [{"voz": "audio/plano_01_1.wav", "texto": "...", "inicio": 1.25}, ...]
  (inicio = segundo del vídeo final en que empieza ese audio)
Quemar en el vídeo:  ffmpeg -i v.mp4 -vf "ass=salida.ass" ...
"""
import json, re, sys
import numpy as np
from scipy.io import wavfile

AMARILLO, BLANCO = r"{\c&H00E5FF&}", r"{\c&HFFFFFF&}"   # colores ASS en BGR


def tramos_con_voz(ruta, paso=0.01):
    sr, y = wavfile.read(ruta)
    y = y.astype(np.float32)
    if y.ndim > 1:
        y = y.mean(axis=1)
    n = int(sr * paso)
    rms = np.array([np.sqrt(np.mean(y[i:i + n] ** 2)) for i in range(0, len(y) - n, n)])
    db = 20 * np.log10(rms + 1e-6)
    voz = db > np.percentile(db, 95) - 28
    return voz, paso


def tiempos_palabras(ruta, texto):
    """Devuelve [(palabra, t_ini, t_fin)] en segundos desde el inicio del audio."""
    palabras = texto.split()
    voz, paso = tramos_con_voz(ruta)
    idx = np.flatnonzero(voz)
    if len(idx) == 0:
        return []
    # peso de cada palabra: sus letras (+ un poco por signos de pausa)
    pesos = [len(re.sub(r"\W", "", p)) + 1 + (2 if re.search(r"[.,…!?;:]$", p) else 0) for p in palabras]
    acum = np.cumsum([0] + pesos) / sum(pesos)
    res = []
    for k, p in enumerate(palabras):
        a = idx[min(len(idx) - 1, int(acum[k] * len(idx)))] * paso
        b = idx[min(len(idx) - 1, max(0, int(acum[k + 1] * len(idx)) - 1))] * paso + paso
        res.append((p, a, max(b, a + 0.08)))
    return res


def ts(t):
    h, r = divmod(max(0, t), 3600); m, s = divmod(r, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def ass(frases, ancho=1080, alto=1920, por_grupo=3):
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {ancho}
PlayResY: {alto}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,Inter Display,{int(alto * 0.047)},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{max(3, alto // 240)},2,2,60,60,{int(alto * 0.20)},1
Style: Rotulo,Inter Display,{int(alto * 0.036)},&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,-1,0,0,0,100,100,0,0,3,18,0,8,60,60,{int(alto * 0.07)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lineas = []
    for f in frases:
        if "rotulo" in f:                      # cartel tipo "EPISODIO 1" / "Mientras tanto…"
            lineas.append(f"Dialogue: 1,{ts(f['inicio'])},{ts(f['inicio'] + f.get('dura', 2.0))},Rotulo,,0,0,0,,{f['rotulo']}")
            continue
        ps = tiempos_palabras(f["voz"], f["texto"])
        grupos, g = [], []                     # grupos de hasta 3 palabras, cortando tras . ! ? …
        for p in ps:
            g.append(p)
            if len(g) == por_grupo or re.search(r"[.!?…]$", p[0]):
                grupos.append(g); g = []
        if g:
            grupos.append(g)
        for gi, g in enumerate(grupos):
            for j, (_, a, b) in enumerate(g):
                sig = grupos[gi + 1][0][1] if gi + 1 < len(grupos) else b + 0.4
                fin = g[j + 1][1] if j + 1 < len(g) else min(b + 0.4, sig)
                txt = " ".join((AMARILLO if k == j else BLANCO) + w for k, (w, _, _) in enumerate(g))
                lineas.append(f"Dialogue: 0,{ts(f['inicio'] + a)},{ts(f['inicio'] + fin)},Sub,,0,0,0,,{txt}")
    return cab + "\n".join(lineas) + "\n"


if __name__ == "__main__":
    frases = json.load(open(sys.argv[1]))
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 1080
    h = int(sys.argv[4]) if len(sys.argv) > 4 else 1920
    open(sys.argv[2], "w").write(ass(frases, w, h))
