# Neido Studio · Organización del formato «explicado» (Shorts animados)

> Aprobado por el propietario el 12/12/2026: **3 vídeos por semana** (desde el 21/12: **1 al día**), el **Explorador elige el tema**,
> revisión por **Telegram** (@NeidoStudioRevisionBot) y publicación tras su ✅.
> Sustituye a la propuesta de 22 agentes (07-productora-agentes.md) para este formato. Desde el 17/12 las imágenes se generan con la GPU gratuita de Kaggle.

> ⚠️ **AVISO PARA LA TAREA DE PRODUCCIÓN (17/12/2026, aprobado por el propietario):** desde el 18/12 todo vídeo nuevo se hace en
> **estilo cine** y del **nicho «¿Qué pasa en tu cuerpo si…?»**. Si las instrucciones de la tarea programada dicen
> «formato de explicado-003» o «dibujos nuevos en dibujo.py», están desfasadas: usa el formato de
> `producciones/explicado-004-sin-dormir/guion.json` (con `"prota"` e `"imagenes"` en cada plano), genera las imágenes con
> `python3 peliculas-ia/pipeline/explicado/imagenes.py <carpeta>` (Kaggle, ≈15 min; la clave la pone el proxy, no hace falta `~/.kaggle`)
> y después `render.py`. Haz commit también de `img/`. Si falta Pillow: `pip install pillow`.
> **NUNCA hagas el vídeo con el estilo antiguo de dibujo** (el propietario lo rechaza). `imagenes.py` ya espera y reintenta solo si Kaggle se bloquea (hasta ~4 h). Si aun así falla, vuelve a ejecutarlo (solo rehace lo que falta) y, si sigue sin ir, avisa al propietario con `cliente.py mensaje` y no envíes vídeo ese día.

> ⚠️ **CAMBIOS DEL 21/12/2026 (aprobados por el propietario; mandan sobre cualquier instrucción anterior):**
> - **Duración 25-35 s** (≈60-80 palabras, 6-8 planos). Nada de 50 s.
> - **Gancho visual en el segundo 0:** el primer plano es la imagen MÁS impactante del vídeo (el momento clave: el estornudo, el rayo, la alucinación…) con un `"cartel"` grande de 2-4 palabras, y la primera frase ≤ 8 palabras que prometa algo («Esto pasa si aguantas un estornudo»). Nada de presentaciones.
> - Usa efectos animados cuando la imagen no muestre la acción (`"efectos_img"`: «estornudo» = chorro de gotitas + ¡ACHÍS!, «presion» = pulso rojo con flechas; ver `producciones/explicado-005-aguantar-estornudo/guion.json`).
> - **Un vídeo al día.** La fecha de publicación la calcula `python3 peliculas-ia/pipeline/explicado/hueco.py --reservar` según `explicado/publicacion.json` (por defecto cada día a las 20:00; si `inmediato_restantes` > 0, se publica a los 10 minutos como prueba).

## Nicho (desde el 17/12/2026)
**«¿Qué pasa en tu cuerpo si…?»**: cuerpo humano y mente, elegido con datos de canales nuevos que crecen (`explicado/nichos/`, `pipeline/explicado/nichos.py`).

## Estilo «cine» (aprobado el 17/12/2026; sustituye al dibujo vectorial)
- Vertical 1080x1920, 25-35 s. **Imágenes 3D tipo película de animación** generadas gratis en la GPU T4 de Kaggle (SDXL):
  `python3 pipeline/explicado/imagenes.py producciones/<carpeta>` (≈30 s por imagen, ≈15 min por vídeo).
- Cada plano de `guion.json` lleva `"imagenes": [prompt en inglés, ...]`: **una imagen distinta cada 2-3 s** (2 por plano normal, 3 si dura ≥7 s).
  `{prota}` = descripción fija del protagonista en `"prota"` (misma ropa en todo el vídeo, para que se reconozca). Opcional `"tiembla": true` (tensión) y `"cartel"` (DÍA 1, cifras…).
