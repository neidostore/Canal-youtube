#!/usr/bin/env python3
"""Prepara las entradas de MuseTalk (labios) para una producción con montaje.json.

Para cada tramo con voz cuyo personaje sale en pantalla (no "voz_off"), recorta la imagen con el mismo
encuadre que usará el montaje (zoom medio), la deja en 1080x1920 y la empareja con su voz.
Salida: <prod>/labios_entrada/{tNN.jpg, tNN.wav, tNN_base.jpg, caras.json, tareas.yaml, dataset-metadata.json}
Uso: python3 musetalk_preparar.py <prod> <usuario_kaggle>
"""
import json, shutil, subprocess, sys
from pathlib import Path
from PIL import Image

W, H = 1080, 1920
prod = Path(sys.argv[1]).resolve(); user = sys.argv[2]
M = json.load(open(prod / "montaje.json"))
out = prod / "labios_entrada"; shutil.rmtree(out, ignore_errors=True); out.mkdir()
tareas, caras = [], {}
for i, t in enumerate(M["tramos"]):
    if not t.get("voz") or t.get("voz_off"):
        continue
    cx, cy, z0, z1 = t.get("encuadre", [0.5, 0.5, 1.0, 1.06]); z = (z0 + z1) / 2
    mov = prod / "mov" / f"tramo_{i:02d}.mp4"
    if mov.exists():   # hay movimiento: se le ponen los labios al vídeo (solo el trozo en que suena la voz)
        ve = t.get("voz_en", 0.3); dv = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries",
                                    "format=duration", "-of", "csv=p=0", str(prod / t["voz"])]))
        vf = f"trim=start={ve}:duration={dv + 0.2},setpts=PTS-STARTPTS"
        if t.get("cara"):
            a, b = (round(W * f / 2) * 2 for f in t["cara"]); vf += f",crop={b - a}:{H}:{a}:0"; caras[f"t{i:02d}"] = a
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(mov), "-vf", vf, "-an", "-c:v", "libx264", "-crf", "16",
                        "-pix_fmt", "yuv420p", str(out / f"t{i:02d}.mp4")], check=True)
        shutil.copy(prod / t["voz"], out / f"t{i:02d}.wav"); tareas.append((i, "mp4")); continue
    im = Image.open(prod / t["img"]).convert("RGB")
    s = max(W * 2 / im.width, H * 2 / im.height)          # igual que el montaje: cubrir 2160x3840 y recortar al centro
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, u = (im.width - W * 2) // 2, (im.height - H * 2) // 2
    im = im.crop((l, u, l + W * 2, u + H * 2))
    cw, ch = W * 2 / z, H * 2 / z
    x = min(max(0, W * 2 * cx - cw / 2), W * 2 - cw); y = min(max(0, H * 2 * cy - ch / 2), H * 2 - ch)
    im = im.crop((round(x), round(y), round(x + cw), round(y + ch))).resize((W, H), Image.LANCZOS)
    if t.get("cara"):   # dos personajes: solo la franja del que habla (luego se pega encima del encuadre completo)
        im.save(out / f"t{i:02d}_base.jpg", quality=95)
        a, b = (round(W * f / 2) * 2 for f in t["cara"])
        im = im.crop((a, 0, b, H)); caras[f"t{i:02d}"] = a
    im.save(out / f"t{i:02d}.jpg", quality=95)
    shutil.copy(prod / t["voz"], out / f"t{i:02d}.wav")
    tareas.append((i, "jpg"))
(out / "tareas.yaml").write_text("".join(
    f't{i:02d}:\n video_path: "ENTRADA/t{i:02d}.{e}"\n audio_path: "ENTRADA/t{i:02d}.wav"\n result_name: "t{i:02d}.mp4"\n' for i, e in tareas))
json.dump(caras, open(out / "caras.json", "w"))
slug = "neido-labios-" + prod.name[-20:].strip("-").lower()
json.dump({"title": slug, "id": f"{user}/{slug}", "licenses": [{"name": "CC0-1.0"}]}, open(out / "dataset-metadata.json", "w"))
print(len(tareas), "tramos con labios →", out, "· dataset", slug)
