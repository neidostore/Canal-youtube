"""Interfaz del «cerebro» (modelo de IA) para los agentes que piensan: investigador, verificador, guionistas y corrector.

Proveedor elegido: «claude_programado». Una tarea programada de Claude en el PC ejecuta
    python -m autopilot cerebro siguiente      → recibe instrucciones + contexto + formato de respuesta
    python -m autopilot cerebro entregar ID f  → entrega el JSON; aquí se valida y se avanza el flujo
Así el código no depende de ninguna API de pago. Si más adelante se usa una API (Gemini o Claude),
solo hay que implementar `resolver_con_api` y el flujo no cambia.
"""
from __future__ import annotations

import json
from pathlib import Path

from . import guion as G
from .nucleo import ahora, cerrar_tarea, config, estado_video, fila, js, lecciones, log, nueva_tarea

AGENTES = Path(__file__).with_name("agentes")
ORDEN = ["community", "corrector", "verificador", "guionista_short", "guionista_largo", "reciclador", "algoritmo", "tiktok_director", "radar", "estratega",
         "investigador"]   # prioridad


def contexto(con) -> dict:
    hechos = [fila(r) for r in con.execute(
        "SELECT id, formato, tipo, categoria, tema, titulo, estado FROM videos ORDER BY creado DESC LIMIT 60")]
    ideas = [fila(r) for r in con.execute("SELECT tema, categoria, estado FROM ideas ORDER BY id DESC LIMIT 80")]
    metr = [fila(r) for r in con.execute(
        "SELECT v.titulo, v.formato, m.datos FROM metricas m JOIN videos v ON v.youtube_id = m.youtube_id "
        "ORDER BY m.fecha DESC LIMIT 30")]
    return {"lecciones": lecciones(con), "videos_recientes": hechos, "ideas_existentes": ideas, "metricas_recientes": metr,
            "titulos_publicados_antes_del_autopilot": TITULOS_PREVIOS}


TITULOS_PREVIOS = [
    "¿Han encontrado el Arca de Noé en Turquía?", "Cleopatra vivió más cerca del iPhone que de las pirámides",
    "Coches de policía más locos del mundo", "Los tiburones son más antiguos que los árboles", "¿Cuál es el animal más rápido del mundo?",
    "El animal más mortal del mundo", "El sonido más fuerte de la historia", "Objetos que NO deberían existir",
    "GTA 6 rompió TODOS los récords", "Pagó 6 millones por un plátano… y se lo comió", "El vídeo más visto de YouTube (no es Despacito)",
    "La perrita del meme que vale millones", "Células de 80 años que vuelven a tener 20", "El Arca de la Alianza", "En 1518 bailaron hasta caer",
]


