import os, subprocess, sys
LS = "/content/LatentSync"
def sh(c): print("$", c[:120], flush=True); subprocess.run(c, shell=True, check=True)
if not os.path.exists(LS): sh(f"git clone -q https://github.com/bytedance/LatentSync.git {LS}")
sh(f"{sys.executable} -m pip install -q uv")
sh(f"cd {LS} && uv venv -q -p 3.10 /content/lsenv && uv pip install -q -p /content/lsenv/bin/python --index-strategy unsafe-best-match -r requirements.txt")
sh(f"cd {LS} && /content/lsenv/bin/python -c \"from huggingface_hub import hf_hub_download as d; [d('ByteDance/LatentSync-1.5', f, local_dir='checkpoints') for f in ('latentsync_unet.pt', 'whisper/tiny.pt')]\"")
print("instalado", flush=True)
