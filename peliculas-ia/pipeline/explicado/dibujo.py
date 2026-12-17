"""Dibujo vectorial (pycairo) de los personajes y fondos del formato «explicado».
Estilo propio de Neido: cuerpos de gominola, cabezas grandes, contorno oscuro grueso,
mejillas, ojos con brillo y acento amarillo. Todo es código: los personajes son siempre iguales."""
import math, random
import cairo

TINTA = (0.11, 0.10, 0.15)
W, H = 1080, 1920


def hexa(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))


def rellena_y_traza(ctx, color, ancho=10):
    ctx.set_source_rgb(*hexa(color) if isinstance(color, str) else color)
    ctx.fill_preserve()
    ctx.set_source_rgb(*TINTA)
    ctx.set_line_width(ancho)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.stroke()


def rect_redondo(ctx, x, y, w, h, r):
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 3 * math.pi / 2)
    ctx.close_path()


def elipse(ctx, cx, cy, rx, ry):
    ctx.save(); ctx.translate(cx, cy); ctx.scale(rx, ry)
    ctx.arc(0, 0, 1, 0, 2 * math.pi); ctx.restore()


def tubo(ctx, puntos, color, grosor=30):
    """Brazo o pierna: línea gruesa con contorno."""
    for g, c in ((grosor + 18, TINTA), (grosor, hexa(color))):
        ctx.set_source_rgb(*c); ctx.set_line_width(g)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.move_to(*puntos[0])
        if len(puntos) == 3:
            ctx.curve_to(*puntos[1], *puntos[1], *puntos[2])
        else:
            for p in puntos[1:]:
                ctx.line_to(*p)
        ctx.stroke()


# ---------- expresiones ----------
EXPR = {
    #            cejas (ángulo, altura)  boca (curva)  párpado  pupila escala
    "normal":   dict(ceja=0, alt=0, curva=0.25, parp=0, pup=1.0),
    "feliz":    dict(ceja=-0.12, alt=-8, curva=0.9, parp=0, pup=1.0),
    "triste":   dict(ceja=0.35, alt=4, curva=-0.6, parp=0.25, pup=1.0),
    "enfadado": dict(ceja=-0.45, alt=12, curva=-0.5, parp=0.15, pup=0.9),
    "sorpresa": dict(ceja=0.0, alt=-26, curva=0.0, parp=0, pup=0.7),
    "chulo":    dict(ceja=-0.1, alt=6, curva=0.5, parp=0.5, pup=1.0),
    "duda":     dict(ceja=0.25, alt=-10, curva=-0.15, parp=0.1, pup=1.0, asim=True),
    "miedo":    dict(ceja=0.4, alt=-18, curva=-0.4, parp=0, pup=0.6),
}

# ---------- poses de brazos: (hombro→codo→mano) relativos, para brazo derecho; el izquierdo se refleja
POSES = {
    "abajo":    [(0, 0), (40, 150), (55, 300)],
    "arriba":   [(0, 0), (90, -120), (110, -280)],
    "jarra":    [(0, 0), (120, 110), (30, 200)],
    "señala":   [(0, 0), (170, -20), (330, -40)],
    "cabeza":   [(0, 0), (120, -150), (20, -290)],
    "cruzados": [(0, 0), (60, 150), (-150, 140)],
    "mano_up":  [(0, 0), (130, 60), (150, -110)],
}


def personaje(ctx, spec, est, t=0.0):
    """Dibuja con origen en los pies (0,0). Altura ≈ 1050 px a escala 1.
    spec: piel, ropa, pantalon, pelo, pelo_color, extra (bigote/gafas/gorra)
    est: expr, boca (0..1 apertura), parpadeo (0..1), brazos (izq, der), mira (-1..1)"""
    e = EXPR.get(est.get("expr", "normal"), EXPR["normal"])
    piel, ropa = spec["piel"], spec["ropa"]
    bi, bd = est.get("brazos", ("abajo", "abajo"))
    hx, hy = 165, -610               # hombro derecho
    cab_y = -840
    sacude = est.get("sacude", 0)
    if bd == "saluda":
        bd = "mano_up"
    # piernas
    for s in (-1, 1):
        tubo(ctx, [(s * 70, -300), (s * 72, -40)], spec.get("pantalon", "#3b4a6b"), 34)
        elipse(ctx, s * 88, -22, 52, 26); rellena_y_traza(ctx, spec.get("zapato", "#2a2733"), 9)
    # brazos detrás si cruzados no (los dibujamos después del cuerpo)
    # cuerpo de gominola
    rect_redondo(ctx, -205, -680, 410, 420, 150)
    rellena_y_traza(ctx, ropa, 11)
    # cuello de la camiseta
    ctx.arc(0, -678, 62, 0.15 * math.pi, 0.85 * math.pi)
    ctx.set_source_rgb(*TINTA); ctx.set_line_width(8); ctx.stroke()
    if spec.get("corbata"):
        ctx.move_to(0, -640); ctx.line_to(-24, -600); ctx.line_to(0, -470); ctx.line_to(24, -600); ctx.close_path()
        rellena_y_traza(ctx, spec["corbata"], 7)
    # brazos
    ola = math.sin(t * 9) * 25 if est.get("brazos", ("", ""))[1] == "saluda" else 0
    for s, pose in ((-1, bi), (1, bd)):
        p = POSES.get(pose, POSES["abajo"])
        pts = [(s * (hx + x), hy + y + (ola if (s == 1 and i == 2) else 0)) for i, (x, y) in enumerate(p)]
        if pose == "cruzados":
            pts = [(s * hx, hy), (s * (hx + 40), hy + 150), (-s * 120, hy + 150 - (s + 1) * 10)]
        tubo(ctx, pts, ropa, 44)
        ctx.arc(pts[-1][0], pts[-1][1], 32, 0, 2 * math.pi); rellena_y_traza(ctx, piel, 9)
    # cabeza
    ctx.save(); ctx.translate(0, cab_y); ctx.rotate(est.get("ladeo", 0) + sacude)
    pelo_detras(ctx, spec)
    elipse(ctx, 0, 0, 215, 205); rellena_y_traza(ctx, piel, 11)
    # orejas
    for s in (-1, 1):
        elipse(ctx, s * 212, 10, 32, 40); rellena_y_traza(ctx, piel, 9)
    elipse(ctx, 0, 0, 205, 196); ctx.set_source_rgb(*hexa(piel)); ctx.fill()
    pelo_delante(ctx, spec)
    cara(ctx, spec, e, est)
    ctx.restore()
    for s, pose in ((-1, bi), (1, bd)):   # manos en la cabeza: por delante del pelo
        if pose == "cabeza":
            x, y = POSES["cabeza"][-1]
            ctx.arc(s * (hx + x), hy + y, 32, 0, 2 * math.pi); rellena_y_traza(ctx, piel, 9)


