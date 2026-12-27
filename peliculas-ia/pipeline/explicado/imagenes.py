#!/usr/bin/env python3
"""Genera las imágenes de un vídeo «explicado» en estilo cine 3D con la GPU gratuita de Kaggle (SDXL, T4).
Lee guion.json: cada plano puede tener "imagenes": [prompt, ...]. {prota} se sustituye por g["prota"],
y a cada prompt se le añade g["estilo"]. Las imágenes van a <prod>/img/pNN_K.jpg (las que ya existen no se repiten;
bórralas para regenerarlas).
Uso: python3 imagenes.py <carpeta_produccion>"""
import json, sys, time, urllib.error, urllib.request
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
import shutil
shutil.make_archive("/kaggle/working/entrega", "zip", OUT)
'''


def api(metodo, datos):
    """API REST de Kaggle. La clave la pone el proxy del entorno (no está en el código ni en ningún archivo)."""
    req = urllib.request.Request(f"https://api.kaggle.com/v1/kernels.KernelsApiService/{metodo}",
                                 data=json.dumps(datos).encode(), headers={
                                     "Content-Type": "application/json", "Authorization": "Bearer proxy-injected"})
    for intento in range(8):   # si Kaggle limita peticiones (429) o falla un momento, espera y reintenta (hasta ~30 min)
        try:
            return json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or intento == 7: raise
        except urllib.error.URLError:
            if intento == 7: raise
        espera = min(600, 30 * 2 ** intento)
        print(f"Kaggle no responde bien; reintento en {espera} s…", flush=True); time.sleep(espera)


def descargar(url):
    """Baja un archivo de Kaggle. Si Kaggle limita las descargas (429), espera y reintenta hasta ~4 horas:
    es mejor tardar que hacer el vídeo con los dibujos antiguos."""
    t0 = time.time(); espera = 60
    while True:
        try:
            return urllib.request.urlopen(url, timeout=300).read()
        except (urllib.error.HTTPError, urllib.error.URLError) as e:
            codigo = getattr(e, "code", None)
            if codigo not in (None, 429, 500, 502, 503, 504) or time.time() - t0 > 4 * 3600: raise
            print(f"Descarga bloqueada ({codigo}); reintento en {espera} s…", flush=True)
            time.sleep(espera); espera = min(900, espera * 2)


def main():
    prod = Path(sys.argv[1]).resolve()
    g = json.loads((prod / "guion.json").read_text())
    dest = prod / "img"; dest.mkdir(exist_ok=True)
    estilo = g.get("estilo", ESTILO)
    pedir = {}
    for i, pl in enumerate(g["planos"]):
        for k, p in enumerate(pl.get("imagenes", [])):
            nombre = f"p{i:02d}_{k}"
            if not (dest / f"{nombre}.jpg").exists():
                texto = p.replace("{prota}", g.get("prota", "a young man"))
                pedir[nombre] = [f"{texto}, {estilo}", NEG, 1000 + i * 10 + k + g.get("semilla", 0)]
    if not pedir:
        print("Todas las imágenes ya existen."); return
    print(f"Pidiendo {len(pedir)} imágenes a Kaggle…", flush=True)
    r = api("SaveKernel", {"slug": f"{USUARIO}/{SLUG}", "newTitle": SLUG, "language": "python", "kernelType": "script",
                           "text": KERNEL.replace("__PROMPTS__", json.dumps(json.dumps(pedir))), "isPrivate": True,
                           "enableGpu": True, "enableInternet": True, "machineShape": "NvidiaTeslaT4"})
    print(f"Respuesta de Kaggle: {r}", flush=True)
    if r.get("error") or r.get("errorMessage") or not (r.get("versionNumber") or r.get("ref") or r.get("url")):
        sys.exit(f"Kaggle no aceptó el trabajo: {r}")
    t0 = time.time(); time.sleep(20)
    while True:
        st = str(api("GetKernelSessionStatus", {"userName": USUARIO, "kernelSlug": SLUG}).get("status", "")).lower()
        if "complete" in st: break
        if "error" in st or "cancel" in st:
            log = api("ListKernelSessionOutput", {"userName": USUARIO, "kernelSlug": SLUG}).get("log", "")
            sys.exit(f"Kaggle falló ({st}). Final del registro:\n{str(log)[-1500:]}")
        if time.time() - t0 > 3600: sys.exit("Kaggle tarda más de 1 hora; revisa el kernel.")
        time.sleep(30)
    n = 0
    salida = api("ListKernelSessionOutput", {"userName": USUARIO, "kernelSlug": SLUG, "pageSize": 200}).get("files", [])
    zipf = next((f for f in salida if f["fileName"].endswith("entrega.zip")), None)
    import io, zipfile
    from PIL import Image
    if zipf:
        z = zipfile.ZipFile(io.BytesIO(descargar(zipf["url"])))
        for nombre in z.namelist():
            base = Path(nombre).name
            if base.endswith(".png") and base[:-4] in pedir:
                Image.open(io.BytesIO(z.read(nombre))).convert("RGB").save(dest / (base[:-4] + ".jpg"), quality=90); n += 1
    else:
        for f in salida:
            base = Path(f["fileName"]).name
            if base.endswith(".png") and base[:-4] in pedir:
                Image.open(io.BytesIO(descargar(f["url"]))).convert("RGB").save(dest / (base[:-4] + ".jpg"), quality=90); n += 1
    print(f"{n} imágenes en {dest} · {(time.time() - t0) / 60:.1f} min")
    if n < len(pedir): sys.exit(f"Faltan {len(pedir) - n} imágenes.")

if __name__ == "__main__":
    main()