def siguiente(con) -> dict | None:
    for agente in ORDEN:
        t = con.execute("SELECT * FROM tareas WHERE agente=? AND estado='pendiente' ORDER BY id LIMIT 1", (agente,)).fetchone()
        if t:
            t = fila(t)
            con.execute("UPDATE tareas SET estado='en_curso', actualizada=? WHERE id=?", (ahora(), t["id"]))
            v = fila(con.execute("SELECT * FROM videos WHERE id=?", (t["video_id"],)).fetchone()) if t["video_id"] else None
            idea = fila(con.execute("SELECT * FROM ideas WHERE id=?", (t["idea_id"],)).fetchone()) if t["idea_id"] else None
            if agente == "community":
                t["datos"] = {**(t["datos"] or {}), "comentarios": [fila(r) for r in con.execute(
                    "SELECT id, autor, texto, youtube_id FROM comentarios WHERE estado='nuevo' LIMIT 40")]}
            if agente == "algoritmo":   # YouTube Algorithm Master: fichas, medianas, experimentos (datos frescos)
                from . import algoritmo as AL
                t["datos"] = {**(t["datos"] or {}), **AL.paquete(con, config())}
            if agente == "tiktok_director":   # TikTok Growth Director: Shorts sin texto, métricas reales de TikTok
                from . import tiktok_director as TD
                t["datos"] = {**(t["datos"] or {}), **TD.paquete(con, config())}
            if agente in ("guionista_short", "corrector") and v and v["formato"] == "short" and v["tipo"] == "cosas":
                serie = config()["calendario"].get("serie_cosas")
                if serie:   # episodio = orden entre los Shorts de la serie (sin contar los descartados)
                    n = con.execute("SELECT COUNT(*) FROM videos WHERE formato='short' AND tipo='cosas' AND id<=? "
                                    "AND estado NOT IN ('descartado','rechazado')", (v["id"],)).fetchone()[0]
                    t["datos"] = {**(t["datos"] or {}), "serie": {**serie, "episodio": n}}
            if agente in ("guionista_largo", "corrector") and v and v["formato"] == "largo" and v["tipo"] == "misterio":
                serie = config()["calendario"].get("serie_misterios")
                if serie and v["id"] >= serie.get("desde", ""):   # 9-dic-2026: serie «Misterios de Shock»
                    n = con.execute("SELECT COUNT(*) FROM videos WHERE formato='largo' AND tipo='misterio' AND id>=? AND id<=? "
                                    "AND estado NOT IN ('descartado','rechazado')", (serie.get("desde", ""), v["id"])).fetchone()[0]
                    t["datos"] = {**(t["datos"] or {}), "serie": {**serie, "episodio": n}}
            if agente in ("guionista_largo", "reciclador") and v and v["formato"] == "largo" and v["tipo"] == "dosis":
                serie = config()["calendario"].get("serie_dosis")
                if serie and v["id"] >= serie.get("desde", ""):
                    n = con.execute("SELECT COUNT(*) FROM videos WHERE formato='largo' AND tipo='dosis' AND id>=? AND id<=? "
                                    "AND estado NOT IN ('descartado','rechazado')", (serie.get("desde", ""), v["id"])).fetchone()[0]
                    t["datos"] = {**(t["datos"] or {}), "serie": {**serie, "episodio": n}}
                    # «El comentario de la semana»: comentarios reales de la Dosis anterior ya publicada
                    prev = con.execute("SELECT youtube_id FROM videos WHERE formato='largo' AND tipo='dosis' AND id<? AND youtube_id IS NOT NULL "
                                       "AND estado='publicado' ORDER BY id DESC LIMIT 1", (v["id"],)).fetchone()
                    if prev:
                        t["datos"]["comentarios_dosis_anterior"] = [fila(r) for r in con.execute(
                            "SELECT autor, texto FROM comentarios WHERE youtube_id=? ORDER BY fecha LIMIT 15", (prev[0],))]
            return {"tarea_id": t["id"], "agente": agente,
                    "instrucciones": (AGENTES / f"{agente}.md").read_text(encoding="utf-8"),
                    "identidad": (AGENTES / "identidad.md").read_text(encoding="utf-8"),
                    "datos": t["datos"], "video": v, "idea": idea, "contexto": contexto(con)}
    return None


