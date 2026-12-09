"""Agente 1 · Director: sincroniza con el bot, planifica según el calendario, encarga tareas,
ejecuta las partes automáticas (producción, calidad, envío) y vigila límites y errores."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from . import calidad, guion as G
from .nucleo import (PROD, REPO, ahora, ajuste, cerrar_tarea, config, estado_video, fila, js, lecciones, log,
                     nueva_tarea)

sys.path.insert(0, str(PROD / "herramientas"))
import revision as RV  # noqa: E402  (bot de Telegram: conf, tg, bot, para_telegram, transcribir)

CEREBRO = {"investigador", "verificador", "guionista_short", "guionista_largo", "corrector", "radar", "reciclador", "estratega"}
ACTIVOS = ("guion", "verificacion", "produccion", "calidad", "revision", "cambios", "aprobado", "programado")


# ---------- calendario ----------
def huecos(cfg: dict, dias: int = 7) -> list[tuple[str, datetime]]:
    """Huecos de publicación de los próximos días: [(formato, fecha_utc)]."""
    zona = ZoneInfo(cfg["general"]["zona"])
    hoy = datetime.now(zona).date()
    out = []
    for k in range(1, dias + 1):
        dia = hoy + timedelta(days=k)
        for formato, clave in (("short", "shorts"), ("largo", "largos")):
            for h in cfg["calendario"][clave]:
                if h.get("hasta") and dia.isoformat() > h["hasta"]:
                    continue   # hueco excepcional que ya caducó
                if dia.weekday() in h["dias"]:
                    hh, mm = map(int, h["hora"].split(":"))
                    f = datetime(dia.year, dia.month, dia.day, hh, mm, tzinfo=zona).astimezone(timezone.utc)
                    if f.strftime("%Y-%m-%dT%H:%M:00.000Z") not in cfg["calendario"].get("reservados", []):
                        out.append((formato, f))
    return out


def calendario_para_bot(cfg: dict) -> dict:
    """Formato del Worker: {short: [[dow_js, h, m]], largo: [...]} con 0 = domingo."""
    out = {}
    hoy = datetime.now(ZoneInfo(cfg["general"]["zona"])).date().isoformat()
    for formato, clave in (("short", "shorts"), ("largo", "largos")):
        out[formato] = [[(d + 1) % 7, *map(int, h["hora"].split(":"))] for h in cfg["calendario"][clave]
                        if not h.get("hasta") or hoy <= h["hasta"] for d in h["dias"]]
    out["reservados"] = cfg["calendario"].get("reservados", [])
    return out


# ---------- sincronizar con el bot ----------
def sincronizar(con, cfg):
    try:
        c = RV.conf()
        RV.bot(c, "calendario", calendario_para_bot(cfg))
        items = {i["id"]: i for i in RV.bot(c, "items")["items"]}
        from . import voz as VZ
        aj = RV.bot(c, "ajustes")
        ve = aj.get("voz_elegida") or {}
        # solo cuenta un botón de Telegram pulsado DESPUÉS del último perfil guardado (p. ej. la G elegida por chat)
        elegida = ve.get("letra") if ve.get("fecha", "") > VZ.perfil_actual().get("fecha", "") else None
        if aj.get("respuestas_ok"):
            from .youtube import publicar_respuestas
            try:
                if publicar_respuestas(con, aj["respuestas_ok"], avisar):
                    RV.bot(c, "respondidas", {})
            except Exception as e:
                log(con, f"no pude publicar respuestas: {e}", agente="community", nivel="error")
        auth = RV.bot(c, "tiktok_code").get("auth")
        if auth:
            from . import tiktok as TT
            try:
                cc = TT.canjear_codigo(auth["code"], auth["state"])
                avisar(f"🎵 TikTok conectado: cuenta «{cc.get('cuenta')}». Queda guardada; no te la volveré a pedir.")
            except Exception as e:
                avisar(f"⚠️ No pude terminar la conexión con TikTok: {e}")
        if elegida in VZ.PERFILES and elegida != VZ.perfil_actual().get("letra"):
            p = VZ.guardar_perfil(elegida)
            log(con, f"nuevo perfil oficial de locución: {elegida} ({p['nombre_perfil']})", agente="voz")
            avisar(f"🎙️ Perfil de voz oficial guardado: {elegida} · {p['nombre_perfil']}. Se usa desde el próximo vídeo.")
    except Exception as e:
        log(con, f"no puedo hablar con el bot: {e}", nivel="error")
        return {}
    for v in map(fila, con.execute("SELECT * FROM videos WHERE estado IN ('revision','cambios','aprobado','programado')")):
        it = items.get(v["id"])
        if not it or it.get("version") != v["version"]:
            continue
        e = it.get("estado")
        if it.get("tiktok") and (v["guion"] or {}).get("tiktok_opciones") != it["tiktok"]:   # ajustes de TikTok elegidos en Telegram
            g = v["guion"]; g["tiktok_opciones"] = it["tiktok"]
            con.execute("UPDATE videos SET guion=? WHERE id=?", (js(g), v["id"]))
        if e in ("programado", "aprobado") and v["estado"] != e:
            estado_video(con, v["id"], e, fecha_sugerida=it.get("fecha_utc"))
            log(con, f"aprobado por ti (versión {v['version']}) → {it.get('fecha_utc')}", video_id=v["id"])
        elif e == "publicado" and v["estado"] != "publicado":
            estado_video(con, v["id"], "publicado")
        elif e == "descartado" and v["estado"] != "rechazado":
            motivo = it.get("motivo_rechazo") or "sin motivo"
            estado_video(con, v["id"], "rechazado")
            con.execute("INSERT INTO lecciones (fecha, video_id, origen, texto) VALUES (?,?,?,?)",
                        (ahora(), v["id"], "rechazo", f"Rechazado «{v['titulo']}»: {motivo}"))
            log(con, f"rechazado: {motivo}", video_id=v["id"])
        elif e == "cambios" and v["estado"] != "cambios":
            instr = []
            for ch in it.get("cambios", []):
                if ch.get("voz"):
                    try:
                        info = RV.tg(c, "getFile", data={"file_id": ch["voz"]})
                        destino = RV.SY.BASE / "audios" / f"{v['id']}-{Path(info['file_path']).name}"
                        destino.parent.mkdir(parents=True, exist_ok=True)
                        if not destino.exists():
                            import requests
                            destino.write_bytes(requests.get(
                                f"https://api.telegram.org/file/bot{c['telegram_token']}/{info['file_path']}", timeout=120).content)
                        instr.append(RV.transcribir(destino))
                    except Exception as ex:
                        instr.append(f"(audio no transcrito: {ex})")
                else:
                    instr.append(ch.get("texto", ""))
            ajuste = [x for x in instr if x.startswith(("[voz]", "[miniatura]"))]
            if ajuste and len(ajuste) == len(instr) and ajuste[0] != "[miniatura] regenerar":
                # cambio de voz o de concepto de miniatura: se rehace el vídeo sin tocar el guion
                g = v["guion"]
                for x in ajuste:
                    arg = x.split("] ", 1)[1].strip()
                    if x.startswith("[voz]"):
                        g["perfil_voz"] = None if arg == "regenerar" else arg
                        g["regenerar_voz"] = g.get("regenerar_voz", 0) + (1 if arg == "regenerar" else 0)
                    else:
                        g["miniatura_elegida"] = arg
                con.execute("UPDATE videos SET version = version + 1 WHERE id=?", (v["id"],))
                estado_video(con, v["id"], "produccion", guion=g)
                RV.bot(c, "estado", {"id": v["id"], "estado": "rehaciendo", "nota": f"🛠️ {', '.join(ajuste)} · «{v['titulo']}»"})
                log(con, f"ajuste directo: {ajuste}", video_id=v["id"])
                continue
            estado_video(con, v["id"], "cambios")
            nueva_tarea(con, "corrector", video_id=v["id"], datos={"instrucciones": instr, "version": v["version"]})
            RV.bot(c, "estado", {"id": v["id"], "estado": "rehaciendo", "nota": f"🛠️ Aplicando tus cambios a «{v['titulo']}»…"})
            log(con, f"cambios pedidos: {instr}", video_id=v["id"])
    return items


# ---------- planificar ----------
def planificar(con, cfg):
    hoy_local = datetime.now().strftime("%Y-%m-%d")
    # Radar de tendencias: una búsqueda al día; las tendencias caducadas salen de la cola
    for i in map(fila, con.execute("SELECT id, puntos FROM ideas WHERE origen='radar' AND estado='nueva'")):
        cad = (i["puntos"] or {}).get("caduca")
        if cad and cad < hoy_local:
            con.execute("UPDATE ideas SET estado='caducada' WHERE id=?", (i["id"],))
    if ajuste(con, "radar_dia") != hoy_local:
        nueva_tarea(con, "radar", datos={"fecha": hoy_local})
        ajuste(con, "radar_dia", hoy_local)
    # Reciclador: cada vídeo largo que apruebas se reaprovecha en 2-3 Shorts (una sola vez)
    for v in map(fila, con.execute("SELECT * FROM videos WHERE formato='largo' AND estado IN ('aprobado','programado','publicado')")):
        g = v["guion"] or {}
        if not g.get("reciclado"):
            nueva_tarea(con, "reciclador", video_id=v["id"])
            g["reciclado"] = True
            con.execute("UPDATE videos SET guion=? WHERE id=?", (js(g), v["id"]))
            log(con, "largo aprobado → encargo al reciclador 2-3 Shorts", agente="director", video_id=v["id"])
    from . import algoritmo
    algoritmo.encargar_diario(con, cfg)   # YouTube Algorithm Master: un análisis al día (domingo: semanal)
    from . import tiktok_director
    tiktok_director.encargar_diario(con, cfg)   # TikTok Growth Director: textos y análisis al día (lunes: semanal)
    hs = huecos(cfg, 7)
    activos = {f: con.execute("SELECT COUNT(*) FROM videos WHERE formato=? AND estado IN (%s)" % ",".join("?" * len(ACTIVOS)),
                              (f, *ACTIVOS)).fetchone()[0] for f in ("short", "largo")}
    necesarios = {f: max(0, sum(1 for x, _ in hs if x == f) - activos[f]) for f in ("short", "largo")}
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    creados_hoy = con.execute("SELECT COUNT(*) FROM videos WHERE creado >= ?", (hoy,)).fetchone()[0]
    cupo = max(0, cfg["limites"]["max_videos_dia"] - creados_hoy)
    ultimas = [r[0] for r in con.execute("SELECT categoria FROM videos ORDER BY creado DESC LIMIT ?",
                                         (cfg["calendario"]["separacion_temas"],))]
    for formato in ("largo", "short"):
        for _ in range(min(necesarios[formato], cupo)):
            filtro = ("SELECT * FROM ideas WHERE estado='nueva' AND (formato=? OR formato IS NULL) "
                      "AND COALESCE(categoria,'') NOT IN (%s)" % (",".join("?" * len(ultimas)) or "''"))
            idea = None
            if formato == "short":   # 1-dic-2026: respetar la mezcla de formatos (antes ganaba siempre el ranking)
                for tipo in tipos_por_mezcla(con, cfg):
                    idea = con.execute(filtro + " AND tipo=? ORDER BY puntuacion DESC LIMIT 1",
                                       (formato, *ultimas, tipo)).fetchone()
                    if idea:
                        break
                pausados = list(algoritmo.pausas_activas(con))
                if not idea:
                    idea = con.execute(filtro + " AND COALESCE(tipo,'') NOT IN (%s) ORDER BY puntuacion DESC LIMIT 1"
                                       % (",".join("?" * len(pausados)) or "''"), (formato, *ultimas, *pausados)).fetchone()
            else:   # 2-dic-2026: serie «Dosis de Shock» → primero ideas de tipo dosis
                # 9-dic-2026 (dueño): alternan Dosis y Misterios de Shock; toca la serie contraria al último largo encargado
                series = [t for t, k in (("dosis", "serie_dosis"), ("misterio", "serie_misterios")) if cfg["calendario"].get(k)]
                ult = con.execute("SELECT tipo FROM videos WHERE formato='largo' AND estado NOT IN ('descartado','rechazado') "
                                  "ORDER BY id DESC LIMIT 1").fetchone()
                if ult and ult[0] in series:
                    series = [t for t in series if t != ult[0]] + [ult[0]]
                for tipo_serie in series:   # la categoría de un misterio se repite a propósito: no se filtra por «ultimas»
                    idea = con.execute("SELECT * FROM ideas WHERE estado='nueva' AND (formato=? OR formato IS NULL) AND tipo=? "
                                       "ORDER BY puntuacion DESC LIMIT 1", (formato, tipo_serie)).fetchone()
                    if idea:
                        break
                idea = idea or con.execute(filtro + " ORDER BY puntuacion DESC LIMIT 1", (formato, *ultimas)).fetchone()
            if not idea:
                break
            idea = fila(idea)
            vid = nuevo_id(con, formato)
            con.execute("INSERT INTO videos (id, idea_id, formato, tipo, categoria, tema, estado, creado, actualizado, prueba) "
                        "VALUES (?,?,?,?,?,?,?,?,?,?)", (vid, idea["id"], formato, idea["tipo"], idea["categoria"], idea["tema"],
                                                       "guion", ahora(), ahora(), 1 if cfg["general"]["modo"] == "prueba" else 0))
            con.execute("UPDATE ideas SET estado='elegida' WHERE id=?", (idea["id"],))
            nueva_tarea(con, "guionista_" + formato, video_id=vid, idea_id=idea["id"])
            ultimas.insert(0, idea["categoria"])
            cupo -= 1
            log(con, f"encargado {formato}: {idea['tema']}", video_id=vid)
    if con.execute("SELECT COUNT(*) FROM ideas WHERE estado='nueva'").fetchone()[0] < 15:
        nueva_tarea(con, "investigador", datos={"cuantas": 20})


def tipos_por_mezcla(con, cfg, ultimos: int = 12) -> list[str]:
    """Tipos de Short ordenados de más a menos «atrasados» respecto a `calendario.mezcla_shorts`
    (comparando con los últimos Shorts encargados)."""
    from . import algoritmo
    pausados = algoritmo.pausas_activas(con)   # pausas cortas aprobadas por el CEO
    mezcla = {t: p for t, p in algoritmo.mezcla_actual(con, cfg).items() if t not in pausados} or {"ranking": 1.0}
    total = sum(mezcla.values()) or 1
    hechos = [r[0] for r in con.execute("SELECT tipo FROM videos WHERE formato='short' ORDER BY creado DESC LIMIT ?",
                                        (ultimos,))]
    n = len(hechos) + 1
    return sorted(mezcla, key=lambda t: hechos.count(t) / n - mezcla[t] / total)


def nuevo_id(con, formato: str) -> str:
    base = ("s" if formato == "short" else "l") + datetime.now().strftime("%y%m%d")
    n = con.execute("SELECT COUNT(*) FROM videos WHERE id LIKE ?", (base + "%",)).fetchone()[0]
    return f"{base}{n + 1:02d}"


# ---------- producción, calidad y envío (automático) ----------
def producir(con, cfg, v: dict, enviar: bool = True):
    g = v["guion"]
    errores = G.validar(g, cfg)
    if errores:
        return devolver(con, cfg, v, errores)
    # Música según el ambiente, sin repetir la de los 2 últimos vídeos montados (se guarda en el guion: TikTok usa la misma)
    if not (g.get("musica") or {}).get("id"):
        usadas = []
        for (gj,) in con.execute("SELECT guion FROM videos WHERE id != ? AND carpeta IS NOT NULL ORDER BY actualizado DESC LIMIT 2",
                                 (v["id"],)):
            try:
                usadas.append(((json.loads(gj) if isinstance(gj, str) else gj or {}).get("musica") or {}).get("id"))
            except Exception:
                pass
        G.poner_musica(g, v["id"], usadas)
        con.execute("UPDATE videos SET guion=?, descripcion=? WHERE id=?", (json.dumps(g, ensure_ascii=False), g["descripcion"], v["id"]))
    try:
        try:
            carpeta = G.preparar(g, v["id"])
        except ValueError as e:   # clip o foto que no existe: es fallo del guion, no del montaje → al guionista
            if "no disponibles" in str(e):
                return devolver(con, cfg, v, [str(e)])
            raise
        r = subprocess.run([sys.executable, str(PROD / "montar.py"), str(carpeta)], capture_output=True, text=True,
                           timeout=3600, cwd=REPO)
        if r.returncode:
            raise RuntimeError(r.stderr[-1500:])
    except Exception as e:
        log(con, f"fallo al producir: {e}", agente="productor", nivel="error", video_id=v["id"])
        t = nueva_tarea(con, "productor", video_id=v["id"])
        if cerrar_tarea(con, t, error=str(e)) == "fallida":
            estado_video(con, v["id"], "bloqueado")
            avisar(f"⚠️ No consigo montar «{v['titulo']}» tras varios intentos:\n{str(e)[:400]}")
        return
    if g["formato"] == "largo":
        miniatura(con, g, carpeta, v["id"])
    from .cerebro import TITULOS_PREVIOS
    anteriores = [fila(x) for x in con.execute("SELECT tema, titulo FROM videos WHERE id != ? AND estado NOT IN ('rechazado')",
                                               (v["id"],))] + [{"tema": t, "titulo": t} for t in TITULOS_PREVIOS]
    rev = calidad.revisar(v["id"], carpeta, g, anteriores, cfg)
    estado_video(con, v["id"], "calidad", carpeta=str(carpeta.relative_to(REPO).as_posix()), calidad=rev,
                 puntuacion=rev["puntuacion"], duracion=rev["medidas"].get("duracion"))
    log(con, f"calidad {rev['puntuacion']}/100 · vetos {rev['vetos']} · avisos {rev['avisos']}", agente="calidad", video_id=v["id"])
    if not rev["ok"]:
        motivos = rev["vetos"] or [f"nota {rev['puntuacion']} < {cfg['calidad']['nota_minima']}"]
        return devolver(con, cfg, v, motivos)
    if g["formato"] == "short" and cfg.get("tiktok", {}).get("activo"):
        version_tiktok(con, g, carpeta, v["id"])
        try:   # comprobaciones de la versión TikTok (formato, códecs, duración, peso, duplicados): van en la ficha
            from . import tiktok_preparar as TP
            TP.preparar(con, fila(con.execute("SELECT * FROM videos WHERE id=?", (v["id"],)).fetchone()))
        except Exception as e:
            log(con, f"no pude comprobar la versión de TikTok: {e}", agente="tiktok", nivel="aviso", video_id=v["id"])
    if enviar:
        enviar_revision(con, cfg, v["id"])


def version_tiktok(con, g: dict, carpeta: Path, vid: str):
    """Versión de más de 61 s para TikTok (Creator Rewards). Si falla, TikTok recibe el Short normal."""
    import shutil
    try:
        ct = G.preparar_tiktok(g, vid, carpeta)
        if not ct:
            return
        r = subprocess.run([sys.executable, str(PROD / "montar.py"), str(ct)], capture_output=True, text=True,
                           timeout=3600, cwd=REPO)
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
        dur = calidad.duracion(ct / "salida" / "video.mp4")
        shutil.copy2(ct / "salida" / "video.mp4", carpeta / "salida" / "video_tiktok.mp4")
        log(con, f"versión TikTok de {dur:.0f} s" + ("" if dur > 61 else " (¡no llega a 61 s!)"), agente="tiktok",
            nivel="info" if dur > 61 else "aviso", video_id=vid)
    except Exception as e:
        log(con, f"sin versión larga para TikTok: {e}", agente="tiktok", nivel="aviso", video_id=vid)


def miniatura(con, g: dict, carpeta: Path, vid: str):
    """Agente 7 · Diseñador: miniatura con la plantilla del canal. Fondo: miniatura_fondo.jpg si existe
    (por ejemplo, una ilustración que hagas con Gemini) o la foto de Commons indicada en guion.miniatura.fondo."""
    if g.get("miniaturas"):   # Thumbnail Director (plantilla v2, 3 conceptos)
        from . import miniaturas as MZ
        try:
            r = MZ.dirigir(g, carpeta)
            (carpeta / "salida" / "miniaturas.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
            log(con, f"miniatura {r['elegida']} ({r.get('nota')}/100) de {len(r['conceptos'])} conceptos", agente="thumbnail", video_id=vid)
        except Exception as e:
            log(con, f"fallo del Thumbnail Director: {e}", agente="thumbnail", nivel="error", video_id=vid)
        return
    m = g.get("miniatura") or {}
    propio = carpeta / "miniatura_fondo.jpg"
    fondo = propio if propio.exists() else carpeta / "fotos" / f"{m.get('fondo', '')}.jpg"
    if not fondo.exists():
        log(con, "sin fondo para la miniatura", agente="disenador", nivel="aviso", video_id=vid)
        return
    datos = {"fondo": str(fondo), "l1": m.get("l1", ""), "l2": m.get("l2", ""), "chip": m.get("chip", ""),
             "fs": m.get("fs", "140px"), "zoom": m.get("zoom", "1"), "desplazar": m.get("desplazar", "0")}
    r = subprocess.run(["node", "generar-shock.js", str(carpeta / "salida" / "miniatura.png"), json.dumps(datos, ensure_ascii=False)],
                       cwd=REPO / "miniaturas", capture_output=True, text=True, timeout=300)
    log(con, "miniatura creada" if r.returncode == 0 else f"fallo miniatura: {r.stderr[-300:]}", agente="disenador",
        nivel="info" if r.returncode == 0 else "error", video_id=vid)


def devolver(con, cfg, v, motivos):
    if v["version"] >= cfg["limites"]["max_versiones"]:
        estado_video(con, v["id"], "bloqueado")
        avisar(f"⛔ «{v['titulo'] or v['tema']}» no supera el control de calidad tras {v['version']} versiones:\n• " +
               "\n• ".join(motivos[:5]) + "\nLo aparco. Si quieres salvarlo, dímelo.")
        return
    con.execute("UPDATE videos SET version = version + 1 WHERE id=?", (v["id"],))
    estado_video(con, v["id"], "guion")
    nueva_tarea(con, "corrector", video_id=v["id"], datos={"instrucciones": motivos, "origen": "control de calidad"})
    log(con, f"devuelto al guionista: {motivos}", agente="calidad", video_id=v["id"])


def _resumen_tiktok(con, v: dict) -> dict:
    """Comprobaciones y texto previsto de TikTok para la ficha (cualquier modo). Si falla, la ficha sale igual."""
    if v["formato"] != "short" or not config().get("tiktok", {}).get("activo"):
        return {}
    try:
        from . import tiktok_preparar as TP
        TP.preparar(con, v)
        return TP.resumen_ficha(con, v)
    except Exception as e:
        log(con, f"sin resumen de TikTok para la ficha: {e}", agente="tiktok", nivel="aviso", video_id=v["id"])
        return {}


def _extra_tiktok(v: dict, g: dict, carpeta: Path) -> dict:
    """Con publicación directa en TikTok, la ficha lleva lo que exige su pantalla previa (cuenta, privacidades, límites)."""
    from . import tiktok as TT
    if v["formato"] != "short" or not TT.directo():
        return {}
    try:
        from .distribucion import titulo_tiktok
        larga = carpeta / "salida" / "video_tiktok.mp4"
        return {"tiktok_info": TT.creator_info(), "tiktok_titulo": titulo_tiktok(g),
                "duracion_tiktok": round(calidad.duracion(larga)) if larga.exists() else None}
    except Exception as e:   # sin datos de TikTok la ficha sale normal y TikTok irá por Telegram
        print(f"sin datos de TikTok para la ficha: {e}")
        return {}


def enviar_revision(con, cfg, vid: str):
    v = fila(con.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone())
    g, carpeta = v["guion"], REPO / v["carpeta"]
    video = carpeta / "salida" / "video.mp4"
    c = RV.conf()
    prueba = cfg["general"]["modo"] == "prueba"
    h = RV.bot(c, "hueco", tipo=v["formato"], id=vid)
    # portada: fotograma elegido (Shorts) o miniatura generada (largos)
    portada = carpeta / "salida" / "portada.jpg"
    seg = g.get("portada_segundo", 1)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(seg), "-i", str(video), "-frames:v", "1", "-q:v", "3", str(portada)])
    mini = carpeta / "salida" / "miniatura.png"
    foto = mini if mini.exists() else portada
    peq = RV.para_telegram(video)
    w, hh, dur = RV.medidas(peq)
    cab = "🧪 PRUEBA · " if prueba else ""
    with open(foto, "rb") as fh:
        RV.tg(c, "sendPhoto", data={"chat_id": c["dueno_id"], "caption": f"{cab}🖼️ Portada · segundo {seg}" if foto == portada
                                    else f"{cab}🖼️ Miniatura"}, files={"photo": fh})
    with open(peq, "rb") as fh:
        RV.tg(c, "sendVideo", data={"chat_id": c["dueno_id"], "caption": f"{cab}🎬 {v['titulo']}", "width": w, "height": hh,
                                    "duration": dur, "supports_streaming": "true"}, files={"video": fh})
    # Conceptos de miniatura (vídeos largos) y vista previa de la narración (primeros ~20 s)
    mz_f = carpeta / "salida" / "miniaturas.json"
    mz = json.loads(mz_f.read_text(encoding="utf-8")) if mz_f.exists() else {}
    conceptos = [c for c in mz.get("conceptos", []) if c.get("png")]
    if len(conceptos) >= 2:
        media, archivos = [], {}
        for cc in conceptos:
            archivos[cc["id"]] = open(cc["png"], "rb")
            media.append({"type": "photo", "media": f"attach://{cc['id']}",
                          "caption": f"{cc['id']}{' ✅' if cc['id'] == mz.get('elegida') else ''} · {cc['idea'][:150]} · {cc['nota']}/100"})
        try:
            RV.tg(c, "sendMediaGroup", data={"chat_id": c["dueno_id"], "media": json.dumps(media)}, files=archivos)
        finally:
            for fh in archivos.values():
                fh.close()
    narr = carpeta / "trabajo" / "narracion.wav"
    if narr.exists():
        muestra = carpeta / "salida" / "voz_muestra.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-t", "20", "-i", str(narr), "-c:a", "libmp3lame", "-b:a", "128k", str(muestra)])
        with open(muestra, "rb") as fh:
            RV.tg(c, "sendAudio", data={"chat_id": c["dueno_id"], "title": f"Voz · {v['titulo'][:40]}", "performer": "Shock Mental"},
                  files={"audio": ("voz.mp3", fh, "audio/mpeg")})
    cal = v["calidad"] or {}
    loc = (cal.get("medidas") or {}).get("locucion", {})
    from . import tiktok as TT
    plataformas = (["YouTube Shorts", "TikTok" + ("" if TT.conectado() else " (pendiente de conectar)")]
                   if v["formato"] == "short" else ["YouTube"])
    avisos = cal.get("avisos", [])
    recomendacion = ("Publicar: pasa todas las comprobaciones." if (v["puntuacion"] or 0) >= 85 and not avisos
                     else "Revisar antes de aprobar: " + ("; ".join(avisos) if avisos else f"nota {v['puntuacion']}"))
    from .voz import perfil_actual
    guion_txt = "\n".join(f["t"] for f in G.todas_frases(g))
    fuentes_txt = "\n".join(f"• {f.get('dato', '')[:80]} — {f.get('fuente', '')}: {f['url']}" for f in g["fuentes"])
    RV.bot(c, "revision", {
        "id": vid, "tipo": v["formato"], "version": v["version"], "titulo": g["titulo"], "descripcion": g["descripcion"],
        "etiquetas": g.get("etiquetas", []), "comentario": g.get("comentario"), "fecha_utc": h["fecha_utc"],
        "youtube_id": v.get("youtube_id"), "prueba": prueba, "duracion": round(v["duracion"] or dur),
        "puntuacion": v["puntuacion"], "coste": round(v["coste"] or 0, 2), "guion_texto": guion_txt[:3500],
        "fuentes_texto": fuentes_txt[:3500], "para_ninos": False, "sintetico": False,
        "avisos_calidad": avisos, "nota_voz": loc.get("nota"), "nota_visual": mz.get("nota"),
        "perfil_voz": g.get("perfil_voz") or perfil_actual().get("letra"), "plataformas": plataformas, "recomendacion": recomendacion,
        "miniaturas": [{"id": x["id"], "idea": x.get("idea", ""), "nota": x.get("nota")} for x in conceptos],
        "miniatura_elegida": mz.get("elegida"), **_resumen_tiktok(con, v), **_extra_tiktok(v, g, carpeta),
    })
    estado_video(con, vid, "revision", fecha_sugerida=h["fecha_utc"])
    log(con, f"enviado a Telegram (versión {v['version']}) para {h['fecha_texto']}", agente="publicador", video_id=vid)


def avisar(texto: str):
    try:
        RV.bot(RV.conf(), "avisar", {"texto": texto})
    except Exception as e:
        print("no puedo avisar por Telegram:", e)


# ---------- ciclo completo ----------
def ciclo(con):
    cfg = config()
    items = sincronizar(con, cfg) or {}
    from . import algoritmo, referentes, tiktok_director, youtube
    for paso in (lambda: youtube.publicar_aprobados(con, cfg, items, avisar), lambda: youtube.analizar(con, cfg, avisar),
                 lambda: algoritmo.recoger(con, cfg, avisar),   # YouTube Algorithm Master: fichas diarias
                 lambda: tiktok_director.recoger(con, avisar),   # TikTok Growth Director: métricas reales (Display API)
                 lambda: youtube.comentarios_fijados(con, avisar), lambda: referentes.semanal(con),
                 lambda: youtube.leer_comentarios(con, youtube.SY.servicio('shockmental')) if youtube.conectado() else None):   # comentarios nuevos cada 2 h   # lunes: canales virales
        try:
            paso()
        except Exception as e:
            log(con, f"YouTube: {e}", agente="publicador/analista", nivel="error")
    from . import ceo, distribucion
    for paso in (lambda: distribucion.ejecutar(con, avisar), lambda: ceo.vigilar(con, cfg, avisar)):
        try:
            paso()
        except Exception as e:
            log(con, f"CEO/distribución: {e}", agente="ceo", nivel="error")
    planificar(con, cfg)
    for v in map(fila, con.execute("SELECT * FROM videos WHERE estado='produccion' ORDER BY creado").fetchall()):
        producir(con, cfg, v)
        con.commit()
    pend = con.execute("SELECT agente, COUNT(*) FROM tareas WHERE estado='pendiente' GROUP BY agente").fetchall()
    # fallos: se avisa UNA vez por tarea y diciendo cuál (antes se repetía en cada ciclo durante 24 h)
    avisados = set(ajuste(con, "fallos_avisados") or [])
    nuevas = [fila(r) for r in con.execute(
        "SELECT t.id, t.agente, v.titulo, v.tema FROM tareas t LEFT JOIN videos v ON v.id = t.video_id "
        "WHERE t.estado='fallida' AND t.actualizada >= ?", ((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(),))
        if r[0] not in avisados]
    if nuevas:
        avisar("⚠️ Ha fallado: " + "; ".join(f"{t['agente']} de «{t['titulo'] or t['tema'] or 'sin vídeo'}»" for t in nuevas)
               + ". Escribe /panel para ver el estado.")
        ajuste(con, "fallos_avisados", sorted(avisados | {t["id"] for t in nuevas})[-200:])
    try:
        ceo.informes_programados(con, cfg, avisar)
    except Exception as e:
        log(con, f"informe: {e}", agente="ceo", nivel="error")
    try:
        from .panel import panel
        RV.bot(RV.conf(), "panel", {"texto": panel(con)})
    except Exception as e:
        log(con, f"no pude actualizar el panel del bot: {e}", nivel="aviso")
    return {a: n for a, n in pend}
