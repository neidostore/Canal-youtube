"""YOUTUBE ALGORITHM MASTER · director de crecimiento de YouTube (creado el 1-dic-2026).

Jerarquía (obligatoria, aplicada por código):
  1. GERENTE humano (última palabra)  →  2. CEO (ceo.py + director.py)  →  3. YOUTUBE ALGORITHM MASTER  →  4. agentes operativos.

Qué hace este módulo (la parte «de datos»; la parte «que piensa» es la tarea `algoritmo` del cerebro):
  · recoger(): una vez al día guarda en `fichas` el historial de cada vídeo del canal (Data API + Analytics API):
    totales, hitos a 1, 2, 7 y 28 días, fuentes de tráfico, curva de retención y el escenario A/B/C/D.
  · paquete(): prepara para el cerebro las fichas, las medianas del canal, los experimentos y las propuestas.
  · procesar(): aplica lo que devuelve el cerebro RESPETANDO LA JERARQUÍA:
      - lo operativo (lecciones e instrucciones a los agentes, ideas, investigaciones, cambios de guion de vídeos
        que aún no te han llegado, pausas cortas de una línea) lo aplica directamente;
      - lo estratégico (mezcla de formatos, experimentos, horarios, frecuencia, presupuesto, objetivos, arquitectura)
        va al CEO (`ceo.evaluar_propuesta`), que lo aprueba, lo rechaza o te lo sube a ti.
Nunca publica, nunca gasta, nunca crea agentes y nunca inventa datos: si la API no da una métrica, lo dice.
"""
from __future__ import annotations

import json
import re
import statistics
from datetime import date, datetime, timedelta, timezone

from .nucleo import ahora, ajuste, decision, fila, js, log, nueva_tarea

AGENTE = "algoritmo"
NOMBRE = "YouTube Algorithm Master"
HITOS = {"d1": 1, "d2": 2, "d7": 7, "d28": 28}
RETRASO_DATOS = 2   # YouTube Analytics tarda ~2 días en consolidar
METRICAS = "views,engagedViews,averageViewDuration,averageViewPercentage,likes,comments,shares,subscribersGained"
CLAVES = ["vistas", "vistas_interesadas", "duracion_media", "porcentaje_visto", "likes", "comentarios", "compartidos", "subs"]
NO_DISPONIBLE = ("La API oficial NO da: impresiones ni CTR de miniaturas, «mostrado en el feed», ni el % exacto «decidió verlo / "
                 "deslizó» de Studio. Como aproximación de «decidió verlo» se usa vistas_interesadas / vistas (engagedViews). "
                 "Para el dato exacto hay que pedir al gerente una captura de Studio (vídeo → Estadísticas → Interacción).")
OPERATIVOS = {"investigador", "radar", "estratega", "guionista_short", "guionista_largo", "corrector", "verificador",
              "reciclador", "community", "miniaturas", "voz", "publicador", "seo"}
PROHIBIDO = re.compile(r"compra\w* (de )?(visitas|vistas|suscriptores|tr[aá]fico)|bots? de (vistas|visitas)|sub4sub|"
                       r"view ?bot|granja de|clickbait engañoso|engañar a (los )?espectadores", re.I)
LIMITES = {"instrucciones": 6, "cambios_guion": 3, "investigaciones": 2, "ideas": 8, "experimentos": 2, "pausas": 1}

TABLAS = """
CREATE TABLE IF NOT EXISTS fichas (            -- historial de cada vídeo del canal (Algorithm Master)
  youtube_id TEXT PRIMARY KEY, video_id TEXT, titulo TEXT, formato TEXT, tipo TEXT, tematica TEXT, publicado TEXT,
  duracion REAL, gancho TEXT, estructura TEXT, total TEXT, hitos TEXT, trafico TEXT, retencion TEXT,
  escenario TEXT, conclusiones TEXT, actualizado TEXT
);
CREATE TABLE IF NOT EXISTS experimentos (
  id INTEGER PRIMARY KEY, fecha TEXT, hipotesis TEXT, variable TEXT, variante_a TEXT, variante_b TEXT, tipo_short TEXT,
  metrica TEXT, muestra_minima INTEGER, estado TEXT, conclusion TEXT, confirmado INTEGER, cerrado TEXT
);
CREATE TABLE IF NOT EXISTS propuestas (        -- lo que el Algorithm Master eleva al CEO
  id INTEGER PRIMARY KEY, fecha TEXT, tipo TEXT, cambio TEXT, motivo TEXT, estado TEXT, respuesta TEXT
);
"""


