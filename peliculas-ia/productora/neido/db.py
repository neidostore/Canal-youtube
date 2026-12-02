"""Almacenamiento en SQLite: proyectos, tareas, decisiones del propietario, registro de agentes y costes."""
import json, sqlite3, time
from pathlib import Path

ESQUEMA = """
CREATE TABLE IF NOT EXISTS proyectos (
  id INTEGER PRIMARY KEY, titulo TEXT NOT NULL, formato TEXT DEFAULT 'horizontal',
  paso INTEGER DEFAULT 1, estado TEXT DEFAULT 'activo',      -- activo | esperando | bloqueado | terminado | cancelado
  datos TEXT DEFAULT '{}', creado REAL, actualizado REAL);
CREATE TABLE IF NOT EXISTS tareas (
  id INTEGER PRIMARY KEY, proyecto INTEGER NOT NULL REFERENCES proyectos(id), paso INTEGER NOT NULL,
  agente TEXT NOT NULL, estado TEXT DEFAULT 'pendiente',     -- pendiente | en_curso | hecha | fallida | sin_implementar
  intentos INTEGER DEFAULT 0, salida TEXT, error TEXT, inicio REAL, fin REAL);
CREATE TABLE IF NOT EXISTS decisiones (
  id INTEGER PRIMARY KEY, proyecto INTEGER NOT NULL REFERENCES proyectos(id), paso INTEGER NOT NULL,
  tipo TEXT NOT NULL, pregunta TEXT, respuesta TEXT,         -- respuesta: aprobar | rechazar | cambios | publicar
  comentario TEXT, creada REAL, respondida REAL);
CREATE TABLE IF NOT EXISTS registro (
  id INTEGER PRIMARY KEY, fecha REAL, agente TEXT, proyecto INTEGER, nivel TEXT, mensaje TEXT);
CREATE TABLE IF NOT EXISTS costes (
  id INTEGER PRIMARY KEY, proyecto INTEGER, concepto TEXT, importe_eur REAL,
  estado TEXT DEFAULT 'solicitado',                          -- solicitado | autorizado | denegado
  decision INTEGER REFERENCES decisiones(id), fecha REAL);
CREATE TABLE IF NOT EXISTS ajustes (clave TEXT PRIMARY KEY, valor TEXT);
"""

class BD:
    def __init__(self, ruta):
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        self.c = sqlite3.connect(str(ruta), isolation_level=None)   # autocommit: cada cambio se guarda al momento
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA journal_mode=WAL"); self.c.executescript(ESQUEMA)
        # identificador de esta base de datos: evita que dos instalaciones mezclen decisiones en Telegram
        if not self.q1("SELECT 1 FROM ajustes WHERE clave='instancia'"):
            import secrets
            self.x("INSERT INTO ajustes VALUES('instancia', ?)", secrets.token_hex(3))
        self.instancia = self.q1("SELECT valor FROM ajustes WHERE clave='instancia'")["valor"]

    def q(self, sql, *a): return self.c.execute(sql, a).fetchall()
    def q1(self, sql, *a): return self.c.execute(sql, a).fetchone()
    def x(self, sql, *a): return self.c.execute(sql, a).lastrowid

    def log(self, agente, mensaje, proyecto=None, nivel="info"):
        self.x("INSERT INTO registro(fecha,agente,proyecto,nivel,mensaje) VALUES(?,?,?,?,?)",
               time.time(), agente, proyecto, nivel, mensaje)

    def datos(self, pid):
        return json.loads(self.q1("SELECT datos FROM proyectos WHERE id=?", pid)["datos"])

    def guardar_datos(self, pid, d):
        self.x("UPDATE proyectos SET datos=?, actualizado=? WHERE id=?", json.dumps(d, ensure_ascii=False), time.time(), pid)
