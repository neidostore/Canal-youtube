#!/usr/bin/env python3
"""Buscador de nichos: para cada nicho mira los Shorts más vistos del último mes (español e inglés)
y, sobre todo, cuántos CANALES NUEVOS (creados hace poco) están consiguiendo muchas visitas.
Un nicho con canales nuevos que crecen rápido = nicho abierto ahora mismo.
Solo datos reales de la API de YouTube. Gasta ~100 unidades de cuota por búsqueda.
Uso: python3 nichos.py [dias_video=30] [dias_canal_nuevo=180] → explicado/nichos/AAAA-MM-DD.{json,md}"""
import datetime as dt, json, statistics, sys, urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from explorador import RAIZ, api, cliente  # noqa: E402

DIAS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
NUEVO = int(sys.argv[2]) if len(sys.argv) > 2 else 180
NICHOS = {  # nicho: [(consulta, idioma), ...]
    "Curiosidades": [("curiosidades que no sabías", "es"), ("facts you didn't know", "en")],
    "Misterios": [("misterio sin resolver", "es"), ("unsolved mystery", "en")],
    "Historia": [("historia explicada", "es"), ("history explained", "en")],
    "Dinero y negocios": [("cómo se hizo millonario", "es"), ("how he became a millionaire", "en")],
    "Psicología": [("psicología datos curiosos", "es"), ("psychology facts", "en")],
    "Animales": [("animales increíbles", "es"), ("animal facts", "en")],
    "Espacio y ciencia": [("universo espacio curiosidades", "es"), ("space facts", "en")],
    "Estoicismo y motivación": [("estoicismo", "es"), ("stoicism", "en")],
    "Terror animado": [("historia de terror animada", "es"), ("scary story animated", "en")],
    "Cuerpo humano": [("cuerpo humano curiosidades", "es"), ("human body facts", "en")],
    "Fútbol y deporte": [("historia futbolista", "es"), ("football story", "en")],
    "Crimen real": [("caso real crimen", "es"), ("true crime story", "en")],
    "Qué pasaría si": [("qué pasaría si", "es"), ("what if scenario", "en")],
    "Países y geografía": [("países curiosidades", "es"), ("geography facts countries", "en")],
    "Tecnología e IA": [("inteligencia artificial curiosidades", "es"), ("tech facts AI", "en")],
    "Comida": [("origen de la comida curiosidades", "es"), ("food facts origin", "en")],
    "Biblia": [("historia de la biblia", "es"), ("bible story", "en")],
    "Coches": [("coches curiosidades", "es"), ("car facts", "en")],
    "Historias de Reddit": [("historias de reddit", "es"), ("reddit stories", "en")],
    "Trucos y vida": [("trucos de vida", "es"), ("life hacks", "en")],
}