def entregar(con, tarea_id: int, resultado: dict) -> str:
    t = fila(con.execute("SELECT * FROM tareas WHERE id=?", (tarea_id,)).fetchone())
    if not t or t["estado"] not in ("en_curso", "pendiente"):
        raise ValueError(f"la tarea {tarea_id} no está abierta")
    cfg = config()
    a = t["agente"]
    if a == "investigador":
        n = 0
        for i in resultado.get("ideas", []):
            p = i.get("puntos", {})
            nota = (0.4 * p.get("interes", 5) + 0.25 * p.get("originalidad", 5) + 0.2 * p.get("facilidad", 5)
                    + 0.15 * (10 - p.get("riesgo_desinformacion", 5))) * 10
            if p.get("riesgo_desinformacion", 0) >= 7:
                continue   # veto: tema con alto riesgo de desinformación
            con.execute("INSERT INTO ideas (tema, formato, tipo, categoria, origen, notas, puntos, puntuacion, creada) "
                        "VALUES (?,?,?,?,?,?,?,?,?)", (i["tema"], i.get("formato", "short"), i.get("tipo", "ranking"),
                                                     i.get("categoria"), "investigador", i.get("notas"), js(p), round(nota, 1), ahora()))
            n += 1
        cerrar_tarea(con, tarea_id, {"ideas": n})
        log(con, f"{n} ideas nuevas", agente=a)
        return f"{n} ideas guardadas"

    if a == "radar":
        n = 0
        for i in resultado.get("tendencias", []):
            p = dict(i.get("puntos", {}))
            if p.get("riesgo_desinformacion", 0) >= 7 or not i.get("fuentes") or not i.get("tema"):
                continue
            nota = (0.4 * p.get("interes", 5) + 0.25 * p.get("originalidad", 5) + 0.2 * p.get("facilidad", 5)
                    + 0.15 * (10 - p.get("riesgo_desinformacion", 5))) * 10
            p["caduca"] = i.get("caduca")
            con.execute("INSERT INTO ideas (tema, formato, tipo, categoria, origen, notas, puntos, puntuacion, creada) "
                        "VALUES (?,?,?,?,?,?,?,?,?)",
                        (i["tema"], i.get("formato", "short"), i.get("tipo", "ranking"), i.get("categoria"), "radar",
                         f"{i.get('por_que', '')} · fuentes: {', '.join(i.get('fuentes', []))}", js(p),
                         round(min(100, nota + 15), 1), ahora()))   # +15: lo actual va antes, mientras no caduque
            n += 1
        cerrar_tarea(con, tarea_id, {"tendencias": n})
        log(con, f"{n} tema(s) en tendencia", agente=a)
        return f"{n} tendencias guardadas"

    if a == "estratega":
        n_l = n_i = 0
        for txt in resultado.get("lecciones", [])[:5]:
            if txt and str(txt).strip():
                con.execute("INSERT INTO lecciones (fecha, origen, texto) VALUES (?,?,?)",
                            (ahora(), "estratega", "REFERENTES: " + str(txt).strip()))
                n_l += 1
        for i in resultado.get("ideas", [])[:8]:
            p = dict(i.get("puntos", {}))
            if not i.get("tema") or p.get("riesgo_desinformacion", 0) >= 7:
                continue
            nota = (0.4 * p.get("interes", 5) + 0.25 * p.get("originalidad", 5) + 0.2 * p.get("facilidad", 5)
                    + 0.15 * (10 - p.get("riesgo_desinformacion", 5))) * 10
            con.execute("INSERT INTO ideas (tema, formato, tipo, categoria, origen, notas, puntos, puntuacion, creada) "
                        "VALUES (?,?,?,?,?,?,?,?,?)",
                        (i["tema"], i.get("formato", "short"), i.get("tipo", "ranking"), i.get("categoria"), "referentes",
                         f"{i.get('por_que', '')} · inspirado en: {i.get('inspirado_en', '')}", js(p),
                         round(min(100, nota + 10), 1), ahora()))   # +10: patrón probado por canales que están rompiendo
            n_i += 1
        cerrar_tarea(con, tarea_id, {"lecciones": n_l, "ideas": n_i})
        log(con, f"análisis de referentes: {n_l} lecciones, {n_i} ideas", agente=a)
        try:
            from .director import avisar
            avisar("📈 <b>Qué está funcionando en el nicho (análisis semanal)</b>\n\n" + str(resultado.get("resumen", ""))[:1500]
                   + f"\n\nHe guardado {n_l} reglas nuevas para los guionistas y {n_i} ideas adaptadas (sobre todo rankings).")
        except Exception as e:
            log(con, f"no pude mandar el resumen a Telegram: {e}", agente=a, nivel="aviso")
        return f"{n_l} lecciones y {n_i} ideas guardadas"

    if a == "algoritmo":
        from . import algoritmo as AL
        from .director import avisar
        res = AL.procesar(con, cfg, t, resultado, avisar)
        cerrar_tarea(con, tarea_id, {"resumen": res})
        return res

    if a == "tiktok_director":
        from . import tiktok_director as TD
        from .director import avisar
        res = TD.procesar(con, cfg, t, resultado, avisar)
        cerrar_tarea(con, tarea_id, {"resumen": res})
        return res

    if a == "reciclador":
        largo =fila(con.execute("SELECT * FROM videos WHERE id=?", (t["video_id"],)).fetchone())
        aceptados, rechazados = [], []
        for g in resultado.get("shorts", [])[:3]:
            errores = G.validar(g, cfg)
            if g.get("formato") != "short":
                errores.append("cada guion del reciclador debe ser formato short")
            if errores:
                rechazados.append("; ".join(errores))
                continue
            from .director import nuevo_id
            vid = nuevo_id(con, "short")
            g["origen_largo"] = largo["id"]
            con.execute("INSERT INTO videos (id, formato, tipo, categoria, tema, estado, creado, actualizado, prueba) "
                        "VALUES (?,?,?,?,?,?,?,?,?)", (vid, "short", g["tipo"], g.get("categoria"), g["titulo"],
                                                       "guion", ahora(), ahora(), largo.get("prueba") or 0))
            estado_video(con, vid, "verificacion", guion=g, titulo=g["titulo"], descripcion=g["descripcion"],
                         comentario=g.get("comentario"), etiquetas=g.get("etiquetas", []), fuentes=g["fuentes"])
            nueva_tarea(con, "verificador", video_id=vid, datos={"verificacion_del_largo": (largo["guion"] or {}).get("verificacion")})
            aceptados.append(vid)
        if not aceptados:
            con.execute("UPDATE tareas SET datos=? WHERE id=?", (js({**(t["datos"] or {}), "errores_formato": rechazados}), tarea_id))
            cerrar_tarea(con, tarea_id, error=" | ".join(rechazados) or "no devolvió ningún short")
            return "RECHAZADO: " + (" | ".join(rechazados) or "no devolvió ningún short")
        cerrar_tarea(con, tarea_id, {"shorts": aceptados, "rechazados": len(rechazados)})
        log(con, f"{len(aceptados)} Short(s) reciclados del largo → verificación", agente=a, video_id=largo["id"])
        return f"{len(aceptados)} shorts creados ({len(rechazados)} rechazados por formato)"

    if a == "community":
        for c in resultado.get("comentarios", []):
            con.execute("UPDATE comentarios SET tipo=?, borrador=?, estado='borrador' WHERE id=?",
                        (c.get("tipo"), c.get("borrador"), c["id"]))
        n_ideas = 0
        for i in resultado.get("ideas", []):
            con.execute("INSERT INTO ideas (tema, formato, tipo, categoria, origen, puntos, puntuacion, creada) VALUES (?,?,?,?,?,?,?,?)",
                        (i["tema"], i.get("formato", "short"), i.get("tipo", "ranking"), i.get("categoria"), "comentarios",
                         js(i.get("puntos", {})), 75, ahora()))
            n_ideas += 1
        cerrar_tarea(con, tarea_id, {"comentarios": len(resultado.get("comentarios", [])), "ideas": n_ideas})
        try:
            enviar_borradores(con)
        except Exception as e:
            log(con, f"no pude mandar los borradores a Telegram: {e}", agente=a, nivel="error")
        return "borradores guardados"
    v = fila(con.execute("SELECT * FROM videos WHERE id=?", (t["video_id"],)).fetchone())
    if a in ("guionista_short", "guionista_largo", "corrector"):
        g = resultado
        errores = G.validar(g, cfg)
        if not errores:
            errores = G.repetidos(con, g, v["id"])
        if errores:
            con.execute("UPDATE tareas SET datos=? WHERE id=?", (js({**(t["datos"] or {}), "errores_formato": errores}), tarea_id))
            if cerrar_tarea(con, tarea_id, error="; ".join(errores)) == "fallida":
                estado_video(con, v["id"], "bloqueado")
                log(con, "guion inválido tras varios intentos: bloqueado", agente=a, nivel="error", video_id=v["id"])
            return "RECHAZADO por formato: " + "; ".join(errores)
        estado_video(con, v["id"], "verificacion", guion=g, titulo=g["titulo"], descripcion=g["descripcion"],
                     comentario=g.get("comentario"), etiquetas=g.get("etiquetas", []), tipo=g["tipo"],
                     categoria=g.get("categoria"), fuentes=g["fuentes"])
        cerrar_tarea(con, tarea_id, {"titulo": g["titulo"]})
        nueva_tarea(con, "verificador", video_id=v["id"])
        log(con, f"guion listo: {g['titulo']}", agente=a, video_id=v["id"])
        return "guion aceptado; pasa a verificación"

    if a == "verificador":
        datos = resultado.get("datos", [])
        if not datos:
            raise ValueError("el verificador debe devolver la lista de datos comprobados")
        malos = [d for d in datos if d.get("estado") != "verificado" or not d.get("fuentes")]
        g = v["guion"]
        g["verificacion"] = resultado
        cerrar_tarea(con, tarea_id, {"verificados": len(datos) - len(malos), "dudosos": len(malos)})
        if malos:
            estado_video(con, v["id"], "guion", guion=g)
            nueva_tarea(con, "corrector", video_id=v["id"], datos={
                "instrucciones": [f"Dato no verificado: «{d.get('dato')}» — {d.get('nota', '')}. Corrígelo con la cifra "
                                  f"correcta o elimínalo." for d in malos], "origen": "verificador"})
            log(con, f"{len(malos)} dato(s) sin verificar → corrector", agente=a, video_id=v["id"])
            return f"{len(malos)} datos dudosos: vuelve al guionista"
        estado_video(con, v["id"], "produccion", guion=g)
        log(con, f"{len(datos)} datos verificados", agente=a, video_id=v["id"])
        return "todo verificado; pasa a producción"
    raise ValueError(f"agente desconocido {a}")