def pelo_detras(ctx, spec):
    est, col = spec.get("pelo", "corto"), spec.get("pelo_color", "#3a2a22")
    if est == "melena":
        rect_redondo(ctx, -245, -150, 490, 420, 140); rellena_y_traza(ctx, col, 11)
    if est == "coleta":
        elipse(ctx, 0, -230, 70, 60); rellena_y_traza(ctx, col, 10)


def pelo_delante(ctx, spec):
    est, col = spec.get("pelo", "corto"), spec.get("pelo_color", "#3a2a22")
    if est in ("corto", "melena", "coleta"):
        ctx.move_to(-212, -10)
        ctx.curve_to(-230, -190, -80, -250, 30, -235)
        ctx.curve_to(170, -225, 240, -130, 212, -10)
        ctx.curve_to(150, -150, 40, -160, -40, -175)
        ctx.curve_to(-90, -120, -160, -100, -212, -10)
        ctx.close_path(); rellena_y_traza(ctx, col, 10)
    elif est == "rizos":
        for i in range(11):
            a = math.pi + i * math.pi / 10
            elipse(ctx, 200 * math.cos(a), -40 + 190 * math.sin(a), 62, 58); rellena_y_traza(ctx, col, 9)
        elipse(ctx, 0, -150, 170, 70); ctx.set_source_rgb(*hexa(col)); ctx.fill()
    elif est == "tupe":
        ctx.move_to(-205, -20); ctx.curve_to(-220, -210, 60, -330, 200, -200)
        ctx.curve_to(260, -150, 225, -60, 208, -20)
        ctx.curve_to(120, -150, -60, -140, -205, -20); ctx.close_path(); rellena_y_traza(ctx, col, 10)
    if spec.get("sombrero"):
        elipse(ctx, 0, -150, 300, 58); rellena_y_traza(ctx, spec["sombrero"], 10)
        ctx.move_to(-150, -160); ctx.curve_to(-170, -330, -40, -360, 0, -300)
        ctx.curve_to(40, -360, 170, -330, 150, -160); ctx.close_path(); rellena_y_traza(ctx, spec["sombrero"], 10)
        ctx.rectangle(-152, -205, 304, 34); ctx.set_source_rgb(*TINTA); ctx.fill()
    if spec.get("gorra"):
        ctx.move_to(-205, -60); ctx.curve_to(-200, -280, 200, -280, 205, -60); ctx.close_path()
        rellena_y_traza(ctx, spec["gorra"], 10)
        rect_redondo(ctx, -60, -85, 330, 48, 24); rellena_y_traza(ctx, spec["gorra"], 9)


