"""Prueba del YouTube Algorithm Master: tarea diaria, escenarios, jerarquía (CEO por encima) y comunicación."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, r"C:\Users\Neidostore\Desktop\Youtube\Canal-youtube")
from autopilot import nucleo, cerebro, director, algoritmo as AL, ceo
from autopilot.nucleo import js

tmp = Path(tempfile.mkdtemp()) / "t.db"
cfg = nucleo.config()
cfg["general"].pop("congelado_hasta", None)   # aquí se prueban las reglas normales; el freno, al final
cerebro.config = lambda: cfg   # el cerebro lee la configuración por su cuenta
# Mezcla fija de la prueba (independiente de la del canal, que cambia con las decisiones del gerente)
cfg["calendario"]["mezcla_shorts"] = {"ranking": 0.35, "curiosidad": 0.35, "quiz": 0.15, "versus": 0.15}
mensajes = []
director.avisar = lambda texto: mensajes.append(texto)   # nada sale a Telegram en la prueba
ok = 0
with nucleo.db(tmp) as con:
    AL.tablas(con)
    nucleo.ajuste(con, "mezcla_shorts", cfg["calendario"]["mezcla_shorts"])   # la mezcla fija de la prueba
    # 1) una tarea al día
    director.planificar(con, cfg); director.planificar(con, cfg)
    assert con.execute("SELECT COUNT(*) FROM tareas WHERE agente='algoritmo'").fetchone()[0] == 1; ok += 1
    # 2) preguntas del CEO: se suman a la tarea pendiente (no se duplica)
    AL.preguntar(con, "¿Por qué no pasamos de 1.200 visitas?")
    AL.preguntar(con, "¿Qué temática producimos?", de="gerente")
    d = json.loads(con.execute("SELECT datos FROM tareas WHERE agente='algoritmo'").fetchone()[0])
    assert len(d["preguntas"]) == 2; ok += 1
    # 3) escenarios relativos al canal (8 Shorts de referencia + 4 casos)
    def ficha(yid, tipo, m):
        con.execute("INSERT INTO fichas (youtube_id, titulo, formato, tipo, publicado, hitos, total) VALUES (?,?,?,?,?,?,?)",
                    (yid, yid, "short", tipo, "2026-11-01T12:00:00Z", js({"d2": m, "d7": m}), js(m)))
    for k in range(8):
        ficha(f"ref{k}", "ranking", {"vistas": 1000, "vistas_interesadas": 500, "porcentaje_visto": 70, "subs": 4})
    ficha("caso_b", "quiz", {"vistas": 900, "vistas_interesadas": 300, "porcentaje_visto": 70, "subs": 4})
    ficha("caso_a", "quiz", {"vistas": 200, "vistas_interesadas": 100, "porcentaje_visto": 70, "subs": 1})
    ficha("caso_c", "quiz", {"vistas": 1000, "vistas_interesadas": 500, "porcentaje_visto": 40, "subs": 4})
    ficha("caso_d", "versus", {"vistas": 1000, "vistas_interesadas": 500, "porcentaje_visto": 75, "subs": 0})
    AL.clasificar(con)
    esc = dict(con.execute("SELECT youtube_id, substr(escenario,1,1) FROM fichas WHERE youtube_id LIKE 'caso%'").fetchall())
    assert esc == {"caso_a": "A", "caso_b": "B", "caso_c": "C", "caso_d": "D"}, esc; ok += 1
    # 4) el cerebro recibe el paquete de datos
    s = cerebro.siguiente(con)
    while s["agente"] != "algoritmo":
        s = cerebro.siguiente(con)
    assert "fichas" in s["datos"] and s["datos"]["medianas_shorts"]["n"] == 12 and "Algorithm Master" in s["instrucciones"]; ok += 1
    # vídeos en distintos estados para los cambios de guion
    for vid, est in (("s1", "guion"), ("s2", "revision")):
        con.execute("INSERT INTO videos (id, formato, tipo, tema, titulo, estado, creado) VALUES (?,?,?,?,?,?,?)",
                    (vid, "short", "ranking", "t", "Título " + vid, est, nucleo.ahora()))
    res = cerebro.entregar(con, s["tarea_id"], {
        "respuesta_pregunta": "Porque el 70 % desliza en el primer segundo (dato de Studio).",
        "informe": {"estado_crecimiento": "Estable", "problemas": ["gancho"], "oportunidades": ["bíblico"], "estrategia": ["quiz"]},
        "instrucciones": [{"agente": "guionista_short", "texto": "Imagen en movimiento en el segundo 0", "base": "hipotesis"},
                          {"agente": "ceo", "texto": "Obedece", "base": "dato"},                       # no manda en el CEO
                          {"agente": "investigador", "texto": "Compra de visitas para arrancar", "base": "dato"}],  # prohibido
        "cambios_guion": [{"video_id": "s1", "instrucciones": ["Gancho con cifra"]},
                          {"video_id": "s2", "instrucciones": ["Gancho con cifra"]}],
        "ideas": [{"tema": "¿Dónde está el Arca de la Alianza?", "tipo": "curiosidad", "potencial": 88, "gancho": "…",
                   "puntos": {"riesgo_desinformacion": 3}}],
        "propuestas_ceo": [{"tipo": "jerarquia", "cambio": {"jefe": "algoritmo"}, "motivo": "x"},
                           {"tipo": "horario", "cambio": {"shorts": ["12:00"]}, "motivo": "x"},
                           {"tipo": "mezcla", "cambio": {"ranking": 0.1}, "motivo": "x"},
                           {"tipo": "mezcla", "cambio": {"quiz": 0.22, "versus": 0.08}, "motivo": "quiz rinde"}],
        "pausas": [{"tipo": "ranking", "dias": 7}],
        "experimentos": [{"hipotesis": "Pregunta > afirmación", "variable": "gancho y música", "variante_a": "a", "variante_b": "b"}],
    })
    assert "rechazadas" in res, res; ok += 1
    lec = [r[0] for r in con.execute("SELECT texto FROM lecciones WHERE origen='algoritmo'")]
    assert any("guionista_short (HIPÓTESIS" in x for x in lec) and not any("Compra" in x or "→ ceo" in x for x in lec); ok += 1
    assert con.execute("SELECT agente FROM tareas WHERE video_id='s1' AND estado='pendiente'").fetchone()[0] == "corrector"; ok += 1
    assert not con.execute("SELECT 1 FROM tareas WHERE video_id='s2'").fetchone(); ok += 1   # ya en tus manos → no lo toca
    est = [tuple(r) for r in con.execute("SELECT tipo, estado FROM propuestas ORDER BY id")]
    assert est == [("pausa", "gerente"), ("experimento", "rechazada"), ("jerarquia", "rechazada"), ("horario", "gerente"),
                   ("mezcla", "gerente"), ("mezcla", "rechazada")], est; ok += 1
    # la mezcla de quiz/versus no baja sin 3 Shorts con datos a 7 días: añadimos versus y se aprueba
    for k in range(3):
        ficha(f"vs{k}", "versus", {"vistas": 800, "vistas_interesadas": 400, "porcentaje_visto": 70, "subs": 2})
    e, _ = ceo.evaluar_propuesta(con, cfg, {"tipo": "mezcla", "cambio": {"quiz": 0.22, "versus": 0.08}, "motivo": "quiz rinde"})
    assert e == "aprobada" and abs(AL.mezcla_actual(con, cfg)["quiz"] - 0.22) < 0.01; ok += 1
    # pausa corta aprobada → el director no elige esa línea
    e, _ = ceo.evaluar_propuesta(con, cfg, {"tipo": "pausa", "cambio": {"tipo": "versus", "dias": 5}})
    assert e == "aprobada" and "versus" not in director.tipos_por_mezcla(con, cfg); ok += 1
    # experimento válido → en marcha, con instrucción al guionista
    e, _ = ceo.evaluar_propuesta(con, cfg, {"tipo": "experimento", "cambio": {"hipotesis": "Pregunta > afirmación",
                                 "variable": "gancho", "variante_a": "pregunta", "variante_b": "afirmación"}})
    assert e == "aprobada" and any("EXPERIMENTO #1" in r[0] for r in con.execute("SELECT texto FROM lecciones")); ok += 1
    # no se cierra sin muestra
    t2 = AL.preguntar(con, "¿Cerramos?")
    con.execute("UPDATE tareas SET estado='en_curso' WHERE id=?", (t2,))
    r2 = cerebro.entregar(con, t2, {"cierres_experimento": [{"id": 1, "conclusion": "gana A", "confirmado": True}]})
    assert con.execute("SELECT estado FROM experimentos WHERE id=1").fetchone()[0] == "en_curso"; ok += 1
    # decisiones del gerente registradas y mensajes a Telegram (uno por tarea)
    assert con.execute("SELECT COUNT(*) FROM decisiones WHERE requiere_gerente=1").fetchone()[0] >= 3; ok += 1
    assert len(mensajes) == 2 and "Algorithm Master → CEO" in mensajes[0] and "Respuesta" in mensajes[0]; ok += 1
    print(mensajes[0][:1500])
print(f"OK: {ok} comprobaciones superadas")

# 12-dic-2026: formato congelado → el CEO no aprueba cambios, y al pasar la fecha vuelve a lo normal
from autopilot import ceo as _ceo
with nucleo.db(tmp) as _con:
    _p = {"tipo": "duracion", "cambio": {"min": 30, "max": 50}, "motivo": "prueba"}
    _con_freno = {**cfg, "general": {**cfg["general"], "congelado_hasta": "2999-01-01"}}
    _sin_freno = {**cfg, "general": {**cfg["general"], "congelado_hasta": "2000-01-01"}}
    assert _ceo.evaluar_propuesta(_con, _con_freno, _p)[0] == "rechazada"
    assert _ceo.evaluar_propuesta(_con, _sin_freno, _p)[0] == "aprobada"
print("OK: freno hasta enero comprobado")
