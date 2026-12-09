# Neido Studio · Labios con MuseTalk 1.5 (TMElyralab, licencia MIT) en Kaggle (GPU T4 gratis).
# Mucho más rápido que InfiniteTalk: solo regenera la zona de la boca sobre la imagen fija.
# Entrada: un dataset de Kaggle con tNN.jpg + tNN.wav + tareas.yaml (lo prepara pipeline/labios/musetalk_preparar.py).
# Salida: /kaggle/working/entrega/tNN.mp4 (+ registro.txt)
import glob, os, subprocess, sys, time
T0 = time.time()
OUT = "/kaggle/working/entrega"; os.makedirs(OUT, exist_ok=True)
W = "/tmp/mt"; os.makedirs(W, exist_ok=True)
REG = open(f"{OUT}/registro.txt", "a")


def log(*a):
    m = f"[{(time.time() - T0) / 60:5.1f} min] " + " ".join(str(x) for x in a)
    print(m, flush=True); REG.write(m + "\n"); REG.flush()


def sh(c, puede_fallar=False):
    log("$", c[:200])
    r = subprocess.run(c, shell=True, capture_output=True, text=True)
    REG.write(r.stdout[-3000:] + r.stderr[-3000:] + "\n"); REG.flush()
    if r.returncode and not puede_fallar:
        log("FALLO", r.returncode, r.stderr[-2000:]); raise SystemExit(1)
    return r.stdout


ent = os.path.dirname(glob.glob("/kaggle/input/**/tareas.yaml", recursive=True)[0])
log("entrada", ent, len(glob.glob(f"{ent}/*.wav")), "voces")
sh("nvidia-smi --query-gpu=name,memory.total --format=csv")

# --- código y entorno (Python 3.10 aparte, como pide MuseTalk)
sh(f"git clone -q --depth 1 https://github.com/TMElyralab/MuseTalk.git {W}/code")
os.chdir(f"{W}/code")
sh(f"{sys.executable} -m pip install -q uv")
sh(f"uv venv --python 3.10 {W}/venv")
py = f"{W}/venv/bin/python"
sh(f"uv pip install --python {py} -q pip setuptools==69.5.1 wheel")
sh(f"{py} -m pip install -q torch==2.0.1 torchvision==0.15.2 torchaudio==2.0.2 --index-url https://download.pytorch.org/whl/cu118")
reqs = [l.strip() for l in open("requirements.txt") if l.strip() and not l.startswith(("tensorflow", "tensorboard", "gradio"))]
open("req2.txt", "w").write("\n".join(reqs))
sh(f"{py} -m pip install -q -r req2.txt")
sh(f"{py} -m pip install -q mmengine==0.10.4")
sh(f"{py} -m pip install -q mmcv==2.0.1 -f https://download.openmmlab.com/mmcv/dist/cu118/torch2.0/index.html")
sh(f"{py} -m pip install -q --no-build-isolation chumpy==0.70", puede_fallar=True)
sh(f"{py} -m pip install -q mmdet==3.1.0 mmpose==1.1.0")
sh(f"{py} -m pip install -q numpy==1.23.5")   # por si algo lo subió
log("dependencias listas")

# --- pesos
sh(f"""{py} -c "from huggingface_hub import hf_hub_download as f
f('TMElyralab/MuseTalk','musetalkV15/musetalk.json',local_dir='models'); f('TMElyralab/MuseTalk','musetalkV15/unet.pth',local_dir='models')
f('stabilityai/sd-vae-ft-mse','config.json',local_dir='models/sd-vae'); f('stabilityai/sd-vae-ft-mse','diffusion_pytorch_model.bin',local_dir='models/sd-vae')
for x in ('config.json','pytorch_model.bin','preprocessor_config.json'): f('openai/whisper-tiny',x,local_dir='models/whisper')
f('yzd-v/DWPose','dw-ll_ucoco_384.pth',local_dir='models/dwpose')
" """)
os.makedirs("models/face-parse-bisent", exist_ok=True)
sh(f"{py} -m pip install -q gdown && {W}/venv/bin/gdown 154JgKpzCPW82qINcVieuPH3fZ2e0P812 -O models/face-parse-bisent/79999_iter.pth")
sh("curl -sL https://download.pytorch.org/models/resnet18-5c106cde.pth -o models/face-parse-bisent/resnet18-5c106cde.pth")
log(sh("du -sh models/*"))

# con imagen fija (no vídeo) el original intenta borrar una carpeta que no existe y da error tras guardar
i = open("scripts/inference.py").read().replace("            shutil.rmtree(save_dir_full)", "            pass")
open("scripts/inference.py", "w").write(i)

# --- tareas
open("tareas.yaml", "w").write(open(f"{ent}/tareas.yaml").read().replace("ENTRADA", ent))
log("generando…")
r = subprocess.run(f"{py} -m scripts.inference --inference_config tareas.yaml --result_dir {W}/res --unet_model_path models/musetalkV15/unet.pth "
                   f"--unet_config models/musetalkV15/musetalk.json --version v15 --use_float16 --batch_size 16 --ffmpeg_path /usr/bin",
                   shell=True, capture_output=True, text=True)
REG.write(r.stdout[-30000:] + "\n" + r.stderr[-15000:] + "\n"); REG.flush()
import shutil
for f in glob.glob(f"{W}/res/v15/t*.mp4"):
    shutil.copy(f, f"{OUT}/{os.path.basename(f)}")
log("fin", r.returncode, "·", sorted(os.listdir(OUT)))
