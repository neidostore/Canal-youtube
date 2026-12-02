# Neido Studio · Episodio de frutas en Colab (GPU T4 gratis): imágenes (SDXL) + movimiento (Wan 2.2 TI2V-5B).
# Pensado para lanzarlo desde el móvil: todo se guarda en Google Drive según se va haciendo,
# así no se pierde nada si el teléfono se bloquea. Formato vertical 9:16 para Shorts.
import gc, json, os, shutil, subprocess, sys, time, traceback, urllib.request
os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"; os.environ["TQDM_DISABLE"] = "1"
T0 = time.time(); LIMITE = 3.2 * 3600
PROD = "__PROD__"
RAW = f"https://raw.githubusercontent.com/neidostore/Canal-youtube/ccr-00644e8b-14b4ji/peliculas-ia/producciones/{PROD}/"
log = lambda *a: print(f"[{(time.time()-T0)/60:5.1f} min]", *a, flush=True)
def sh(c): subprocess.run(c + " > /content/log_comandos.txt 2>&1", shell=True, check=True)

# --- dónde guardar: Google Drive (si se da permiso) y siempre /content/entrega
OUT = "/content/entrega"; os.makedirs(OUT, exist_ok=True); DRIVE = None
try:
    from google.colab import drive
    drive.mount("/content/drive")
    DRIVE = f"/content/drive/MyDrive/neido/{PROD}"; os.makedirs(DRIVE, exist_ok=True)
    log("guardando también en Google Drive:", DRIVE.replace("/content/drive/MyDrive/", "Mi unidad/"))
except Exception:
    log("sin Google Drive: solo se descargará al final")
def guardar(f):
    if DRIVE:
        try: shutil.copy(f, DRIVE)
        except Exception: traceback.print_exc()

PLANOS = json.loads(urllib.request.urlopen(RAW + "planos.json").read())
def texto(p):
    for nom, c in PLANOS["personajes"].items():
        p = p.replace("{" + nom + "}", c.get("descripcion", nom))
    return p

sh(f"{sys.executable} -m pip install -q -U 'diffusers>=0.35' 'transformers>=4.51' accelerate ftfy 'imageio[ffmpeg]'")
import torch
from PIL import Image

# ---------------- 1) imágenes ----------------
IW, IH = 768, 1344
try:
    from diffusers import StableDiffusionXLPipeline
    log("cargando SDXL")
    pipe = StableDiffusionXLPipeline.from_pretrained("stabilityai/stable-diffusion-xl-base-1.0", torch_dtype=torch.float16,
                                                     variant="fp16", use_safetensors=True).to("cuda")
    pipe.set_progress_bar_config(disable=True)
    for pl in PLANOS["planos"]:
        n = pl["n"]
        if os.path.exists(f"{OUT}/plano_{n:02d}.png"): continue
        img = pipe(prompt=f"{texto(pl['prompt'])}. {PLANOS['estilo']}", negative_prompt=PLANOS["negativo"],
                   width=IW, height=IH, num_inference_steps=32, guidance_scale=6.5,
                   generator=torch.Generator("cuda").manual_seed(1000 + n)).images[0]
        img.save(f"{OUT}/plano_{n:02d}.png"); guardar(f"{OUT}/plano_{n:02d}.png"); log("imagen", n)
    del pipe; gc.collect(); torch.cuda.empty_cache()
except Exception:
    traceback.print_exc(); open(f"{OUT}/error_imagenes.txt", "w").write(traceback.format_exc())

# ---------------- 2) movimiento ----------------
import html, re, ftfy
from transformers import UMT5EncoderModel, AutoTokenizer
from diffusers import WanImageToVideoPipeline, WanTransformer3DModel, AutoencoderKLWan
from diffusers.utils import export_to_video
M = "Wan-AI/Wan2.2-TI2V-5B-Diffusers"; FPS = 24
RESOLUCIONES = [(448, 800), (384, 672)]      # vertical; si falta memoria, se baja
NEG = ("static, frozen, blurry, distorted, deformed, extra limbs, extra eyes, flicker, morphing, melting, "
       "text, subtitles, watermark, logo, low quality, realistic photo")
