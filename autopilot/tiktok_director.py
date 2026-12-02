"""TIKTOK GROWTH DIRECTOR · departamento de TikTok de Shock Mental (subordinado al CEO).

Jerarquía: Gerente humano > CEO > TikTok Growth Director (este agente) > Responsable de TikTok (tiktok.py + distribucion.py,
que solo EJECUTA: sube o manda por Telegram lo que tú apruebas). Trabaja en paralelo al YouTube Algorithm Master
(que manda en la estrategia de YouTube): se coordinan, no se pisan.

Qué hace (una tarea al día del cerebro, con informe semanal los lunes):
- escribe el texto de TikTok (frase inicial + texto + 3-4 hashtags) de cada Short que va a TikTok, SOLO con datos del guion;
- analiza métricas REALES de TikTok (Display API, si hay permiso) y de YouTube (fichas del Algorithm Master);
- propone mejoras al CEO (que decide con `ceo.evaluar_propuesta`) y le pasa al Algorithm Master lo que afecta a los dos.

Lo que el código impide: inventar cifras en los textos (cada número del texto tiene que estar en el guion), hashtags
engañosos o de relleno, publicar, gastar, cambiar la jerarquía, tráfico pagado o bots.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone

from . import guion as G
from . import tiktok_preparar as TP
from .nucleo import ahora, ajuste, decision, fila, js, log, nueva_tarea

AGENTE = "tiktok_director"
NOMBRE = "TikTok Growth Director"
TABLA = """
CREATE TABLE IF NOT EXISTS tiktok_metricas (     -- métricas reales de la Display API (una foto por vídeo y día)
  tiktok_id TEXT, fecha TEXT, video_id TEXT, descripcion TEXT, creado TEXT, datos TEXT, PRIMARY KEY (tiktok_id, fecha)
);
"""
PROHIBIDO = re.compile(r"compra\w* (de )?(visitas|vistas|seguidores|likes)|\bbots?\b|sub4sub|follow ?for ?follow|"
                       r"#(fyp|foryou|parati|viral|xyzbca)\b", re.I)   # hashtags de relleno: no aportan y parecen spam
NUM = re.compile(r"\d[\d.,]*")
LIMITE_TEXTO = 150


def tablas(con):
    TP.tabla(con)
    con.executescript(TABLA)


# ---------------------------------------------------------------- métricas reales
def recoger(con, avisar=None) -> int:
    """Una vez al día: métricas de la Display API (si hay permiso video.list). Sin permiso no se guarda nada."""
    from . import tiktok as TT
    tablas(con)
    hoy = date.today().isoformat()
    if ajuste(con, "tiktok_metricas_dia") == hoy:
        return 0
    ajuste(con, "tiktok_metricas_dia", hoy)
    if not TT.puede_leer_metricas():
        ajuste(con, "tiktok_metricas_estado", "sin permiso video.list (hay que volver a autorizar TikTok)")
        return 0
    try:
        vids = TT.videos(40)
    except Exception as e:
        ajuste(con, "tiktok_metricas_estado", f"error: {str(e)[:200]}")
        log(con, f"métricas de TikTok: {e}", agente=AGENTE, nivel="aviso")
        return 0
    textos = {vid: (t or "") for vid, t in con.execute("SELECT video_id, texto FROM tiktok_contenidos")}
    titulos = {i: (t or "") for i, t in con.execute("SELECT id, titulo FROM videos WHERE formato='short'")}
    n = 0
    for v in vids:
        desc = (v.get("video_description") or v.get("title") or "").strip()
        creado = datetime.fromtimestamp(v.get("create_time", 0), timezone.utc).isoformat() if v.get("create_time") else None
        vid = _emparejar(desc, textos, titulos) or _por_duracion(con, v.get("duration"), creado)
        datos = {k: v.get(k) for k in ("view_count", "like_count", "comment_count", "share_count", "duration", "share_url")}
        con.execute("INSERT OR REPLACE INTO tiktok_metricas (tiktok_id, fecha, video_id, descripcion, creado, datos) VALUES (?,?,?,?,?,?)",
                    (str(v.get("id")), hoy, vid, desc[:300], creado, js(datos)))
        n += 1
    try:
        cuenta = TT.perfil()
        if cuenta is not None:
            ajuste(con, "tiktok_perfil", {"fecha": hoy, **cuenta})
    except Exception as e:
        log(con, f"seguidores de TikTok: {e}", agente=AGENTE, nivel="aviso")
    ajuste(con, "tiktok_metricas_estado", f"ok: {n} vídeos ({hoy})")
    return n


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9áéíóúñü ]", "", re.sub(r"#\S+", "", t.lower())).strip()[:45]


def _emparejar(desc: str, textos: dict, titulos: dict) -> str | None:
    """Une un vídeo de TikTok con el nuestro por el principio del texto (el gerente lo sube con nuestro texto)."""
    d = _norm(desc)
    if len(d) < 12:
        return None
    for vid, t in list(textos.items()) + list(titulos.items()):
        if t and _norm(t)[:30] and d.startswith(_norm(t)[:30]):
            return vid
    return None


def _por_duracion(con, duracion, creado: str | None) -> str | None:
    """Si el vídeo se subió sin texto: TikTok da la duración en segundos enteros (truncada). Vale solo si hay UN candidato
    con esa duración enviado a TikTok en las 48 h anteriores a su publicación (si hay dudas, no se empareja)."""
    if not duracion or not creado:
        return None
    t = datetime.fromisoformat(creado)
    cand = []
    for vid, comp, enviado in con.execute(
            "SELECT c.video_id, c.comprobaciones, p.hora_real FROM tiktok_contenidos c JOIN publicaciones p "
            "ON p.video_id = c.video_id AND p.plataforma='tiktok' WHERE p.hora_real IS NOT NULL"):
        d = (json.loads(comp or "{}").get("medidas") or {}).get("duracion")
        if d is None or int(float(d)) != int(duracion):
            continue
        h = datetime.fromisoformat(enviado.replace("Z", "+00:00"))
        if timedelta(0) <= t - h <= timedelta(hours=48):
            cand.append(vid)
    return cand[0] if len(cand) == 1 else None


# ---------------------------------------------------------------- tarea del cerebro
def _shorts_sin_texto(con) -> list[dict]:
    tablas(con)
    filas = con.execute(
        "SELECT v.id, v.titulo, v.guion, v.estado, v.tipo FROM videos v LEFT JOIN tiktok_contenidos t ON t.video_id = v.id "
        "WHERE v.formato='short' AND v.estado IN ('revision','aprobado','programado') AND (t.texto IS NULL OR t.texto='') "
        "ORDER BY v.creado LIMIT 12").fetchall()
    out = []
    for vid, titulo, guion, estado, tipo in filas:
        g = json.loads(guion or "{}")
        frases = [f.get("t", "") for f in G.todas_frases(g)]
        out.append({"video_id": vid, "estado": estado, "tipo": tipo, "titulo": titulo, "etiquetas": g.get("etiquetas", []),
                    "guion": " ".join(frases)[:1500], "comentario": g.get("comentario")})
    return out


def paquete(con, cfg) -> dict:
    from . import algoritmo as AL
    from . import tiktok as TT
    tablas(con)
    AL.tablas(con)
    desde = (datetime.now(timezone.utc) - timedelta(days=60)).date().isoformat()
    metr = [fila(r) for r in con.execute(
        "SELECT m.tiktok_id, m.video_id, m.descripcion, m.creado, m.datos FROM tiktok_metricas m "
        "WHERE m.fecha = (SELECT MAX(fecha) FROM tiktok_metricas) AND COALESCE(m.creado,'') >= ? ORDER BY m.creado DESC", (desde,))]
    pubs = [fila(r) for r in con.execute(
        "SELECT p.video_id, v.titulo, p.estado, p.hora_prevista, p.hora_real FROM publicaciones p JOIN videos v ON v.id = p.video_id "
        "WHERE p.plataforma='tiktok' ORDER BY p.hora_prevista DESC LIMIT 20")]
    yt = [{"titulo": f["titulo"], "tipo": f["tipo"], "escenario": f["escenario"],
           "total": json.loads(f["total"] or "{}")} for f in map(fila, con.execute(
               "SELECT titulo, tipo, escenario, total FROM fichas WHERE formato='short' ORDER BY publicado DESC LIMIT 15"))]
    tk = TT.conf()
    return {
        "jerarquia": "Gerente humano > CEO > TikTok Growth Director (tú) > Responsable de TikTok (ejecuta). "
                     "El YouTube Algorithm Master es tu par: manda en YouTube.",
        "shorts_sin_texto": _shorts_sin_texto(con),
        "metricas_tiktok": metr,
        "estado_metricas_tiktok": ajuste(con, "tiktok_metricas_estado") or "aún no se han recogido",
        "cuenta_tiktok": ajuste(con, "tiktok_perfil") or "sin datos (falta el permiso user.info.stats)",
        "publicaciones_tiktok": pubs,
        "fichas_youtube_recientes": yt,
        "modo_tiktok": tk.get("modo", "inbox") + (" (app sin auditar: el gerente sube el vídeo a mano con el texto que le llega por Telegram)"
                                                  if tk.get("modo", "inbox") == "inbox" else ""),
        "limitaciones_de_datos": "La Display API solo da visualizaciones, me gusta, comentarios y compartidos de los vídeos públicos. "
                                 "Los seguidores totales están en cuenta_tiktok. NO da retención, tráfico, «Para ti» ni seguidores ganados por vídeo: para eso, captura de TikTok Studio.",
    }


def encargar_diario(con, cfg):
    """El director lo llama en cada ciclo: una tarea al día (los lunes, con informe semanal)."""
    if not cfg.get("tiktok", {}).get("activo"):
        return
    hoy = date.today()
    if ajuste(con, "tiktok_director_dia") == hoy.isoformat():
        return
    nueva_tarea(con, AGENTE, datos={"informe": "semanal" if hoy.weekday() == 0 else "diario"})
    ajuste(con, "tiktok_director_dia", hoy.isoformat())


# ---------------------------------------------------------------- aplicar lo que entrega
def _texto_valido(texto: str, hashtags: list, guion: str, titulo: str) -> list[str]:
    err = []
    base = (guion + " " + titulo).replace(".", "").replace(",", "")
    for n in NUM.findall(texto):
        if n.replace(".", "").replace(",", "") not in base:
            err.append(f"la cifra «{n}» no está en el guion (no se inventan datos)")
    if PROHIBIDO.search(texto + " " + " ".join("#" + h.lstrip("#") for h in hashtags)):
        err.append("hashtags de relleno o prácticas prohibidas")
    if len(texto) > LIMITE_TEXTO:
        err.append(f"texto de {len(texto)} caracteres (máx. {LIMITE_TEXTO}: con más líneas TikTok tapa los subtítulos)")
    if not 2 <= len(hashtags) <= 4:
        err.append("pon entre 2 y 4 hashtags")
    return err


def procesar(con, cfg, tarea: dict, r: dict, avisar=None) -> str:
    from . import ceo
    tablas(con)
    hechos, rechazos = [], []
    pendientes = {s["video_id"]: s for s in _shorts_sin_texto(con)}
    for t in r.get("textos", []):
        vid = t.get("video_id")
        v = fila(con.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone())
        if not v or v["formato"] != "short":
            rechazos.append(f"{vid}: no es un Short del sistema")
            continue
        s = pendientes.get(vid) or {"guion": "", "titulo": v["titulo"] or ""}
        if vid not in pendientes:
            g = v["guion"] or {}
            s["guion"] = " ".join(f.get("t", "") for f in G.todas_frases(g))
        texto = str(t.get("texto", "")).strip()
        tags = [str(x).lstrip("#").replace(" ", "") for x in (t.get("hashtags") or []) if str(x).strip()]
        err = _texto_valido(texto, tags, s["guion"], s["titulo"])
        if err:
            rechazos.append(f"{vid}: " + "; ".join(err))
            continue
        TP.preparar(con, v)   # por si aún no estaba registrado
        con.execute("UPDATE tiktok_contenidos SET texto=?, hashtags=?, gancho=?, texto_origen=?, actualizado=? WHERE video_id=?",
                    (texto, js(tags), str(t.get("gancho", ""))[:200], AGENTE, ahora(), vid))
        hechos.append(vid)
    propuestas = []
    for p in r.get("propuestas_ceo", [])[:5]:
        estado, resp = ceo.evaluar_propuesta(con, cfg, {**p, "de": NOMBRE})
        propuestas.append((p, estado, resp))
    para_algoritmo = str(r.get("para_algoritmo") or "").strip()
    if para_algoritmo:
        from . import algoritmo as AL
        AL.preguntar(con, f"Del TikTok Growth Director: {para_algoritmo[:600]}", de="CEO")
    inf = r.get("informe") or {}
    semanal = (tarea.get("datos") or {}).get("informe") == "semanal"
    if avisar and (semanal or propuestas or r.get("respuesta_pregunta")):   # sin spam: el diario solo si hay algo que decidir
        avisar(mensaje(inf, propuestas, hechos, rechazos, r.get("respuesta_pregunta"), semanal))
    if rechazos:
        log(con, "textos rechazados: " + " | ".join(rechazos)[:600], agente=AGENTE, nivel="aviso")
    decision(con, "tiktok", f"{NOMBRE}: {len(hechos)} textos de TikTok, {len(propuestas)} propuestas al CEO",
             "; ".join(rechazos)[:300])
    return f"{len(hechos)} textos guardados, {len(rechazos)} rechazados, {len(propuestas)} propuestas"


VEREDICTO = {"aprobada": "✅ CEO aprueba", "rechazada": "⛔ CEO rechaza", "gerente": "🙋 lo decides tú"}


def mensaje(inf: dict, propuestas, hechos, rechazos, respuesta=None, semanal=False) -> str:
    L = [f"🎵 {NOMBRE} → CEO · informe {'semanal' if semanal else 'diario'}"]
    if respuesta:
        L += ["", "Respuesta: " + str(respuesta)[:800]]
    for clave, nombre in (("estado", "Estado"), ("rendimiento", "Rendimiento"), ("que_funciona", "Qué funciona"),
                          ("que_no", "Qué no funciona"), ("recomendaciones", "Recomendaciones")):
        x = inf.get(clave)
        if x:
            L += ["", f"{nombre}:"] + ([f"• {i}" for i in x[:5]] if isinstance(x, list) else [str(x)[:500]])
    if hechos:
        L += ["", f"Textos de TikTok listos: {len(hechos)}"]
    if rechazos:
        L += [f"Textos rechazados por el control: {len(rechazos)}"]
    if propuestas:
        L += ["", "Propuestas y decisión del CEO:"] + [
            f"• {p.get('tipo')}: {str(p.get('motivo', ''))[:150]} → {VEREDICTO.get(e, e)}" for p, e, _ in propuestas]
    return "\n".join(L)
