#!/usr/bin/env python3
"""Genera en Kaggle las imágenes base de la marca en estilo cine (logo cuadrado y fondo del banner).
Uso: python3 marca_cine.py  → explicado/marca/cine/{logo_N,banner_N}.jpg"""
import io, json, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import imagenes as im
from PIL import Image

DEST = Path(__file__).resolve().parents[2] / "explicado" / "marca" / "cine"
PROTA = "a young man with messy brown hair, big expressive green eyes and a green hoodie"
EST = ", Pixar style 3D animation render, vibrant saturated colors, cinematic lighting, soft global illumination, highly detailed"
PEDIDOS = {  # nombre: (prompt, ancho, alto, semilla)
    "logo_1": (f"portrait of {PROTA}, amazed wow face looking up, a glowing pink brain hologram floating above his head, sparkles, plain deep purple background, centered" + EST, 1024, 1024, 21),
    "logo_2": (f"portrait of {PROTA}, curious smile, holding a glowing transparent anatomical heart in his hand, plain teal background, centered" + EST, 1024, 1024, 22),
    "banner_1": (f"wide panoramic scene, {PROTA} on the right side looking amazed at a giant glowing transparent human body hologram with brain, heart, lungs and neurons sparkling, futuristic purple and teal lab, lots of empty space in the center" + EST, 1344, 768, 23),
    "banner_2": ("wide panoramic view inside the human body, glowing neurons, red blood cells floating, pink and electric blue light, magical, dreamy, depth of field, lots of empty space in the center" + EST, 1344, 768, 24),
}


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    codigo = im.KERNEL.replace("width=768, height=1344", "width=P[nombre][3], height=P[nombre][4]")
    codigo = codigo.replace("for nombre, (prompt, neg, semilla) in P.items():", "for nombre, (prompt, neg, semilla, _w, _h) in P.items():")
    pedir = {k: [p, im.NEG, s, w, h] for k, (p, w, h, s) in PEDIDOS.items()}
    r = im.api("SaveKernel", {"slug": f"{im.USUARIO}/neido-marca", "newTitle": "neido-marca", "language": "python",
                              "kernelType": "script", "text": codigo.replace("__PROMPTS__", json.dumps(json.dumps(pedir))),
                              "isPrivate": True, "enableGpu": True, "enableInternet": True, "machineShape": "NvidiaTeslaT4"})
    if r.get("error"): sys.exit(r)
    time.sleep(30)
    while True:
        st = str(im.api("GetKernelSessionStatus", {"userName": im.USUARIO, "kernelSlug": "neido-marca"}).get("status", "")).lower()
        if "complete" in st: break
        if "error" in st or "cancel" in st:
            sys.exit(str(im.api("ListKernelSessionOutput", {"userName": im.USUARIO, "kernelSlug": "neido-marca"}).get("log", ""))[-1500:])
        time.sleep(30)
    for f in im.api("ListKernelSessionOutput", {"userName": im.USUARIO, "kernelSlug": "neido-marca", "pageSize": 50}).get("files", []):
        n = Path(f["fileName"]).name
        if n.endswith(".png"):
            Image.open(io.BytesIO(urllib.request.urlopen(f["url"], timeout=120).read())).convert("RGB").save(DEST / (n[:-4] + ".jpg"), quality=93)
            print(n)


if __name__ == "__main__":
    main()
