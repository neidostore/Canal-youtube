# Frutero Island ep01 · imágenes de los planos con diálogo (1ª aparición de cada personaje), estilo Fresi aprobado:
# cabeza entera de fruta con cara Pixar expresiva + cuerpo humano. 4 candidatas por plano. Boca cerrada (la abre InfiniteTalk).
import os, torch
from diffusers import StableDiffusionXLPipeline
from transformers import CLIPVisionModelWithProjection
from PIL import Image
O = "/content/planos2"; os.makedirs(O, exist_ok=True)
enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder", torch_dtype=torch.float16)
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", image_encoder=enc, torch_dtype=torch.float16,
                                                 variant="fp16", use_safetensors=True).to("cuda")
pipe.set_progress_bar_config(disable=True)
pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", weight_name="ip-adapter-plus_sdxl_vit-h.safetensors")
NEG = ("human head, human hair, hair, hairstyle, wig, realistic photo, 2D, text, watermark, logo, one eye, cyclops, three eyes, "
       "extra limbs, extra fingers, deformed hands, blurry, open mouth, teeth, phone, smartphone, two characters, crowd")
CARA = "cartoon Pixar face on the fruit with two big expressive eyes, eyebrows, small nose and small closed lips"
P = {
 "p01_pina": ("a character whose entire head is a giant golden pineapple with green spiky leaves on top, " + CARA +
              ", glamorous woman body in a gold sequin dress, sunglasses resting on the pineapple, holding a microphone, "
              "TV host standing on a tropical reality show stage with spotlights and palm trees, a giant glowing blender in the background, medium shot"),
 "p03_fresi": ("a character whose entire head is a giant shiny red strawberry with seeds and green leaves on top, " + CARA +
               ", smug confident look, slim woman body in pink crop top, sitting alone on a rattan chair in a reality show confession room, "
               "bamboo walls, tropical plants, warm lamp light, medium close-up, facing camera"),
 "p04_paco": ("a character whose entire head is a big yellow banana with a cartoon face, " + CARA +
              ", sweet naive dreamy look, man body in a blue hawaiian shirt, lying relaxed in a hammock between palm trees on a sunny beach, "
              "medium close-up, facing camera"),
 "p05_limon": ("a character whose entire head is a big round yellow lemon with a white bushy mustache and a grey flat cap, " + CARA +
               ", sarcastic old man look, half-closed eyes, old man body in an open linen shirt, sitting alone on a rattan chair in a reality show "
               "confession room, bamboo walls, tropical plants, warm lamp light, medium close-up, facing camera"),
 "p06_coco": ("a character whose entire head is a big brown hairy coconut shell with a cartoon face, " + CARA +
              ", dumb confident grin with closed lips, huge muscular bodybuilder body in a black tank top, flexing his biceps next to a resort "
              "swimming pool with palm trees, sunny day, medium shot, facing camera"),
}
REF = {"p03_fresi": "/content/ref/p03b_1.png"}
for k, pr in P.items():
    for s in range(4):
        f = f"{O}/{k}_{s}.png"
        if os.path.exists(f): continue
        if k in REF:
            pipe.set_ip_adapter_scale(0.45); ip = Image.open(REF[k]).convert("RGB")
        else:
            pipe.set_ip_adapter_scale(0.0); ip = Image.new("RGB", (224, 224), "white")
        pipe(prompt="3D Pixar style animation still, " + pr, negative_prompt=NEG, ip_adapter_image=ip, width=768, height=1344,
             num_inference_steps=30, guidance_scale=7.0, generator=torch.Generator("cuda").manual_seed(700 + s)).images[0].save(f)
        print(k, s, flush=True)
h = Image.new("RGB", (4 * 256, len(P) * 448))
for j, k in enumerate(P):
    for s in range(4): h.paste(Image.open(f"{O}/{k}_{s}.png").resize((256, 448)), (256 * s, 448 * j))
h.save(f"{O}/hoja_a.jpg", quality=85); print("hecho")
