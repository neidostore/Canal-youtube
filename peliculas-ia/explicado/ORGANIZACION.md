# Neido Studio · Organización del formato «explicado» (Shorts animados)

> Aprobado por el propietario el 12/12/2026: **3 vídeos por semana**, el **Explorador elige el tema**,
> revisión por **Telegram** (@NeidoStudioRevisionBot) y publicación tras su ✅.
> Sustituye a la propuesta de 22 agentes (07-productora-agentes.md) para este formato: aquí no hace falta GPU.

## Estilo
- Vertical 1080x1920, 40-60 s. Dibujo vectorial propio hecho con código (`pipeline/explicado/dibujo.py`):
  personajes de cuerpo de gominola, cabeza grande, contorno oscuro, acento amarillo.
- Voz del narrador: **Azure es-ES-AlvaroNeural**, velocidad +12 % (elegida por el propietario).
- Subtítulos grandes palabra a palabra (la palabra que suena, en amarillo). Música original (`pipeline/musica/curiosidad.py`) y efectos sintetizados.
- Motor: `python3 pipeline/explicado/render.py producciones/<carpeta>` lee `guion.json` y deja `salida/video.mp4` (unos 20-40 s de cálculo).

## Puestos (cada uno es Claude con estas instrucciones)
| # | Puesto | Qué hace | Herramienta |
|---|---|---|---|
| 1 | **Explorador de tendencias** | Busca Shorts recientes (es + en) y ordena por visitas/día. Detecta temas, títulos y formatos que funcionan. Propone 3 historias no contadas aún por nosotros. | `pipeline/explicado/explorador.py` → `explicado/tendencias/` |
| 2 | **Verificador** | Comprueba cada dato en ≥2 fuentes fiables (web oficial, enciclopedia, prensa seria). Lo que no se confirma, se quita. | búsqueda web |
| 3 | **Guionista** | 40-60 s. Gancho en la primera frase (pregunta o dato chocante), frases cortas, final con pregunta para comentarios. Palabras propias, nunca copiadas. | `guion.json` |
| 4 | **Animador** | Escenas, personajes, carteles y objetos. Si la historia necesita un fondo u objeto nuevo, lo dibuja en `dibujo.py`. | `render.py` |
| 5 | **SEO** | Título (≤70 car., con gancho), descripción con fuentes, etiquetas. Categoría 27 (Educación). | `datos.json` |
| 6 | **Control de calidad** | Hoja de fotogramas: texto que no tape caras, carteles que no se pisen, sincronía voz-subtítulo, datos = fuentes. Si falla, se corrige antes de enviar. | ffmpeg |
| 7 | **Propietario (director)** | Revisa en Telegram: ✅ aprobar · ✏️ cambios (texto o audio) · ❌ descartar. | Telegram |
| 8 | **Publicador** | Si hay ✅: sube a YouTube privado con publicación programada en el siguiente hueco libre. | `bot/cliente.py subir` |
| 9 | **Analista** | (cuando haya vídeos publicados) mira visitas/retención de los nuestros y ajusta temas y ganchos. | API de YouTube |

## Orden de temas
`explicado/temas.json`: los tipos se intercalan (mente → invento/negocio → objeto → misterio). Se produce el primer tema "pendiente" (y se marca "hecho"), salvo que el Explorador encuentre ese día algo claramente mejor; en ese caso se explica en la nota de Telegram y el tema de la lista espera. Los temas virales que encuentre el Explorador se añaden respetando el intercalado. El propietario puede cambiar el orden o añadir temas por Telegram (/idea).

## Reglas fijas
- **Nada se publica sin ✅ del propietario.** Nunca público directo: siempre privado + `publishAt`.
- Sin datos inventados. Toda cifra o fecha, con fuente en la descripción.
- Se copian temas, formatos y técnicas de los canales que funcionan; **nunca** guiones literales, personajes, dibujos, música, nombres o logos ajenos (además YouTube penaliza el contenido reutilizado).
- No repetir historias: `explicado/historial.json`.
- Evitar temas que dañen a personas reales, salud con consejos médicos, o «hazte rico rápido».

## Calendario
- Producción: **lunes, miércoles y viernes** por la mañana (tarea programada) → el vídeo llega a Telegram.
- Publicación: el mismo día a las **20:00 (hora de Madrid)** si se aprueba antes de las 18:00; si no, el siguiente hueco libre L/X/V 20:00.
- Revisión de respuestas en Telegram: cada 2 horas de 9:00 a 23:00 (los cambios tardan como mucho ese tiempo).

## Entorno
La sesión programada necesita: `fluidsynth`, `fluid-soundfont-gm`, `pycairo`, `mido` (script de preparación del entorno),
claves en el proxy (Azure, bot) y la rama de trabajo `ccr-00644e8b-14b4ji`.
