# Neido Studio · Productora autónoma con 22 agentes (arquitectura y plan por fases)

> Estado: **propuesta pendiente de aprobación del propietario** (02/12/2026). No se programa nada hasta el visto bueno.
> Encargo original: mensaje del propietario del 02/12/2026 ("PROYECTO: PRODUCTORA AUDIOVISUAL AUTÓNOMA CON INTELIGENCIA ARTIFICIAL").

## 1. Punto de partida (lo que ya existe y funciona, comprobado)
| Pieza | Estado real |
|---|---|
| Bot de Telegram @NeidoStudioRevisionBot | ✅ instalado en Cloudflare Workers (gratis, 24 h) — falta conectarlo al flujo |
| Subida a YouTube por API | ✅ subida privada probada (25/11). Pendiente: comprobar `publishAt` |
| Imágenes (SDXL / RealVisXL + IP-Adapter) | ✅ en Colab (GPU T4 gratis). Kaggle: cola de GPU poco fiable |
| Movimiento (Wan 2.2 TI2V-5B) | ✅ en Colab, ~10-20 min por plano |
| Labios (LatentSync 1.5) | ⏳ preparado, falta una ejecución correcta |
| Voces | ✅ Azure AI Speech, plan gratuito F0 (Colombia, México, España; voces HD con emoción) |
| Música | ✅ composición propia en MIDI + FluidSynth; himnos de dominio público |
| Montaje | ✅ `montar.py`: horizontal 2,39:1 con cortinilla y vertical 9:16 para Shorts |
| GPU automática sin intervención | ❌ No hay GPU gratis, fiable y manejable por programa sin tarjeta. Colab exige pulsar un botón |

## 2. Límites reales que condicionan el diseño (no se simulan)
1. **GPU**: Colab gratis solo se lanza a mano (un toque desde el móvil). Kaggle se lanza por API, pero su cola puede tardar días. Modal se maneja por API, pero exige tarjeta (30 $/mes gratis; el exceso se cobra). El PC con Windows depende de su tarjeta gráfica, aún sin auditar.
2. **"Cerebro" de los agentes** (escribir ideas, guiones, prompts, revisar calidad): necesita un modelo de lenguaje. Hay tres opciones (ver §4).
3. **TikTok**: su API de publicación exige que TikTok apruebe la app. Sin esa aprobación, solo deja publicar en privado. Hasta entonces, el sistema prepara el vídeo y el texto, y el propietario lo sube.
4. **YouTube**: para comentarios, miniaturas y estadísticas hacen falta permisos (scopes) que el bot aún no tiene: `youtube.force-ssl` y `yt-analytics.readonly`. Se piden una vez, con autorización del propietario.
5. **Calidad máxima a coste cero**: el techo actual es el de Wan 2.2 5B a ~480-512 px y LatentSync a 256 px. Subir de nivel (Kling, GPU de pago) solo con autorización del Director financiero y del propietario.

