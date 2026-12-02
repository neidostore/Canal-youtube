"""Uso (Windows o Linux):
  python -m neido.cli nuevo "Título" [vertical|horizontal]
  python -m neido.cli avanzar <proyecto>
  python -m neido.cli estado [<proyecto>]
  python -m neido.cli pendientes
  python -m neido.cli decidir <decision> aprobar|rechazar|cambios|publicar ["comentario"]
  python -m neido.cli registro [<proyecto>]
  python -m neido.cli agentes
  python -m neido.cli sincronizar          # recoge las respuestas de Telegram
Con NEIDO_TELEGRAM=1 los avisos y decisiones van al bot de Telegram."""
import os, sys, time
from pathlib import Path
from .db import BD
from .agentes.base import crear_agentes
from .agentes.roles import ROLES
from .flujo import POR_NUMERO
from .notificador import Notificador
from .orquestador import Orquestador

RAIZ = Path(__file__).resolve().parents[1] / "datos"

def main(argv=None):
    a = argv if argv is not None else sys.argv[1:]
    if not a:
        print(__doc__); return
    bd = BD(RAIZ / "productora.sqlite")
    if os.environ.get("NEIDO_TELEGRAM") == "1":
        from .telegram import TelegramNotificador
        noti = TelegramNotificador(RAIZ / "avisos.jsonl", bd.instancia)
    else:
        noti = Notificador(RAIZ / "avisos.jsonl")
    o = Orquestador(bd, crear_agentes(bd), noti)
    if o.recuperar():
        print("Se reanudaron tareas interrumpidas.")
    cmd = a[0]
    if cmd == "nuevo":
        print("Proyecto", o.nuevo_proyecto(a[1], a[2] if len(a) > 2 else "horizontal"))
    elif cmd == "avanzar":
        print("Estado:", o.avanzar(int(a[1])))
    elif cmd == "estado":
        filas = bd.q("SELECT * FROM proyectos" + (" WHERE id=?" if len(a) > 1 else ""), *( [int(a[1])] if len(a) > 1 else []))
        for p in filas:
            print(f"#{p['id']} «{p['titulo']}» · paso {p['paso']} ({POR_NUMERO[p['paso']][1]}) · {p['estado']}")
    elif cmd == "pendientes":
        for d in bd.q("SELECT * FROM decisiones WHERE respuesta IS NULL"):
            print(f"decisión {d['id']} · proyecto {d['proyecto']} · {d['tipo']} · {d['pregunta']}")
    elif cmd == "decidir":
        o.decidir(int(a[1]), a[2], a[3] if len(a) > 3 else ""); print("Anotado.")
    elif cmd == "registro":
        filas = bd.q("SELECT * FROM registro" + (" WHERE proyecto=?" if len(a) > 1 else "") + " ORDER BY id", *([int(a[1])] if len(a) > 1 else []))
        for r in filas:
            print(time.strftime("%d/%m %H:%M", time.localtime(r["fecha"])), f"[{r['nivel']}]", r["agente"], "·", r["mensaje"])
    elif cmd == "sincronizar":
        from .telegram import sincronizar
        print("Decisiones recogidas:", sincronizar(o))
    elif cmd == "agentes":
        for clave, (n, dep, nombre, fun) in ROLES.items():
            print(f"{n:2d}. {nombre} ({dep}) — {fun}")
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