- Por defecto el `"prota"` es el protagonista del canal (el de la foto de perfil): "a young man with messy brown hair, big expressive green eyes and a green hoodie".
- El `"prota"` NO puede parecerse a personajes famosos (p. ej. nada de chica pelirroja de pelo rizado = Mérida de «Brave», ni melena negra + gafas + jersey naranja/amarillo = Vilma de Scooby-Doo, ni princesas, superhéroes o personajes de películas): rasgos corrientes y una prenda de color propia. Revisa las imágenes también con esto en mente.
- Prompts: escena concreta y visual, emoción exagerada, nada de texto dentro de la imagen, nunca personas reales ni marcas ni logos.
- Ejemplo de referencia: `producciones/explicado-004-sin-dormir/guion.json`.
- El motor añade zoom/desplazamiento, destello y «whoosh» en cada corte y oscurece abajo para leer los subtítulos.
- Control de calidad: mirar TODAS las imágenes (hoja con ffmpeg); si una sale deforme (manos, caras raras) o no encaja con lo que dice la voz, borrarla de `img/` (pNN_K.jpg), cambiar el prompt o `"semilla"` y volver a ejecutar `imagenes.py` (solo rehace las que faltan).
- El estilo antiguo de dibujo vectorial (`dibujo.py`) ya NO se usa para vídeos nuevos (rechazado por el propietario el 22-23/12).
- Voz del narrador: **Azure es-ES-AlvaroNeural**, velocidad +12 % (elegida por el propietario).
- Subtítulos grandes palabra a palabra (la palabra que suena, en amarillo). Música original (`pipeline/musica/curiosidad.py`) y efectos sintetizados.
- Motor: `python3 pipeline/explicado/render.py producciones/<carpeta>` lee `guion.json` y deja `salida/video.mp4` (unos 20-40 s de cálculo).

## Puestos (cada uno es Claude con estas instrucciones)
| # | Puesto | Qué hace | Herramienta |
|---|---|---|---|
| 1 | **Explorador de tendencias** | Busca Shorts recientes (es + en) y ordena por visitas/día. Detecta temas, títulos y formatos que funcionan. Propone 3 historias no contadas aún por nosotros. | `pipeline/explicado/explorador.py` → `explicado/tendencias/` |
| 2 | **Verificador** | Comprueba cada dato en ≥2 fuentes fiables (web oficial, enciclopedia, prensa seria). Lo que no se confirma, se quita. | búsqueda web |
| 3 | **Guionista** | 25-35 s. Gancho visual en el segundo 0 (la imagen más impactante + cartel) y primera frase ≤ 8 palabras, frases cortas, final con pregunta para comentarios. Palabras propias, nunca copiadas. | `guion.json` |
| 4 | **Animador** | Escribe los prompts de imagen de cada plano (estilo cine), genera las imágenes en Kaggle y monta el vídeo. | `imagenes.py` + `render.py` |
| 5 | **SEO** | Título (≤70 car., con gancho), descripción con fuentes, etiquetas. Categoría 27 (Educación). | `datos.json` |
| 6 | **Control de calidad** | Hoja de fotogramas: texto que no tape caras, carteles que no se pisen, sincronía voz-subtítulo, datos = fuentes. Si falla, se corrige antes de enviar. | ffmpeg |
| 7 | **Propietario (director)** | Revisa en Telegram: ✅ aprobar · ✏️ cambios (texto o audio) · ❌ descartar. | Telegram |
| 8 | **Publicador** | Si hay ✅: sube a YouTube privado con publicación programada en el siguiente hueco libre. | `bot/cliente.py subir` |
| 9 | **Analista** | (cuando haya vídeos publicados) mira visitas/retención de los nuestros y ajusta temas y ganchos. | API de YouTube |

## Orden de temas
`explicado/temas.json`: se intercalan cuerpo → mente (nicho «¿Qué pasa en tu cuerpo si…?»). Se produce el primer tema "pendiente" (y se marca "hecho"), salvo que el Explorador encuentre ese día algo claramente mejor; en ese caso se explica en la nota de Telegram y el tema de la lista espera. Los temas virales que encuentre el Explorador se añaden respetando el intercalado. El propietario puede cambiar el orden o añadir temas por Telegram (/idea).

## Reglas fijas
- **Nada se publica sin ✅ del propietario.** Nunca público directo: siempre privado + `publishAt`.
- Sin datos inventados. Toda cifra o fecha, con fuente en la descripción.
- Se copian temas, formatos y técnicas de los canales que funcionan; **nunca** guiones literales, personajes, dibujos, música, nombres o logos ajenos (además YouTube penaliza el contenido reutilizado).
- No repetir historias: `explicado/historial.json`.
- Evitar temas que dañen a personas reales, salud con consejos médicos, o «hazte rico rápido».

## Calendario
- Producción: **todos los días** a las 9:23 (tarea programada) → el vídeo llega a Telegram.
- Publicación: la decide `pipeline/explicado/hueco.py` con `explicado/publicacion.json` (cada día a las **20:00, hora de Madrid**, en el siguiente hueco libre; o al momento si hay «inmediatos» de prueba).
- Revisión de respuestas en Telegram: cada 2 horas de 9:00 a 23:00 (los cambios tardan como mucho ese tiempo).

## Entorno
La sesión programada necesita: `fluidsynth`, `fluid-soundfont-gm`, `pycairo`, `mido` (script de preparación del entorno),
claves en el proxy (Azure, bot) y la rama de trabajo `ccr-00644e8b-14b4ji`.
