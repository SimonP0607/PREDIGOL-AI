# IA-277 · El porqué de cada pick en lenguaje de lector

*Segunda auditoría, C-01, y defectos que UX vio en un pick real de producción (4-dic-2026). Bajo `FBI_PICK_WHY`.*

## Qué pasaba

UX vio en un pick real cuatro defectos: códigos crudos de forma («PEEEEE», «EEPEPP»), viñetas «Equipo elegido» repetidas, líneas genéricas que se repetían entre picks y hechos con el sentido cambiado (derrotas contadas a favor).

En las 14 explicaciones guardadas en producción, la frase del servidor decía «Sturm Graz II perdió 5 de 7 partidos fuera de casa» como razón **a favor** de «Local». La lógica era correcta, porque Sturm Graz II es el rival, pero la frase no lo decía. «Botev Vratsa ganó 2 de 15» y «Dinamo empató 2 de 16» se leían igual de mal.

## Qué cambia

1. **Cada hecho se escribe desde sus cifras** (`why-short-v2`, `fbi.picks.why.sentence`): de quién es, qué, cuántas veces y frente a la media de su liga. Por ejemplo: «El rival, Sturm Graz II, perdió 5 de sus 7 partidos fuera de casa esta temporada, más que la media de su liga (47 de cada 100).» La explicación guarda las cifras del hecho (`fact_params`: equipo, clave, aciertos, muestra, liga, dirección, lado y sujeto).
2. **Nunca un código:** una línea con rachas de letras, referencias o marcadores se descarta y no se muestra.
3. **Una sola fuente, más cobertura:** el porqué se busca por selección (partido, mercado, selección y línea), no por el número de pick, que en evaluación cambia cada hora. El trabajo de explicaciones (`FBI_PICK_EXPLANATIONS`, en sombra) guarda primero las de parlays y las calificadas, y después una por cada selección del tablero de las próximas 36 h; son 80 por pasada y ningún modelo se llama.
4. **La sombra no se enseña al lector:** con `FBI_PICK_WHY` o `FBI_PICK_DISPLAY_PROB` en `shadow`, solo la vista previa del dueño recibe `why`, `news` y `plausibility`. La tarjeta del lector no cambia hasta `on`.
5. **Revisión antes de publicar:** la consola `GET /admin/intelligence/picks/why-sample?n=50` lista los porqués recientes con sus defectos y sus totales:
   - `codigo`;
   - `sin_sujeto`;
   - `sentido_invertido`;
   - `repetido`;
   - `sin_porque`;
   - `sin_cifras` (filas anteriores a IA-277).

## Lo que no cambia

Ninguna probabilidad, ninguna regla del pick y ninguna explicación ya guardada.

## Vuelta atrás

Revertir el commit.
