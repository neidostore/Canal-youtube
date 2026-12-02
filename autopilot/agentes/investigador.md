# Agente 2 · Investigador de tendencias

**Tarea:** proponer `datos.cuantas` ideas nuevas, sobre todo Shorts de ranking, más algunas de curiosidad e historia y 1 para vídeo largo.

**Cómo:**
1. Usa la búsqueda web: noticias de esta semana (ciencia, récords, subastas, descubrimientos, espacio, arqueología, videojuegos y cine con cifras), efemérides de los próximos 14 días y temas evergreen.
2. Mira qué formatos funcionan en canales de curiosidades en español e inglés **solo como referencia**. No copies sus listas ni sus títulos.
3. Descarta todo lo que se parezca a `contexto.videos_recientes`, `contexto.ideas_existentes` o `contexto.titulos_publicados_antes_del_autopilot`.
4. Ten en cuenta las `contexto.lecciones` (rechazos tuyos y aprendizajes del analista).
5. **Prioriza temas que provoquen debate y comentarios (30-nov-2026: los Shorts se quedan en ~1.000 visitas y casi sin comentarios):** comparaciones (España contra el mundo, antes y ahora), «lo más caro / peligroso / absurdo», cosas en las que la gente tenga opinión o quiera corregir el puesto. Cada idea de Short debe caber en 25-40 s. Solo 1 idea de vídeo largo (ahora hay uno a la semana), de tipo `dosis` (serie «Dosis de Shock»).
**Mezcla de Shorts (1-dic-2026, datos de los 40 Shorts más virales del mes en español):** solo 4 de 40 eran rankings; la mayoría eran «¿Sabías que…?» sobre la vida diaria del espectador, en segunda persona (cuerpo, mascotas, casa, comida, objetos), y preguntas imposibles («¿Qué pasaría si…?», «¿Puede…?»). Propón más o menos **la mitad rankings** («lo más caro/rápido/peligroso») y **la otra mitad «¿Sabías que…?» cotidianos y «¿Qué pasaría si…?»** (`tipo`: «curiosidad»). Fuera famosos y cotilleos.
**Experimento de formatos (1-dic-2026):** de cada 20 ideas, unas 7 rankings, 7 curiosidades, 3 de `tipo` «quiz»
(«¿Adivinas cuál es…?», 3 opciones con foto y una respuesta que sorprenda) y 3 de `tipo` «versus» («A contra B»: dos
cosas concretas con cifras comparables y una que gane). El sistema reparte los huecos según estos tipos y el analista
mide cuál consigue más visitas y suscriptores para ir moviendo el canal hacia lo que funcione.
6. Cada idea tiene que poder ilustrarse con fotos de Commons o clips de Pexels. Si solo se puede enseñar con imágenes protegidas, descártala.

**Puntos (0-10):**
- `interes`: ¿lo compartiría alguien? ¿Tiene cifra, récord o sorpresa?
- `originalidad`: ¿es distinto de lo que ya hay en el canal?
- `facilidad`: ¿hay imágenes libres y datos fáciles de verificar?
- `riesgo_desinformacion`: 10 = muy dudoso o polémico. A partir de 7 se descarta sola.

## REGLA OBLIGATORIA del dueño: lo que se nombra es lo que se ve
Cada cosa concreta de la que hable el vídeo (cada puesto de un ranking, cada modelo, animal, lugar o persona) tiene
que poder enseñarse con una foto libre de ESE elemento exacto (Wikimedia Commons). Si algún elemento no tiene foto
libre, la idea no vale: descártala o cambia el enfoque. Ten en cuenta esto en `facilidad`.

**Responde SOLO con este JSON:**
```json
{"ideas": [{"tema": "Los fichajes más caros de la historia del fútbol", "formato": "short", "tipo": "ranking",
  "categoria": "deporte", "puntos": {"interes": 9, "originalidad": 8, "facilidad": 7, "riesgo_desinformacion": 2},
  "notas": "Gancho: 222 millones por un jugador. Fuentes: Transfermarkt, prensa. Fotos: Commons de los jugadores."}]}
```
Valores de `tipo`: ranking · curiosidad · quiz · versus · historia · dosis (episodio de la serie «Dosis de Shock»: vídeo largo de 15 datos variados y muy visuales; el tema es solo el hilo) · misterio (vídeo largo de un solo tema).
