# Neido Studio · Productora autónoma (22 agentes)

Arquitectura y plan por fases: [../07-productora-agentes.md](../07-productora-agentes.md).

## Estado por fases
| Fase | Estado |
|---|---|
| 0. Auditoría | ✅ PC: Intel Core i7 + AMD Radeon (modelo y VRAM sin confirmar). AMD en Windows no sirve para vídeo con IA → núcleo en la nube, GPU en Colab/Kaggle |
| 1. Núcleo | ✅ base de datos SQLite, 22 roles, flujo de 22 pasos, puertas del propietario, reintentos, recuperación tras cortes, control de gastos, registro por agente. 10 pruebas pasan |
| 2. Telegram | ✅ decisiones con botones APROBAR / RECHAZAR / CAMBIOS (texto o audio) / VER / PUBLICAR (con confirmación), avisos y alertas, `sincronizar`. Probado de punta a punta con el propietario el 02/12 |
| 3-7 | ⏳ |

Los agentes que aún no tienen implementación real **lo dicen** (`sin_implementar`) y el proyecto se queda bloqueado con un aviso: no se simula nada.

## Instalación (Windows 10 / Linux)
Solo necesita **Python 3.10 o superior** (sin librerías extra en esta fase).
```
cd peliculas-ia/productora
python -m unittest discover -s tests -v      # pruebas
python -m neido.cli agentes                   # los 22 agentes
python -m neido.cli nuevo "Título" vertical   # crear proyecto
python -m neido.cli avanzar 1                 # hacerlo avanzar
python -m neido.cli pendientes                # decisiones que esperan al propietario
python -m neido.cli decidir 1 aprobar         # aprobar | rechazar | cambios | publicar
python -m neido.cli registro 1                # qué hizo cada agente
```
Datos en `datos/productora.sqlite` (no se sube al repositorio).

## Reglas que el núcleo hace cumplir
- Publicar exige la respuesta **PUBLICAR** del propietario en el paso 19 (APROBAR no basta) y se vuelve a comprobar antes del paso 20.
- Ningún gasto queda autorizado sin decisión del propietario.
- Un fallo se reintenta 3 veces; después el proyecto se bloquea y se avisa.
- Al arrancar, las tareas que quedaron a medias se reanudan.
