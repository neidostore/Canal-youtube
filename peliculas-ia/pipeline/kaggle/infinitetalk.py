# Neido Studio · Labios naturales con InfiniteTalk (MeiGen-AI, Apache-2.0) en Kaggle (GPU T4 gratis).
# Una imagen + una voz -> vídeo en el que el personaje habla con la cara entera (estilo frutinovela).
# Modelo Wan 2.1 I2V 14B cuantizado a int8 (con LoRA de pocos pasos ya fundida) para caber en una T4.
# Adaptaciones para la T4 (no soporta flash-attn 2 ni bf16): atención con SDPA de PyTorch y todo en float16.
#
# Entradas incrustadas al lanzar: __IMAGEN_B64__ (jpg), __VOZ_B64__ (wav), __PROMPT__.
# Salida: /kaggle/working/entrega/hablando.mp4 (+ registro.txt)
import base64, os, subprocess, sys, time, json
T0 = time.time()
OUT = "/kaggle/working/entrega"; os.makedirs(OUT, exist_ok=True)
W = "/tmp/it"; os.makedirs(W, exist_ok=True)
REG = open(f"{OUT}/registro.txt", "a")


def log(*a):
    m = f"[{(time.time() - T0) / 60:5.1f} min] " + " ".join(str(x) for x in a)
    print(m, flush=True); REG.write(m + "\n"); REG.flush()


def sh(c):
    log("$", c[:160])
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    REG.write(r.stdout[-3000:] + r.stderr[-3000:] + "\n"); REG.flush()
    if r.returncode:
        log("FALLO", r.returncode, r.stderr[-1500:]); raise SystemExit(1)
    return r.stdout


sh("nvidia-smi --query-gpu=name,memory.total --format=csv; free -g; df -h /tmp /kaggle/working")
log(sh("free -g; df -h /tmp"))

# --- código y dependencias
sh(f"git clone -q --depth 1 https://github.com/MeiGen-AI/InfiniteTalk.git {W}/code")
os.chdir(f"{W}/code")
# Kaggle trae Python 3.13 y InfiniteTalk pide 3.10 (torch 2.4.1): entorno aparte con uv
sh(f"{sys.executable} -m pip install -q uv")
sh(f"uv venv --python 3.10 {W}/venv")
py = f"{W}/venv/bin/python"
sh(f"uv pip install --python {py} -q pip")
sh(f"{py} -m pip install -q torch==2.4.1 torchvision==0.19.1 torchaudio==2.4.1 --index-url https://download.pytorch.org/whl/cu121")
sh(f"{py} -m pip install -q xformers==0.0.28 --index-url https://download.pytorch.org/whl/cu121")
FIJAS = {"diffusers": "diffusers==0.34.0", "transformers": "transformers==4.49.0", "xfuser": "xfuser==0.4.1",
         "accelerate": "accelerate==1.1.1", "tokenizers": "tokenizers==0.21.0"}   # versiones de la época de torch 2.4.1
reqs = []
for l in open("requirements.txt"):
    l = l.strip()
    if not l or l.startswith("gradio"):
        continue
    nombre = l.split(">")[0].split("=")[0].split("<")[0].strip()
    reqs.append(FIJAS.get(nombre, l))
open("req2.txt", "w").write("\n".join(reqs))
sh(f"{py} -m pip install -q -r req2.txt librosa soundfile 'misaki[en]' kokoro einops regex psutil ninja 'huggingface_hub<1.0'")

# --- parches para la T4
a = open("wan/modules/attention.py").read()
a = a.replace('''    half_dtypes = (torch.float16, torch.bfloat16)
    assert dtype in half_dtypes
    assert q.device.type == 'cuda' and q.size(-1) <= 256
''', '''    half_dtypes = (torch.float16, torch.bfloat16)
    if not (FLASH_ATTN_2_AVAILABLE or FLASH_ATTN_3_AVAILABLE):   # T4: SDPA de PyTorch
        od = q.dtype
        if k_lens is not None:
            m = int(k_lens.max()); k, v = k[:, :m], v[:, :m]
        if q_scale is not None:
            q = q * q_scale
        o = torch.nn.functional.scaled_dot_product_attention(
            q.transpose(1, 2).half(), k.transpose(1, 2).half(), v.transpose(1, 2).half(), scale=softmax_scale, is_causal=causal)
        return o.transpose(1, 2).contiguous().type(od)
    assert dtype in half_dtypes
    assert q.device.type == 'cuda' and q.size(-1) <= 256
''', 1)
open("wan/modules/attention.py", "w").write(a)
c = open("wan/configs/shared_config.py").read().replace("param_dtype = torch.bfloat16", "param_dtype = torch.float16")   # T5 sigue en bf16 (va en CPU y sus pesos fp8 son bf16)
open("wan/configs/shared_config.py", "w").write(c)
t = open("wan/modules/t5.py").read()
t = t.replace('f"t5_{quant}.safetensors"', '"t5_fp8.safetensors"').replace('f"t5_map_{quant}.json"', '"t5_map_fp8.json"')
open("wan/modules/t5.py", "w").write(t)
for f in ("wan/multitalk.py", "wan/modules/multitalk_model.py", "generate_infinitetalk.py"):   # bf16 fijo en el código
    s = open(f).read().replace("torch.bfloat16", "torch.float16"); open(f, "w").write(s)
