#!/usr/bin/env python3
"""Prepara las entradas de movimiento (Wan 2.2 TI2V-5B en Kaggle) de una producción con montaje.json y movimiento.json.
Para cada tramo con instrucción en movimiento.json: recorta la imagen con el encuadre del montaje (zoom medio)
y la deja en 480x832; calcula los fotogramas (24 fps; el kernel los genera en trozos encadenados) y reparte el trabajo en 2 tandas.
Salida: <prod>/mov_entrada/{mNN.jpg, tareas.json, dataset-metadata.json}
Uso: python3 preparar.py <prod> <usuario_kaggle>"""
import json, shutil, sys
from pathlib import Path
from PIL import Image

W, H = 1080, 1920; MW, MH = 480, 832
prod = Path(sys.argv[1]).resolve(); user = sys.argv[2]
M = json.load(open(prod / "montaje.json")); MOV = json.load(open(prod / "movimiento.json"))
out = prod / "mov_entrada"; shutil.rmtree(out, ignore_errors=True); out.mkdir()


def encuadre(t):
    cx, cy, z0, z1 = t.get("encuadre", [0.5, 0.5, 1.0, 1.06]); z = (z0 + z1) / 2
    im = Image.open(prod / t["img"]).convert("RGB")
    s = max(W * 2 / im.width, H * 2 / im.height)
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    l, u = (im.width - W * 2) // 2, (im.height - H * 2) // 2
    im = im.crop((l, u, l + W * 2, u + H * 2))
    cw, ch = W * 2 / z, H * 2 / z
    x = min(max(0, W * 2 * cx - cw / 2), W * 2 - cw); y = min(max(0, H * 2 * cy - ch / 2), H * 2 - ch)
    return im.crop((round(x), round(y), round(x + cw), round(y + ch)))


tareas = []
for i, t in enumerate(M["tramos"]):
    if str(i) not in MOV or t.get("negro"):
        continue
    im = encuadre(t)
    h = round(im.width * MH / MW); im = im.crop((0, (im.height - h) // 2, im.width, (im.height - h) // 2 + h))   # 9:16 → 480:832
    im.resize((MW, MH), Image.LANCZOS).save(out / f"m{i:02d}.jpg", quality=95)
    n = max(49, round(float(t["dura"]) * 24 / 1.1))   # se ralentiza un 10 % al montar; el kernel lo hace en trozos de ≤73
    tareas.append({"k": f"m{i:02d}", "prompt": "3D Pixar animation movie, smooth natural motion. " + MOV[str(i)], "frames": n})
# dos tandas equilibradas por número de fotogramas
tareas.sort(key=lambda x: -x["frames"]); carga = [0, 0]
for x in tareas:
    j = carga.index(min(carga)); x["tanda"] = j; carga[j] += x["frames"]
json.dump(tareas, open(out / "tareas.json", "w"), ensure_ascii=False, indent=1)
slug = "neido-mov-" + prod.name[-20:].strip("-").lower()
json.dump({"title": slug, "id": f"{user}/{slug}", "licenses": [{"name": "CC0-1.0"}]}, open(out / "dataset-metadata.json", "w"))
print(len(tareas), "tramos · fotogramas por tanda", carga, "· dataset", slug)
