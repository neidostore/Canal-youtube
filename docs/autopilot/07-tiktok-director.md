# Departamento de TikTok y servicio local (coste 0 €)

## Jerarquía
Gerente (dueño, aprueba en Telegram) → CEO → **TikTok Growth Director** (`autopilot/tiktok_director.py`,
reglas en `autopilot/agentes/tiktok_director.md`) → Responsable de TikTok (`tiktok.py` + `distribucion.py`, solo ejecuta).
Su par es el YouTube Algorithm Master: se comunican con `para_algoritmo`, sin duplicar funciones.

## Flujo de un Short
1. `director.producir` monta el vídeo y `tiktok_preparar.preparar` lo registra en `tiktok_contenidos`: formato 9:16,
   códecs h264/aac, duración, peso, fps, que sea nuestro archivo (sin marca de agua) y que no sea un duplicado (SHA-256).
   El original nunca se modifica.
2. La ficha de Telegram enseña esas comprobaciones y el texto previsto para TikTok.
3. Botones: **APROBAR YOUTUBE + TIKTOK**, **SOLO YOUTUBE**, **SOLO TIKTOK**, **SOLICITAR CAMBIOS**, **RECHAZAR**.
   Cada botón lleva la versión del vídeo: el de una versión anterior no vale, y tras aprobar el vídeo deja de estar en
   revisión (no se puede aprobar dos veces).
4. `publicaciones` tiene una fila por plataforma. Un reintento de TikTok nunca toca YouTube.
   «Solo TikTok» deja YouTube en `omitido` y no sube nada a YouTube.
5. A la hora prevista, `distribucion` vuelve a comprobar el vídeo (si no es apto: `bloqueado` + aviso) y:
   - modo `inbox` (actual): manda el vídeo y el texto por Telegram para subirlo con «+ Crear»
     (los borradores de la app sandbox no llegan);
   - modo `directo`: solo cuando TikTok audite la app (sin auditoría publica en privado, SELF_ONLY).
   Vídeos de más de 64 MB se suben por trozos.

## Métricas
`tiktok_director.recoger` (una vez al día) usa la Display API oficial (`/v2/video/list/`, permiso `video.list`).
Sin ese permiso no se guarda nada ni se inventa nada. Para activarlo:
1. developers.tiktok.com → tu app → añadir el producto **Display API** (permiso `video.list`).
2. `python -m autopilot tiktok conectar` y autorizar de nuevo.

## Servicio local (Programador de tareas de Windows, sin Claude Code)
| Tarea | Cada | Hace |
|---|---|---|
| ShockMental-Autopilot-Ciclo | 2 h (y 3 min tras iniciar sesión) | sincroniza con Telegram, planifica, produce, copia diaria de la BD |
| ShockMental-Autopilot-Distribuir | 10 min | publica/manda lo aprobado cuando llega su hora |
| shockmental-autopilot-cerebro (tarea de Claude) | 9:00 y 17:00 | agentes de IA (guiones, verificación, TikTok Director…) |

- Si el PC estaba apagado, la tarea se ejecuta al volver (StartWhenAvailable).
- Candados con PID: nunca dos procesos iguales; un candado de un proceso muerto no bloquea.
- Sin Internet: reintentos a los 15, 30, 60 y 120 s; si sigue sin red, se salta la vuelta sin error.
- 3 fallos seguidos → aviso por Telegram; otro aviso cuando se recupera.
- Copias diarias en `~/.canales-youtube/copias/` (14 días). Logs recortados a 5 MB.

## Órdenes
```
python -m autopilot estado      # estado del servicio, TikTok, publicaciones, errores
python -m autopilot copia       # copia de la base de datos ahora
python -m autopilot ciclo       # una vuelta a mano
```
Parar: Programador de tareas → deshabilitar las dos tareas `ShockMental-Autopilot-*` (o
`Disable-ScheduledTask ShockMental-Autopilot-Ciclo`). Reanudar: `Enable-ScheduledTask`.

## Pruebas
`python -m autopilot.pruebas.test_tiktok` (sin red y sin publicar).
