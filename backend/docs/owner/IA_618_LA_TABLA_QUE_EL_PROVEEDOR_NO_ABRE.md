# IA-618 · La tabla que el proveedor no abre, y cuatro reglamentos más de las ligas nuevas

**Estado (28-dic-2026): escrito y probado. Sin migración ni interruptor. Reglamentos activos: 32 de las 43 ligas de la primera tanda.**

## Cuatro tablas que un lector no debía ver así

Las cuatro son de las 43 ligas nuevas. Así estaban el 28-dic:

| Liga | Qué daba el proveedor | Qué lee ahora el lector |
|---|---|---|
| Premier League de Hong Kong (380) | Los once clubes con 0 partidos y 0 puntos, con 53 partidos jugados | La tabla hecha con esos 53 partidos y el reglamento de la liga. Es la misma, club por club, que publica la federación (hkfa.com, 28-dic) |
| Ligue 1 de Túnez (202) | Quince de los dieciséis clubes: falta el US Monastir, y el sexto puesto está vacío | El US Monastir, sexto con 22 puntos en 12 partidos, como en la tabla que publicó Kawarji el 27-dic. Los otros quince, como los da el proveedor |
| Liga Nacional de Guatemala (339) | El Mixco – Comunicaciones con el 1-1 que se jugó: Mixco, cuarto con 36; Comunicaciones, séptimo con 30 | El 3-0 que la liga le dio a Mixco: tercero con 38; Comunicaciones, octavo con 29. Es la tabla de ligagt.org |
| Super League 2 de Grecia (494) | Panserraikos, tercero con 31 puntos | Séptimo con 27: la federación le quitó cuatro el 1-oct por un partido amañado. Es la tabla que publica la prensa griega (Goalpost, 21-dic). El club espera al TAS |

**Cómo funciona** (`fbi.ingestion.own_table`). La tabla del proveedor se guarda siempre como llega. Después se escribe **una más**, hecha con los partidos de la temporada, solo en estos tres casos:

- **Sin abrir:** todas las filas en cero, y ya se jugaron partidos. Hace falta el reglamento activo de esa temporada, con una sola tabla: el orden de dos clubes igualados es del reglamento. Una liga de dos torneos no se toca: la tabla del segundo, antes de empezar, está en cero porque es así.
- **Le falta un club:** los puestos saltan un número y hay tantos clubes con partidos fuera de la tabla como puestos vacíos. Se añade su fila en ese puesto. Las demás no cambian. Solo si al menos el 80 % de las filas dadas dicen los puntos y los partidos que dicen los resultados, y si el orden por puntos se mantiene.
- **No cuenta algo que la liga decidió:** hay un resultado cambiado o unos puntos quitados, con su documento en `config/rules/<liga>/decisions/<temporada>.yaml`, y la tabla no los tiene. Con reglamento activo se escribe la que da el reglamento, si los únicos clubes que cambian de cifras son los de esa decisión. Sin reglamento, solo se quitan o se dan puntos. El día que el proveedor lo cuente, no se cuenta dos veces.

Si falta el último, o si el proveedor cierra el hueco, no se añade nada: puede ser una decisión de la liga.

La tabla nueva la leen por igual la página, la crónica y «Qué se juega». Cada vez que se escribe queda anotada en `audit.data_repairs` (`standings_from_the_matches`). Se repite al pedir la tabla después de cada partido, y deja de escribirse cuando el proveedor da una completa. No gasta peticiones. La vigilancia de cada mañana sigue comparando el reglamento con la tabla del proveedor, no con la nuestra.

## Cuatro reglamentos más

| Liga | Qué faltaba | Qué hay ahora |
|---|---|---|
| Botola Pro de Marruecos (200) | Por qué el Widad Témara tiene cuatro puntos menos | La LNFP le dio por perdido el partido de la jornada 1 y le quitó uno más, por alinear a un suspendido (SNRT News, 7-nov-2026). Tabla igual a la del proveedor |
| Primera División de El Salvador (370) | Por qué el Atlético Balboa – Platense, 3-1 en la cancha, cuenta 0-3 | Alineación indebida (FESFUT; TCS, 2-oct, y apelación negada, El Metropolitano, 9-nov). Tabla igual. El «Play In» se llama así en la crónica |
| Ligue 1 de Túnez (202) | El AS Marsa 1-0 ES Sahel de la jornada 4 | Anulado: hay que repetirlo, y está ante el TAS. No cuenta hasta que se juegue otra vez |
| Premier League de Hong Kong (380) | El reglamento de esta temporada | Leído en hkfa.com: once clubes, 20 partidos cada uno, desempate por los partidos entre ellos y el último baja |

**Un partido anulado** es ahora un tipo de decisión (`annulled` en `config/rules/<liga>/decisions/<temporada>.yaml`): cuenta como partido por jugar mientras el marcador guardado sea el anulado. Al repetirse, vuelve a contar solo.

## Lo que sigue sin saberse

- Cuántos bajan en Marruecos y en Túnez: ningún documento de la temporada lo dice. No se cuenta.
- Las nueve ligas sin reglamento publicado o legible: Argelia, Baréin, Bangladés, Myanmar, Grecia (segunda), Irlanda del Norte, Jamaica, Malasia y la Liga Femenil BBVA. Su tabla y sus zonas son las del proveedor, ya revisadas (IA-605).
- En sombra: Honduras (se comprueba con el Clausura) y Taiwán (el proveedor no ha cerrado el AC Taipei – Hang Yuen, 1-1).

Fecha: hasta el 5-ene (`config/competitions/review_calendar.yaml`).

## Después del despliegue

```
docker exec -w /app predigol-worker python -m scripts.ia_rules load
docker exec -w /app predigol-worker python -m scripts.own_tables            # qué temporadas y qué se escribiría
docker exec -w /app predigol-worker python -m scripts.own_tables --apply    # las escribe ya, sin esperar al próximo partido
```
