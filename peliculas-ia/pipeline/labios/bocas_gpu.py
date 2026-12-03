# GPU (Colab): dibuja las 6 bocas sobre la imagen base de un plano, repintando solo la zona de la boca.
# Uso dentro del entorno: BASE=/content/planos/p03.png CAJA="x,y,w,h" SALIDA=/content/bocas/p03 python bocas_gpu.py
import os, torch
from PIL import Image, ImageDraw, ImageFilter
from diffusers import AutoPipelineForInpainting
BASE, SALIDA = os.environ["BASE"], os.environ["SALIDA"]; x, y, w, h = [int(v) for v in os.environ["CAJA"].split(",")]
os.makedirs(SALIDA, exist_ok=True)
pipe = AutoPipelineForInpainting.from_pretrained("diffusers/stable-diffusion-xl-1.0-inpainting-0.1", torch_dtype=torch.float16, variant="fp16").to("cuda")
pipe.set_progress_bar_config(disable=True)
base = Image.open(BASE).convert("RGB"); W, H = base.size
m = Image.new("L", (W, H), 0); mx, my = int(w * 0.25), int(h * 0.3)
ImageDraw.Draw(m).ellipse((x - mx, y - my, x + w + mx, y + h + my), fill=255); m = m.filter(ImageFilter.GaussianBlur(6))
EST = "3D Pixar style cartoon character face, close-up of the mouth, "
BOCAS = {
 "X": "mouth closed, lips together, neutral",
 "A": "mouth slightly open, small gap between lips",
 "B": "mouth open talking, upper teeth visible",
 "C": "mouth wide open saying aah, tongue visible",
 "O": "lips rounded in an O shape saying ooh",
 "E": "wide smile showing teeth saying eee",
}
NEG = "deformed, extra mouth, two mouths, blurry, text, realistic photo"
for k, p in BOCAS.items():
    im = pipe(prompt=EST + p, negative_prompt=NEG, image=base, mask_image=m, width=W, height=H, strength=0.85 if k != "X" else 0.6,
              num_inference_steps=30, guidance_scale=7.0, generator=torch.Generator("cuda").manual_seed(7)).images[0]
    Image.composite(im, base, m).save(f"{SALIDA}/{k}.png"); print("boca", k, flush=True)
tira = Image.new("RGB", (6 * 220, 220))
for i, k in enumerate(BOCAS):
    c = Image.open(f"{SALIDA}/{k}.png").crop((x - w, y - h, x + 2 * w, y + 2 * h)).resize((220, 220)); tira.paste(c, (i * 220, 0))
tira.save(f"{SALIDA}/tira.jpg", quality=85); print("hecho")