def cara(ctx, spec, e, est):
    mira = est.get("mira", 0) * 12
    parp = max(e["parp"], est.get("parpadeo", 0))
    for s in (-1, 1):
        ex, ey = s * 78, 5
        ctx.save()
        elipse(ctx, ex, ey, 46, 54 * (1 - parp) + 3)
        rellena_y_traza(ctx, "#ffffff", 8)
        if parp < 0.85:
            elipse(ctx, ex, ey, 46, 54 * (1 - parp) + 3); ctx.clip()
            r = 22 * e["pup"]
            ctx.arc(ex + mira, ey + 6, r, 0, 2 * math.pi); ctx.set_source_rgb(*TINTA); ctx.fill()
            ctx.arc(ex + mira + r * 0.35, ey + 6 - r * 0.4, r * 0.32, 0, 2 * math.pi); ctx.set_source_rgb(1, 1, 1); ctx.fill()
        ctx.restore()
        if parp > 0.1:  # párpado
            ctx.move_to(ex - 50, ey - 54 * (1 - parp) + 2); ctx.line_to(ex + 50, ey - 54 * (1 - parp) + 2)
            ctx.set_source_rgb(*TINTA); ctx.set_line_width(8); ctx.stroke()
        # ceja
        ang = e["ceja"] * s * (-1 if (e.get("asim") and s < 0) else 1)
        ctx.save(); ctx.translate(ex, ey - 82 + e["alt"]); ctx.rotate(ang)
        ctx.move_to(-38, 0); ctx.line_to(38, 0); ctx.set_source_rgb(*TINTA)
        ctx.set_line_width(15); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke(); ctx.restore()
        # mejilla
        elipse(ctx, s * 128, 82, 34, 20); ctx.set_source_rgba(1, 0.45, 0.45, 0.35); ctx.fill()
    if spec.get("gafas"):
        for s in (-1, 1):
            ctx.arc(s * 78, 5, 66, 0, 2 * math.pi); ctx.set_source_rgb(*TINTA); ctx.set_line_width(9); ctx.stroke()
        ctx.move_to(-12, 0); ctx.line_to(12, 0); ctx.stroke()
    # nariz
    ctx.move_to(-6, 40); ctx.curve_to(-30, 80, 10, 92, 18, 78)
    ctx.set_source_rgb(*TINTA); ctx.set_line_width(7); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    if spec.get("bigote"):
        ctx.move_to(0, 100); ctx.curve_to(-40, 80, -100, 100, -110, 130); ctx.curve_to(-60, 115, -20, 122, 0, 112)
        ctx.curve_to(20, 122, 60, 115, 110, 130); ctx.curve_to(100, 100, 40, 80, 0, 100)
        rellena_y_traza(ctx, spec.get("pelo_color", "#3a2a22"), 6)
    # boca
    ab = est.get("boca", 0)
    by = 138 if spec.get("bigote") else 125
    if e is EXPR["sorpresa"] or est.get("expr") == "sorpresa":
        ab = max(ab, 0.55)
    if ab > 0.08:
        ancho = 62 + 10 * e["curva"]
        alto = 14 + 62 * ab
        ctx.move_to(-ancho, by - 6 * e["curva"])
        ctx.curve_to(-ancho * 0.6, by + alto * (1.2 + e["curva"] * 0.3), ancho * 0.6, by + alto * (1.2 + e["curva"] * 0.3), ancho, by - 6 * e["curva"])
        ctx.curve_to(ancho * 0.5, by - 10 + alto * 0.15 * min(0, e["curva"]), -ancho * 0.5, by - 10, -ancho, by - 6 * e["curva"])
        ctx.close_path(); rellena_y_traza(ctx, "#7a2630", 8)
        # lengua
        ctx.save(); ctx.move_to(-ancho, by); ctx.curve_to(-ancho * 0.6, by + alto * 1.2, ancho * 0.6, by + alto * 1.2, ancho, by)
        ctx.close_path(); ctx.clip()
        elipse(ctx, 0, by + alto * 0.95, ancho * 0.55, alto * 0.35); ctx.set_source_rgb(*hexa("#e2626e")); ctx.fill(); ctx.restore()
    else:
        c = e["curva"] * 38
        ctx.move_to(-48, by); ctx.curve_to(-20, by + c, 20, by + c, 48, by)
        ctx.set_source_rgb(*TINTA); ctx.set_line_width(11); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()


# ---------- fondos ----------
def degradado(ctx, a, b, y0=0, y1=H):
    g = cairo.LinearGradient(0, y0, 0, y1); g.add_color_stop_rgb(0, *hexa(a)); g.add_color_stop_rgb(1, *hexa(b))
    ctx.rectangle(0, y0, W, y1 - y0); ctx.set_source(g); ctx.fill()


