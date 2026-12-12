#!/usr/bin/env python3
"""Agente Explorador de tendencias: busca en YouTube Shorts recientes de nuestros temas (español e inglés),
mide visitas por día y deja un informe para elegir la próxima historia.
Solo datos reales de la API de YouTube (token del bot; Claude nunca ve el refresh token).
Uso: python3 explorador.py [dias=30]   → explicado/tendencias/AAAA-MM-DD.json y .md"""
import datetime as dt, json, sys, urllib.parse, urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "bot"))
import cliente  # noqa: E402

DIAS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
BUSQUEDAS = [  # (consulta, idioma)
    ("se hizo millonario idea", "es"), ("negocio absurdo millonario", "es"), ("historia de una marca", "es"),
    ("curiosidades dinero", "es"), ("la empresa que", "es"), ("por qué nadie sabe", "es"),
    ("historia real increíble", "es"), ("animated story became millionaire", "en"),
    ("business story explained", "en"), ("how this company", "en"), ("crazy true story", "en"),
    ("weird business idea millions", "en"),
]


def api(token, ruta, **p):
    url = f"https://www.googleapis.com/youtube/v3/{ruta}?" + urllib.parse.urlencode(p)
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + token}), timeout=30))


def main():
    t = cliente.peticion("youtube-token")
    if not t.get("access_token"):
        sys.exit(f"Sin token de YouTube: {t}")
    tok = t["access_token"]
    ahora = dt.datetime.now(dt.UTC)
    desde = (ahora - dt.timedelta(days=DIAS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    vistos = {}
    for q, lang in BUSQUEDAS:
        r = api(tok, "search", part="snippet", q=q, type="video", videoDuration="short", order="viewCount",
                publishedAfter=desde, relevanceLanguage=lang, maxResults=25)
        for it in r.get("items", []):
            vistos.setdefault(it["id"]["videoId"], {"busqueda": q, "idioma": lang})
    ids = list(vistos)
    vids = []
    for i in range(0, len(ids), 50):
        r = api(tok, "videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50]))
        for v in r.get("items", []):
            pub = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
            dias = max(0.5, (ahora - pub).total_seconds() / 86400)
            s = v["statistics"]; vis = int(s.get("viewCount", 0))
            vids.append({"id": v["id"], "titulo": v["snippet"]["title"], "canal": v["snippet"]["channelTitle"],
                         "publicado": pub.date().isoformat(), "visitas": vis, "visitas_dia": round(vis / dias),
                         "likes": int(s.get("likeCount", 0)), "comentarios": int(s.get("commentCount", 0)),
                         "duracion": v["contentDetails"]["duration"], **vistos[v["id"]],
                         "url": f"https://www.youtube.com/shorts/{v['id']}"})
    vids.sort(key=lambda x: -x["visitas_dia"])
    dest = RAIZ / "explicado" / "tendencias"; dest.mkdir(parents=True, exist_ok=True)
    hoy = ahora.date().isoformat()
    (dest / f"{hoy}.json").write_text(json.dumps(vids, ensure_ascii=False, indent=1))
    lin = [f"# Tendencias {hoy} (Shorts de los últimos {DIAS} días, datos de la API de YouTube)", "",
           "| Visitas/día | Visitas | Idioma | Canal | Título |", "|---|---|---|---|---|"]
    for v in vids[:60]:
        lin.append(f"| {v['visitas_dia']:,} | {v['visitas']:,} | {v['idioma']} | {v['canal']} | [{v['titulo'][:80]}]({v['url']}) |")
    (dest / f"{hoy}.md").write_text("\n".join(lin) + "\n")
    print(f"{len(vids)} vídeos → {dest / (hoy + '.md')}")
    for v in vids[:25]:
        print(f"{v['visitas_dia']:>8}/día {v['visitas']:>10} {v['idioma']} | {v['canal'][:20]:20} | {v['titulo'][:75]}")


if __name__ == "__main__":
    main()
