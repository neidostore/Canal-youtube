import sys, time
sys.path.insert(0, "/home/user/Canal-youtube/peliculas-ia/pipeline/colab")
import colab_api as c
rt, ses, nombre = sys.argv[1:4]
visto = ""
while True:
    try: fin, cod, log = c.estado(rt, nombre, ses, 600)
    except Exception as e: print("AVISO:", str(e)[:150], flush=True); time.sleep(60); continue
    ult = log.strip().splitlines()[-1:] 
    if ult and ult[0] != visto: visto = ult[0]; print(visto[:250], flush=True)
    if fin: print("FIN codigo", cod, flush=True); break
    time.sleep(45)