metricas = {}
try:
    trabajos = [(pl, f"{pl.get('movimiento_video', 'subtle natural movement')}. {texto(pl['prompt'])}. "
                     "3D animated film, cute cartoon fruit characters, smooth natural motion.")
                for pl in PLANOS["planos"] if os.path.exists(f"{OUT}/plano_{pl['n']:02d}.png")]
    limpiar = lambda t: re.sub(r"\s+", " ", html.unescape(html.unescape(ftfy.fix_text(t)))).strip()
    log("calculando textos con T5")
    tok = AutoTokenizer.from_pretrained(M, subfolder="tokenizer")
    te = UMT5EncoderModel.from_pretrained(M, subfolder="text_encoder", torch_dtype=torch.bfloat16, device_map="cuda")
    @torch.no_grad()
    def embed(t, L=512):
        x = tok([limpiar(t)], padding="max_length", max_length=L, truncation=True, add_special_tokens=True,
                return_attention_mask=True, return_tensors="pt")
        e = te(x.input_ids.cuda(), x.attention_mask.cuda()).last_hidden_state
        e[:, int(x.attention_mask.sum()):] = 0
        return e.to(torch.float16).cpu()
    neg = embed(NEG); embs = {pl["n"]: embed(p) for pl, p in trabajos}
    del te; gc.collect(); torch.cuda.empty_cache()
    log("cargando Wan 2.2")
    try:
        tr = WanTransformer3DModel.from_pretrained(M, subfolder="transformer", torch_dtype=torch.float16, device_map="cuda")
    except Exception:
        tr = WanTransformer3DModel.from_pretrained(M, subfolder="transformer", torch_dtype=torch.float16, low_cpu_mem_usage=True).to("cuda")
    try:
        tr.enable_layerwise_casting(storage_dtype=torch.float8_e4m3fn, compute_dtype=torch.float16)
    except Exception:
        traceback.print_exc()
    vae = AutoencoderKLWan.from_pretrained(M, subfolder="vae", torch_dtype=torch.float32).to("cuda")
    try: vae.enable_tiling()
    except Exception: pass
    vp = WanImageToVideoPipeline.from_pretrained(M, transformer=tr, vae=vae, text_encoder=None, tokenizer=None,
                                                 torch_dtype=torch.float16).to("cuda")
    vp.set_progress_bar_config(disable=True)
    for pl, p in trabajos:
        n = pl["n"]
        if time.time() - T0 > LIMITE:
            log("sin tiempo: me salto el plano", n); continue
        try:
            frames = int(min(float(pl["duracion"]), 4) * FPS) // 4 * 4 + 1
            ti = time.time(); v = None
            for W, H in RESOLUCIONES:
                img = Image.open(f"{OUT}/plano_{n:02d}.png").convert("RGB").resize((W, H), Image.LANCZOS)
                try:
                    v = vp(image=img, prompt_embeds=embs[n].cuda(), negative_prompt_embeds=neg.cuda(), height=H, width=W,
                           num_frames=frames, num_inference_steps=22, guidance_scale=5.0,
                           generator=torch.Generator("cuda").manual_seed(404 + n)).frames[0]
                    break
                except torch.OutOfMemoryError:
                    log(f"plano {n}: sin memoria a {W}x{H}"); gc.collect(); torch.cuda.empty_cache()
            if v is None: raise RuntimeError("sin memoria")
            export_to_video(v, f"{OUT}/plano_{n:02d}.mp4", fps=FPS); guardar(f"{OUT}/plano_{n:02d}.mp4")
            metricas[n] = {"segundos": round(time.time() - ti), "fotogramas": frames, "tam": f"{W}x{H}"}
            log(f"vídeo {n} listo", metricas[n])
        except Exception:
            traceback.print_exc(); metricas[n] = {"error": traceback.format_exc()[-800:]}
            gc.collect(); torch.cuda.empty_cache()
except Exception:
    traceback.print_exc(); open(f"{OUT}/error_video.txt", "w").write(traceback.format_exc())
json.dump(metricas, open(f"{OUT}/metricas.json", "w"), indent=1); guardar(f"{OUT}/metricas.json")
shutil.make_archive(f"/content/neido-{PROD}", "zip", OUT); guardar(f"/content/neido-{PROD}.zip")
log("FIN. El zip está en Google Drive → Mi unidad/neido/" + PROD)
