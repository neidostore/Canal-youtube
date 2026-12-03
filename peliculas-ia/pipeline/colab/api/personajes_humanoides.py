import torch, os
from diffusers import StableDiffusionXLPipeline
from PIL import Image
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16, variant="fp16", use_safetensors=True).to("cuda")
pipe.set_progress_bar_config(disable=True)
ESTILO = "3D Pixar style animation render, anthropomorphic fruit character with a human body, fruit head with a human-like face and expressive human mouth with lips and teeth, two eyes, full body, standing, soft studio light, plain light background"
NEG = "realistic human head, human hair, photo, 2D, flat illustration, sketch, text, watermark, crowd, one eye, cyclops, three eyes, extra limbs, deformed hands, blurry"
PJ0 = {
 "pina": "a pineapple woman TV host, green leaf crown, glamorous sequin gold dress, sunglasses on her head, holding a microphone",
 "fresi": "a red strawberry woman influencer, green leaf crown, pink crop top and white shorts, pink sunglasses on her head, holding a phone, confident smirk",
 "paco": "a yellow banana man, sweet naive face, hawaiian shirt and swim shorts, flip-flops, shy smile",
 "limon": "an old yellow lemon man, white bushy mustache, grey flat cap, open linen shirt, sandals, sarcastic look",
 "coco": "a brown hairy coconut man bodybuilder, huge muscles, black tank top, gym shorts, dumb confident grin",
}
PJ = {
 "fresi2": "a character whose entire head is a giant shiny red strawberry with seeds, cartoon face drawn on the strawberry, green leaves on top, slim woman body in pink crop top and white shorts, holding a phone",
 "paco2": "a character whose entire head is a big yellow banana with a cartoon face on it, two big eyes, man body in hawaiian shirt and swim shorts, flip-flops, shy smile",
 "coco2": "a character whose entire head is a giant brown hairy coconut shell with a cartoon face on it, no human hair, bodybuilder body with huge muscles, black tank top, gym shorts",
}
NEG = NEG + ", human face, human skin on head, beard, hairstyle"
os.makedirs("/content/ref", exist_ok=True)
for k, d in PJ.items():
    for s in range(6):
        f = f"/content/ref/{k}_{s}.png"
        if os.path.exists(f): continue
        pipe(prompt=f"{d}, {ESTILO}", negative_prompt=NEG, width=832, height=1216,
             num_inference_steps=30, guidance_scale=7.0, generator=torch.Generator("cuda").manual_seed(90+s)).images[0].save(f)
        print("ref", k, s, flush=True)
ims=[Image.open(f"/content/ref/{k}_{s}.png").resize((256,374)) for k in PJ for s in range(6)]
h=Image.new("RGB",(256*6,374*3))
for i,im in enumerate(ims): h.paste(im,((i%6)*256,(i//6)*374))
h.save("/content/ref/hoja2.jpg",quality=85); print("hecho")
