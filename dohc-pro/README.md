# DOHC PRO · MÁQUINAS. POTENCIA. ADRENALINA.

Canal de entretenimiento del motor (antes "Neido Studio", cuenta neidostore). **Independiente de Shock Mental**: no comparte archivos, agentes ni automatizaciones con él.

## Estado (28/12/2026)
- Fase 1 (auditoría y plan): hecha y aprobada.
- Neido Studio: 12 vídeos antiguos **borrados** de YouTube con autorización del propietario. Tareas automáticas de Neido **pausadas**.
- Fase 2 (identidad): **logo CERRADO = F** (racing: DOHC rojo biselado + tacómetro + franja de cuadros con PRO; inspirado en una referencia del propietario, sin copiarla). `marca/final/logo_dohc_pro.png`, foto de perfil `marca/final/perfil_800.png` = versión mejorada por el propietario (`perfil_original_propietario.jpg`, 28/12; la v1 generada por programa queda en `perfil_800_v1.png`). Pendiente: banner, marca de agua, miniaturas, intro/outro.
- Gemini: módulo `pipeline/gemini_img.py` listo pero **desactivado** (sin nivel gratuito para imágenes; ver `pipeline/gemini_config.json`). Pendiente: decisión de gasto + clave como network secret (cabecera `x-goog-api-key`, host `generativelanguage.googleapis.com`).

## Reglas
- No publicar nada sin ✅ del propietario. No borrar sin autorización.
- No inventar datos técnicos: cada dato con 2 fuentes.
- Sin material audiovisual sin licencia clara (licencia y autor registrados por clip).
- Imágenes IA: nunca presentadas como fotos reales; sin logotipos de fabricantes inventados; si un modelo concreto sale mal, usar foto/vídeo real con licencia.
- Tipografías: Google Fonts (licencia OFL) en `marca/fuentes/`.
- Colores: negro #0A0A0C, rojo #E1121E, blanco metálico #EEF0F3, gris titanio #80848A.

## Canal (28/12/2026)
- ✅ Nombre: DOHC PRO (cambiado por el propietario). ✅ Banner, marca de agua, descripción, palabras clave, país ES (puestos por API).
- ⏳ Foto de perfil: la sube el propietario (`marca/final/perfil_800.png`).
- ⏳ @usuario sigue siendo @neidostudio: YouTube bloquea el cambio 14 días (hasta ~11/01/2027). Objetivo: @dohcpro (libre el 28/12; alternativas @dohc_pro, @dohcprotv).


## Regla de contenido (28/12/2026, del propietario)
- **A partir de ahora, vídeos con IMÁGENES REALES**: carreras, pruebas de motores, motos y coches. La animación técnica solo como apoyo puntual.
- **Formato estrella: REPORTAJES DE MOTORES.** Mezcla permitida: vídeo y sonido reales con licencia + imágenes nuestras + imágenes creadas por IA como APOYO.
  **Imágenes ESPECÍFICAS (regla del propietario):** si se nombra un modelo (CBR 600, Aventador…), sale ESE modelo real. Fotos por modelo de Wikimedia Commons (categorías por modelo), revisadas a ojo una a una; si no coincide, se rechaza.
  **Debe prevalecer lo original, auténtico y verdadero**: la mayor parte del tiempo en pantalla es material real; lo de IA es puntual, nunca se presenta como foto o vídeo real de un modelo concreto (se rotula «Recreación» cuando pueda confundirse) y los datos van siempre contrastados con fuentes.
- Toda imagen y sonido sale de `biblioteca/registro.jsonl` (fuente, autor, licencia y revisión visual aprobada). Nada generado por IA como imagen principal.

## Publicados
- 28/12/2026 · Short 001 «¿Qué significa DOHC?» · https://youtube.com/shorts/r0zoL6EMBDg · programado 19:00 (Madrid)
- 01/01/2027 · Short 003 «Atmosférico vs turbo» · https://youtube.com/shorts/DkR5vLzsF8I
- 31/12/2026 · Short 002 «V8 vs V10 vs V12» (canal nuevo) · https://youtube.com/shorts/rmwz4zH5oM0 · prueba limpia (vídeo inédito)

## Canal de prueba / posible definitivo (30/12/2026)
- Canal nuevo **DOHC PRO** (cuenta de marca de neidostore): UC99XZwwqOmL-9ryUKAsOy-w · **@dohcpro** · conexión del bot `canal=prueba`.
- Motivo: el canal antiguo (UCk-Xzf0pmSA8_FOOcTwV0yA) dejó el Short 001 en 3 visualizaciones en 41 h.
- 30/12: el canal antiguo queda OCULTO por el propietario (renombrado «borrad»). El bot sube por defecto al nuevo (config.json canal_youtube=prueba).
- Prueba: el mismo Short 001 subido al canal nuevo (https://youtube.com/shorts/-ju6I2PNeRw, publicado 30/12 14:12 UTC). Comparar a las 24-48 h.
- Marca aplicada por API: banner B, descripción, palabras clave, país, marca de agua. Foto de perfil: la pone el propietario (la API no lo permite).

## Temas (propietario, 30/12)
- Reportajes de motores; carreras de superdeportivos y de motos; «un poco de todo del motor».
- Carreras ILEGALES: solo como tema informativo (historia, consecuencias), sin glorificarlas ni usar vídeos sin licencia; YouTube restringe o desmonetiza contenido que promueve actividades peligrosas.

## Plan acordado (31/12/2026)
- El propietario creará, cuando pueda, un CORREO NUEVO y un canal DOHC PRO nuevo desde cero (los dos canales anteriores no muestran los vídeos a nadie).
- Estreno en el canal nuevo: Short 003 inédito, SUBIDO A MANO por el propietario (prepararle vídeo + título + descripción). Los Shorts 001 y 002 se publicarán más tarde, poniéndolos antes en privado en el canal actual para que no cuenten como copias.

- 01/01/2027: el Short 002 (inédito) logró 15 visualizaciones en 24 h → se DESCARTA el correo nuevo; seguimos en el canal @dohcpro. Regla: no volver a subir vídeos repetidos.
