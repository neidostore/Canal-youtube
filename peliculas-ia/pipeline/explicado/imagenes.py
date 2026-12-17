#!/usr/bin/env python3
"""Genera las imágenes de un vídeo «explicado» en estilo cine 3D con la GPU gratuita de Kaggle (SDXL, T4).
Lee guion.json: cada plano puede tener "imagenes": [prompt, ...]. {prota} se sustituye por g["prota"],
y a cada prompt se le añade g["estilo"]. Las imágenes van a <prod>/img/pNN_K.png (las que ya existen no se repiten;
bórralas para regenerarlas).
Uso: python3 imagenes.py <carpeta_produccion>"""
import json, shutil, subprocess, sys, tempfile, time
from pathlib import Path

ESTILO = ("Pixar style 3D animation render, expressive cartoon characters, vibrant saturated colors, cinematic lighting, "
          "soft global illumination, highly detailed, vertical composition")
NEG = "text, letters, watermark, logo, signature, deformed hands, extra fingers, extra limbs, blurry, lowres, ugly, disfigured"
USUARIO = "aitorneiracaldelas"
SLUG = "neido-cine"

KERNEL = r'''
import json, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers>=0.32", "transformers", "accelerate"], check=True)
import torch
from diffusers import StableDiffusionXLPipeline
P = json.loads(__PROMPTS__)
OUT = "/kaggle/working/entrega"; os.makedirs(OUT, exist_ok=True)
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16, variant="fp16").to("cuda")
for nombre, (prompt, neg, semilla) in P.items():
    t = time.time()
    img = pipe(prompt, negative_prompt=neg, width=768, height=1344, num_inference_steps=30, guidance_scale=6.0,
               generator=torch.Generator("cpu").manual_seed(semilla)).images[0]
    img.save(f"{OUT}/{nombre}.png"); print(nombre, round(time.time() - t), "s", flush=True)
'''


def kaggle(*a):
    r = subprocess.run(["kaggle", *a], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"kaggle {' '.join(a)} falló:\n{r.stdout}\n{r.stderr}")
    return r.stdout


def main():
    prod = Path(sys.argv[1]).resolve()
    g = json.loads((prod / "guion.json").read_text())
    dest = prod / "img"; dest.mkdir(exist_ok=True)
    estilo = g.get("estilo", ESTILO)
    pedir = {}
    for i, pl in enumerate(g["planos"]):
        for k, p in enumerate(pl.get("imagenes", [])):
            nombre = f"p{i:02d}_{k}"
            if not (dest / f"{nombre}.png").exists():
                texto = p.replace("{prota}", g.get("prota", "a young man"))
                pedir[nombre] = [f"{texto}, {estilo}", NEG, 1000 + i * 10 + k + g.get("semilla", 0)]
    if not pedir:
        print("Todas las imágenes ya existen."); return
    print(f"Pidiendo {len(pedir)} imágenes a Kaggle…", flush=True)
    tmp = Path(tempfile.mkdtemp())
    (tmp / f"{SLUG}.py").write_text(KERNEL.replace("__PROMPTS__", json.dumps(json.dumps(pedir))))
    (tmp / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{USUARIO}/{SLUG}", "title": SLUG, "code_file": f"{SLUG}.py", "language": "python",
        "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
        "dataset_sources": [], "competition_sources": [], "kernel_sources": []}))
    kaggle("kernels", "push", "-p", str(tmp), "--accelerator", "NvidiaTeslaT4")
    t0 = time.time()
    while True:
        time.sleep(30)
        st = kaggle("kernels", "status", f"{USUARIO}/{SLUG}").lower()
        if "complete" in st: break
        if "error" in st or "cancel" in st:
            kaggle("kernels", "output", f"{USUARIO}/{SLUG}", "-p", str(tmp / "out"))
            sys.exit(f"Kaggle falló: {st}. Registro en {tmp / 'out'}")
        if time.time() - t0 > 3600: sys.exit("Kaggle tarda más de 1 hora; revisa el kernel.")
    kaggle("kernels", "output", f"{USUARIO}/{SLUG}", "-p", str(tmp / "out"))
    n = 0
    for f in (tmp / "out").rglob("*.png"):
        shutil.copy(f, dest / f.name); n += 1
    print(f"{n} imágenes en {dest} · {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