def fondo(ctx, nombre, t=0.0):
    if nombre == "salon":
        degradado(ctx, "#3d3a6b", "#2b2850", 0, 1380)
        degradado(ctx, "#6b4a3a", "#4e3529", 1380, H)
        for i in range(8):  # tablas del suelo
            ctx.move_to(0, 1380 + i * 80); ctx.line_to(W, 1380 + i * 80)
        ctx.set_source_rgba(0, 0, 0, 0.15); ctx.set_line_width(4); ctx.stroke()
        # ventana nocturna
        rect_redondo(ctx, 600, 330, 360, 420, 18); rellena_y_traza(ctx, "#1d2a55", 12)
        random.seed(3)
        for _ in range(14):
            x, y = 620 + random.random() * 320, 350 + random.random() * 380
            ctx.arc(x, y, 3 + 2 * abs(math.sin(t * 2 + x)), 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 0.85, 0.9); ctx.fill()
        ctx.move_to(780, 330); ctx.line_to(780, 750); ctx.move_to(600, 540); ctx.line_to(960, 540)
        ctx.set_source_rgb(*TINTA); ctx.set_line_width(10); ctx.stroke()
        # cuadro
        rect_redondo(ctx, 110, 380, 260, 300, 10); rellena_y_traza(ctx, "#f3ead6", 10)
        ctx.arc(240, 530, 80, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#f2b84b")); ctx.fill()
        # sofá
        rect_redondo(ctx, -40, 1120, 460, 300, 60); rellena_y_traza(ctx, "#4b5fa8", 10)
    elif nombre == "oficina":
        degradado(ctx, "#e9e3d3", "#d8cfba", 0, 1400)
        degradado(ctx, "#a8805c", "#8c6a4b", 1400, H)
        rect_redondo(ctx, 90, 300, 420, 520, 14); rellena_y_traza(ctx, "#bfe3f2", 12)
        for i, h in enumerate((260, 380, 200, 330, 240)):
            ctx.rectangle(110 + i * 80, 800 - h, 66, h); ctx.set_source_rgb(*hexa("#8fb4c9")); ctx.fill()
        ctx.move_to(300, 300); ctx.line_to(300, 820); ctx.set_source_rgb(*TINTA); ctx.set_line_width(10); ctx.stroke()
        rect_redondo(ctx, 640, 380, 330, 120, 10); rellena_y_traza(ctx, "#7a5a3f", 9)
        rect_redondo(ctx, 640, 560, 330, 120, 10); rellena_y_traza(ctx, "#7a5a3f", 9)
        for i in range(5):
            rect_redondo(ctx, 660 + i * 60, 400 + (i % 2) * 10, 44, 92 - (i % 2) * 10, 6)
            rellena_y_traza(ctx, ["#d9534f", "#f2b84b", "#4b8fd9", "#5bb06a", "#9b6bd9"][i], 6)
        rect_redondo(ctx, 600, 1250, 600, 70, 14); rellena_y_traza(ctx, "#7a5a3f", 10)
    elif nombre == "noche":
        degradado(ctx, "#141a45", "#2c2468")
        random.seed(7)
        for _ in range(70):
            x, y = random.random() * W, random.random() * 1300
            ctx.arc(x, y, 2 + 2.5 * abs(math.sin(t * 1.5 + x * 0.3)), 0, 2 * math.pi); ctx.set_source_rgba(1, 1, 1, 0.85); ctx.fill()
        for i in range(14):
            h = 250 + (i * 137) % 380
            ctx.rectangle(i * 80 - 10, 1520 - h, 84, h + 400); ctx.set_source_rgb(*hexa("#1c1838")); ctx.fill()
            for j in range(0, h - 60, 70):
                if (i * 7 + j) % 3:
                    ctx.rectangle(i * 80 + 12, 1520 - h + 40 + j, 18, 26); ctx.set_source_rgba(1, 0.85, 0.4, 0.7); ctx.fill()
    elif nombre == "escenario":
        degradado(ctx, "#5b2340", "#2d1022")
        for x in (200, 540, 880):
            g = cairo.LinearGradient(x, 0, x, 1500)
            g.add_color_stop_rgba(0, 1, 0.95, 0.7, 0.35); g.add_color_stop_rgba(1, 1, 0.95, 0.7, 0)
            ctx.move_to(x - 40, 0); ctx.line_to(x + 40, 0); ctx.line_to(x + 260, 1500); ctx.line_to(x - 260, 1500)
            ctx.close_path(); ctx.set_source(g); ctx.fill()
        degradado(ctx, "#6a4630", "#4c3020", 1500, H)
    elif nombre == "oeste":
        degradado(ctx, "#f6b26b", "#fbe3a3", 0, 1350)
        ctx.arc(760, 520, 170, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#fff1c1")); ctx.fill()
        for x0, h, c in ((-100, 420, "#d98b5f"), (420, 300, "#c97a52"), (760, 480, "#d98b5f")):
            ctx.move_to(x0, 1350); ctx.line_to(x0 + 120, 1350 - h); ctx.line_to(x0 + 380, 1350 - h); ctx.line_to(x0 + 500, 1350)
            ctx.close_path(); rellena_y_traza(ctx, c, 10)
        degradado(ctx, "#e8b97a", "#d29b5c", 1350, H)
        for cx, cy, e in ((140, 1330, 1.0), (980, 1300, 0.8)):
            ctx.save(); ctx.translate(cx, cy); ctx.scale(e, e)
            rect_redondo(ctx, -40, -330, 80, 330, 40); rellena_y_traza(ctx, "#5fa35a", 10)
            rect_redondo(ctx, -130, -250, 60, 140, 30); rellena_y_traza(ctx, "#5fa35a", 9)
            rect_redondo(ctx, 70, -290, 60, 120, 30); rellena_y_traza(ctx, "#5fa35a", 9)
            ctx.restore()
    elif nombre == "taller":
        degradado(ctx, "#cfe0d8", "#b5cbc1", 0, 1400)
        degradado(ctx, "#9c7b5b", "#7d6046", 1400, H)
        for i, c in enumerate(("#3b5ba5", "#2f4a87", "#4d6fbf", "#d9a441")):
            rect_redondo(ctx, 90 + i * 130, 380, 110, 520, 12); rellena_y_traza(ctx, c, 9)
        rect_redondo(ctx, 640, 560, 340, 200, 14); rellena_y_traza(ctx, "#fdf6e3", 10)
        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(64)
        ctx.move_to(680, 685); ctx.set_source_rgb(*TINTA); ctx.show_text("SASTRE")
        rect_redondo(ctx, 560, 1240, 640, 80, 14); rellena_y_traza(ctx, "#7a5a3f", 10)
    else:  # liso
        g = cairo.RadialGradient(540, 900, 50, 540, 900, 1200)
        g.add_color_stop_rgb(0, *hexa("#3b2f63")); g.add_color_stop_rgb(1, *hexa("#17122b"))
        ctx.rectangle(0, 0, W, H); ctx.set_source(g); ctx.fill()


# ---------- elementos ----------
def cartel(ctx, texto, cx, cy, escala=1.0, tam=150):
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala, escala)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(tam)
    ext = ctx.text_extents(texto)
    w, h = ext.width + 110, tam * 1.25
    ctx.save(); ctx.translate(10, 14); rect_redondo(ctx, -w / 2, -h / 2, w, h, 34)
    ctx.set_source_rgba(0, 0, 0, 0.3); ctx.fill(); ctx.restore()
    rect_redondo(ctx, -w / 2, -h / 2, w, h, 34); rellena_y_traza(ctx, "#ffffff", 12)
    ctx.move_to(-ext.width / 2 - ext.x_bearing, -ext.height / 2 - ext.y_bearing)
    ctx.set_source_rgb(*TINTA); ctx.show_text(texto)
    ctx.restore()


def burbujas(ctx, cx, cy, t, signos="?!?!"):
    for i, s in enumerate(signos):
        a = math.pi * (1.1 + 0.8 * i / max(1, len(signos) - 1))
        x, y = cx + 340 * math.cos(a), cy - 60 + 300 * math.sin(a) + 14 * math.sin(t * 3 + i)
        for dx, dy, r in ((-30, 8, 50), (25, -6, 56), (0, 20, 48)):
            ctx.new_sub_path(); ctx.arc(x + dx, y + dy, r, 0, 2 * math.pi)
        ctx.set_source_rgb(*hexa("#4a4560")); ctx.fill()
        ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        ctx.set_font_size(72); e = ctx.text_extents(s)
        ctx.move_to(x - e.width / 2 - e.x_bearing, y + e.height / 2); ctx.set_source_rgb(*hexa("#ffd23f")); ctx.show_text(s)


def billetes(ctx, t, n=14):
    random.seed(11)
    for i in range(n):
        x0 = random.random() * W; v = 300 + random.random() * 300; f = random.random()
        y = ((t * v + f * 2200) % 2300) - 200
        x = x0 + 60 * math.sin(t * 2 + i)
        ctx.save(); ctx.translate(x, y); ctx.rotate(math.sin(t * 3 + i) * 0.6)
        rect_redondo(ctx, -80, -42, 160, 84, 10); rellena_y_traza(ctx, "#7bc47f", 7)
        ctx.arc(0, 0, 24, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#4e9a54")); ctx.fill()
        ctx.restore()


def bombilla(ctx, cx, cy, t):
    brillo = 0.5 + 0.5 * abs(math.sin(t * 4))
    for r in (150, 115):
        ctx.arc(cx, cy, r, 0, 2 * math.pi); ctx.set_source_rgba(1, 0.9, 0.3, 0.12 * brillo); ctx.fill()
    ctx.arc(cx, cy, 80, 0, 2 * math.pi); rellena_y_traza(ctx, "#ffe066", 10)
    rect_redondo(ctx, cx - 38, cy + 66, 76, 60, 10); rellena_y_traza(ctx, "#9aa1ad", 8)
    for i in range(8):
        a = i * math.pi / 4
        ctx.move_to(cx + 105 * math.cos(a), cy + 105 * math.sin(a)); ctx.line_to(cx + 140 * math.cos(a), cy + 140 * math.sin(a))
    ctx.set_source_rgb(*hexa("#ffd23f")); ctx.set_line_width(12); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()


def vaqueros(ctx, cx, cy, t, escala=1.0, resalta=True, remaches=True):
    """Unos vaqueros vistos de frente con el bolsillo pequeño resaltado."""
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala, escala)
    ctx.move_to(-230, -300); ctx.line_to(230, -300); ctx.line_to(260, 380); ctx.line_to(40, 380)
    ctx.line_to(0, -60); ctx.line_to(-40, 380); ctx.line_to(-260, 380); ctx.close_path()
    rellena_y_traza(ctx, "#3d5f9e", 12)
    rect_redondo(ctx, -232, -300, 464, 70, 8); rellena_y_traza(ctx, "#35558f", 10)
    ctx.arc(0, -265, 16, 0, 2 * math.pi); rellena_y_traza(ctx, "#d9a441", 6)
    for s in (-1, 1):   # bolsillos delanteros
        ctx.move_to(s * 225, -228); ctx.curve_to(s * 160, -150, s * 110, -160, s * 90, -228)
        ctx.set_source_rgb(*hexa("#f2b84b")); ctx.set_line_width(7); ctx.stroke()
    # bolsillito
    rect_redondo(ctx, 120, -215, 80, 74, 8); rellena_y_traza(ctx, "#35558f", 8)
    ctx.rectangle(126, -209, 68, 62); ctx.set_source_rgba(1, 0.8, 0.3, 0.0); ctx.fill()
    if remaches:
        for x, y in ((122, -213), (198, -213)):
            ctx.arc(x, y, 9, 0, 2 * math.pi); rellena_y_traza(ctx, "#e0b04a", 5)
    if resalta:
        r = 95 + 10 * math.sin(t * 6)
        ctx.arc(160, -178, r, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#ffd23f")); ctx.set_line_width(14); ctx.stroke()
    ctx.restore()


def reloj(ctx, cx, cy, t, escala=1.0):
    """Reloj de bolsillo que se balancea colgado de su cadena."""
    ang = 0.35 * math.sin(t * 2.4)
    ctx.save(); ctx.translate(cx, cy - 330 * escala); ctx.rotate(ang); ctx.scale(escala, escala)
    ctx.move_to(0, 0); ctx.line_to(0, 210); ctx.set_source_rgb(*hexa("#c9a13b")); ctx.set_line_width(10)
    ctx.set_dash([18, 8]); ctx.stroke(); ctx.set_dash([])
    ctx.arc(0, 220, 26, 0, 2 * math.pi); rellena_y_traza(ctx, "#e0b04a", 8)
    ctx.arc(0, 360, 140, 0, 2 * math.pi); rellena_y_traza(ctx, "#e0b04a", 12)
    ctx.arc(0, 360, 112, 0, 2 * math.pi); rellena_y_traza(ctx, "#fffaf0", 8)
    for i in range(12):
        a = i * math.pi / 6
        ctx.move_to(92 * math.cos(a), 360 + 92 * math.sin(a)); ctx.line_to(104 * math.cos(a), 360 + 104 * math.sin(a))
    ctx.set_source_rgb(*TINTA); ctx.set_line_width(6); ctx.stroke()
    for l, a in ((60, t * 0.5), (85, t * 6)):
        ctx.move_to(0, 360); ctx.line_to(l * math.sin(a), 360 - l * math.cos(a))
        ctx.set_line_width(9); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.restore()


def flecha(ctx, x0, y0, x1, y1, t):
    """Flecha curva amarilla que señala algo (con pequeño latido)."""
    k = 1 + 0.06 * math.sin(t * 6)
    mx, my = (x0 + x1) / 2 + 80, (y0 + y1) / 2 - 80
    for g, c in ((34, TINTA), (20, hexa("#ffd23f"))):
        ctx.move_to(x0, y0); ctx.curve_to(mx, my, mx, my, x1, y1)
        ctx.set_source_rgb(*c); ctx.set_line_width(g * k); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    a = math.atan2(y1 - my, x1 - mx)
    ctx.save(); ctx.translate(x1, y1); ctx.rotate(a); ctx.scale(k, k)
    ctx.move_to(30, 0); ctx.line_to(-40, -40); ctx.line_to(-40, 40); ctx.close_path()
    rellena_y_traza(ctx, "#ffd23f", 9); ctx.restore()


# ---------- explicado-002: gasolinera, coche, indicador, lluvia ----------
def surtidor(ctx, cx, cy, escala=1.0):
    """Surtidor de gasolina con su manguera (cy = base en el suelo)."""
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala, escala)
    rect_redondo(ctx, -110, -560, 220, 560, 20); rellena_y_traza(ctx, "#d9534f", 11)
    rect_redondo(ctx, -75, -500, 150, 110, 12); rellena_y_traza(ctx, "#1d2a55", 8)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(52)
    ctx.move_to(-48, -428); ctx.set_source_rgb(*hexa("#7CFC9A")); ctx.show_text("1,6")
    rect_redondo(ctx, -60, -340, 120, 70, 10); rellena_y_traza(ctx, "#fdf6e3", 7)
    ctx.move_to(110, -300); ctx.curve_to(220, -260, 200, -80, 150, -40)
    ctx.set_source_rgb(*TINTA); ctx.set_line_width(18); ctx.stroke()
    rect_redondo(ctx, 125, -90, 50, 90, 10); rellena_y_traza(ctx, "#2f3642", 7)
    ctx.restore()


def gasolinera(ctx, t=0.0, lluvia=False):
    if lluvia:
        degradado(ctx, "#5d6b7c", "#8a97a6", 0, 1350)
    else:
        degradado(ctx, "#7ec8f0", "#cfeefc", 0, 1350)
    degradado(ctx, "#8b8f98", "#6d717a", 1350, H)
    # marquesina
    ctx.rectangle(-20, 180, W + 40, 130); rellena_y_traza(ctx, "#f2b84b", 12)
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(78)
    e = ctx.text_extents("GASOLINERA"); ctx.move_to(540 - e.width / 2 - e.x_bearing, 272)
    ctx.set_source_rgb(*TINTA); ctx.show_text("GASOLINERA")
    for x in (70, 1010):
        ctx.rectangle(x - 22, 310, 44, 1050); rellena_y_traza(ctx, "#c9cdd4", 9)
    # isleta y surtidor
    rect_redondo(ctx, 340, 1300, 400, 70, 12); rellena_y_traza(ctx, "#b8bcc4", 9)
    surtidor(ctx, 540, 1310, 0.9)
    for i in range(6):   # líneas del suelo
        ctx.move_to(0, 1450 + i * 90); ctx.line_to(W, 1450 + i * 90)
    ctx.set_source_rgba(1, 1, 1, 0.12); ctx.set_line_width(5); ctx.stroke()


def lluvia(ctx, t, n=90):
    random.seed(21)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for _ in range(n):
        x0 = random.random() * (W + 300); v = 1500 + random.random() * 900; f = random.random()
        y = ((t * v + f * 2200) % 2200) - 150
        x = x0 - (y + 150) * 0.15
        ctx.move_to(x, y); ctx.line_to(x - 9, y + 60)
        ctx.set_source_rgba(0.85, 0.92, 1, 0.55); ctx.set_line_width(6); ctx.stroke()


def coche(ctx, cx, cy, t, escala=1.0, color="#4b8fd9", tapa="derecha", resalta=False):
    """Coche visto de lado, mirando a la derecha. tapa: 'derecha' = tapa visible en este lado;
    'oculta' = no se ve (está en el otro lado). cy = suelo."""
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala, escala)
    # carrocería
    ctx.move_to(-380, -80); ctx.line_to(-380, -200); ctx.curve_to(-370, -230, -340, -240, -300, -240)
    ctx.line_to(-200, -240); ctx.line_to(-120, -360); ctx.line_to(140, -360); ctx.line_to(240, -240)
    ctx.line_to(360, -225); ctx.curve_to(395, -215, 400, -190, 400, -160); ctx.line_to(400, -80); ctx.close_path()
    rellena_y_traza(ctx, color, 12)
    # ventanillas
    ctx.move_to(-175, -245); ctx.line_to(-110, -335); ctx.line_to(0, -335); ctx.line_to(0, -245); ctx.close_path()
    rellena_y_traza(ctx, "#bfe3f2", 8)
    ctx.move_to(25, -245); ctx.line_to(25, -335); ctx.line_to(130, -335); ctx.line_to(205, -245); ctx.close_path()
    rellena_y_traza(ctx, "#bfe3f2", 8)
    # faros
    rect_redondo(ctx, 360, -205, 36, 34, 8); rellena_y_traza(ctx, "#ffe066", 6)
    rect_redondo(ctx, -380, -200, 26, 40, 6); rellena_y_traza(ctx, "#d9534f", 6)
    ctx.move_to(10, -235); ctx.line_to(10, -100); ctx.set_source_rgb(*TINTA); ctx.set_line_width(6); ctx.stroke()
    # tapa del depósito (atrás)
    if tapa == "derecha":
        rect_redondo(ctx, -300, -215, 64, 58, 10); rellena_y_traza(ctx, "#2f3642" if False else color, 7)
        ctx.arc(-268, -186, 13, 0, 2 * math.pi); ctx.set_source_rgb(*TINTA); ctx.fill()
        if resalta:
            r = 70 + 8 * math.sin(t * 6)
            ctx.arc(-268, -186, r, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#ffd23f")); ctx.set_line_width(12); ctx.stroke()
    # ruedas
    for x in (-230, 250):
        ctx.arc(x, -80, 78, 0, 2 * math.pi); rellena_y_traza(ctx, "#2b2b33", 10)
        ctx.arc(x, -80, 32, 0, 2 * math.pi); rellena_y_traza(ctx, "#c9cdd4", 6)
    ctx.restore()


def indicador(ctx, cx, cy, t, escala=1.0, lado="izquierda", resalta=True, nivel=0.15):
    """Indicador de gasolina del salpicadero con el surtidor y la flechita del lado del depósito."""
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala, escala)
    ctx.arc(0, 0, 330, 0, 2 * math.pi); rellena_y_traza(ctx, "#1b1d26", 14)
    ctx.arc(0, 0, 300, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#252836")); ctx.fill()
    a0, a1 = math.pi * 0.8, math.pi * 0.2 + 2 * math.pi  # de E (izq) a F (der) por arriba
    for i in range(9):
        a = a0 + (a1 - a0) * i / 8
        r1 = 220 if i % 2 else 200
        ctx.move_to(260 * math.cos(a), 260 * math.sin(a)); ctx.line_to(r1 * math.cos(a), r1 * math.sin(a))
        ctx.set_source_rgb(*((1, 0.35, 0.3) if i == 0 else (1, 1, 1))); ctx.set_line_width(12 if i % 2 == 0 else 7); ctx.stroke()
    ctx.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD); ctx.set_font_size(70)
    for txt, a in (("E", a0), ("F", a1)):
        e = ctx.text_extents(txt)
        ctx.move_to(160 * math.cos(a) - e.width / 2 - e.x_bearing, 160 * math.sin(a) + e.height / 2)
        ctx.set_source_rgb(1, 1, 1); ctx.show_text(txt)
    # aguja
    a = a0 + (a1 - a0) * (nivel + 0.02 * math.sin(t * 3))
    ctx.move_to(0, 0); ctx.line_to(240 * math.cos(a), 240 * math.sin(a))
    ctx.set_source_rgb(*hexa("#ff6b4a")); ctx.set_line_width(14); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.arc(0, 0, 30, 0, 2 * math.pi); rellena_y_traza(ctx, "#ff6b4a", 7)
    # icono surtidor
    ctx.save(); ctx.translate(-10, 205)
    rect_redondo(ctx, -42, -60, 70, 110, 8); ctx.set_source_rgb(1, 1, 1); ctx.fill()
    rect_redondo(ctx, -30, -48, 46, 34, 4); ctx.set_source_rgb(*hexa("#252836")); ctx.fill()
    ctx.move_to(28, -40); ctx.line_to(52, -30); ctx.line_to(52, 30); ctx.set_source_rgb(1, 1, 1); ctx.set_line_width(9); ctx.stroke()
    ctx.restore()
    # flechita
    s = -1 if lado == "izquierda" else 1
    bx = (-115 if s < 0 else 105)
    k = 1 + (0.15 * math.sin(t * 7) if resalta else 0)
    ctx.save(); ctx.translate(bx, 205); ctx.scale(k * s, k)
    ctx.move_to(-28, -24); ctx.line_to(14, 0); ctx.line_to(-28, 24); ctx.close_path()
    ctx.set_source_rgb(*hexa("#ffd23f") if resalta else (1, 1, 1)); ctx.fill()
    ctx.restore()
    if resalta:
        r = 58 + 6 * math.sin(t * 6)
        ctx.arc(bx, 205, r, 0, 2 * math.pi); ctx.set_source_rgb(*hexa("#ffd23f")); ctx.set_line_width(10); ctx.stroke()
    ctx.restore()


