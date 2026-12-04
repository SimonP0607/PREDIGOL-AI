# IA-276 · Las noticias de cada pick: confirman, son riesgo o son contexto

*Plan de ejecución de la segunda auditoría, requisito C-21. 4-dic-2026. Bajo el interruptor `FBI_PICK_WHY` (apagado de nacimiento).*

## Qué pasaba

Las noticias que confirman un pick, o que lo ponen en riesgo, no se enlazaban con él.

## Qué cambia

Con `FBI_PICK_WHY` en `shadow` u `on`, cada tarjeta lleva `news`: las noticias de su partido (como mucho 6, primero los riesgos) y qué le dicen a ESA selección (`fbi.picks.news_link`, `pick-news-v1`):

- **riesgo**: una baja o duda (lesión, sanción, duda, rotación) del lado que la selección respalda;
- **confirma**: una baja o duda del otro lado;
- **contexto**: cualquier otra noticia (alineación, entrenador, clima) o una selección que no respalda a ningún lado (empate, goles, ambos marcan).

Cada enlace lleva su nivel: confirmada, probable, rumor o contradictoria. Una noticia caducada o una nota del dueño nunca se enlaza. Una lista vacía significa «sin noticias». El lado se toma del que ya tiene la noticia o de su equipo; no se deduce nada más.

## Vuelta atrás

`FBI_PICK_WHY=off` o revertir el commit.
