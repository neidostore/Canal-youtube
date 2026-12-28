"""DOHC PRO · generador de imágenes con la API de Gemini (Nano Banana).

Uso:
  python3 dohc-pro/pipeline/gemini_img.py modelos
  python3 dohc-pro/pipeline/gemini_img.py generar --proyecto marca --video banner \
      --nombre fondo_v1 --formato horizontal --prompt "..." [--modelo gemini-nano-banana-2.1] [--tam 2K]
  python3 dohc-pro/pipeline/gemini_img.py gasto

Clave: nunca en el código ni en los logs. Se toma de la variable de entorno GEMINI_API_KEY;
si no existe, se envía un valor de relleno y el proxy de la sesión pone la clave guardada como
"network secret" (cabecera x-goog-api-key para generativelanguage.googleapis.com).

Precios (documentación oficial, comprobada el 28/12/2026): NINGÚN modelo de imagen tiene nivel
gratuito en la API. Por eso hay límites de gasto en config.json y todo se registra en registro.jsonl.
"""
import argparse, base64, datetime, hashlib, json, os, sys, time, urllib.error, urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
CONFIG = os.path.join(AQUI, "gemini_config.json")
RECURSOS = os.path.join(RAIZ, "recursos", "ia")
REGISTRO = os.path.join(RECURSOS, "registro.jsonl")
API = "https://generativelanguage.googleapis.com/v1beta"

FORMATOS = {"horizontal": "16:9", "vertical": "9:16", "cuadrado": "1:1", "miniatura": "16:9", "banner": "16:9"}


def cfg():
    return json.load(open(CONFIG, encoding="utf-8"))


def cabeceras():
    clave = os.environ.get("GEMINI_API_KEY") or "proxy-injected"
    return {"x-goog-api-key": clave, "Content-Type": "application/json", "Api-Revision": cfg()["api_revision"]}


def peticion(url, cuerpo=None, intentos=6):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    espera = 10
    for i in range(intentos):
        try:
            r = urllib.request.Request(url, data=datos, headers=cabeceras(), method="POST" if datos else "GET")
            return json.load(urllib.request.urlopen(r, timeout=300))
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "ignore")[:500]
            if e.code in (429, 500, 502, 503, 504) and i < intentos - 1:
                log({"evento": "reintento", "codigo": e.code, "espera_s": espera})
                time.sleep(espera); espera = min(espera * 2, 300); continue
            raise RuntimeError(f"Gemini HTTP {e.code}: {txt}")
        except urllib.error.URLError as e:
            if i < intentos - 1:
                time.sleep(espera); espera = min(espera * 2, 300); continue
            raise


