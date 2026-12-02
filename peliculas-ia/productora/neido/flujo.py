"""El flujo de producción de 22 pasos: responsable de cada paso y puertas del propietario."""
# (número, nombre, agente responsable, puerta)  puerta: None | "aprobar" | "publicar"
PASOS = [
 (1,  "Investigar tendencias",            "tendencias",    None),
 (2,  "Generar propuestas",               "dir_creativo",  None),
 (3,  "Seleccionar las mejores ideas",    "ceo",           None),
 (4,  "Presentar propuestas",             "ceo",           "aprobar"),
 (5,  "Escribir guion",                   "guionista",     None),
 (6,  "Fichas de personajes",             "personajes",    None),
 (7,  "Planificar escenas",               "dir_cine",      None),
 (8,  "Diseñar planos",                   "dir_foto",      None),
 (9,  "Generar imágenes",                 "supervisor_ia", None),
 (10, "Generar vídeos",                   "supervisor_ia", None),
 (11, "Crear voces y diálogos",           "sonido",        None),
 (12, "Sincronizar labios",               "sonido",        None),
 (13, "Editar escenas",                   "editor",        None),
 (14, "Música y efectos autorizados",     "sonido",        None),
 (15, "Control de calidad",               "calidad",       None),
 (16, "Crear miniaturas",                 "miniaturas",    None),
 (17, "Títulos y descripciones",          "seo",           None),
 (18, "Presentar resultado final",        "ceo",           "aprobar"),
 (19, "Esperar autorización",             "ceo",           "publicar"),
 (20, "Publicar",                         "director_ejec", None),
 (21, "Analizar resultados",              "analista",      None),
 (22, "Aprender y optimizar",             "ceo",           None),
]
POR_NUMERO = {p[0]: p for p in PASOS}
ULTIMO = PASOS[-1][0]