## 3. Arquitectura
```
                         PROPIETARIO (Telegram: APROBAR · RECHAZAR · CAMBIOS · VER · PUBLICAR)
                                              ▲ │
                         ┌────────────────────┘ ▼
   Cloudflare Worker "neido-bot" (24 h, gratis) ── cola de decisiones y notificaciones
                                              ▲ │
                                              │ ▼
   ORQUESTADOR (Python)  ← Agente 1 CEO + Agente 2 Director ejecutivo
     · máquina de estados del flujo de 22 pasos por proyecto
     · SQLite: proyectos, tareas, artefactos, decisiones, registro de cada agente, costes
     · reintentos, recuperación de trabajos interrumpidos, bloqueos (publicar = solo con aprobación)
        │
        ├─ Agentes de "pensamiento" (LLM + plantilla de rol + lista de comprobación)
        │    3 Dir. creativo · 4 Guionista · 5 Tendencias · 6 Personajes · 7 Continuidad
        │    8 Dir. cinematográfico · 9 Dir. fotografía · 13 Algoritmo · 14 Community · 15 SEO
        │    16 Miniaturas (concepto) · 18 Analista · 19 Monetización · 20 Calidad · 22 Finanzas
        │
        └─ Agentes "herramienta" (código determinista, sustituible por configuración)
             10 Supervisor IA → backends de GPU: Colab | Kaggle | PC local | (Modal, si se autoriza)
             11 Editor → montar.py (FFmpeg)       12 Sonido → Azure TTS, música, LatentSync
             16 Miniaturas (render) · 17 TikTok (versión vertical) · 21 Automatización (vigilante)
```
Principios:
- **Un agente = un rol con permisos acotados**, su plantilla (`agentes/<rol>.md`), sus entradas y salidas en SQLite y su propio registro. Los agentes no se llaman entre sí: escriben en el tablero y el Director ejecutivo enruta. El CEO resuelve conflictos.
- **Herramientas intercambiables**: cada etapa (imagen, vídeo, voz, labios, música, montaje) es un "proveedor" configurable. Si uno falla, el Supervisor IA prueba el siguiente.
- **Puertas del propietario** (bloqueantes): elegir idea, aprobar guion, aprobar película final, PUBLICAR, cualquier gasto.
- **Nada de estadísticas inventadas**: el Analista solo usa datos de la API de YouTube; si faltan, lo dice.

## 4. Decisiones que debe tomar el propietario
| Decisión | Opciones | Recomendación |
|---|---|---|
| Dónde vive el orquestador | (a) PC Windows encendido 24 h · (b) nube gratis: GitHub Actions + Cloudflare, sin depender del PC | (b) si el PC no tiene una GPU potente; (a) si la tiene |
| Cerebro de los agentes | (a) Claude, en sesiones programadas de esta cuenta (sin coste extra) · (b) Gemini API, plan gratuito · (c) modelo local, si el PC lo permite | (a) ya funciona hoy; (b) como respaldo |
| GPU | Colab (un toque) · Kaggle (automático, lento) · PC local · Modal (tarjeta) | Colab + Kaggle ya; PC local según auditoría |

## 5. Plan por fases (cada fase se prueba antes de pasar a la siguiente)
| Fase | Qué se construye | Prueba de que funciona |
|---|---|---|
| **0. Auditoría** | Hardware del PC (GPU, RAM, disco), herramientas instaladas, inventario de lo ya hecho, decisiones del §4 | Informe con datos reales del PC |
| **1. Núcleo** | Carpetas, SQLite, orquestador (CEO + Director ejecutivo), registro, recuperación, definición de los 22 roles | Un proyecto de prueba recorre los 22 pasos con agentes "de mentira", se corta a mitad y se reanuda solo |
| **2. Telegram** | Conectar el bot: propuestas, avances, alertas y botones APROBAR / RECHAZAR / CAMBIOS / VER / PUBLICAR. Publicar bloqueado sin aprobación | Recibes una propuesta de prueba, pulsas y el sistema reacciona |
| **3. Creativo** | Tendencias (API de YouTube), Director creativo, Guionista, Personajes, Continuidad, Dir. cinematográfico y de fotografía | 3 propuestas reales en Telegram; eliges una y llega el guion con su planificación |
| **4. Producción** | Integrar imágenes, vídeo, voces, labios, música y montaje como proveedores; vigilante de GPU (Colab/Kaggle) | Un episodio completo producido desde el guion aprobado |
| **5. Calidad y empaquetado** | Responsable de calidad (revisión de fotogramas, audio, derechos), Miniaturas, SEO | Informe de calidad + 3 miniaturas + título y descripción |
| **6. Distribución** | Publicación en YouTube solo tras PUBLICAR; versión vertical y paquete para TikTok | Vídeo publicado tras tu botón; paquete de TikTok listo |
| **7. Análisis y mejora** | Analista, Algoritmo, Community, Monetización, Finanzas: informes semanales y lecciones guardadas | Primer informe semanal con datos reales |

Primera producción del sistema: **La familia Frutero, episodio 1** (en curso a mano).
