"""Shock Mental Autopilot · órdenes

  python -m autopilot ciclo                      sincroniza con el bot, planifica, produce, revisa y envía a Telegram
  python -m autopilot cerebro siguiente          (lo usa la tarea programada de Claude) siguiente tarea de pensar, en JSON
  python -m autopilot cerebro entregar ID F.json entrega el resultado de esa tarea
  python -m autopilot idea "tema" [--formato short|largo] [--tipo ranking]   añade una idea a mano
  python -m autopilot panel                      estado del canal, la cola y los objetivos
  python -m autopilot probar GUION.json [--id X] produce un guion sin pasar por la cola (para pruebas)
  python -m autopilot enviar ID                  manda a Telegram un vídeo que ya pasó la calidad
  python -m autopilot estado                     estado del servicio (tareas de Windows, red, TikTok, colas, copias)
  python -m autopilot copia                      copia de seguridad de la base de datos ahora
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:  # certificados de Windows (el antivirus inspecciona las conexiones)
    import truststore
    truststore.inject_into_ssl()
except ImportError:
    pass

from . import calidad, cerebro, director, guion as G
from .nucleo import REPO, ahora, config, db, fila, js
from .panel import panel


def main():
    p = argparse.ArgumentParser(prog="autopilot")
    s = p.add_subparsers(dest="orden", required=True)
    s.add_parser("ciclo")
    c = s.add_parser("cerebro"); c.add_argument("accion", choices=["siguiente", "entregar", "liberar"])
    c.add_argument("tarea", nargs="?", type=int); c.add_argument("archivo", nargs="?")
    i = s.add_parser("idea"); i.add_argument("tema"); i.add_argument("--formato", default="short")
    i.add_argument("--tipo", default="ranking"); i.add_argument("--categoria")
    s.add_parser("panel")
    pr = s.add_parser("probar"); pr.add_argument("guion"); pr.add_argument("--id")
    e = s.add_parser("enviar"); e.add_argument("id")
    s.add_parser("distribuir")
    s.add_parser("estado")    # estado del servicio: tareas de Windows, red, TikTok, colas, publicaciones, copias
    s.add_parser("copia")     # copia de seguridad de la base de datos ahora
    inf = s.add_parser("informe"); inf.add_argument("tipo", choices=["diario", "semanal"], nargs="?", default="diario")
    tk = s.add_parser("tiktok"); tk.add_argument("accion", choices=["conectar", "estado", "vuelta"])
    tk.add_argument("direccion", nargs="?", help="con «vuelta»: la dirección completa de la página de vuelta de TikTok")
    vz = s.add_parser("voz"); vz.add_argument("accion", choices=["pruebas", "perfil"])
    al = s.add_parser("algoritmo")   # YouTube Algorithm Master
    al.add_argument("accion", choices=["recoger", "pregunta", "fichas", "propuestas"]); al.add_argument("texto", nargs="?")
    al.add_argument("--de", default="CEO", choices=["CEO", "gerente"])
    s.add_parser("referentes")   # analiza ya los canales virales del nicho (normalmente va solo cada lunes)
    a = p.parse_args()

    # Tareas del Programador de Windows: abren su propia conexión dentro del servicio (candado, red, reintentos, registro)
    if a.orden == "ciclo":   # cada 2 h
        from . import servicio

        def trabajo(c):
            servicio.mantenimiento(c)   # copia diaria de la base de datos y recorte de logs
            print(json.dumps({"tareas_pendientes": director.ciclo(c)}, ensure_ascii=False))
        print(servicio.ejecutar("ciclo", trabajo, director.avisar))
        return
    if a.orden == "distribuir":   # cada 10 min: TikTok a su hora
        from . import distribucion, servicio
        print(servicio.ejecutar("distribuir", lambda c: distribucion.ejecutar(c, director.avisar), director.avisar, max_horas=0.5))
        return

    with db() as con:
        if a.orden in ("estado", "copia"):
            from . import servicio
            if a.orden == "estado":
                print(servicio.estado(con))
            else:
                print(f"copia guardada en {servicio.copia_bd(forzar=True)}")
        elif a.orden == "cerebro":
            if a.accion == "siguiente":
                t = cerebro.siguiente(con)
                print(json.dumps(t or {"nada": "no hay tareas de pensar pendientes"}, ensure_ascii=False, indent=1, default=str))
            elif a.accion == "entregar":
                res = json.loads(Path(a.archivo).read_text(encoding="utf-8-sig"))
                print(cerebro.entregar(con, a.tarea, res))
            else:   # liberar tareas que se quedaron «en curso» (la sesión se cortó)
                n = con.execute("UPDATE tareas SET estado='pendiente' WHERE estado='en_curso'").rowcount
                print(f"{n} tareas liberadas")
        elif a.orden == "idea":
            con.execute("INSERT INTO ideas (tema, formato, tipo, categoria, origen, puntuacion, creada) VALUES (?,?,?,?,?,?,?)",
                        (a.tema, a.formato, a.tipo, a.categoria, "dueño", 90, ahora()))
            print("idea guardada")
        elif a.orden == "panel":
            print(panel(con))
        elif a.orden == "probar":
            g = json.loads(Path(a.guion).read_text(encoding="utf-8-sig"))
            cfg = config()
            err = G.validar(g, cfg)
            if err:
                sys.exit("Guion no válido:\n- " + "\n- ".join(err))
            vid = a.id or "prueba-" + G.slug(g["tema"])
            con.execute("INSERT OR REPLACE INTO videos (id, formato, tipo, categoria, tema, estado, version, guion, titulo, "
                        "descripcion, fuentes, creado, actualizado) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (vid, g["formato"], g["tipo"], g.get("categoria"), g["tema"], "produccion", 1, js(g), g["titulo"],
                         g["descripcion"], js(g["fuentes"]), ahora(), ahora()))
            v = fila(con.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone())
            director.producir(con, cfg, v, enviar=False)
            v = fila(con.execute("SELECT * FROM videos WHERE id=?", (vid,)).fetchone())
            print(json.dumps({"id": vid, "estado": v["estado"], "calidad": v["calidad"]}, ensure_ascii=False, indent=1))
        elif a.orden == "enviar":
            director.enviar_revision(con, config(), a.id)
        elif a.orden == "informe":
            from . import ceo
            texto = ceo.informe(con, config(), a.tipo)
            print(texto); director.avisar(texto)
        elif a.orden == "tiktok":
            from . import tiktok as TT
            if a.accion == "estado":
                c = TT.conf()
                print({"conectado": TT.conectado(), "cuenta": c.get("cuenta"), "modo": c.get("modo", "inbox")})
            elif a.accion == "vuelta":
                # Plan B si el PC no llega al bot: se pega aquí la dirección de vuelta (con code y state) y se canjea ya.
                from urllib.parse import urlparse, parse_qs
                q = parse_qs(urlparse((a.direccion or "").strip()).query)
                if "code" not in q or "state" not in q:
                    sys.exit("En esa dirección no vienen «code» y «state». Copia la dirección completa de la barra.")
                cc = TT.canjear_codigo(q["code"][0], q["state"][0])
                print(f"TikTok conectado: cuenta «{cc.get('cuenta')}». Queda guardado en el PC.")
            else:
                url_bot = director.RV.conf()["url"].rstrip("/") + "/tiktok/callback"
                print("Abre este enlace OFICIAL de TikTok con la cuenta de Shock Mental y pulsa Autorizar:\n" + TT.url_autorizacion(url_bot))
        elif a.orden == "referentes":
            from . import referentes
            lista = referentes.semanal(con, forzar=True) or []
            for x in lista[:15]:
                print(f"{x['vistas']:>11,} vistas · {x['vistas_por_suscriptor']:>5}×subs · {x['duracion_s']:>4}s · {x['canal'][:22]:22} · {x['titulo'][:70]}")
            print(f"{len(lista)} referentes → tarea del estratega creada")
        elif a.orden == "algoritmo":
            from . import algoritmo as AL
            AL.tablas(con)
            if a.accion == "recoger":
                print(f"{AL.recoger(con, config(), forzar=True)} fichas actualizadas")
            elif a.accion == "pregunta":
                if not a.texto:
                    sys.exit("Escribe la pregunta entre comillas.")
                print(f"pregunta añadida a la tarea {AL.preguntar(con, a.texto, a.de)}; la respuesta llegará por Telegram")
            elif a.accion == "fichas":
                for f in map(fila, con.execute("SELECT * FROM fichas ORDER BY publicado DESC LIMIT 40")):
                    t = json.loads(f["total"] or "{}")
                    print(f"{f['publicado'][:10]} {f['formato']:5} {t.get('vistas', 0):>6} vistas · {(f['escenario'] or '')[:70]} · {f['titulo'][:45]}")
            else:
                for p in map(fila, con.execute("SELECT * FROM propuestas ORDER BY id DESC LIMIT 20")):
                    print(f"#{p['id']} {p['fecha'][:10]} {p['tipo']}: {p['estado']} — {p['respuesta']}")
        elif a.orden == "voz":
            from . import voz
            if a.accion == "perfil":
                print(voz.perfil_actual())
            else:
                voz.enviar_pruebas(voz.generar_pruebas(Path.home() / ".canales-youtube" / "pruebas_voz"))


if __name__ == "__main__":
    main()