def log(d):
    os.makedirs(RECURSOS, exist_ok=True)
    d["cuando"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    with open(REGISTRO, "a", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")


def registros():
    if not os.path.exists(REGISTRO):
        return []
    return [json.loads(l) for l in open(REGISTRO, encoding="utf-8") if l.strip()]


def gasto():
    hoy = datetime.date.today().isoformat(); mes = hoy[:7]
    gen = [r for r in registros() if r.get("evento") == "generada"]
    return {
        "imagenes_hoy": sum(1 for r in gen if r["cuando"][:10] == hoy),
        "usd_hoy": round(sum(r.get("usd", 0) for r in gen if r["cuando"][:10] == hoy), 4),
        "usd_mes": round(sum(r.get("usd", 0) for r in gen if r["cuando"][:7] == mes), 4),
        "usd_total": round(sum(r.get("usd", 0) for r in gen), 4),
    }


def modelos():
    out, tok = [], ""
    while True:
        r = peticion(f"{API}/models?pageSize=200" + (f"&pageToken={tok}" if tok else ""))
        out += r.get("models", [])
        tok = r.get("nextPageToken")
        if not tok:
            break
    return [m["name"].split("/")[-1] for m in out if "image" in m["name"] or "banana" in m["name"]]


def generar(prompt, proyecto, video, nombre, formato="horizontal", modelo=None, tam=None, forzar=False):
    c = cfg()
    modelo = modelo or c["modelo_por_defecto"]
    tam = tam or c["tam_por_defecto"]
    if not c.get("activado"):
        sys.exit("Gemini está desactivado en gemini_config.json (\"activado\": false). El propietario debe autorizar el gasto.")
    precio = c["precios_usd"].get(modelo, {}).get(tam)
    if precio is None:
        sys.exit(f"Sin precio conocido para {modelo} {tam}: añádelo a gemini_config.json antes de usarlo.")
    huella = hashlib.sha256(json.dumps([modelo, prompt, formato, tam]).encode()).hexdigest()[:16]
    carpeta = os.path.join(RECURSOS, proyecto, video)
    os.makedirs(carpeta, exist_ok=True)
    # duplicados: mismo modelo + prompt + formato + tamaño => se reutiliza la imagen existente
    if not forzar:
        for r in registros():
            if r.get("evento") == "generada" and r.get("huella") == huella and os.path.exists(os.path.join(RAIZ, r["archivo"])):
                print("Ya existe (duplicado evitado):", r["archivo"]); return os.path.join(RAIZ, r["archivo"])
    g = gasto()
    if g["imagenes_hoy"] >= c["limite_imagenes_dia"] or g["usd_mes"] + precio > c["limite_usd_mes"]:
        sys.exit(f"Límite alcanzado {g}. No se genera nada.")
    cuerpo = {"model": modelo, "input": [{"type": "text", "text": prompt}],
              "response_format": {"type": "image", "mime_type": "image/png",
                                  "aspect_ratio": FORMATOS.get(formato, formato), "image_size": tam}}
    try:
        r = peticion(f"{API}/interactions", cuerpo)
    except Exception as e:
        log({"evento": "error", "modelo": modelo, "proyecto": proyecto, "video": video, "nombre": nombre, "error": str(e)[:300]})
        raise
    imgs = [p for s in r.get("steps", []) if s.get("type") == "model_output"
            for p in s.get("content", []) if p.get("type") == "image"]
    if not imgs:
        log({"evento": "error", "modelo": modelo, "nombre": nombre, "error": "respuesta sin imagen"})
        raise RuntimeError("Gemini no devolvió imagen (posible bloqueo de contenido).")
    ext = ".png" if "png" in imgs[-1].get("mime_type", "png") else ".jpg"
    ruta = os.path.join(carpeta, nombre + ext)
    open(ruta, "wb").write(base64.b64decode(imgs[-1]["data"]))
    with open(os.path.join(carpeta, nombre + ".prompt.txt"), "w", encoding="utf-8") as f:
        f.write(f"modelo: {modelo}\nformato: {formato}\ntam: {tam}\n\n{prompt}\n")
    log({"evento": "generada", "modelo": modelo, "tam": tam, "usd": precio, "huella": huella,
         "proyecto": proyecto, "video": video, "archivo": os.path.relpath(ruta, RAIZ)})
    print("OK", ruta, f"(~{precio} USD)")
    return ruta


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("accion", choices=["modelos", "generar", "gasto"])
    ap.add_argument("--prompt"); ap.add_argument("--proyecto", default="general"); ap.add_argument("--video", default="varios")
    ap.add_argument("--nombre"); ap.add_argument("--formato", default="horizontal"); ap.add_argument("--modelo"); ap.add_argument("--tam")
    ap.add_argument("--forzar", action="store_true")
    a = ap.parse_args()
    if a.accion == "modelos":
        print("\n".join(modelos()))
    elif a.accion == "gasto":
        print(json.dumps(gasto(), indent=1))
    else:
        if not (a.prompt and a.nombre):
            sys.exit("Faltan --prompt y --nombre")
        generar(a.prompt, a.proyecto, a.video, a.nombre, a.formato, a.modelo, a.tam, a.forzar)
