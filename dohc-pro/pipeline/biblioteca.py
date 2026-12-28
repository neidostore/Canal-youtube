#!/usr/bin/env python3
"""DOHC PRO · biblioteca de vídeo REAL con licencia registrada.

Regla: ningún clip entra sin fuente, autor y licencia apuntados. Si la licencia no está clara, no entra.
La búsqueda pasa por el bot (la clave de Pixabay es un secreto en Cloudflare; aquí no hay ninguna clave).

Uso:
  python3 biblioteca.py buscar pixabay "sports car" [n]     # lista candidatos (no descarga)
  python3 biblioteca.py buscar commons "Ferrari" [n]
  python3 biblioteca.py traer pixabay <id> [etiquetas...]   # descarga y registra un clip
  python3 biblioteca.py traer commons "File:Nombre.webm" [etiquetas...]
  python3 biblioteca.py revisar <archivo> aprobado|rechazado <motivo>   # revisión visual obligatoria
  python3 biblioteca.py lista                               # registro completo

Registro: biblioteca/registro.jsonl (en git). Vídeos: biblioteca/clips/ (fuera de git; se vuelven a bajar con 'url_archivo').
"""
import hashlib, json, re, subprocess, sys, time, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1] / "biblioteca"
CLIPS, REG = RAIZ / "clips", RAIZ / "registro.jsonl"
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "peliculas-ia" / "bot"))
import cliente  # noqa: E402

LICENCIAS_OK = {"Pixabay Content License", "CC0", "Public domain", "CC BY 4.0", "CC BY 3.0", "CC BY 2.0",
                "CC BY-SA 4.0", "CC BY-SA 3.0", "CC BY-SA 2.0"}


NO_REAL = re.compile(r"\b(ai|ai generated|ai-generated|generated|cgi|3d|render|animation|animated|cartoon|futuristic|concept|illustration|toy|model car|miniature)\b", re.I)


def es_real(c):
    """Fuera lo generado por IA, CGI, 3D, animación o maquetas: el canal es de VÍDEO REAL."""
    return not NO_REAL.search(c.get("descripcion", ""))


AUDIO = (".opus", ".ogg", ".oga", ".wav", ".mp3", ".flac")


def _api(fuente, q, n=50, pagina=1, ident=None, audio=False):
    ruta = f"buscar-clips?fuente={fuente}&q={urllib.parse.quote(q)}&n={n}&pagina={pagina}" + (f"&id={ident}" if ident else "")
    if audio or q.lower().endswith(AUDIO): ruta += "&tipo=audio"
    for intento in range(4):
        try:
            d = json.loads(cliente.peticion(ruta, crudo=True))
            if "too-busy" in str(d.get("error", "")):  # el buscador de Commons a veces está saturado
                time.sleep(10 * (intento + 1)); continue
            return d
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(15 * (intento + 1))
    raise SystemExit("La fuente sigue diciendo 'demasiadas peticiones'; prueba más tarde.")


