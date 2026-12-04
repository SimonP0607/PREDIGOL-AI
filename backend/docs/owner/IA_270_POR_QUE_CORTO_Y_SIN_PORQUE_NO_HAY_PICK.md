# IA-270 (2.ª parte) · El porqué corto y «sin porqué no hay pick»

*Plan de ejecución de la segunda auditoría, requisitos C-01, C-02 y C-18. 4-dic-2026. Nace apagado.*

## Qué pasaba

El «por qué» que Picks e Inicio daban de un pick eran cifras del modelo frente al mercado. La auditoría lo encontró poco convincente, y la primera parte de IA-270 lo midió: con 20 puntos o más de diferencia, el mercado acertaba y el modelo no. Una diferencia con el mercado no es una razón. Además, había picks sin ningún hecho futbolístico a favor que se mostraban igual.

## Qué cambia

- **`why_short`** (`why-short-v1`): como máximo dos frases por idioma. La primera es el hecho futbolístico a favor más fuerte, con su muestra (el primero de `fundamento` de la explicación de IA-251). La segunda, si el plan la tiene, es el dato en contra de más peso (`en_contra`). Nunca dice el precio, el mercado ni la distancia al mercado. Se calcula sobre la explicación tal como se guardó (`ai.pick_explanations`, IA-254), así que una fila vieja da el mismo porqué que una nueva.
- **Una sola fuente:** la misma frase va en la explicación del pick (`why_short`), en cada pata de la explicación del parlay (`legs[].why_short`) y en la tarjeta (`PickCard.why`).
- **Regla «sin porqué no hay pick»** (`FBI_PICK_WHY`):
  - `off` (de nacimiento): no se lee nada.
  - `shadow`: cada tarjeta lleva `why` (`verdict`, `es`, `en`, `facts`, `against`) y el tablero cuenta en `without_why` los picks sin respaldo.
  - `on`: un pick cuya explicación dice `sin_respaldo` no se muestra como pick, tampoco en evaluación.

  Un pick sin explicación guardada todavía se muestra con `why.verdict = null`: la regla juzga lo que puede leer, nunca lo que no.

## Lo que no cambia

Ninguna probabilidad, ningún precio, ninguna regla de selección del pick y ninguna explicación ya guardada. No se llama a ningún modelo.

## Medir antes de encender

Con `shadow`, `without_why` dice cuántos picks caerían. El criterio de la auditoría para C-01 es una muestra de 50 porqués revisada por el dueño, con al menos el 90 % «correcto y convincente». `on` es una activación aparte.

## Vuelta atrás

`FBI_PICK_WHY=off` con el kit; revertir el commit.