def memo(ctx, cx, cy, t, escala=1.0):
    """Hoja de nota con un cochecito dibujado visto desde arriba y la tapa abierta."""
    ctx.save(); ctx.translate(cx, cy); ctx.rotate(-0.06 + 0.02 * math.sin(t * 2)); ctx.scale(escala, escala)
    rect_redondo(ctx, -230, -300, 460, 600, 14); rellena_y_traza(ctx, "#fdf6e3", 11)
    for i in range(6):
        ctx.move_to(-180, -220 + i * 46); ctx.line_to(180 - (i % 3) * 50, -220 + i * 46)
    ctx.set_source_rgba(0.2, 0.2, 0.3, 0.35); ctx.set_line_width(8); ctx.stroke()
    # coche desde arriba
    rect_redondo(ctx, -70, 60, 140, 200, 40); rellena_y_traza(ctx, "#ffffff", 8)
    rect_redondo(ctx, -50, 100, 100, 50, 10); rellena_y_traza(ctx, "#bfe3f2", 6)
    ctx.move_to(70, 200); ctx.line_to(115, 180); ctx.line_to(115, 225); ctx.line_to(70, 235)
    ctx.set_source_rgb(*hexa("#d9534f")); ctx.set_line_width(8); ctx.stroke()
    ctx.restore()