def enviar_borradores(con):
    from .director import RV
    c = RV.conf()
    for r in map(fila, con.execute("SELECT * FROM comentarios WHERE estado='borrador' AND tipo IN ('rutinario','delicado','idea') LIMIT 15")):
        txt = f"💬 <b>{r['autor']}</b>: {r['texto'][:300]}\n\n"
        if r["tipo"] == "delicado":
            txt += "⚠️ Comentario delicado: no propongo publicar nada. Decide tú si respondes (desde YouTube)."
            kb = None
        else:
            txt += f"✍️ Propuesta: {r['borrador']}"
            kb = {"inline_keyboard": [[{"text": "✅ Publicar esta respuesta", "callback_data": f"cr:{r['id']}"}]]}
        RV.tg(c, "sendMessage", data={"chat_id": c["dueno_id"], "text": txt.replace("<b>", "").replace("</b>", ""),
                                      **({"reply_markup": json.dumps(kb)} if kb else {})})
        con.execute("UPDATE comentarios SET estado=? WHERE id=?", ("enviado" if kb else "revisado", r["id"]))


def resolver_con_api(tarea: dict) -> dict:   # interfaz preparada para Gemini / Claude API
    raise NotImplementedError("Proveedor de API no configurado. El cerebro actual es la tarea programada de Claude.")