def lotes(xs, n=50):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def main():
    tok = cliente.peticion("youtube-token")["access_token"]
    ahora = dt.datetime.now(dt.UTC)
    desde = (ahora - dt.timedelta(days=DIAS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    encontrados = []  # (nicho, idioma, videoId)
    for nicho, consultas in NICHOS.items():
        for q, lang in consultas:
            try:
                r = api(tok, "search", part="snippet", q=q, type="video", videoDuration="short", order="viewCount",
                        publishedAfter=desde, relevanceLanguage=lang, maxResults=50)
            except urllib.error.HTTPError as e:
                print(f"⚠️ {nicho}/{lang}: {e.code} {e.read()[:200]}"); continue
            encontrados += [(nicho, lang, it["id"]["videoId"]) for it in r.get("items", [])]
            print(f"{nicho} [{lang}]: {len(r.get('items', []))}", flush=True)
    vids = {}
    for b in lotes(sorted({v for _, _, v in encontrados})):
        for v in api(tok, "videos", part="snippet,statistics", id=",".join(b)).get("items", []):
            pub = dt.datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
            vis = int(v["statistics"].get("viewCount", 0))
            vids[v["id"]] = {"titulo": v["snippet"]["title"], "canal_id": v["snippet"]["channelId"],
                            "canal": v["snippet"]["channelTitle"], "visitas": vis,
                            "visitas_dia": round(vis / max(0.5, (ahora - pub).total_seconds() / 86400))}
    canales = {}
    for b in lotes(sorted({v["canal_id"] for v in vids.values()})):
        for c in api(tok, "channels", part="snippet,statistics", id=",".join(b)).get("items", []):
            s = c["statistics"]
            creado = dt.datetime.fromisoformat(c["snippet"]["publishedAt"].replace("Z", "+00:00"))
            nv = max(1, int(s.get("videoCount", 0)))
            canales[c["id"]] = {"nombre": c["snippet"]["title"], "creado": creado.date().isoformat(),
                                "edad_dias": (ahora - creado).days,
                                "subs": None if s.get("hiddenSubscriberCount") else int(s.get("subscriberCount", 0)),
                                "visitas": int(s.get("viewCount", 0)), "videos": int(s.get("videoCount", 0)),
                                "visitas_por_video": int(s.get("viewCount", 0)) // nv,
                                "url": f"https://www.youtube.com/channel/{c['id']}"}
    res = []
    for nicho in NICHOS:
        for lang in ("es", "en"):
            ids = [v for n, l, v in encontrados if n == nicho and l == lang and v in vids]
            if not ids:
                continue
            vd = sorted((vids[i]["visitas_dia"] for i in ids), reverse=True)
            nuevos = {}
            for i in ids:
                c = canales.get(vids[i]["canal_id"])
                if c and c["edad_dias"] <= NUEVO:
                    nuevos.setdefault(vids[i]["canal_id"], {**c, "ejemplo": vids[i]["titulo"],
                                                             "ejemplo_url": f"https://www.youtube.com/shorts/{i}"})
            nuevos = sorted(nuevos.values(), key=lambda c: -c["visitas"])
            fuertes = [c for c in nuevos if c["visitas"] >= 1_000_000]
            res.append({"nicho": nicho, "idioma": lang, "videos": len(ids),
                        "mediana_visitas_dia_top10": int(statistics.median(vd[:10])),
                        "canales_nuevos": len(nuevos), "canales_nuevos_1M": len(fuertes),
                        "visitas_canales_nuevos": sum(c["visitas"] for c in nuevos), "ejemplos": nuevos[:6]})
    res.sort(key=lambda r: (-r["canales_nuevos_1M"], -r["visitas_canales_nuevos"]))
    dest = RAIZ / "explicado" / "nichos"; dest.mkdir(parents=True, exist_ok=True)
    hoy = ahora.date().isoformat()
    (dest / f"{hoy}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    L = [f"# Nichos {hoy}", "", f"Shorts de los últimos {DIAS} días. «Canal nuevo» = creado hace ≤ {NUEVO} días.", "",
         "| Nicho | Idioma | Canales nuevos | Nuevos con ≥1M visitas | Visitas de los nuevos | Mediana visitas/día top 10 |",
         "|---|---|---|---|---|---|"]
    L += [f"| {r['nicho']} | {r['idioma']} | {r['canales_nuevos']} | {r['canales_nuevos_1M']} | "
          f"{r['visitas_canales_nuevos']:,} | {r['mediana_visitas_dia_top10']:,} |" for r in res]
    for r in res[:12]:
        L += ["", f"## {r['nicho']} ({r['idioma']})"]
        L += [f"- [{c['nombre']}]({c['url']}) · creado {c['creado']} · {c['videos']} vídeos · {c['visitas']:,} visitas · "
              f"{c['subs'] if c['subs'] is not None else '?'} subs · ej.: [{c['ejemplo'][:70]}]({c['ejemplo_url']})"
              for c in r["ejemplos"]]
    (dest / f"{hoy}.md").write_text("\n".join(L) + "\n")
    print("\n".join(L[:len(res) + 5]))


if __name__ == "__main__":
    main()
