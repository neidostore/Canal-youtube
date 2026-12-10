# Neido Studio · Movimiento de un capítulo con Wan 2.2 TI2V-5B (Apache 2.0) en Kaggle (2 x T4).
# Entrada: dataset con mNN.jpg (480x832) + tareas.json (lo hace pipeline/movimiento/preparar.py).
# Esta copia procesa solo la tanda __TANDA__. Salida: /kaggle/working/entrega/mNN.mp4 (24 fps) + registro.txt
import glob, json, os, subprocess, sys, time
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.35", "transformers", "accelerate", "ftfy", "imageio[ffmpeg]", "sentencepiece"], check=True)
import torch
from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
from diffusers.utils import export_to_video
from PIL import Image
TANDA = int("__TANDA__")
OUT = "/kaggle/working/entrega"; os.makedirs(OUT, exist_ok=True)
REG = open(f"{OUT}/registro.txt", "a"); T0 = time.time()
def log(*a):
    m = f"[{(time.time()-T0)/60:5.1f} min] " + " ".join(map(str, a)); print(m, flush=True); REG.write(m + "\n"); REG.flush()
ent = os.path.dirname(glob.glob("/kaggle/input/**/tareas.json", recursive=True)[0])
TAREAS = [t for t in json.load(open(f"{ent}/tareas.json")) if t["tanda"] == TANDA]
log("tanda", TANDA, "·", len(TAREAS), "tramos")
M = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
vae = AutoencoderKLWan.from_pretrained(M, subfolder="vae", torch_dtype=torch.float32)
pipe = WanImageToVideoPipeline.from_pretrained(M, vae=vae, torch_dtype=torch.float16)
pipe.text_encoder.to("cuda:1")                      # codificador de texto (11 GB) en la segunda T4
NEG = ("static, frozen, still image, blurry, low quality, distorted face, deformed face, melting, morphing, extra limbs, "
       "extra arms, extra fingers, bad hands, human hair on fruit, flicker, text, subtitles, watermark, logo")
EMB = {}
with torch.no_grad():
    for t in TAREAS:
        pe, ne = pipe.encode_prompt(prompt=t["prompt"], negative_prompt=NEG, do_classifier_free_guidance=True, device=torch.device("cuda:1"))
        EMB[t["k"]] = (pe.to("cuda:0"), ne.to("cuda:0"))
pipe.text_encoder = None; torch.cuda.empty_cache()
pipe.transformer.to("cuda:0"); pipe.vae.to("cuda:0"); pipe.vae.enable_tiling()
log("modelo listo")
for t in TAREAS:
    t0 = time.time()
    try:
        im = Image.open(f"{ent}/{t['k']}.jpg").convert("RGB")
        pe, ne = EMB[t["k"]]
        g = torch.Generator("cuda:0").manual_seed(42)
        # trozos de 73 fotogramas como máximo (más no cabe en la T4); cada trozo sigue desde el último fotograma del anterior
        todos, falta = [], t["frames"]
        while falta > 1:
            n = max(49, min(73, (falta - 1) // 4 * 4 + 1 + (4 if (falta - 1) % 4 else 0)))
            fr = pipe(image=im, prompt_embeds=pe, negative_prompt_embeds=ne, height=832, width=480, num_frames=n,
                      num_inference_steps=30, guidance_scale=5.0, generator=g, output_type="pil").frames[0]
            todos += fr if not todos else fr[1:]
            falta = t["frames"] - len(todos); im = fr[-1]; torch.cuda.empty_cache()
        export_to_video(todos, f"{OUT}/{t['k']}.mp4", fps=24)
        log(t["k"], t["frames"], "fotogramas en", round((time.time() - t0) / 60, 1), "min")
    except Exception as e:
        log(t["k"], "FALLO", repr(e)[:300]); torch.cuda.empty_cache()
log("fin")
