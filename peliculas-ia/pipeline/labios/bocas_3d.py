# GPU (Colab): convierte las 6 bocas dibujadas (bocas_dibujadas.py) en bocas 3D estilo Pixar,
# como las de las frutinovelas. La forma la marca el dibujo; la IA solo le da volumen, brillo y textura
# (repintado parcial con fuerza media: conserva la forma, cambia el acabado).
# Uso: DIBUJADAS=/content/bocas_dib CAJA="x,y,w,h" SALIDA=/content/bocas3d [FUERZAS="0.45,0.6"] python bocas_3d.py
import os, torch
from PIL import Image, ImageDraw, ImageFilter
from diffusers import AutoPipelineForInpainting
D, SALIDA = os.environ["DIBUJADAS"], os.environ["SALIDA"]
x, y, w, h = [int(v) for v in os.environ["CAJA"].split(",")]
FUERZAS = [float(f) for f in os.environ.get("FUERZAS", "0.45,0.6").split(",")]
os.makedirs(SALIDA, exist_ok=True)
pipe = AutoPipelineForInpainting.from_pretrained("diffusers/stable-diffusion-xl-1.0-inpainting-0.1", torch_dtype=torch.float16, variant="fp16").to("cuda")
pipe.set_progress_bar_config(disable=True)
cx, cy = x + w // 2, y + h // 2
L = int(max(w, h) * 3.2)                                   # recorte cuadrado alrededor de la boca
caja = (cx - L // 2, cy - L // 2, cx - L // 2 + L, cy - L // 2 + L)
esc = 1024 / L
m = Image.new("L", (1024, 1024), 0)
rx, ry = w * 0.62 * esc, h * 0.85 * esc
ImageDraw.Draw(m).ellipse((512 - rx, 512 - ry, 512 + rx, 512 + ry), fill=255)
m = m.filter(ImageFilter.GaussianBlur(10))
EST = "3D Pixar animation render, close-up of a cartoon character face, glossy natural lips, soft subsurface skin, studio lighting, "
BOCAS = {
 "X": "mouth closed, lips gently pressed together, slight smile",
 "A": "mouth slightly open, small gap between the lips, a hint of upper teeth",
 "B": "mouth open while talking, upper teeth visible, tongue inside",
 "C": "mouth wide open saying aah, upper teeth and tongue visible",
 "O": "lips rounded and pushed forward in an O shape saying ooh",
 "E": "lips stretched wide showing both rows of teeth saying eee",
}
NEG = "flat, 2D, sticker, outline, thick red outline, deformed, extra mouth, two mouths, blurry, text, photo"
for f in FUERZAS:
    for k, p in BOCAS.items():
        full = Image.open(f"{D}/{k}.png").convert("RGB")
        rec = full.crop(caja).resize((1024, 1024), Image.LANCZOS)
        im = pipe(prompt=EST + p, negative_prompt=NEG, image=rec, mask_image=m, width=1024, height=1024, strength=f,
                  num_inference_steps=40, guidance_scale=6.5, generator=torch.Generator("cuda").manual_seed(11)).images[0]
        im = Image.composite(im, rec, m).resize((L, L), Image.LANCZOS)
        full.paste(im, caja[:2]); full.save(f"{SALIDA}/{k}_{f}.png"); print("boca", k, f, flush=True)
tira = Image.new("RGB", (6 * 220, 220 * len(FUERZAS)))
for j, f in enumerate(FUERZAS):
    for i, k in enumerate(BOCAS):
        c = Image.open(f"{SALIDA}/{k}_{f}.png").crop((x - w // 2, y - h, x + w + w // 2, y + 2 * h)).resize((220, 220))
        tira.paste(c, (i * 220, j * 220))
tira.save(f"{SALIDA}/tira.jpg", quality=88); print("hecho")