def _limpia(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


def candidatos(fuente, q, n=50, ident=None, audio=False):
    d, out = _api(fuente, q, n, ident=ident, audio=audio), []
    if fuente == "pixabay":
        for h in d.get("hits", []):
            vs = [x for x in h["videos"].values() if x.get("size", 0) > 0]
            hd = [x for x in vs if max(x["width"], x["height"]) >= 1920]  # 1080p basta y pesa mucho menos que 4K
            v = min(hd, key=lambda x: x["width"]) if hd else max(vs, key=lambda x: x["width"])
            out.append({"fuente": "pixabay", "id": str(h["id"]), "duracion": h["duration"], "ancho": v["width"], "alto": v["height"],
                        "autor": h["user"], "pagina": h["pageURL"], "url_archivo": v["url"], "licencia": "Pixabay Content License",
                        "url_licencia": "https://pixabay.com/service/license-summary/", "descripcion": h["tags"]})
    else:
        for p in d.get("query", {}).get("pages", {}).values():
            ii = (p.get("imageinfo") or [{}])[0]; m = ii.get("extmetadata", {})
            lic = _limpia(m.get("LicenseShortName", {}).get("value"))
            out.append({"fuente": "commons", "id": p["title"], "duracion": round(float(ii.get("duration", 0) or 0)),
                        "ancho": ii.get("width"), "alto": ii.get("height"), "autor": _limpia(m.get("Artist", {}).get("value")),
                        "pagina": ii.get("descriptionurl"), "url_archivo": ii.get("url"), "licencia": lic,
                        "url_licencia": m.get("LicenseUrl", {}).get("value", ""),
                        "descripcion": _limpia(m.get("ImageDescription", {}).get("value"))[:200]})
    return [c for c in out if es_real(c)]


def registro():
    return [json.loads(l) for l in REG.read_text().splitlines() if l.strip()] if REG.exists() else []


def traer(fuente, ident, etiquetas):
    ya = {(r["fuente"], r["id"]) for r in registro()}
    if (fuente, ident) in ya:  # incluye los rechazados: no se vuelven a bajar
        return print("ya está en la biblioteca")
    if fuente == "commons":  # el buscador de Commons falla con paréntesis: buscamos por las palabras del título
        palabras = re.sub(r"\(.*?\)|^File:|\.\w+$", " ", ident); palabras = re.sub(r"[^\w ]", " ", palabras)
        lista = candidatos(fuente, " ".join(palabras.split()), 50, audio=ident.lower().endswith(AUDIO))
    else:
        lista = candidatos(fuente, "", 3, ident=ident)
    c = next((x for x in lista if x["id"] == ident), None)
    if not c: raise SystemExit("No encontrado o no es vídeo real")
    if c["licencia"] not in LICENCIAS_OK:
        raise SystemExit(f"Licencia no admitida: {c['licencia']!r}. No entra.")
    CLIPS.mkdir(parents=True, exist_ok=True)
    ext = Path(urllib.parse.urlparse(c["url_archivo"]).path).suffix or ".mp4"
    nombre = f"{fuente}-{hashlib.md5(ident.encode()).hexdigest()[:10]}{ext}"
    req = urllib.request.Request(c["url_archivo"], headers={"User-Agent": "DOHCPRO-clips/1.0"})
    with urllib.request.urlopen(req, timeout=300) as r: (CLIPS / nombre).write_bytes(r.read())
    c.update({"archivo": nombre, "etiquetas": etiquetas, "fecha_alta": date.today().isoformat(),
              "atribucion": _atribucion(c), "estado": "pendiente",  # pendiente → aprobado | rechazado (revisión visual)
              "revision": "", "monetizable": True})
    with REG.open("a") as f: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    if ext in AUDIO:
        return print("OK (audio)", nombre, c["licencia"], c["autor"])
    hoja = RAIZ / "hojas" / (Path(nombre).stem + ".jpg"); hoja.parent.mkdir(exist_ok=True)
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(CLIPS / nombre), "-vf",
                    f"fps={6 / max(c['duracion'], 1):.3f},scale=480:-1,tile=3x2", "-frames:v", "1", str(hoja)])
    print("OK", nombre, c["ancho"], "x", c["alto"], c["licencia"], "· hoja para revisar:", hoja)


def revisar(archivo, estado, motivo):
    """Revisión visual obligatoria: ¿es vídeo REAL (no IA/CGI)? ¿logos, matrículas o caras problemáticos?"""
    assert estado in ("aprobado", "rechazado")
    rs = registro()
    for r in rs:
        if r["archivo"] == archivo:
            r["estado"], r["revision"] = estado, motivo
            if estado == "rechazado": (CLIPS / archivo).unlink(missing_ok=True)
    REG.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rs))


def aprobados(*etiquetas):
    return [r for r in registro() if r["estado"] == "aprobado" and all(e in r["etiquetas"] for e in etiquetas)]


def _atribucion(c):
    if c["fuente"] == "pixabay":
        return f"Vídeo: {c['autor']} (Pixabay) · {c['pagina']}"
    return f"Vídeo: {c['autor']} · {c['pagina']} · {c['licencia']} {c['url_licencia']}".strip()


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] in (["buscar"], ["buscar-audio"]):
        for c in candidatos(a[1], a[2], int(a[3]) if len(a) > 3 else 30, audio=a[0] == "buscar-audio"):
            print(f"{c['id'][:48]:48} {c['duracion']:>3}s {c['ancho']}x{c['alto']}  {c['licencia'][:22]:22} {c['autor'][:20]:20} {c['descripcion'][:60]}")
    elif a[:1] == ["traer"]:
        traer(a[1], a[2], a[3:])
    elif a[:1] == ["revisar"]:
        revisar(a[1], a[2], " ".join(a[3:]))
    elif a[:1] == ["lista"]:
        for r in registro(): print(f"{r['estado']:9} {r['archivo']:28} {r['ancho']}x{r['alto']} {r['licencia'][:20]:20} {r['autor'][:18]:18} {r['etiquetas']} {r['revision']}")
    else:
        print(__doc__)
