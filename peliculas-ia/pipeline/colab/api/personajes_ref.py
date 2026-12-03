import torch, os
from diffusers import StableDiffusionXLPipeline
from PIL import Image
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16, variant="fp16", use_safetensors=True).to("cuda")
pipe.set_progress_bar_config(disable=True)
ESTILO = "3D Pixar style animation render, cute cartoon fruit mascot, no human features, glossy, soft studio light"
NEG = "human, person, girl, woman, man, human face, human skin, human hair, realistic, photo, 2D, flat illustration, drawing, sketch, text, watermark, crowd, many characters, deformed, blurry"
PJ = {
 "paco": "a single yellow banana character, big round worried cartoon eyes, tiny arms and legs, small brown spot on peel",
 "fresi": "a single red strawberry character, green leaf crown on top, big sparkling cartoon eyes with eyelashes, tiny pink sunglasses on her leaves, tiny arms and legs",
 "limon": "a single grumpy old yellow lemon character, big white bushy mustache, white eyebrows, tiny grey flat cap, half-closed eyes, tiny arms and legs",
}
os.makedirs("/content/ref", exist_ok=True)
for k, d in PJ.items():
    for s in range(4):
        f = f"/content/ref/{k}_{s}.png"
        if os.path.exists(f): continue
        pipe(prompt=f"{ESTILO}, {d}, full body, plain light background", negative_prompt=NEG, width=832, height=1216,
             num_inference_steps=30, guidance_scale=7.0, generator=torch.Generator("cuda").manual_seed(50+s)).images[0].save(f)
        print("ref", k, s, flush=True)
ims=[Image.open(f"/content/ref/{k}_{s}.png").resize((256,374)) for k in PJ for s in range(4)]
h=Image.new("RGB",(256*4,374*3))
for i,im in enumerate(ims): h.paste(im,((i%4)*256,(i//4)*374))
h.save("/content/ref/hoja.jpg",quality=85); print("hecho")
