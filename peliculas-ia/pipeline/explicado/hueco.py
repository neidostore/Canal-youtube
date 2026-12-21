#!/usr/bin/env python3
"""Calcula cuándo publicar el siguiente vídeo aprobado, según explicado/publicacion.json:
  {"hora": "20:00", "dias": [0,1,2,3,4,5,6], "inmediato_restantes": N}
- Si inmediato_restantes > 0: publica en ~10 minutos (prueba: ver si el carrusel de Shorts lo coge).
- Si no: el siguiente día permitido a esa hora (hoy solo si faltan > 2 h), sin repetir hueco con otro "programado" del historial.
Uso: python3 hueco.py [--reservar]   → imprime la fecha ISO con zona (con --reservar descuenta un «inmediato»)."""
import datetime as dt, json, sys
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parents[2]
CONF = RAIZ / "explicado" / "publicacion.json"
MAD = ZoneInfo("Europe/Madrid")


def main():
    c = json.loads(CONF.read_text())
    ahora = dt.datetime.now(MAD)
    if c.get("inmediato_restantes", 0) > 0:
        f = (ahora + dt.timedelta(minutes=10)).replace(second=0, microsecond=0)
        if "--reservar" in sys.argv:
            c["inmediato_restantes"] -= 1
            CONF.write_text(json.dumps(c, ensure_ascii=False, indent=1) + "\n")
        print(f.isoformat()); return
    h, m = map(int, c.get("hora", "20:00").split(":"))
    dias = c.get("dias", list(range(7)))
    ocupados = {x.get("publicar_en", "")[:16] for x in json.loads((RAIZ / "explicado" / "historial.json").read_text())
                if x.get("estado") == "programado"}
    for i in range(60):
        f = (ahora + dt.timedelta(days=i)).replace(hour=h, minute=m, second=0, microsecond=0)
        if f.weekday() in dias and f - ahora > dt.timedelta(hours=2) and f.isoformat()[:16] not in ocupados:
            print(f.isoformat()); return
    sys.exit("No hay hueco libre en 60 días")


if __name__ == "__main__":
    main()
