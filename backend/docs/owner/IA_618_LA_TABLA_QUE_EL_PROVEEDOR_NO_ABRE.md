# IA-618 · Las tablas que no eran las de la temporada, y cinco reglamentos más de las ligas nuevas

**Estado (28-dic-2026): escrito y probado. Sin migración ni interruptor. Reglamentos activos: 33 de las 43 ligas de la primera tanda.**

## Nueve tablas que un lector no debía ver así

El 28-dic se comparó la tabla que enseñamos de 110 ligas en juego con la que publican la propia liga o la prensa de su país. Cien coinciden, con las quitas de puntos que ya traían. Estas nueve no:

| Liga | Qué daba el proveedor | Qué lee ahora el lector |
|---|---|---|
| Ligue 1 de Francia (61) | Marsella, 27 puntos | 26: la DNCG le quitó uno el 17-dic y el club no recurre (LFP) |
| Liga Nacional de Honduras (234) | La fase regular sumada con las finales: Olimpia, 46 puntos en 20 partidos | La fase regular: Olimpia, 38 en 16. Con los tres puntos que le quitaron al Choloma y el 3-0 de Olimpia a Olancho. Los doce clubes, como en ESPN y Diez |
| Premier League de Bangladés (398) | La tabla final de la temporada pasada | La de esta: trece clubes, con Bashundhara Kings primero con 25 puntos (Futbol24) |
| I-League de la India (324) | Mohammedan, que se retiró el 1-dic, y los puntos que los demás le ganaron | Diez clubes, sin esos partidos: la liga los anuló. Sreenidi Deccan, primero con 15 |
| Premier League de Hong Kong (380) | Los once clubes con 0 partidos y 0 puntos, con 53 partidos jugados | La tabla de esos 53 partidos. Es la misma, club por club, que publica la federación (hkfa.com) |
| Ligue 1 de Túnez (202) | Quince de los dieciséis clubes: falta el US Monastir, y el sexto puesto está vacío | El US Monastir, sexto con 22 puntos (Kawarji, 27-dic). Los otros quince, como los da el proveedor |
| Liga Nacional de Guatemala (339) | El Mixco – Comunicaciones con el 1-1 que se jugó: Mixco, cuarto con 36 | El 3-0 que la liga le dio a Mixco: tercero con 38; Comunicaciones, octavo con 29 (ligagt.org) |
| Super League 2 de Grecia (494) | Panserraikos, tercero con 31 puntos | Séptimo con 27: la federación le quitó cuatro el 1-oct por un partido amañado (Goalpost). El club espera al TAS |
| Primera División de Costa Rica (162) | Municipal Liberia en el puesto once, con 0 partidos | Los diez que juegan: Liberia quedó fuera por su licencia |

Queda una duda: en la segunda división de Egipto, El Mansura tiene 31 puntos en unas fuentes y 28 en otras, por una sanción del 30-ago. No se ha tocado.

## Cómo funciona

La tabla del proveedor se guarda siempre como llega. Después se escribe **una más**, hecha con los partidos de la temporada, solo si la suya es una de estas (`fbi.ingestion.own_table`):

| Caso | Cuándo |
|---|---|
| Sin abrir | Todas las filas en cero, y ya se jugaron partidos |
| De otra temporada | Casi todas las filas cuentan más partidos de los que el club ha jugado, y faltan clubes que sí han jugado |
| Le falta un club | Los puestos saltan un número, y hay tantos clubes con partidos fuera de la tabla como puestos vacíos |
| Le sobra un club | Una fila en cero de un club que no tiene ningún partido en la temporada |
| Suma las eliminatorias | El reglamento ordena una fase, y cada fila es la suma de esa fase y de los cruces de después |
| No cuenta algo decidido | Un resultado cambiado o unos puntos quitados, con su documento en `config/rules/<liga>/decisions/<temporada>.yaml` |
| Cuenta a un club que se fue | Lo mismo, con los resultados de ese club anulados |

**Quién va delante de quién.** Con reglamento activo, el orden que da el reglamento. Sin él: puntos, diferencia de goles y goles a favor, que es como el proveedor ordena a los empatados. Y nunca en una temporada de varias fases.

Lo que no encaja en un caso no se toca: lo dice la vigilancia de cada mañana, que sigue comparando el reglamento con la tabla del proveedor y no con la nuestra.

La tabla nueva la leen por igual la página, la crónica y «Qué se juega». Cada vez que se escribe queda anotada en `audit.data_repairs` (`standings_from_the_matches`). Se repite al pedir la tabla después de cada partido, y deja de escribirse cuando el proveedor da la buena. No gasta peticiones.

## Cinco reglamentos más

| Liga | Qué faltaba | Qué hay ahora |
|---|---|---|
| Botola Pro de Marruecos (200) | Por qué el Widad Témara tiene cuatro puntos menos | La LNFP le dio por perdido el partido de la jornada 1 y le quitó uno más, por alinear a un suspendido (SNRT News, 7-nov-2026). Tabla igual a la del proveedor |
| Primera División de El Salvador (370) | Por qué el Atlético Balboa – Platense, 3-1 en la cancha, cuenta 0-3 | Alineación indebida (FESFUT; TCS, 2-oct, y apelación negada, El Metropolitano, 9-nov). Tabla igual. El «Play In» se llama así en la crónica |
| Ligue 1 de Túnez (202) | El AS Marsa 1-0 ES Sahel de la jornada 4 | Anulado: hay que repetirlo, y está ante el TAS. No cuenta hasta que se juegue otra vez |
| Liga Nacional de Honduras (234) | Una tabla con la que comparar | La publicada el 28-nov: la del reglamento es la misma. El «repechaje» se llama así en la crónica |
| Premier League de Hong Kong (380) | El reglamento de esta temporada | Leído en hkfa.com: once clubes, 20 partidos cada uno, desempate por los partidos entre ellos y el último baja |

Dos cosas nuevas que se pueden escribir en `decisions/<temporada>.yaml`: un **partido anulado** (`kind: annulled`), que cuenta como por jugar hasta que se repita, y un **club que se fue** (`withdrawn`), cuyos partidos dejan de contar para todos.

## Lo que sigue sin saberse

- Cuántos bajan en Marruecos y en Túnez: ningún documento de la temporada lo dice. No se cuenta.
- Las nueve ligas sin reglamento publicado o legible: Argelia, Baréin, Bangladés, Myanmar, Grecia (segunda), Irlanda del Norte, Jamaica, Malasia y la Liga Femenil BBVA. Sus zonas son las del proveedor, ya revisadas (IA-605).
- En sombra, Taiwán: el proveedor no ha cerrado el AC Taipei – Hang Yuen (1-1).

Fecha: hasta el 5-ene (`config/competitions/review_calendar.yaml`).

## Después del despliegue

```
docker exec -w /app predigol-worker python -m scripts.ia_rules load
docker exec -w /app predigol-worker python -m scripts.own_tables            # qué temporadas y qué se escribiría
docker exec -w /app predigol-worker python -m scripts.own_tables --apply    # las escribe ya, sin esperar al próximo partido
```
