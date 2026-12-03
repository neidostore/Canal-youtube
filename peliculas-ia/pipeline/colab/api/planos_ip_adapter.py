# Planos con IP-Adapter: cada personaje se dibuja a partir de su imagen de referencia elegida.
import torch, os, json
from diffusers import StableDiffusionXLPipeline
from diffusers.image_processor import IPAdapterMaskProcessor
from transformers import CLIPVisionModelWithProjection
from PIL import Image
REF = json.load(open("/content/ref/elegidas.json"))   # {"paco": "/content/ref/paco_2.png", ...}
enc = CLIPVisionModelWithProjection.from_pretrained("h94/IP-Adapter", subfolder="models/image_encoder", torch_dtype=torch.float16)
pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", image_encoder=enc,
        torch_dtype=torch.float16, variant="fp16", use_safetensors=True).to("cuda")
pipe.load_ip_adapter("h94/IP-Adapter", subfolder="sdxl_models", weight_name="ip-adapter-plus_sdxl_vit-h.safetensors")
pipe.set_progress_bar_config(disable=True)
W, H = 768, 1344
ESTILO = "3D Pixar style animation still, cute cartoon fruit characters, cozy kitchen, warm window light"
NEG = "human, person, girl, woman, man, human face, human hair, realistic photo, 2D, flat illustration, drawing, text, watermark, crowd, many fruits with faces, deformed, blurry"
P = json.load(open("/content/planos_cortos.json"))  # [{"n":1,"pj":["paco"],"txt":"..."}]
mp = IPAdapterMaskProcessor()
import shutil; shutil.rmtree("/content/planos", ignore_errors=True); os.makedirs("/content/planos", exist_ok=True)
for pl in P:
    for s in range(2):
        f = f"/content/planos/p{pl['n']:02d}_{s}.png"
        if os.path.exists(f): continue
        refs = [Image.open(REF[k]).convert("RGB") for k in pl["pj"]]
        kw = dict(prompt=f"{ESTILO}, {pl['txt']}", negative_prompt=NEG, width=W, height=H, num_inference_steps=30,
                  guidance_scale=7.5, generator=torch.Generator("cuda").manual_seed(300 + 10 * pl["n"] + s))
        if len(refs) == 1:
            pipe.set_ip_adapter_scale(0.32); kw["ip_adapter_image"] = refs[0]
        else:  # dos personajes: izquierda / derecha
            iz = Image.new("L", (W, H), 0); de = Image.new("L", (W, H), 0)
            iz.paste(255, (0, 0, W // 2, H)); de.paste(255, (W // 2, 0, W, H))
            m = mp.preprocess([iz, de], height=H, width=W)
            pipe.set_ip_adapter_scale([[0.3, 0.3]])
            kw["ip_adapter_image"] = [refs]
            kw["cross_attention_kwargs"] = {"ip_adapter_masks": [m.reshape(1, m.shape[0], m.shape[2], m.shape[3])]}
        pipe(**kw).images[0].save(f); print("plano", pl["n"], s, flush=True)
ims = [Image.open(f"/content/planos/p{pl['n']:02d}_{s}.png").resize((256, 448)) for pl in P for s in range(2)]
h = Image.new("RGB", (256 * 6, 448 * 3))
for i, im in enumerate(ims): h.paste(im, ((i % 6) * 256, (i // 6) * 448))
h.save("/content/planos/hoja.jpg", quality=85); print("hecho")
