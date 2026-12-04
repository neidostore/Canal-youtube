#!/usr/bin/env python3
"""Bocas de dibujos animados a partir de la voz (sin programas externos).

Para cada fotograma decide una de 6 bocas, como en la animación clásica:
  X = cerrada (silencio, m/b/p)     A = entreabierta
  B = abierta normal                C = muy abierta ("a")
  O = redonda ("o", "u")           E = estirada con dientes ("e", "i", "s")
Cómo: volumen (RMS) para lo abierta que está, formantes (LPC) para la forma de la vocal
y cruces por cero para las eses. Después se suaviza para que no parpadee.

Uso: python3 visemas.py voz.wav [fps=24]  -> imprime JSON con una letra por fotograma
"""
import json, sys
import numpy as np
from scipy.io import wavfile
from scipy.signal import lfilter, resample_poly, medfilt


def formantes(trozo, sr, orden=12):
    x = lfilter([1, -0.63], 1, trozo * np.hamming(len(trozo)))
    r = np.correlate(x, x, "full")[len(x) - 1:len(x) + orden]
    if r[0] <= 0:
        return []
    # Levinson-Durbin
    a = np.zeros(orden + 1); a[0] = 1.0; e = r[0]
    for i in range(1, orden + 1):
        k = -(r[i] + np.dot(a[1:i], r[i - 1:0:-1])) / e
        a[1:i + 1] = a[1:i + 1] + k * np.concatenate((a[i - 1:0:-1], [1.0]))
        e *= (1 - k * k)
        if e <= 0:
            break
    raices = [z for z in np.roots(a) if np.imag(z) > 0.01]
    fr = sorted(np.angle(raices) * sr / (2 * np.pi))
    anchos = [-0.5 * sr / np.pi * np.log(abs(z)) for z in raices]
    return [f for f, b in sorted(zip(fr, anchos)) if 200 < f < 4000 and b < 500]


def visemas(ruta, fps=24):
    sr, y = wavfile.read(ruta)
    y = y.astype(np.float32)
    if y.ndim > 1:
        y = y.mean(axis=1)
    if sr != 16000:
        y = resample_poly(y, 16000, sr); sr = 16000
    y /= (np.abs(y).max() + 1e-9)
    paso = sr / fps; ven = int(0.04 * sr)
    n = int(len(y) / paso) + 1
    rms, zcr, f1, f2 = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    for i in range(n):
        c = int(i * paso + paso / 2); t = y[max(0, c - ven // 2): c + ven // 2]
        if len(t) < ven // 2:
            continue
        rms[i] = np.sqrt(np.mean(t ** 2))
        zcr[i] = np.mean(np.abs(np.diff(np.sign(t)))) / 2
        fs = formantes(t, sr)
        if len(fs) >= 2:
            f1[i], f2[i] = fs[0], fs[1]
    db = 20 * np.log10(rms + 1e-6); tope = np.percentile(db, 95)
    nivel = np.clip((db - (tope - 30)) / 30, 0, 1)          # 0 = silencio, 1 = máximo
    # ritmo de sílabas: en los valles de volumen la boca se cierra un poco (A), en los picos se abre
    suave = np.convolve(db, np.ones(3) / 3, "same")
    letras = []
    for i in range(n):
        v = suave[max(0, i - 3): i + 4]
        valle = suave[i] <= v.min() + 2.5 and suave[i] < v.max() - 6
        if nivel[i] < 0.25:
            letras.append("X")
        elif zcr[i] > 0.3 and nivel[i] < 0.6:                 # eses y efes: dientes
            letras.append("E")
        elif valle:
            letras.append("A")
        elif f1[i] > 650:
            letras.append("C" if nivel[i] > 0.6 else "B")
        elif 0 < f2[i] < 1150 and f1[i] < 550:
            letras.append("O")
        elif f2[i] > 2300 and 0 < f1[i] < 400 and nivel[i] < 0.85:
            letras.append("E")
        else:
            letras.append("B" if nivel[i] > 0.5 else "A")
    # tramos largos con la misma boca: variar con el volumen para que se note cada sílaba
    i = 0
    while i < n:
        j = i
        while j < n and letras[j] == letras[i]:
            j += 1
        if j - i >= 5 and letras[i] in "BA":
            med = np.median(suave[i:j])
            for k in range(i, j):
                if suave[k] < med - 1.5:
                    letras[k] = "A"
                elif suave[k] > med + 1.5 and nivel[k] > 0.6:
                    letras[k] = "C"
                else:
                    letras[k] = "B"
        i = j
    # suavizado: quita cambios de un solo fotograma
    for i in range(1, n - 1):
        if letras[i - 1] == letras[i + 1] != letras[i]:
            letras[i] = letras[i - 1]
    return letras


if __name__ == "__main__":
    fps = int(sys.argv[2]) if len(sys.argv) > 2 else 24
    print(json.dumps({"fps": fps, "bocas": "".join(visemas(sys.argv[1], fps))}))
