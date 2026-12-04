"""Maneja Google Colab (GPU T4 gratis) sin navegador, por el servidor MCP oficial de Colab.

El permiso es el de la cuenta del canal (neidostore), guardado en el bot: el token se pide a
/api/youtube-token (el proxy de la sesión pone la clave del bot). Nada de secretos en el repo.

Uso:
  python colab_api.py specs | runtimes | sub
  python colab_api.py crear [T4]            -> crea un entorno y escribe su id
  python colab_api.py ejecutar <runtime> <archivo.py|-c codigo> [sesion]
  python colab_api.py bajar <runtime> <ruta_remota> <destino_local>
  python colab_api.py borrar <runtime>
"""
import http.client, json, sys, time, uuid, urllib.error, urllib.request

MCP = "https://colaboratory.googleapis.com/mcp"
BOT = "https://neido-bot.neidostore.workers.dev/api/youtube-token"


def token():
    r = urllib.request.Request(BOT, headers={"Authorization": "Bearer proxy-injected", "User-Agent": "neido-productora/1.0"})
    return json.load(urllib.request.urlopen(r, timeout=60))["access_token"]


def herramienta(nombre, args=None, tok=None, espera=700):
    cuerpo = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": nombre, "arguments": args or {}}}).encode()
    r = urllib.request.Request(MCP, data=cuerpo, headers={"Authorization": f"Bearer {tok or token()}", "Content-Type": "application/json"})

    for intento in range(8):  # 429/503: esperar y repetir (Google limita la frecuencia)
        try:
            texto = urllib.request.urlopen(r, timeout=espera).read().decode()
            break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or intento == 7:
                raise
            time.sleep(min(60, 4 * 2 ** intento))
    # Llegan varios JSON seguidos (avisos de progreso y, al final, el resultado)
    dec, i, res = json.JSONDecoder(), 0, None
    while i < len(texto):
        obj, i = dec.raw_decode(texto, i)
        while i < len(texto) and texto[i].isspace():
            i += 1
        if "result" in obj or "error" in obj:
            res = obj
    if res is None:
        raise RuntimeError("Sin respuesta final del servidor de Colab")
    if "error" in res:
        raise RuntimeError(res["error"].get("message", str(res["error"])))
    res = res["result"]
    if res.get("isError"):
        raise RuntimeError(res["content"][0]["text"])
    return res.get("structuredContent") or json.loads(res["content"][0]["text"] or "{}")


def crear(acelerador="T4"):
    variante = "VARIANT_CPU" if acelerador == "NONE" else "VARIANT_GPU"
    spec = {"variant": variante, "accelerator": acelerador, "shape": "SHAPE_STANDARD"}
    rid = "neido-" + uuid.uuid4().hex[:10]
    args = {"requestId": str(uuid.uuid4()), "runtimeId": rid, "runtime": {"runtimeSpec": spec}}
    for _ in range(6):  # DEADLINE_EXCEEDED: repetir la misma llamada espera al mismo entorno
        try:
            return herramienta("create_runtime", args)
        except Exception as e:
            if not any(k in str(e) for k in ("DEADLINE", "timed out", "unavailable", "UNAVAILABLE")):
                raise
    raise RuntimeError("El entorno no terminó de crearse")


def ejecutar(runtime, codigo, sesion=None):
    eid = str(uuid.uuid4())
    args = {"executionId": eid, "code": codigo}
    if sesion:
        args["session"] = sesion
    else:
        args["runtime"] = runtime if runtime.startswith("runtimes/") else f"runtimes/{runtime}"
    for _ in range(200):  # cada llamada se corta a los 600 s; repetirla con el mismo id se reengancha
        try:
            return herramienta("execute_code", args)
        except Exception as e:
            corte = (isinstance(e, (OSError, TimeoutError)) and not isinstance(e, urllib.error.HTTPError)) or type(e).__name__ == "IncompleteRead"
            if (corte or "DEADLINE" in str(e) or "timed out" in str(e) or "UNAVAILABLE" in str(e)) and "session" in args:
                continue
            if "currently unavailable" in str(e) and _ < 6:      # fallo pasajero del servicio: reintentar
                time.sleep(10 * (_ + 1)); continue
            raise
    raise RuntimeError("La ejecución no terminó")


