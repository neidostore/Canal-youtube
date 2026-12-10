#!/usr/bin/env python3
"""Ajusta los vídeos de movimiento (mNN.mp4, 480x832 a 24 fps) a cada tramo del montaje:
1080x1920 a 25 fps y con la duración exacta del tramo (ralentiza hasta 1,25x si falta; si aún falta, rebota).
Salida: <prod>/mov/tramo_NN.mp4 (sin labios).  Uso: python3 ajustar.py <prod> <carpeta_con_mNN.mp4> [...]"""
import json, subprocess, sys
from pathlib import Path

prod = Path(sys.argv[1]).resolve(); M = json.load(open(prod / "montaje.json"))
(prod / "mov").mkdir(exist_ok=True)
for carpeta in sys.argv[2:]:
    for v in sorted(Path(carpeta).glob("m??.mp4")):
        i = int(v.stem[1:]); d = round(float(M["tramos"][i]["dura"]) * 25) / 25
        dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(v)]))
        f = min(1.25, max(1.0, d / dur))
        vf = f"setpts={f}*PTS,fps=25,scale=1108:1920:flags=lanczos,crop=1080:1920,setsar=1"
        if dur * f < d:   # rebote: ida y vuelta
            vf = f"{vf},split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1:a=0"
        vf += f",trim=duration={d},setpts=PTS-STARTPTS"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(v), "-filter_complex", vf, "-an", "-c:v", "libx264",
                        "-crf", "16", "-pix_fmt", "yuv420p", str(prod / "mov" / f"tramo_{i:02d}.mp4")], check=True)
        print(v.stem, "→", d, "s", "(x%.2f)" % f)
