# FLUX.1-schnell ejecutado en la propia T4 de Colab (sin Space, sin límite de usos).
# T5 en CPU (bf16) para que no desborde; transformer cuantizado GGUF (city96) en fp16; VAE en fp32.
import os, subprocess, sys, json, gc
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "diffusers", "gguf", "sentencepiece"], check=True)
import torch
from huggingface_hub import list_repo_files
from diffusers import FluxPipeline, FluxTransformer2DModel, GGUFQuantizationConfig, AutoencoderKL
from PIL import Image
R = "unsloth/FLUX.1-schnell"   # copia sin acceso restringido de los pesos oficiales (Apache-2.0)
O = "/content/flux"; os.makedirs(O, exist_ok=True)
P = json.load(open("/content/flux_prompts.json")); N = int(os.environ.get("N", "3"))
fal = {k: p for k, p in P.items() if not all(os.path.exists(f"{O}/{k}_{s}.png") for s in range(N))}
te = FluxPipeline.from_pretrained(R, transformer=None, vae=None, torch_dtype=torch.bfloat16)
emb = {}
with torch.no_grad():
    for k, p in fal.items():
        pe, pp, _ = te.encode_prompt(prompt=p, prompt_2=p, device="cpu", max_sequence_length=256)
        emb[k] = (pe.to(torch.float16), pp.to(torch.float16)); print("texto", k, flush=True)
del te; gc.collect()
g = [f for f in list_repo_files("city96/FLUX.1-schnell-gguf") if f.endswith(".gguf")]
f = next((x for x in g if "Q5_K_S" in x), next(x for x in g if "Q4" in x)); print("gguf", f, flush=True)
tr = FluxTransformer2DModel.from_single_file(f"https://huggingface.co/city96/FLUX.1-schnell-gguf/blob/main/{f}",
        quantization_config=GGUFQuantizationConfig(compute_dtype=torch.float16), torch_dtype=torch.float16,
        config=R, subfolder="transformer")
vae = AutoencoderKL.from_pretrained(R, subfolder="vae", torch_dtype=torch.float32)
pipe = FluxPipeline.from_pretrained(R, transformer=tr, vae=vae, text_encoder=None, text_encoder_2=None, tokenizer=None,
                                    tokenizer_2=None, torch_dtype=torch.float16).to("cuda")
pipe.vae.to(torch.float32); pipe.set_progress_bar_config(disable=True)
for k, (pe, pp) in emb.items():
    for s in range(N):
        out = f"{O}/{k}_{s}.png"
        if os.path.exists(out): continue
        lat = pipe(prompt_embeds=pe.cuda(), pooled_prompt_embeds=pp.cuda(), width=768, height=1344, num_inference_steps=4,
                   guidance_scale=0.0, max_sequence_length=256, output_type="latent",
                   generator=torch.Generator("cuda").manual_seed(800 + s)).images
        lat = pipe._unpack_latents(lat, 1344, 768, pipe.vae_scale_factor)
        lat = (lat / pipe.vae.config.scaling_factor + pipe.vae.config.shift_factor).float()
        with torch.no_grad(): im = pipe.vae.decode(lat).sample
        im = ((im[0].clamp(-1, 1) + 1) * 127.5).permute(1, 2, 0).byte().cpu().numpy()
        Image.fromarray(im).save(out); print(k, s, "media", im.mean(), flush=True)
h = Image.new("RGB", (N * 256, len(P) * 448), "black")
for j, k in enumerate(P):
    for s in range(N):
        if os.path.exists(f"{O}/{k}_{s}.png"): h.paste(Image.open(f"{O}/{k}_{s}.png").resize((256, 448)), (256 * s, 448 * j))
h.save(f"{O}/hoja.jpg", quality=85); print("hecho")