def tablas(con):
    con.executescript(TABLAS)


# ---------------------------------------------------------------- datos de YouTube
def _iso_duracion(s: str) -> float:
    m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    d, h, mi, se = (int(x or 0) for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


def _videos_canal(yt) -> list[dict]:
    up = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, tok = [], None
    while len(ids) < 400:
        r = yt.playlistItems().list(part="contentDetails", playlistId=up, maxResults=50, pageToken=tok).execute()
        ids += [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        tok = r.get("nextPageToken")
        if not tok:
            break
    out = []
    for k in range(0, len(ids), 50):
        r = yt.videos().list(part="snippet,contentDetails,status,statistics", id=",".join(ids[k:k + 50])).execute()
        for v in r.get("items", []):
            if v["status"].get("privacyStatus") != "public":
                continue
            out.append({"youtube_id": v["id"], "titulo": v["snippet"]["title"], "publicado": v["snippet"]["publishedAt"],
                        "duracion": _iso_duracion(v["contentDetails"]["duration"]),
                        "directo": int(v.get("statistics", {}).get("viewCount", 0))})   # contador en directo (sin retraso)
    return out


def _fila_metricas(r: list) -> dict:
    return dict(zip(CLAVES, r[1:]))


def recoger(con, cfg, avisar=None, forzar: bool = False) -> int:
    """Una vez al día: actualiza las fichas. Devuelve cuántas fichas se han tocado."""
    tablas(con)
    from . import youtube
    hoy = date.today()
    if not youtube.conectado() or (not forzar and ajuste(con, "algoritmo_recogida") == hoy.isoformat()):
        return 0
    yt, ya = youtube.SY.servicio("shockmental"), youtube._analytics()
    q = lambda ini, fin, **kw: ya.reports().query(ids="channel==MINE", startDate=ini, endDate=fin, **kw).execute()
    lista = _videos_canal(yt)
    if not lista:
        return 0
    ini = min(v["publicado"][:10] for v in lista)
    totales = {r[0]: _fila_metricas(r) for r in q(ini, hoy.isoformat(), metrics=METRICAS, dimensions="video",
                                                  sort="-views", maxResults=200).get("rows", [])}
    consultas = 0
    for v in lista:
        f = fila(con.execute("SELECT * FROM fichas WHERE youtube_id=?", (v["youtube_id"],)).fetchone()) or {}
        hitos = json.loads(f["hitos"]) if f.get("hitos") else {}
        pub = date.fromisoformat(v["publicado"][:10])
        for h, dias in HITOS.items():   # hitos aproximados por días naturales (Analytics no da horas)
            if h in hitos or (hoy - pub).days < dias + RETRASO_DATOS or consultas > 60:
                continue
            rows = q(pub.isoformat(), (pub + timedelta(days=dias)).isoformat(), metrics=METRICAS, dimensions="video",
                     filters=f"video=={v['youtube_id']}", sort="-views", maxResults=1).get("rows", [])
            hitos[h] = _fila_metricas(rows[0]) if rows else {"vistas": 0}
            consultas += 1
        trafico, retencion = f.get("trafico"), f.get("retencion")
        if (hoy - pub).days <= 35 and consultas <= 60:   # se refresca mientras el vídeo es reciente
            t = q(pub.isoformat(), hoy.isoformat(), metrics="views", dimensions="insightTrafficSourceType",
                  filters=f"video=={v['youtube_id']}").get("rows", [])
            trafico = js({k: n for k, n in sorted(t, key=lambda x: -x[1]) if n})
            r = q(pub.isoformat(), hoy.isoformat(), metrics="audienceWatchRatio", dimensions="elapsedVideoTimeRatio",
                  filters=f"video=={v['youtube_id']}").get("rows", [])
            puntos = {round(x, 2): round(y, 3) for x, y in r}
            retencion = js({str(p): puntos.get(p) for p in (0.01, 0.1, 0.25, 0.5, 0.75, 1.0) if puntos.get(p) is not None})
            consultas += 2
        nuestro = fila(con.execute("SELECT id, formato, tipo, categoria, guion FROM videos WHERE youtube_id=?",
                                   (v["youtube_id"],)).fetchone()) or {}
        g = nuestro.get("guion") or {}
        frases = [x.get("t", "") for b in g.get("bloques", []) for x in b.get("frases", [])] or [x.get("t", "") for x in g.get("frases", [])]
        formato = nuestro.get("formato") or ("short" if v["duracion"] <= 180 else "largo")
        estructura = (f"{g.get('tipo')} · {len(frases)} frases" + (f" · experimento #{g['experimento'].get('id')} "
                      f"variante {g['experimento'].get('variante')}" if isinstance(g.get("experimento"), dict) else "")) if g else None
        con.execute("""INSERT INTO fichas (youtube_id, video_id, titulo, formato, tipo, tematica, publicado, duracion, gancho,
                       estructura, total, hitos, trafico, retencion, conclusiones, actualizado)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                       ON CONFLICT(youtube_id) DO UPDATE SET titulo=excluded.titulo, video_id=excluded.video_id,
                       formato=excluded.formato, tipo=COALESCE(excluded.tipo, fichas.tipo),
                       tematica=COALESCE(excluded.tematica, fichas.tematica), duracion=excluded.duracion,
                       gancho=COALESCE(excluded.gancho, fichas.gancho), estructura=COALESCE(excluded.estructura, fichas.estructura),
                       total=excluded.total, hitos=excluded.hitos, trafico=excluded.trafico, retencion=excluded.retencion,
                       actualizado=excluded.actualizado""",
                    (v["youtube_id"], nuestro.get("id"), v["titulo"], formato, nuestro.get("tipo"), nuestro.get("categoria"),
                     v["publicado"], v["duracion"], frases[0] if frases else None, estructura,
                     js({**totales.get(v["youtube_id"], {}), "vistas_directo": v["directo"],
                         "horas_publicado": round((datetime.now(timezone.utc) - datetime.fromisoformat(
                             v["publicado"].replace("Z", "+00:00"))).total_seconds() / 3600)}), js(hitos), trafico, retencion, f.get("conclusiones"), ahora()))
    clasificar(con)
    lentos = [f for f in map(fila, con.execute("SELECT youtube_id, titulo, escenario FROM fichas WHERE escenario LIKE 'A?%'"))
              if not ajuste(con, f"alerta_lento_{f['youtube_id']}")]
    if lentos and avisar:
        avisar(f"🐢 <b>{NOMBRE}</b>: " + str(len(lentos)) + " Short(s) van muy por debajo de lo normal:\n• "
               + "\n• ".join(f"«{f['titulo'][:50]}» — {f['escenario'][4:120]}" for f in lentos)
               + "\n\nSi puedes, mándame captura de Studio (Estadísticas → Interacción) de alguno: así sé si YouTube no lo "
                 "muestra o si la gente desliza.")
        for f in lentos:
            ajuste(con, f"alerta_lento_{f['youtube_id']}", hoy.isoformat())
    ajuste(con, "algoritmo_recogida", hoy.isoformat())
    log(con, f"fichas actualizadas: {len(lista)} vídeos, {consultas} consultas", agente=AGENTE)
    return len(lista)


# ---------------------------------------------------------------- escenarios A/B/C/D
def _med(xs):
    xs = [x for x in xs if x is not None]
    return statistics.median(xs) if xs else None


def _ratio(m: dict, a: str, b: str):
    return (m.get(a) or 0) / m[b] if m.get(b) else None


def medianas(con, formato: str = "short") -> dict:
    """Medianas del canal POR FORMATO (nunca se comparan Shorts con largos), con el hito d2 (o el total si no hay)."""
    tablas(con)
    ms = []
    for f in map(fila, con.execute("SELECT hitos, total FROM fichas WHERE formato=?", (formato,))):
        h = json.loads(f["hitos"] or "{}")
        ms.append(h.get("d2") or json.loads(f["total"] or "{}"))
    ms = [m for m in ms if m.get("vistas")]
    d1 = [json.loads(f[0] or "{}").get("d1", {}).get("vistas") for f in
          con.execute("SELECT hitos FROM fichas WHERE formato=?", (formato,))]
    return {"n": len(ms), "vistas": _med([m["vistas"] for m in ms]), "d1": _med([x for x in d1 if x]),
            "interes": _med([_ratio(m, "vistas_interesadas", "vistas") for m in ms]),
            "porcentaje_visto": _med([m.get("porcentaje_visto") for m in ms]),
            "subs_1k": _med([1000 * (m.get("subs") or 0) / m["vistas"] for m in ms])}


def escenario(m: dict, med: dict, formato: str = "short") -> tuple[str, str]:
    """Devuelve (escenario, explicación). Los umbrales son RELATIVOS al propio canal y del mismo formato.
    En los largos no hay escenario B por API: «decidió verlo» depende del CTR, que la API no da."""
    if not m or not m.get("vistas"):
        d, h = (m or {}).get("vistas_directo"), (m or {}).get("horas_publicado") or 0
        if d is not None and h >= 18 and med.get("n", 0) >= 4 and med.get("d1") and d < 0.3 * med["d1"]:
            return "A?", (f"va LENTO: {d} vistas en {h} h (lo normal en el canal son ~{med['d1']:.0f} el primer día). "
                          "Sin Analytics aún no se sabe si es A (no lo muestran) o B (deslizan): mira en Studio "
                          "«Mostrado en el feed» y «Lo vieron / Deslizaron»")
        return "?", f"aún sin datos de Analytics (tarda ~2 días){f'; en directo: {d} vistas en {h} h' if d is not None else ''}"
    if not med.get("n") or med["n"] < 4:
        return "?", "muestra insuficiente para comparar (hacen falta 4 vídeos del mismo formato con datos)"
    interes = _ratio(m, "vistas_interesadas", "vistas")
    if formato == "short" and med["interes"] and interes is not None and interes < 0.85 * med["interes"]:
        return "B", f"lo muestran pero deslizan: {interes:.0%} decide verlo (canal {med['interes']:.0%}) → gancho, 1.ª imagen y 1.ª frase"
    if med["vistas"] and m["vistas"] < 0.4 * med["vistas"]:
        return "A", (f"apenas se muestra: {m['vistas']} vistas a 2 días (mediana {med['vistas']:.0f}) con interés normal → "
                     "hipótesis: tema poco demandado, hora, o el feed lo probó con poca gente; no se ve en la API, solo en Studio")
    if med["porcentaje_visto"] and (m.get("porcentaje_visto") or 0) < 0.85 * med["porcentaje_visto"]:
        return "C", f"empiezan a verlo pero se van: {m.get('porcentaje_visto', 0):.0f} % visto (canal {med['porcentaje_visto']:.0f} %) → ritmo y estructura"
    s1k = 1000 * (m.get("subs") or 0) / m["vistas"]
    if med["subs_1k"] is not None and s1k < 0.5 * med["subs_1k"] and (m.get("porcentaje_visto") or 0) >= med["porcentaje_visto"]:
        return "D", f"buena retención pero pocos suscriptores ({s1k:.1f}/1k; canal {med['subs_1k']:.1f}/1k) → identidad, CTA y series"
    return "OK", "en la media del canal o por encima"


def clasificar(con):
    for formato in ("short", "largo"):
        med = medianas(con, formato)
        for f in map(fila, con.execute("SELECT youtube_id, hitos, total FROM fichas WHERE formato=?", (formato,))):
            h = json.loads(f["hitos"] or "{}")
            e, txt = escenario(h.get("d2") or json.loads(f["total"] or "{}"), med, formato)
            con.execute("UPDATE fichas SET escenario=? WHERE youtube_id=?", (f"{e}: {txt}", f["youtube_id"]))


# ---------------------------------------------------------------- tarea del cerebro
def mezcla_actual(con, cfg) -> dict:
    return ajuste(con, "mezcla_shorts") or dict(cfg["calendario"].get("mezcla_shorts") or {"ranking": 1.0})


def pausas_activas(con) -> dict:
    hoy = date.today().isoformat()
    return {t: hasta for t, hasta in (ajuste(con, "algoritmo_pausas") or {}).items() if hasta >= hoy}


def resultados_experimentos(con) -> list[dict]:
    tablas(con)
    out = []
    for e in map(fila, con.execute("SELECT * FROM experimentos WHERE estado='en_curso'")):
        grupos = {"A": [], "B": []}
        for f in map(fila, con.execute("SELECT estructura, hitos FROM fichas WHERE estructura LIKE ?", (f"%experimento #{e['id']} %",))):
            var = "A" if "variante A" in (f["estructura"] or "") else "B"
            m = json.loads(f["hitos"] or "{}").get("d7")
            if m and m.get("vistas"):
                grupos[var].append(m)
        e["resultados"] = {k: {"n": len(v), "vistas_mediana": _med([m["vistas"] for m in v]),
                               "interes_mediana": _med([_ratio(m, "vistas_interesadas", "vistas") for m in v]),
                               "porcentaje_visto_mediana": _med([m.get("porcentaje_visto") for m in v])} for k, v in grupos.items()}
        out.append(e)
    return out


def paquete(con, cfg) -> dict:
    """Lo que recibe el cerebro cuando le toca al Algorithm Master."""
    tablas(con)
    fichas = {}
    for formato in ("short", "largo"):
        fichas[formato] = [{k: (json.loads(v) if k in ("total", "hitos", "trafico", "retencion") and v else v)
                            for k, v in fila(r).items() if k not in ("actualizado",)}
                           for r in con.execute("SELECT * FROM fichas WHERE formato=? ORDER BY publicado DESC LIMIT 40", (formato,))]
    # Cuántos Shorts salieron cerca de cada uno: en este canal, los publicados en grupo apenas se mostraron.
    fechas = [(f["youtube_id"], datetime.fromisoformat(f["publicado"].replace("Z", "+00:00"))) for f in fichas["short"] if f.get("publicado")]
    for f in fichas["short"]:
        t = dict(fechas).get(f["youtube_id"])
        if t:
            f["shorts_a_menos_de_12h"] = sum(1 for y, u in fechas if y != f["youtube_id"] and abs((u - t).total_seconds()) < 12 * 3600)
    return {
        "jerarquia": "Gerente humano > CEO > YouTube Algorithm Master (tú) > agentes operativos",
        "objetivos_del_ceo": cfg.get("objetivos", {}),
        "fichas": fichas,
        "medianas_shorts": medianas(con, "short"), "medianas_largos": medianas(con, "largo"),
        "canal": json.loads((con.execute("SELECT datos FROM canal ORDER BY fecha DESC LIMIT 1").fetchone() or ["{}"])[0]),
        "mezcla_actual": mezcla_actual(con, cfg), "pausas_activas": pausas_activas(con),
        "calendario": {"shorts": [s["hora"] for s in cfg["calendario"]["shorts"] if not s.get("hasta")],
                       "largos": len(cfg["calendario"]["largos"])},
        "experimentos_en_curso": resultados_experimentos(con),
        "propuestas_recientes": [fila(r) for r in con.execute("SELECT * FROM propuestas ORDER BY id DESC LIMIT 10")],
        "cola_videos": [fila(r) for r in con.execute(
            "SELECT id, tipo, titulo, estado FROM videos WHERE estado IN ('guion','verificacion','produccion','revision') ORDER BY creado")],
        "limitaciones_de_datos": NO_DISPONIBLE,
        "capturas_studio": ajuste(con, "studio_capturas") or [],   # datos que el gerente pasa de Studio (la API no los da)
    }


def preguntar(con, pregunta: str, de: str = "CEO") -> int:
    """El CEO (o el gerente) le pregunta algo; se responde en la siguiente tarea del cerebro, por Telegram."""
    t = con.execute("SELECT id, datos FROM tareas WHERE agente=? AND estado='pendiente' ORDER BY id LIMIT 1", (AGENTE,)).fetchone()
    if t:
        d = json.loads(t[1] or "{}")
        d.setdefault("preguntas", []).append({"de": de, "texto": pregunta})
        con.execute("UPDATE tareas SET datos=? WHERE id=?", (js(d), t[0]))
        return t[0]
    return nueva_tarea(con, AGENTE, datos={"informe": "pregunta", "preguntas": [{"de": de, "texto": pregunta}]})


def encargar_diario(con, cfg):
    """El director lo llama en cada ciclo: una tarea al día (el domingo, con informe semanal)."""
    hoy = date.today()
    if ajuste(con, "algoritmo_dia") == hoy.isoformat():
        return
    nueva_tarea(con, AGENTE, datos={"informe": "semanal" if hoy.weekday() == 6 else "diario"})
    ajuste(con, "algoritmo_dia", hoy.isoformat())


# ---------------------------------------------------------------- aplicar respetando la jerarquía
def _limpio(txt) -> str | None:
    txt = str(txt or "").strip()
    return None if not txt or PROHIBIDO.search(txt) else txt


VEREDICTO = {"aprobada": "✅ CEO aprueba", "rechazada": "⛔ CEO rechaza", "gerente": "🙋 lo decides tú"}


def procesar(con, cfg, tarea: dict, r: dict, avisar=None) -> str:
    from . import ceo
    tablas(con)
    hecho, rechazado = [], []
    # 1) instrucciones estratégicas a los agentes operativos (se guardan como lecciones que leen todos)
    for i in (r.get("instrucciones") or [])[:LIMITES["instrucciones"]]:
        txt, ag = _limpio(i.get("texto")), i.get("agente", "")
        if ag not in OPERATIVOS:
            rechazado.append(f"no puede dar órdenes a «{ag}» (solo a agentes operativos)"); continue
        if not txt:
            rechazado.append(f"instrucción a «{ag}» bloqueada: contenido prohibido o vacío"); continue
        etiqueta = "" if i.get("base") == "dato" else " (HIPÓTESIS en prueba)"
        con.execute("INSERT INTO lecciones (fecha, origen, texto) VALUES (?,?,?)",
                    (ahora(), AGENTE, f"ALGORITHM MASTER → {ag}{etiqueta}: {txt}"))
        hecho.append(f"→ {ag}: {txt[:90]}")
    # 2) cambios de guion: solo de vídeos que aún NO te han llegado; los demás te los propone
    for c in (r.get("cambios_guion") or [])[:LIMITES["cambios_guion"]]:
        v = fila(con.execute("SELECT id, estado, titulo FROM videos WHERE id=?", (c.get("video_id"),)).fetchone())
        ins = [x for x in map(_limpio, c.get("instrucciones") or []) if x]
        if not v or not ins:
            continue
        if v["estado"] in ("guion", "verificacion", "produccion"):
            con.execute("UPDATE videos SET estado='guion' WHERE id=?", (v["id"],))
            nueva_tarea(con, "corrector", video_id=v["id"], datos={"instrucciones": ins, "origen": AGENTE})
            hecho.append(f"guion de {v['id']} → corrector")
        else:
            decision(con, "crecimiento", f"{NOMBRE} sugiere cambiar «{v['titulo']}» ({v['estado']}): " + " / ".join(ins),
                     "ya está en tus manos: decides tú", requiere_gerente=True)
            hecho.append(f"🙋 lo decides tú · cambio en «{v['titulo']}» (ya te había llegado): " + " / ".join(ins)[:120])
    # 3) investigaciones
    for inv in (r.get("investigaciones") or [])[:LIMITES["investigaciones"]]:
        ag, txt = inv.get("agente", "investigador"), _limpio(inv.get("instrucciones"))
        if ag in ("investigador", "radar") and txt:
            datos = {"cuantas": 10, "instrucciones": txt} if ag == "investigador" else {"fecha": date.today().isoformat(), "instrucciones": txt}
            if con.execute("SELECT 1 FROM tareas WHERE agente=? AND estado IN ('pendiente','en_curso')", (ag,)).fetchone():
                con.execute("UPDATE tareas SET datos=json_set(COALESCE(datos,'{}'),'$.instrucciones_algoritmo',?) "
                            "WHERE agente=? AND estado='pendiente'", (txt, ag))
            else:
                nueva_tarea(con, ag, datos=datos)
            hecho.append(f"investigación → {ag}")
    # 4) ideas con ficha estratégica
    n_ideas = 0
    for i in (r.get("ideas") or [])[:LIMITES["ideas"]]:
        if not _limpio(i.get("tema")) or (i.get("puntos") or {}).get("riesgo_desinformacion", 0) >= 7:
            continue
        notas = " · ".join(f"{k}: {i[k]}" for k in ("titulo_provisional", "publico", "gancho", "motivo", "competencia", "riesgos",
                                                     "metricas_objetivo", "serie") if i.get(k))
        con.execute("INSERT INTO ideas (tema, formato, tipo, categoria, origen, notas, puntos, puntuacion, creada) VALUES (?,?,?,?,?,?,?,?,?)",
                    (i["tema"], i.get("formato", "short"), i.get("tipo", "ranking"), i.get("categoria"), AGENTE, notas,
                     js(i.get("puntos", {})), min(95, max(50, float(i.get("potencial", 75)))), ahora()))
        n_ideas += 1
    if n_ideas:
        hecho.append(f"{n_ideas} ideas nuevas")
    # 5) pausa temporal de una línea de producción (máx. 7 días; los rankings no: eso lo decide el CEO)
    for p in (r.get("pausas") or [])[:LIMITES["pausas"]]:
        res, motivo = ceo.evaluar_propuesta(con, cfg, {"tipo": "pausa", "cambio": p, "motivo": p.get("motivo", "")})
        hecho.append(f"{VEREDICTO[res]} · pausa de «{p.get('tipo')}» ({motivo})")
    # 6) experimentos nuevos → al CEO
    for e in (r.get("experimentos") or [])[:LIMITES["experimentos"]]:
        res, motivo = ceo.evaluar_propuesta(con, cfg, {"tipo": "experimento", "cambio": e, "motivo": e.get("hipotesis", "")})
        hecho.append(f"{VEREDICTO[res]} · experimento «{str(e.get('hipotesis'))[:60]}» ({motivo})")
    # 7) cierre de experimentos: solo con muestra suficiente
    for c in r.get("cierres_experimento") or []:
        e = next((x for x in resultados_experimentos(con) if x["id"] == c.get("id")), None)
        if not e:
            continue
        n = min(e["resultados"]["A"]["n"], e["resultados"]["B"]["n"])
        if n < (e["muestra_minima"] or 3):
            rechazado.append(f"experimento #{e['id']}: no se cierra, muestra {n}/{e['muestra_minima']} por variante")
            continue
        con.execute("UPDATE experimentos SET estado='cerrado', conclusion=?, confirmado=?, cerrado=? WHERE id=?",
                    (_limpio(c.get("conclusion")), int(bool(c.get("confirmado"))), ahora(), e["id"]))
        con.execute("UPDATE lecciones SET activa=0 WHERE origen=? AND texto LIKE ?", (AGENTE, f"%EXPERIMENTO #{e['id']}:%"))
        if c.get("confirmado"):
            con.execute("INSERT INTO lecciones (fecha, origen, texto) VALUES (?,?,?)",
                        (ahora(), AGENTE, f"CONFIRMADO por experimento #{e['id']} ({n} vídeos por variante): {c.get('conclusion')}"))
        hecho.append(f"experimento #{e['id']} cerrado")
    # 8) propuestas estratégicas → al CEO
    for p in r.get("propuestas_ceo") or []:
        res, motivo = ceo.evaluar_propuesta(con, cfg, p)
        hecho.append(f"{VEREDICTO[res]} · {p.get('tipo')}: {str(p.get('motivo', ''))[:80]} ({motivo})")
    # 9) conclusiones por vídeo
    for d in r.get("diagnosticos") or []:
        if d.get("youtube_id") and _limpio(d.get("conclusion")):
            etiqueta = "CONFIRMADO" if d.get("confianza") == "confirmado" else "HIPÓTESIS"
            con.execute("UPDATE fichas SET conclusiones=? WHERE youtube_id=?", (f"[{etiqueta}] {d['conclusion']}", d["youtube_id"]))
    log(con, f"aplicado: {len(hecho)} acciones, {len(rechazado)} rechazadas", agente=AGENTE)
    if avisar:
        avisar(mensaje(tarea, r, hecho, rechazado))
    return f"{len(hecho)} acciones aplicadas, {len(rechazado)} rechazadas"


def mensaje(tarea: dict, r: dict, hecho: list, rechazado: list) -> str:
    """UN solo mensaje por tarea (sin bombardear)."""
    tipo = (tarea.get("datos") or {}).get("informe", "diario")
    inf = r.get("informe") or {}
    L = [f"🧠 <b>{NOMBRE} → CEO</b> · informe {tipo}"]
    if r.get("respuesta_pregunta"):
        L.append("❓ <b>Respuesta</b>: " + str(r["respuesta_pregunta"])[:1500])
    for clave, icono in (("estado_crecimiento", "📈"), ("rendimiento", "🎬")):
        if inf.get(clave):
            L.append(f"{icono} {str(inf[clave])[:600]}")
    for clave, icono in (("problemas", "⚠️"), ("oportunidades", "💡"), ("estrategia", "🧭")):
        if inf.get(clave):
            L.append(f"{icono} " + " · ".join(map(str, inf[clave]))[:700])
    if hecho:
        L.append("<b>Órdenes y decisiones del CEO</b>:\n• " + "\n• ".join(hecho[:12]))
    if rechazado:
        L.append("⛔ No aplicado: " + "; ".join(rechazado[:5]))
    return "\n\n".join(L)[:3900]
