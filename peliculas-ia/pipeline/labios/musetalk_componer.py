#!/usr/bin/env python3
"""Convierte la salida de MuseTalk (tNN.mp4) en clips del montaje: <prod>/clips/tramo_NN.mp4 (1080x1920, sin audio).
En planos de dos personajes pega la franja con labios encima del encuadre completo (labios_entrada/tNN_base.jpg).
Uso: python3 musetalk_componer.py <prod> <carpeta_con_tNN.mp4>"""
import json, subprocess, sys
from pathlib import Path

prod, sal = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
M = json.load(open(prod / "montaje.json"))
ent = prod / "labios_entrada"; caras = json.load(open(ent / "caras.json"))
(prod / "clips").mkdir(exist_ok=True)
for v in sorted(sal.glob("t??.mp4")):
    k = v.stem; i = int(k[1:]); dest = prod / "clips" / f"tramo_{i:02d}.mp4"
    mov = prod / "mov" / f"tramo_{i:02d}.mp4"
    if mov.exists():   # labios pegados sobre el vídeo con movimiento, desde que empieza la voz
        ve = M["tramos"][i].get("voz_en", 0.3); x = caras.get(k, 0)
        cmd = ["-i", mov, "-i", v, "-filter_complex",
               f"[0:v]format=rgb24[b];[1:v]fps=25,format=rgb24,setpts=PTS-STARTPTS+{ve}/TB[f];"
               f"[b][f]overlay=x={x}:y=0:eof_action=pass:format=rgb,setsar=1[o]", "-map", "[o]"]
    elif k in caras:
        cmd = ["-loop", "1", "-i", ent / f"{k}_base.jpg", "-i", v, "-filter_complex",
               f"[0:v]format=rgb24[b];[1:v]format=rgb24[f];[b][f]overlay=x={caras[k]}:y=0:shortest=1:format=rgb,fps=25,scale=1080:1920,setsar=1[o]", "-map", "[o]"]
    else:
        cmd = ["-i", v, "-vf", "fps=25,scale=1080:1920,setsar=1"]
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *map(str, cmd), "-an", "-c:v", "libx264", "-crf", "18",
                    "-pix_fmt", "yuv420p", str(dest)], check=True)
    print(dest.name)
