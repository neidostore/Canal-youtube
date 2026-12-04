# Vídeo Wan 2.2 de una imagen, cámara fija y boca cerrada (para pegar bocas después). Env: IMG, OUT
import os, gc, re, html, torch, ftfy
from PIL import Image
from transformers import UMT5EncoderModel, AutoTokenizer
from diffusers import WanImageToVideoPipeline, WanTransformer3DModel, AutoencoderKLWan
from diffusers.utils import export_to_video
M = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"
IMG, OUT = os.environ["IMG"], os.environ["OUT"]
P = ("Static locked-off camera, no zoom, no camera movement. The strawberry-headed woman sits still and looks at the camera, "
     "subtle breathing, slight head tilt, blinks, mouth closed the whole time. 3D animated film, smooth natural motion.")
NEG = ("camera movement, zoom, pan, talking, open mouth, teeth, static, frozen, blurry, distorted, deformed, extra limbs, "
       "extra eyes, flicker, morphing, melting, text, subtitles, watermark, low quality")
tok = AutoTokenizer.from_pretrained(M, subfolder="tokenizer")
te = UMT5EncoderModel.from_pretrained(M, subfolder="text_encoder", torch_dtype=torch.bfloat16, device_map="cuda")
@torch.no_grad()
def embed(t, L=512):
    t = re.sub(r"\s+", " ", html.unescape(ftfy.fix_text(t))).strip()
    x = tok([t], padding="max_length", max_length=L, truncation=True, add_special_tokens=True, return_attention_mask=True, return_tensors="pt")
    e = te(x.input_ids.cuda(), x.attention_mask.cuda()).last_hidden_state
    e[:, int(x.attention_mask.sum()):] = 0
    return e.to(torch.float16)
pe, ne = embed(P), embed(NEG)
del te; gc.collect(); torch.cuda.empty_cache(); print("textos listos", flush=True)
tr = WanTransformer3DModel.from_pretrained(M, subfolder="transformer", torch_dtype=torch.float16, low_cpu_mem_usage=True).to("cuda")
try: tr.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.float16)
except Exception as e: print("sin fp8", e)
vae = AutoencoderKLWan.from_pretrained(M, subfolder="vae", torch_dtype=torch.float32).to("cuda")
vae.enable_tiling()
vp = WanImageToVideoPipeline.from_pretrained(M, transformer=tr, vae=vae, text_encoder=None, tokenizer=None, torch_dtype=torch.float16).to("cuda")
vp.set_progress_bar_config(disable=True)
W, H = 448, 784
img = Image.open(IMG).convert("RGB").resize((W, H), Image.LANCZOS)
print("generando", flush=True)
v = vp(image=img, prompt_embeds=pe, negative_prompt_embeds=ne, height=H, width=W, num_frames=97, num_inference_steps=22,
       guidance_scale=5.0, generator=torch.Generator("cuda").manual_seed(303)).frames[0]
export_to_video(v, OUT, fps=24); print("hecho", OUT, flush=True)