# ---------- explicado-003: cerebro ----------
def cerebro(ctx, cx, cy, t, escala=1.0, brillo=True):
    """Cerebro rosa con circunvoluciones; late suavemente y puede tener un destello de 'familiaridad'."""
    k = 1 + 0.03 * math.sin(t * 3)
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala * k, escala * k)
    if brillo:
        for r, a in ((330, 0.10), (280, 0.16)):
            ctx.arc(0, 0, r, 0, 2 * math.pi); ctx.set_source_rgba(1, 0.85, 0.3, a * (0.6 + 0.4 * abs(math.sin(t * 2.5)))); ctx.fill()
    ctx.move_to(-240, 40)
    ctx.curve_to(-280, -120, -170, -230, -40, -215)
    ctx.curve_to(60, -260, 230, -210, 250, -60)
    ctx.curve_to(290, 40, 220, 150, 120, 150)
    ctx.curve_to(80, 200, -20, 190, -60, 150)
    ctx.curve_to(-170, 190, -260, 130, -240, 40); ctx.close_path()
    rellena_y_traza(ctx, "#f4a7b9", 12)
    ctx.move_to(0, -210); ctx.curve_to(-20, -120, 30, -40, 0, 150)
    for pts in (((-200, -60), (-140, -120), (-90, -60)), ((-210, 60), (-150, 10), (-90, 80)),
                ((60, -150), (120, -90), (180, -140)), ((70, 20), (140, -30), (210, 30)), ((-150, -170), (-100, -130), (-60, -175))):
        ctx.move_to(*pts[0]); ctx.curve_to(*pts[1], *pts[1], *pts[2])
    ctx.set_source_rgb(*hexa("#c76e86")); ctx.set_line_width(10); ctx.set_line_cap(cairo.LINE_CAP_ROUND); ctx.stroke()
    ctx.restore()


