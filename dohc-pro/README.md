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
  **Debe prevalecer lo original, auténtico y verdadero**: la mayor parte del tiempo en pantalla es material real; lo de IA es puntual, nunca se presenta como foto o vídeo real de un modelo concreto (se rotula «Recreación» cuando pueda confundirse) y los datos van siempre contrastados con fuentes.
- Toda imagen y sonido sale de `biblioteca/registro.jsonl` (fuente, autor, licencia y revisión visual aprobada). Nada generado por IA como imagen principal.

## Publicados
- 28/12/2026 · Short 001 «¿Qué significa DOHC?» · https://youtube.com/shorts/r0zoL6EMBDg · programado 19:00 (Madrid)