m = open("wan/multitalk.py").read()   # el texto sale del T5 en bf16: pasarlo a fp16 al llevarlo a la GPU
# (además, con --t5_cpu el original deja una lista donde el modelo espera un tensor: se toma el [0])
m = m.replace("context = [t.to(self.device) for t in context]", "context = context[0].to(self.device, self.param_dtype)")
m = m.replace("context_null = [t.to(self.device) for t in context_null]", "context_null = context_null[0].to(self.device, self.param_dtype)")
if "__PERFIL__" == "1":   # modo diagnóstico: mide una sola pasada del modelo y para
    m = m.replace("""                    noise_pred_cond = self.model(
                    latent_model_input, t=timestep, **arg_c)[0] """, """                    import torch.profiler as _tp, time as _t
                    with _tp.profile(activities=[_tp.ProfilerActivity.CPU, _tp.ProfilerActivity.CUDA]) as _p:
                        _t0 = _t.time(); noise_pred_cond = self.model(latent_model_input, t=timestep, **arg_c)[0]; torch.cuda.synchronize()
                    print("PERFIL segundos", _t.time() - _t0, "tokens", latent_model_input[0].shape, flush=True)
                    print(_p.key_averages().table(sort_by="cuda_time_total", row_limit=25))
                    print(_p.key_averages().table(sort_by="cpu_time_total", row_limit=15)); raise SystemExit(0)""")
    assert "PERFIL segundos" in m
open("wan/multitalk.py", "w").write(m)
log("parches aplicados")
sh(f"{py} -c \"import wan, generate_infinitetalk\"")   # falla pronto si falta algo, antes de bajar 30 GB

# --- pesos (sin el modelo grande sin cuantizar: no hace falta)
os.environ["HF_HUB_ENABLE_HF_TRANSFER"] = "0"
baja = f"""{py} -c "from huggingface_hub import snapshot_download as d, hf_hub_download as f
d('Wan-AI/Wan2.1-I2V-14B-480P', local_dir='weights/Wan2.1-I2V-14B-480P', allow_patterns=['config.json','Wan2.1_VAE.pth','models_clip_open-clip-xlm-roberta-large-vit-huge-14.pth','google/*','xlm-roberta-large/*'])
d('TencentGameMate/chinese-wav2vec2-base', local_dir='weights/chinese-wav2vec2-base')
f('TencentGameMate/chinese-wav2vec2-base', 'model.safetensors', revision='refs/pr/1', local_dir='weights/chinese-wav2vec2-base')
d('MeiGen-AI/InfiniteTalk', local_dir='weights/InfiniteTalk', allow_patterns=['quant_models/infinitetalk_single_int8_lora.*','quant_models/t5_fp8.safetensors','quant_models/t5_map_fp8.json','quant_models/quant.json'])
" """
sh(baja)
log(sh("du -sh weights/*; free -g; df -h /tmp"))

# --- entradas
os.makedirs("entrada", exist_ok=True)
open("entrada/imagen.jpg", "wb").write(base64.b64decode("__IMAGEN_B64__"))
open("entrada/voz.wav", "wb").write(base64.b64decode("__VOZ_B64__"))
json.dump({"prompt": "__PROMPT__", "cond_video": "entrada/imagen.jpg", "cond_audio": {"person1": "entrada/voz.wav"}},
          open("entrada/entrada.json", "w"))

# --- generar
q = "weights/InfiniteTalk/quant_models/infinitetalk_single_int8_lora.safetensors"
cmd = (f"{py} generate_infinitetalk.py --ckpt_dir weights/Wan2.1-I2V-14B-480P --wav2vec_dir weights/chinese-wav2vec2-base "
       f"--infinitetalk_dir {q} --quant int8 --quant_dir {q} --input_json entrada/entrada.json --size infinitetalk-480 "
       f"--sample_steps 6 --sample_text_guide_scale 1.0 --sample_audio_guide_scale 2.0 --sample_shift 2 "
       f"--mode streaming --motion_frame 9 --num_persistent_param_in_dit 0 --t5_cpu --save_file {OUT}/hablando")
log("generando…")
r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
REG.write(r.stdout[-30000:] + "\n" + r.stderr[-12000:] + "\n"); REG.flush()
log("fin generación", r.returncode, "·", os.listdir(OUT))
