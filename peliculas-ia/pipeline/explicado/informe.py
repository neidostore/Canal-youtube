#!/usr/bin/env python3
"""Agente Analista: informe semanal del canal con datos reales de la API de YouTube.
Guarda una foto en explicado/informes/AAAA-MM-DD.json y compara con la anterior.
Uso: python3 informe.py [--enviar]   (sin --enviar solo imprime el texto)"""
import datetime as dt, json, sys, urllib.parse, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "bot"))
import cliente  # noqa: E402


def api(tok, ruta):
    req = urllib.request.Request("https://www.googleapis.com/youtube/v3/" + ruta, headers={"Authorization": "Bearer " + tok})
    return json.load(urllib.request.urlopen(req, timeout=30))


def n(x):
    return f"{x:,}".replace(",", ".")


def main():
    t = cliente.peticion("youtube-token")
    if not t.get("access_token"):
        sys.exit(f"Sin token de YouTube: {t}")
    tok = t["access_token"]
    ch = api(tok, "channels?part=statistics,contentDetails&mine=true")["items"][0]
    st = {k: int(v) for k, v in ch["statistics"].items() if k != "hiddenSubscriberCount"}
    hist = json.loads((RAIZ / "explicado" / "historial.json").read_text())
    ids = [h["youtube_id"] for h in hist if h.get("youtube_id")]
    vids = {}
    if ids:
        for v in api(tok, "videos?part=snippet,statistics,status&id=" + ",".join(ids))["items"]:
            s = v["statistics"]
            vids[v["id"]] = {"titulo": v["snippet"]["title"], "estado": v["status"]["privacyStatus"],
                             "visitas": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                             "comentarios": int(s.get("commentCount", 0))}
    hoy = dt.date.today().isoformat()
    carpeta = RAIZ / "explicado" / "informes"; carpeta.mkdir(parents=True, exist_ok=True)
    previos = sorted(p for p in carpeta.glob("*.json") if p.stem < hoy)
    ant = json.loads(previos[-1].read_text()) if previos else None
    foto = {"fecha": hoy, "canal": st, "videos": vids}
    (carpeta / f"{hoy}.json").write_text(json.dumps(foto, ensure_ascii=False, indent=1))

    def dif(a, b):
        return f" ({'+' if a - b >= 0 else ''}{n(a - b)})" if ant is not None else ""
    ac = (ant or {}).get("canal", {})
    lin = ["📊 Informe semanal de Neido Studio", "",
           f"👥 Suscriptores: {n(st.get('subscriberCount', 0))}{dif(st.get('subscriberCount', 0), ac.get('subscriberCount', 0))}",
           f"👀 Visitas totales: {n(st.get('viewCount', 0))}{dif(st.get('viewCount', 0), ac.get('viewCount', 0))}",
           f"🎬 Vídeos públicos: {n(st.get('videoCount', 0))}", ""]
    pub = {k: v for k, v in vids.items() if v["estado"] == "public"}
    if pub:
        av = (ant or {}).get("videos", {})
        orden = sorted(pub.items(), key=lambda kv: -(kv[1]["visitas"] - av.get(kv[0], {}).get("visitas", 0)))
        lin.append("Vídeos (visitas esta semana · total · 👍 · 💬):")
        for k, v in orden:
            sem = v["visitas"] - av.get(k, {}).get("visitas", 0)
            lin.append(f"• {v['titulo'][:55]}: +{n(sem)} · {n(v['visitas'])} · {v['likes']} · {v['comentarios']}")
        mejor = orden[0][1]
        lin += ["", f"🏆 El que más ha crecido: {mejor['titulo'][:60]}"]
    else:
        lin.append("Todavía no hay vídeos públicos con datos.")
    prog = [h for h in hist if h.get("estado") == "programado" and h.get("youtube_id") in vids and vids[h["youtube_id"]]["estado"] != "public"]
    if prog:
        lin += ["", "📅 Programados: " + "; ".join(f"{h['tema'][:40]} ({h['publicar_en'][:10]})" for h in prog)]
    # de dónde vienen las visitas (YouTube Analytics; llega con 2-3 días de retraso)
    try:
        q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": (dt.date.today() - dt.timedelta(days=7)).isoformat(),
                                    "endDate": hoy, "metrics": "views", "dimensions": "insightTrafficSourceType"})
        filas = json.load(urllib.request.urlopen(urllib.request.Request(
            "https://youtubeanalytics.googleapis.com/v2/reports?" + q, headers={"Authorization": "Bearer " + tok}), timeout=30)).get("rows", [])
        fuentes = {f: int(v) for f, v in filas}
        nombres = {"SHORTS": "carrusel de Shorts", "YT_SEARCH": "buscador", "YT_CHANNEL": "página del canal",
                   "EXT_URL": "webs externas", "NO_LINK_OTHER": "otros"}
        lin += ["", f"📲 Visitas desde el carrusel de Shorts (7 días): {n(fuentes.get('SHORTS', 0))}  ← el número que importa"]
        if fuentes:
            lin.append("   Origen: " + ", ".join(f"{nombres.get(k, k.lower())} {n(v)}" for k, v in sorted(fuentes.items(), key=lambda kv: -kv[1])))
        foto["fuentes_7d"] = fuentes
        (carpeta / f"{hoy}.json").write_text(json.dumps(foto, ensure_ascii=False, indent=1))
    except Exception as e:  # noqa: BLE001
        lin += ["", f"(No se pudo leer el origen de las visitas: {e})"]
    if ant is None:
        lin += ["", "(Primer informe: desde la semana que viene verás cuánto sube cada dato.)"]
    texto = "\n".join(lin)
    print(texto)
    if "--enviar" in sys.argv:
        print(cliente.peticion("mensaje", {"texto": texto}))


if __name__ == "__main__":
    main()
