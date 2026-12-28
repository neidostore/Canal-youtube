#!/usr/bin/env python3
"""DOHC PRO · generador GRATIS de imágenes con la GPU de Kaggle (SDXL fotorrealista, T4).
Infraestructura propia de DOHC PRO (kernel "dohc-img"); no comparte nada con Shock Mental.

Uso: python3 dohc-pro/pipeline/kaggle_img.py <pedido.json> <carpeta_salida>
pedido.json = {"nombre": {"prompt": "...", "neg": "...(opcional)", "semilla": 1, "w": 1344, "h": 768}, ...}
Las imágenes que ya existen en la carpeta no se vuelven a pedir (evita duplicados y gasto de cuota).
Cuota gratis de Kaggle: ~30 h de GPU a la semana.
"""
import io, json, sys, time, urllib.error, urllib.request, zipfile
from pathlib import Path

USUARIO = "aitorneiracaldelas"
SLUG = "dohc-img"
NEG = ("text, letters, watermark, logo, brand emblem, badge, license plate, signature, deformed, distorted wheels, "
       "asymmetric wheels, melted, extra wheels, broken body panels, blurry, lowres, cartoon, illustration, painting")
MODELO = "RunDiffusion/Juggernaut-XL-v9"          # SDXL fotorrealista (licencia CreativeML Open RAIL++-M)
RESERVA = "stabilityai/stable-diffusion-xl-base-1.0"

KERNEL = r'''
import json, os, subprocess, sys, time, shutil
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers>=0.32", "transformers", "accelerate"], check=True)
import torch
from diffusers import StableDiffusionXLPipeline
P = json.loads(__PEDIDO__)
OUT = "/kaggle/working/entrega"; os.makedirs(OUT, exist_ok=True)
try:
    pipe = StableDiffusionXLPipeline.from_pretrained("__MODELO__", torch_dtype=torch.float16, variant="fp16")
except Exception as e:
    print("modelo principal no disponible:", e, flush=True)
    pipe = StableDiffusionXLPipeline.from_pretrained("__RESERVA__", torch_dtype=torch.float16, variant="fp16")
pipe = pipe.to("cuda")
for nombre, d in P.items():
    t = time.time()
    img = pipe(d["prompt"], negative_prompt=d["neg"], width=d["w"], height=d["h"], num_inference_steps=d.get("pasos", 32),
               guidance_scale=d.get("guia", 5.5), generator=torch.Generator("cpu").manual_seed(d["semilla"])).images[0]
    img.save(f"{OUT}/{nombre}.png"); print(nombre, round(time.time() - t), "s", flush=True)
shutil.make_archive("/kaggle/working/entrega", "zip", OUT)
'''


def api(metodo, datos):
    req = urllib.request.Request(f"https://api.kaggle.com/v1/kernels.KernelsApiService/{metodo}",
                                 data=json.dumps(datos).encode(), headers={
                                     "Content-Type": "application/json", "Authorization": "Bearer proxy-injected"})
    for intento in range(8):
        try:
            return json.load(urllib.request.urlopen(req, timeout=120))
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or intento == 7: raise
        except urllib.error.URLError:
            if intento == 7: raise
        espera = min(600, 30 * 2 ** intento)
        print(f"Kaggle no responde bien; reintento en {espera} s…", flush=True); time.sleep(espera)


def descargar(url):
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
    pedido = json.loads(Path(sys.argv[1]).read_text())
    dest = Path(sys.argv[2]); dest.mkdir(parents=True, exist_ok=True)
    pedir = {}
    for n, d in pedido.items():
        if not (dest / f"{n}.jpg").exists():
            pedir[n] = {"prompt": d["prompt"], "neg": d.get("neg", NEG), "semilla": d.get("semilla", 1),
                        "w": d.get("w", 1344), "h": d.get("h", 768), "pasos": d.get("pasos", 32), "guia": d.get("guia", 5.5)}
    if not pedir:
        print("Todas las imágenes ya existen."); return
    print(f"Pidiendo {len(pedir)} imágenes a Kaggle…", flush=True)
    texto = (KERNEL.replace("__PEDIDO__", json.dumps(json.dumps(pedir)))
             .replace("__MODELO__", MODELO).replace("__RESERVA__", RESERVA))
    r = api("SaveKernel", {"slug": f"{USUARIO}/{SLUG}", "newTitle": SLUG, "language": "python", "kernelType": "script",
                           "text": texto, "isPrivate": True, "enableGpu": True, "enableInternet": True,
                           "machineShape": "NvidiaTeslaT4"})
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
        if time.time() - t0 > 3 * 3600: sys.exit("Kaggle tarda más de 3 horas; revisa el kernel.")
        time.sleep(30)
    from PIL import Image
    salida = api("ListKernelSessionOutput", {"userName": USUARIO, "kernelSlug": SLUG, "pageSize": 200}).get("files", [])
    zipf = next((f for f in salida if f["fileName"].endswith("entrega.zip")), None)
    n = 0
    if zipf:
        z = zipfile.ZipFile(io.BytesIO(descargar(zipf["url"])))
        for nombre in z.namelist():
            base = Path(nombre).name
            if base.endswith(".png") and base[:-4] in pedir:
                Image.open(io.BytesIO(z.read(nombre))).convert("RGB").save(dest / (base[:-4] + ".jpg"), quality=92); n += 1
    print(f"{n} imágenes en {dest} · {(time.time() - t0) / 60:.1f} min")
    log = api("ListKernelSessionOutput", {"userName": USUARIO, "kernelSlug": SLUG}).get("log", "")
    if "modelo principal no disponible" in str(log): print("AVISO: se usó el modelo de reserva (SDXL base).")
    if n < len(pedir): sys.exit(f"Faltan {len(pedir) - n} imágenes.")


if __name__ == "__main__":
    main()
