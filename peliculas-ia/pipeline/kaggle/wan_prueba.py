# Neido Studio · Prueba de movimiento con Wan 2.2 TI2V-5B (Apache 2.0) en Kaggle T4: mide tiempo y calidad.
# Entrada: dataset con tNN.jpg (1080x1920). Salida: /kaggle/working/entrega/mov_tNN.mp4 + registro.txt
import glob, os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "diffusers>=0.35", "transformers", "accelerate", "ftfy", "imageio[ffmpeg]", "sentencepiece"], check=True)
import torch
from diffusers import WanImageToVideoPipeline, AutoencoderKLWan
from diffusers.utils import export_to_video
from PIL import Image
OUT = "/kaggle/working/entrega"; os.makedirs(OUT, exist_ok=True)
REG = open(f"{OUT}/registro.txt", "a"); T0 = time.time()
def log(*a):
    m = f"[{(time.time()-T0)/60:5.1f} min] " + " ".join(map(str, a)); print(m, flush=True); REG.write(m + "\n"); REG.flush()
ent = os.path.dirname(glob.glob("/kaggle/input/**/tareas.yaml", recursive=True)[0])
M = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
vae = AutoencoderKLWan.from_pretrained(M, subfolder="vae", torch_dtype=torch.float32)
pipe = WanImageToVideoPipeline.from_pretrained(M, vae=vae, torch_dtype=torch.float16)
pipe.enable_model_cpu_offload()
log("modelo cargado")
NEG = "static, frozen, blurry, distorted face, deformed, extra limbs, extra arms, flicker, text, watermark, low quality"
P = {"t04": "3D Pixar animation. A glamorous pineapple-headed TV host in a golden sequin dress on a tropical dock at sunset waves at the camera with her hand, sways her hips, holds the microphone, her pineapple leaves move in the breeze, the ocean shimmers, gentle camera push in.",
     "t24": "3D Pixar animation. A furious watermelon-headed woman in a pink dress by a night pool shakes her head angrily, frowns, clenches her fists, her shoulders tense up, pool lights shimmer, subtle handheld camera."}
for k, prompt in P.items():
    im = Image.open(f"{ent}/{k}.jpg").convert("RGB").resize((480, 832))
    t = time.time()
    fr = pipe(image=im, prompt=prompt, negative_prompt=NEG, height=832, width=480, num_frames=73,
              num_inference_steps=30, guidance_scale=5.0).frames[0]
    export_to_video(fr, f"{OUT}/mov_{k}.mp4", fps=24)
    log(k, "listo en", round((time.time()-t)/60, 1), "min")
log("fin")
