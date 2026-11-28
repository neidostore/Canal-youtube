"""Prueba de los agentes nuevos (radar y reciclador) sobre una base de datos temporal."""
import json, sys, tempfile
from pathlib import Path
sys.path.insert(0, r"C:\Users\Neidostore\Desktop\Youtube\Canal-youtube")
from autopilot import nucleo, cerebro, director
from autopilot.nucleo import fila, js

tmp = Path(tempfile.mkdtemp()) / "t.db"
ej = json.loads(Path(r"C:\Users\Neidostore\Desktop\Youtube\Canal-youtube\autopilot\pruebas\guion_ejemplo_memes.json").read_text(encoding="utf-8"))
cfg = nucleo.config()
ok = 0
with nucleo.db(tmp) as con:
    # radar: la planificación crea una tarea al día
    director.planificar(con, cfg)
    t = con.execute("SELECT id FROM tareas WHERE agente='radar' AND estado='pendiente'").fetchone()
    assert t; ok += 1
    director.planificar(con, cfg)
    assert con.execute("SELECT COUNT(*) FROM tareas WHERE agente='radar'").fetchone()[0] == 1; ok += 1   # solo una al día
    sig = None
    while True:
        s = cerebro.siguiente(con)
        if s["agente"] == "radar":
            sig = s; break
    r = cerebro.entregar(con, sig["tarea_id"], {"tendencias": [
        {"tema": "Las 5 cosas de papel más caras", "categoria": "dinero", "caduca": "2099-01-01", "fuentes": ["https://x"],
         "puntos": {"interes": 9, "originalidad": 8, "facilidad": 8, "riesgo_desinformacion": 2}},
        {"tema": "Caducado", "categoria": "datos", "caduca": "2000-01-01", "fuentes": ["https://x"], "puntos": {}},
        {"tema": "Sin fuente", "categoria": "datos", "caduca": "2099-01-01", "fuentes": [], "puntos": {}}]})
    assert "2 tendencias" in r, r; ok += 1
    con.execute("UPDATE ajustes SET valor='\"x\"' WHERE clave='radar_dia'")
    director.planificar(con, cfg)
    est = dict(con.execute("SELECT tema, estado FROM ideas WHERE origen='radar'").fetchall())
    assert est["Caducado"] == "caducada", est; ok += 1
    # reciclador: un largo aprobado genera una tarea (una sola vez)
    con.execute("INSERT INTO videos (id, formato, tipo, estado, guion, titulo, creado, actualizado, prueba) VALUES "
                "('l99','largo','curiosidades','aprobado',?, 'Largo de prueba', ?, ?, 0)", (js({"verificacion": {"datos": []}}), nucleo.ahora(), nucleo.ahora()))
    director.planificar(con, cfg); director.planificar(con, cfg)
    assert con.execute("SELECT COUNT(*) FROM tareas WHERE agente='reciclador'").fetchone()[0] == 1; ok += 1
    tid = con.execute("SELECT id FROM tareas WHERE agente='reciclador'").fetchone()[0]
    malo = dict(ej); malo.pop("titulo")
    r = cerebro.entregar(con, tid, {"shorts": [ej, malo]})
    assert "1 shorts creados" in r, r; ok += 1
    nuevo = fila(con.execute("SELECT * FROM videos WHERE formato='short' AND estado='verificacion'").fetchone())
    assert nuevo["guion"]["origen_largo"] == "l99"; ok += 1
    assert con.execute("SELECT datos FROM tareas WHERE agente='verificador' AND video_id=?", (nuevo["id"],)).fetchone(); ok += 1
print(f"OK: {ok} comprobaciones de radar y reciclador")
