# IA-602 · Los cuatro sí del dueño del 27 de diciembre

**Estado (27-dic-2026): en código. Cada punto se aplica en el servidor con su orden, abajo.**

El 27-dic-2026 el dueño contestó a las cuatro preguntas abiertas de los ejes 5 y 6: «SI A LAS CUATRO QUE ME PEDISTE».

| | Pregunta | Qué hace este cambio | Orden en el servidor |
|---|---|---|---|
| 1 | La lista con el nivel de 1.122 sitios de noticias (IA-595) | Nada: ya está en el código | `python -m scripts.ia_sources_load outlets --apply --confirm-owner` |
| 2 | Fuera 29 páginas de la búsqueda | **La lista de exclusión v4** | `python -m scripts.ia_sources_load load` y `… sign-exclusion --reason "…" --confirm-owner` |
| 3 | El lector de bajas, siempre en español (IA-593) | Su línea dice su sí | `predigolctl switch set FBI_AI_EXTRACT_SPANISH=on --why "…"` |
| 4 | La probabilidad de cada titular (IA-600), solo el porcentaje | **Su línea en la lista de interruptores** | `predigolctl switch set FBI_STARTERS_READERS=on --why "…"`, cuando UX tenga la vista |

## La lista de exclusión v4

`exclusion_dominios_2026-12-27_v4.csv` (`excl-v4-2026-12-27-eac5ebe70583`): 29 dominios más bloqueados.

- **28 de pronósticos o apuestas**, encontrados al leer uno por uno todos los sitios de los que salen las noticias (IA-595). Los que más traían: btfnews.com (384 piezas en 60 días), bottadiculo.it (106), squadmind.ai (87) y kickoffscore.com (42).
- **isportant.com**: todos sus textos los escribe una inteligencia artificial, y el propio sitio dice que es experimental.
- Dos estaban como dudosos (btfnews.com y bottadiculo.it): su fila cambia de clase y de motivo. Los otros 27 se añaden al final. El resto de la v3 queda byte a byte.
- **No se tocan** telecomasia.net, agones.gr ni los sitios de fútbol fantástico: son medios, o hablan de quién juega.

En los últimos 60 días trajeron 1.028 piezas. Desde que la lista entra, la búsqueda no las lee más. Lo ya guardado se queda como estaba.

## Vuelta atrás

- Lista de niveles: `python -m scripts.ia_sources_load outlets --revert --confirm-owner`.
- Exclusión: `FBI_SOURCE_EXCLUSION=shadow` solo registra; volver a la v3 es desplegar su código y cargarla.
- Interruptores: `predigolctl switch off NOMBRE`.
