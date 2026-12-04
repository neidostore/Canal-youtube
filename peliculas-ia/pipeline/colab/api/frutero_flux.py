# Imágenes de planos con FLUX.1-schnell (Space público de Hugging Face, gratis) llamado desde Colab.
# Sigue mucho mejor que SDXL la idea "cabeza entera de fruta con cara + cuerpo humano".
import os, shutil, subprocess, sys, json
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "gradio_client"], check=True)
from gradio_client import Client
from PIL import Image
O = "/content/flux"; os.makedirs(O, exist_ok=True)
P = json.load(open("/content/flux_prompts.json"))
c = Client("black-forest-labs/FLUX.1-schnell")
for k, pr in P.items():
    for s in range(int(os.environ.get("N", "3"))):
        f = f"{O}/{k}_{s}.png"
        if os.path.exists(f): continue
        try:
            r = c.predict(prompt=pr, seed=800 + s, randomize_seed=False, width=768, height=1344, num_inference_steps=4, api_name="/infer")
            Image.open(r[0]).convert("RGB").save(f); print(k, s, flush=True)
        except Exception as e:
            print("FALLO", k, s, str(e)[:300], flush=True)
ks = list(P); n = int(os.environ.get("N", "3"))
h = Image.new("RGB", (n * 256, len(ks) * 448), "black")
for j, k in enumerate(ks):
    for s in range(n):
        if os.path.exists(f"{O}/{k}_{s}.png"): h.paste(Image.open(f"{O}/{k}_{s}.png").resize((256, 448)), (256 * s, 448 * j))
h.save(f"{O}/hoja.jpg", quality=85); print("hecho")