def bajar(runtime, remota, destino, sesion=None, trozo=1_500_000):
    """Trae un archivo del entorno en trozos base64 por execute_code (el dominio *.colab.dev
    no está permitido en la red de esta sesión). Los bytes no pasan por la conversación."""
    import base64
    tam = int(ejecutar(runtime, f"import os; print(os.path.getsize({remota!r}))", sesion)["stdout"].strip())
    with open(destino, "wb") as o:
        for ini in range(0, tam, trozo):
            cod = f"import base64; f=open({remota!r},'rb'); f.seek({ini}); print(base64.b64encode(f.read({trozo})).decode())"
            r = ejecutar(runtime, cod, sesion)
            if r.get("outputTruncated"):
                raise RuntimeError("Salida truncada: baja el tamaño del trozo")
            o.write(base64.b64decode(r["stdout"].strip()))
    return tam


def bajar_http(runtime, remota, destino):
    info = herramienta("get_runtime", {"name": f"runtimes/{runtime}"})["connectionInfo"]
    r = urllib.request.Request(f"{info['url'].rstrip('/')}/files/{remota.lstrip('/')}", headers={"X-Colab-Runtime-Proxy-Token": info["token"]})
    with urllib.request.urlopen(r, timeout=600) as f, open(destino, "wb") as o:
        while b := f.read(1 << 20):
            o.write(b)


if __name__ == "__main__":
    c, a = sys.argv[1], sys.argv[2:]
    if c == "sub": print(herramienta("get_subscription"))
    elif c == "specs": print(json.dumps(herramienta("list_runtime_specs"), indent=1))
    elif c == "runtimes": print(json.dumps(herramienta("list_runtimes"), indent=1))
    elif c == "crear": print(json.dumps(crear(*(a or ["T4"])), indent=1))
    elif c == "ejecutar":
        cod = a[2] if a[1] == "-c" else open(a[1]).read()
        print(json.dumps(ejecutar(a[0], cod, a[3] if len(a) > 3 else None), indent=1, ensure_ascii=False))
    elif c == "bajar": bajar(*a)
    elif c == "borrar": print(herramienta("delete_runtime", {"name": f"runtimes/{a[0]}"}))


# ---- trabajos largos: se lanzan en segundo plano dentro del entorno y se consultan después
def lanzar(runtime, nombre, codigo, sesion=None):
    cod = (f"import os, subprocess; os.makedirs('/content/tareas', exist_ok=True)\n"
           f"open('/content/tareas/{nombre}.py','w').write({codigo!r})\n"
           f"for f in ('/content/tareas/{nombre}.fin',):\n    os.path.exists(f) and os.remove(f)\n"
           f"subprocess.Popen('cd /content && (python /content/tareas/{nombre}.py > /content/tareas/{nombre}.log 2>&1; "
           f"echo $? > /content/tareas/{nombre}.fin) &', shell=True); print('lanzado')")
    return ejecutar(runtime, cod, sesion)


def estado(runtime, nombre, sesion=None, cola=1500):
    """Devuelve (terminado, codigo_salida, final_del_log)."""
    cod = (f"import os; l='/content/tareas/{nombre}.log'; f='/content/tareas/{nombre}.fin'\n"
           f"print(open(f).read().strip() if os.path.exists(f) else 'NO')\n"
           f"print(open(l).read()[-{cola}:] if os.path.exists(l) else '')")
    out = ejecutar(runtime, cod, sesion).get("stdout", "")
    primera, _, resto = out.partition("\n")
    return primera != "NO", (None if primera == "NO" else primera), resto


def subir(runtime, local, remota, sesion=None, trozo=400_000):
    """Sube un archivo local al entorno en trozos base64 dentro del código (sin servicios externos)."""
    import base64
    datos = open(local, "rb").read()
    for i in range(0, len(datos), trozo):
        b = base64.b64encode(datos[i:i + trozo]).decode()
        modo = "wb" if i == 0 else "ab"
        ejecutar(runtime, f"import base64, os; os.makedirs(os.path.dirname({remota!r}) or '.', exist_ok=True)\n"
                          f"open({remota!r}, {modo!r}).write(base64.b64decode({b!r}))", sesion)
    return len(datos)
