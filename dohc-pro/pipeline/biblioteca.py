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
  python3 biblioteca.py fotos "Lamborghini Aventador" etiquetas...   # fotos reales del MODELO exacto (categoría de Commons)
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
                        "pagina": ii.get("descriptionurl"), "url_archivo": ii.get("thumburl") or ii.get("url"), "licencia": lic,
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
    elif a[:1] == ["fotos"]:
        pass  # se atiende al final del archivo
    else:
        print(__doc__)


# ---------------- fotos reales por MODELO (categorías de Wikimedia Commons) ----------------
def fotos_categoria(categoria, n=100):
    """Usa la miniatura estándar de 1920 px (lo que recomienda Wikimedia), no el original."""
    d = _api_cat(categoria, n)
    out = []
    for p in d.get("query", {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]; m = ii.get("extmetadata", {})
        if not ii.get("mime", "").startswith("image/") or ii.get("width", 0) < 1400: continue
        out.append({"fuente": "commons", "id": p["title"], "duracion": 0, "ancho": ii["width"], "alto": ii["height"],
                    "autor": _limpia(m.get("Artist", {}).get("value")), "pagina": ii.get("descriptionurl"),
                    "url_archivo": ii.get("thumburl") or ii.get("url"), "licencia": _limpia(m.get("LicenseShortName", {}).get("value")),
                    "url_licencia": m.get("LicenseUrl", {}).get("value", ""), "descripcion": f"[{categoria}] " +
                    _limpia(m.get("ImageDescription", {}).get("value"))[:160], "categoria": categoria})
    return [c for c in out if c["licencia"] in LICENCIAS_OK or c["licencia"].lower() in ("public domain", "pd")]


def _api_cat(categoria, n):
    for intento in range(4):
        try:
            return json.loads(cliente.peticion(f"buscar-clips?fuente=commons&categoria={urllib.parse.quote(categoria)}&n={n}", crudo=True))
        except urllib.error.HTTPError as e:
            if e.code != 429: raise
            time.sleep(15 * (intento + 1))
    raise SystemExit("Commons dice 'demasiadas peticiones'")


def traer_fotos(categoria, etiquetas, maximo=12):
    """Baja hasta `maximo` fotos (1920 px) de la categoría del modelo, las registra como pendientes y hace una hoja para revisarlas."""
    ya = {(r["fuente"], r["id"]) for r in registro()}
    cands = [c for c in fotos_categoria(categoria) if (c["fuente"], c["id"]) not in ya]
    cands.sort(key=lambda c: -c["ancho"] * c["alto"])
    CLIPS.mkdir(parents=True, exist_ok=True); nuevos = []
    for c in cands[:maximo]:
        nombre = f"foto-{hashlib.md5(c['id'].encode()).hexdigest()[:10]}.jpg"
        try:
            req = urllib.request.Request(c["url_archivo"], headers={"User-Agent": "DOHCPRO-clips/1.0 (low volume)"})
            for espera in (0, 30, 90, 240):  # respeta los límites de Wikimedia: si dice 429, espera y vuelve a probar
                time.sleep(espera)
                try:
                    with urllib.request.urlopen(req, timeout=180) as r: crudo = r.read()
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 429 or espera == 240: raise
            from PIL import Image, ImageOps
            import io
            im = ImageOps.exif_transpose(Image.open(io.BytesIO(crudo))).convert("RGB"); im.thumbnail((2400, 2400))
            im.save(CLIPS / nombre, quality=92)
        except Exception as e:
            print("fallo", c["id"][:60], e); continue
        c.update({"archivo": nombre, "etiquetas": etiquetas, "fecha_alta": date.today().isoformat(), "atribucion": _atribucion(c),
                  "estado": "pendiente", "revision": "", "monetizable": True})
        with REG.open("a") as f: f.write(json.dumps(c, ensure_ascii=False) + "\n")
        nuevos.append(nombre); time.sleep(6)  # despacio, para no saturar Wikimedia
    if nuevos:  # hoja numerada para la revisión visual
        hoja = RAIZ / "hojas" / f"fotos-{re.sub(r'[^a-z0-9]+', '-', categoria.lower())}.jpg"; hoja.parent.mkdir(exist_ok=True)
        from PIL import Image, ImageDraw
        ims = [Image.open(CLIPS / x).convert("RGB") for x in nuevos]; cw, ch, cols = 480, 300, 4
        lam = Image.new("RGB", (cw * cols, ch * ((len(ims) + cols - 1) // cols)), (20, 20, 20)); dr = ImageDraw.Draw(lam)
        for i, (im, nm) in enumerate(zip(ims, nuevos)):
            im.thumbnail((cw, ch)); x, y = (i % cols) * cw, (i // cols) * ch; lam.paste(im, (x, y))
            dr.rectangle((x, y, x + 150, y + 22), fill=(0, 0, 0)); dr.text((x + 4, y + 4), nm[5:15], fill=(255, 255, 0))
        lam.save(hoja, quality=85); print("hoja:", hoja)
    return nuevos


if __name__ == "__main__" and sys.argv[1:2] == ["fotos"]:
    traer_fotos(sys.argv[2], sys.argv[3:], 12)


def traer_archivo_commons(titulo, autor, licencia, etiquetas, descripcion=""):
    """Baja un archivo de Commons por su nombre exacto (la ruta se calcula con md5, sin usar el buscador) y lo registra."""
    nombre_f = titulo.removeprefix("File:").replace(" ", "_")
    h = hashlib.md5(nombre_f.encode()).hexdigest()
    url = f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{urllib.parse.quote(nombre_f)}"
    ext = Path(nombre_f).suffix.lower()
    nombre = f"commons-{hashlib.md5(titulo.encode()).hexdigest()[:10]}{ext}"
    if any(r["archivo"] == nombre for r in registro()): return nombre
    req = urllib.request.Request(url, headers={"User-Agent": "DOHCPRO-clips/1.0 (low volume)"})
    for espera in (0, 30, 90, 240):
        time.sleep(espera)
        try:
            with urllib.request.urlopen(req, timeout=180) as r: (CLIPS / nombre).write_bytes(r.read()); break
        except urllib.error.HTTPError as e:
            if e.code != 429 or espera == 240: raise
    c = {"fuente": "commons", "id": titulo, "duracion": 0, "ancho": None, "alto": None, "autor": autor,
         "pagina": "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(titulo.replace(" ", "_")), "url_archivo": url,
         "licencia": licencia, "url_licencia": {"CC BY 3.0": "https://creativecommons.org/licenses/by/3.0"}.get(licencia, ""),
         "descripcion": descripcion, "archivo": nombre, "etiquetas": etiquetas, "fecha_alta": date.today().isoformat(),
         "estado": "pendiente", "revision": "", "monetizable": True}
    c["atribucion"] = _atribucion(c)
    with REG.open("a") as f: f.write(json.dumps(c, ensure_ascii=False) + "\n")
    return nombre
