# IA-285 · La crónica v4 deja de rechazarse por su forma (C-07)

*Segunda auditoría, 5-dic-2026. La v3 de los lectores no cambia.*

## Causa real (llamadas reales, solo nombres de claves, sin guardar nada)

- El modelo metía la lista `news` dentro de `es`/`en` (el prompt pedía devolver una lista de noticias vacía junto a ellas) e inventaba `form_placeholder`: la guardia común de salidas las rechazaba enteras.
- El párrafo de forma recibía unos 20 hechos (diez resultados, rachas, goles, goleador, campo) para un tope de 6 frases: escribía 7–10 y la crónica se rechazaba.
- Párrafos que la historia no tiene: IA-283 ya los quita sin tocar el resto.

## El cambio

- La v4 responde solo `es` y `en` (nunca una lista de noticias); el prompt nombra las claves prohibidas.
- La forma recibe los 3 últimos resultados de cada lado (el registro de los últimos partidos sigue en su hecho), admite hasta 8 frases y se le piden 7 (`asked`): pasarse de una sola frase ya no tira la crónica.
- El prompt dice que pasarse de un tope rechaza toda la crónica y que, con más hechos que frases, se eligen los más significativos.
- Todas las comprobaciones de veracidad siguen igual.

## Validación previa con 50 partidos reales

Rama sin fusionar, ejecutada en el worker de producción sin guardar crónicas (llamadas registradas en el presupuesto de lectores):

| | Antes (producción, 4–5 dic) | Rama IA-285 |
| --- | --- | --- |
| Aceptadas (incluidas las rescatadas) | 6 de 33 (18 %) | 38 de 49 (78 %) |
| Rechazadas | 13 (39 %) | 6 (12 %) |
| Inválidas | 14 (42 %) | 6 (12 %) |

Rechazos restantes, todos por veracidad (no se relajan): números no citados, rumor contado como hecho, una noticia probable como hecho, palabra prohibida. Inválidas restantes: claves en `en` (en diagnóstico).

**Criterio de la auditoría aún no cumplido** (rechazos ≤ 10 %, inválidas ≤ 3 %): la v4 sigue en sombra; los lectores leen la v3.

## IA-291 · Un párrafo largo se recorta en vez de rechazar la crónica (solo v4)

En producción (4-dic 18:47 a 5-dic 01:37 UTC), 11 de las 13 crónicas v4 rechazadas tenían un párrafo por encima de su límite (casi siempre la forma), y en 5 era el único tipo de fallo. Desde IA-291, la v4 conserva las primeras frases del párrafo hasta su límite, igual en los dos idiomas; las sobrantes cuentan como quitadas (la regla de un tercio sigue) y lo que queda se vuelve a comprobar entero. Ninguna frase se reescribe ni se acepta una que no pase. La v3 de los lectores no cambia.

## Validación con IA-285 + IA-291 (5-dic, 50 partidos reales nuevos, sin guardar nada)

| Resultado | Partidos |
| --- | ---: |
| Aceptadas tal cual | 15 |
| Aceptadas quitando frases (IA-264, IA-283, IA-291) | 24 |
| Rechazadas por veracidad o forma de frase | 4 (8 %) |
| Inválidas (forma de la respuesta) | 7 (14 %) |

Aceptadas: 39 de 50 (78 %); rechazos dentro del límite (≤ 10 %), inválidas por encima (≤ 3 %). Coste: US$ 0,15.

## IA-292 · Una respuesta con forma rechazada se pide otra vez (solo v4)

El diagnóstico de forma (16 respuestas reales, solo nombres de clave) mostró las dos causas de las inválidas: el modelo envuelve la respuesta entera dentro de `en` (`{"en": {"es": …, "en": …}}`) o deja un `form_placeholder` vacío. El guardián de salidas las rechaza y así sigue: no se afloja. La v4 pide una vez más con los motivos (`Spec.retry_invalid`); la v3 no cambia.