def cama(ctx, cx, cy, t, escala=1.0):
    """Cama vista de lado, con almohada y edredón (cy = suelo)."""
    ctx.save(); ctx.translate(cx, cy); ctx.scale(escala, escala)
    rect_redondo(ctx, -380, -420, 60, 420, 20); rellena_y_traza(ctx, "#8a5a3c", 10)   # cabecero
    rect_redondo(ctx, -340, -200, 700, 120, 24); rellena_y_traza(ctx, "#a86e48", 10)  # estructura
    for x in (-320, 320):
        ctx.rectangle(x - 15, -90, 30, 90); rellena_y_traza(ctx, "#6e472f", 8)
    rect_redondo(ctx, -320, -270, 660, 90, 30); rellena_y_traza(ctx, "#f4f1ea", 10)   # colchón
    elipse(ctx, -220, -300, 95, 50); rellena_y_traza(ctx, "#ffffff", 10)               # almohada
    rect_redondo(ctx, -110, -300, 450, 130, 40); rellena_y_traza(ctx, "#4b8fd9", 10)  # edredón
    ctx.restore()


def hamburguesa(ctx, cx, cy, t, escala=1.0):
    """Hamburguesa que bota un poco."""
    ctx.save(); ctx.translate(cx, cy + 12 * math.sin(t * 5)); ctx.scale(escala, escala)
    ctx.move_to(-200, 70); ctx.line_to(200, 70); ctx.curve_to(200, 130, -200, 130, -200, 70); rellena_y_traza(ctx, "#e0a050", 10)
    rect_redondo(ctx, -215, 20, 430, 50, 25); rellena_y_traza(ctx, "#6b3b22", 10)     # carne
    ctx.move_to(-210, 20)
    for i in range(9):
        ctx.line_to(-210 + i * 52 + 26, 50); ctx.line_to(-210 + (i + 1) * 52, 20)
    ctx.close_path(); rellena_y_traza(ctx, "#ffd23f", 8)                             # queso
    ctx.move_to(-210, 10); ctx.curve_to(-120, -20, 120, -20, 210, 10); ctx.line_to(210, 25); ctx.line_to(-210, 25)
    ctx.close_path(); rellena_y_traza(ctx, "#5cc46a", 8)                             # lechuga
    ctx.move_to(-205, 5); ctx.curve_to(-200, -170, 200, -170, 205, 5); ctx.close_path(); rellena_y_traza(ctx, "#e8a04a", 10)
    random.seed(5)
    for _ in range(9):
        elipse(ctx, -140 + random.random() * 280, -100 + random.random() * 70, 9, 5); ctx.set_source_rgb(1, 0.95, 0.8); ctx.fill()
    ctx.restore()


def alucinaciones(ctx, t, n=6):
    """Figuras transparentes que flotan y ondulan: lo que 'ves' sin dormir."""
    random.seed(11)
    for i in range(n):
        x0, y0 = 120 + random.random() * 840, 300 + random.random() * 900
        x, y = x0 + 60 * math.sin(t * 0.9 + i), y0 + 40 * math.cos(t * 1.3 + i * 2)
        a = 0.4 + 0.2 * math.sin(t * 2 + i)
        ctx.save(); ctx.translate(x, y); ctx.scale(1 + 0.08 * math.sin(t * 3 + i), 1)
        ctx.move_to(-70, 60); ctx.curve_to(-80, -110, 80, -110, 70, 60)
        for k in range(4):
            ctx.line_to(70 - (k + 0.5) * 35, 85 if k % 2 == 0 else 55)
        ctx.close_path(); ctx.set_source_rgba(0.85, 0.8, 1, a); ctx.fill()
        for ox in (-25, 25):
            elipse(ctx, ox, -20, 11, 15); ctx.set_source_rgba(0.15, 0.1, 0.3, a * 2); ctx.fill()
        ctx.restore()
