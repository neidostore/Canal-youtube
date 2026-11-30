# TikTok · solicitud de auditoría para publicar solo

**Objetivo:** que cada Short aprobado en Telegram se publique **solo** en TikTok a la misma hora que en YouTube.
Para eso TikTok tiene que aprobar la app «Shock Mental Autopilot» con **Direct Post** (scope `video.publish`).
Sin auditoría, TikTok solo deja publicar como «Solo yo» (privado), así que no hay atajo.

**Qué ya está hecho (30-nov-2026):**
- Ficha de Telegram con la pantalla que exige TikTok antes de publicar: cuenta de destino, vídeo y texto,
  «¿Quién puede verlo?» sin opción marcada, comentarios/dúo/stitch sin marcar, contenido comercial
  («Tu marca» / «Contenido de marca» con su etiqueta), enlace a la Confirmación de uso de música y aviso de que
  TikTok tarda unos minutos en procesarlo. Respeta el límite de duración de la cuenta y lo que el creador tenga desactivado.
- El PC publica a la hora con exactamente lo elegido (`tiktok.publicar(..., opciones)`), y «Solo YouTube» lo omite.
- Mientras la app no esté aprobada (`modo: inbox`), el vídeo y su texto llegan por Telegram para subirlos con «Crear».

## Paso 1 · Configurar la app (developers.tiktok.com → Manage apps → Shock Mental Autopilot)
1. **Products → Content Posting API:** activar **Direct Post**. Dejar también Login Kit.
2. **Scopes:** `user.info.basic`, `video.upload`, `video.publish`.
3. **App details** (ya están): icono, nombre, categoría «Entertainment», web `https://shockmental-revision.neidostore.workers.dev/`,
   términos `/condiciones`, privacidad `/privacidad`, redirect `/tiktok/callback`.

## Paso 2 · Probar en el sandbox (para grabar el vídeo de demostración)
1. En `~/.canales-youtube/tiktok.json` poner `"modo": "directo"`.
2. Volver a autorizar con el nuevo permiso: `python -m autopilot tiktok conectar` (abrir el enlace con la cuenta de Shock Mental).
3. Con la app sin auditar, TikTok solo permite publicar en **privado** y puede exigir que la cuenta sea privada:
   durante la grabación, pon la cuenta en privado o elige «🔒 Solo yo» en la ficha. Después se vuelve a dejar pública.

## Paso 3 · Vídeo de demostración (1-2 min, grabación de pantalla del móvil)
TikTok quiere ver el flujo completo desde el punto de vista del usuario:
1. (5 s) La app de Telegram abierta en el bot «Shock Mental · Revisión»: llega la ficha de un Short con el vídeo.
2. (15 s) Pulsar **✅ APROBAR Y PUBLICAR** → aparece la pantalla de TikTok: se ve **la cuenta**, el vídeo, el texto,
   la hora y el enlace de la **Confirmación de uso de música**.
3. (20 s) Elegir **quién puede verlo**, marcar **Comentarios**, activar y desactivar **Contenido comercial** para que se
   vean «Tu marca» / «Contenido de marca» y sus etiquetas.
4. (5 s) Pulsar **✅ PUBLICAR EN YOUTUBE Y TIKTOK** → mensaje «Programado».
5. (20 s) A la hora indicada (o con una prueba programada para 5 minutos después), abrir **TikTok** y enseñar el vídeo publicado en el perfil.
6. (opcional) Enseñar «📺 Solo YouTube» para mostrar que el usuario puede no publicar en TikTok.

## Paso 4 · Textos para la solicitud (en inglés; copiar y pegar)
**App description:**
> Shock Mental Autopilot is a private tool used only by the owner of the SHOCK MENTAL channel (curiosities and rankings).
> It prepares short videos and sends each one to the owner on Telegram for review. Only after the owner approves a video,
> chooses its TikTok settings (who can view it, comments/duet/stitch, commercial content disclosure) and accepts TikTok's
> Music Usage Confirmation, the tool publishes that exact video to the owner's own TikTok account at the scheduled time.
> No other users log in to the tool and it does not collect data from viewers.

**Why do you need Content Posting API / video.publish?**
> To publish the owner's approved videos to their own TikTok account at the same time they are published on YouTube,
> with the privacy level and interaction settings the owner selects before each post. The owner always sees the
> destination account, the video and its caption before confirming. Videos are uploaded without watermarks or added branding.

**Why do you need user.info.basic?**
> To show the owner which TikTok account the video will be posted to (nickname) before confirming.

## Paso 5 · Cuando TikTok apruebe
- Dejar `"modo": "directo"` en `tiktok.json` (y la cuenta en público).
- Cada Short aprobado mostrará la pantalla de TikTok en Telegram y se publicará solo a su hora.
- El aviso «📤 Distribución» dirá «TikTok: ✅ publicado».
