# IA-236 · Comparador de la cuota del lector: ruta y contrato, apagados (RP-10.2)

Qué es: la ruta y el contrato que faltaban para que un lector escriba la cuota que encontró en su casa y lea, frente al mercado, qué probabilidad
implica esa cuota, cuál sería la cuota justa equivalente, a qué distancia está y qué margen paga. El cálculo ya existía (IA-209); ahora tiene por
dónde servirse.

Qué no es: no recomienda apostar, no dice «valor», no usa ninguna probabilidad de PrediGol y no cambia ningún pick, precio, modelo ni umbral.

**Estado a 29-nov-2026: escrito y probado; apagado. No está desplegado, no se ha medido en producción y la web todavía no lo dibuja.** Se enciende
solo con tu decisión (`FBI_READER_ODDS=1`) y solo responde mientras el tablero de precios esté abierto (`FBI_MARKET_PROBS`).

## Qué envía el lector y qué recibe

`POST /api/v1/matches/{partido}/reader-odds`

| Envía | Qué es |
|---|---|
| `market`, `selection`, `line` | Una selección del tablero de precios del partido, tal como el tablero la nombra (contrato C-14) |
| `odds` | La cuota decimal que encontró |
| `house` (opcional) | El nombre de su casa |

| Recibe | Qué es |
|---|---|
| `implied_probability` | Uno entre su cuota: lo que su cuota implica, con el margen de la casa dentro |
| `fair_probability`, `fair_odds` | El consenso sin margen de las casas para esa selección y su cuota equivalente: **la misma cifra que muestra el tablero** |
| `distance_pct` | Cuánto se aleja su cuota de la justa, en porcentaje de la justa (positivo: por encima) |
| `margin_points` | El margen que paga: puntos de probabilidad entre lo que implica su cuota y la justa |
| `books`, `reference_as_of`, `reference_age_minutes` | Cuántas casas forman la referencia y de cuándo es |
| `reference` | `suficiente` (se compara), `insuficiente` (una o dos casas: no se da cuota justa), `sin_dato` (el tablero no tiene consenso para esa selección) o `fuera_de_plazo` (el partido ya empezó o no está programado) |
| `house` | `cotizada`, `no_cotizada`, `no_licenciada` o `sin_casa` (ver «La casa del lector») |
| `atypical` | Su cuota supera la justa en más de un 25 %: se le pide que la compruebe |
| `status` | `ok`, o `cuota_invalida` si la cuota no está entre 1,01 y 1000 (no se calcula nada) |
| `note_es`, `note_en` | La frase que acompaña, en los dos idiomas. Nunca una recomendación |

Una cifra que no se puede dar llega vacía, con su motivo en `reference`; nunca un cero.

## Las cuatro tareas de la ficha

1. **Función pura con sus pruebas.** `fbi.market.reader_odds` (IA-209), ahora `reader-odds-v2` por las dos cautelas de más abajo. Las cifras de
   los casos de siempre no cambian.
2. **Ruta apagada por defecto.** Con el interruptor apagado responde 404 sin mirar lo que se envió, y `/auth/me` dice `reader_odds: false`.
3. **La cuota no se guarda ni se asocia a la cuenta.** Viaja en el cuerpo de la petición (nunca en la dirección), entra en un cálculo sin estado y
   sale en su respuesta. Comprobado con base de datos real: 102 llamadas seguidas (una de ellas rechazada por no traer un número) no insertan,
   modifican ni borran una sola fila en ninguna tabla; el registro de esas llamadas contiene método, ruta y estado, nunca la cuota ni la casa; la
   respuesta no repite ni la cuota ni el nombre de la casa; un error de validación nombra el campo, nunca el valor; Sentry no recibe cuerpos de
   petición. Entre llamadas solo se conserva el consenso del partido (60 segundos, el mismo para todos los lectores) y las horas de las llamadas de
   cada cuenta, para el límite.
4. **Contrato y mensaje a la web.** Contrato en `fbi/api/contracts/reader_odds.py` y en el documento OpenAPI; campo `reader_odds` en la
   sesión; aviso a UX/UI en la coordinación del 29-nov. La vista es de UX/UI y no existe todavía.

## De dónde sale la referencia

De las mismas funciones que el tablero de precios: los precios vigentes del partido, un precio por casa y selección, y la media, entre las casas
que cotizan la línea entera, del precio de cada casa sin su margen. Una prueba pide el tablero como lo pide un lector y compara, selección a
selección (las 30 del partido de prueba), la cuota justa, el número de casas, la hora y la antigüedad del comparador con las del tablero:
coinciden todas. Con menos de tres casas ni el tablero ni el comparador dan cuota justa (la regla de IA-232).

## Líneas con devolución

En una línea que devuelve la apuesta (goles 2, hándicap −1 o 0, empate no apuesta) o de cuarto (goles 2,25; hándicap −0,25 o −0,75), la
«cuota justa» es la cuota a la que una apuesta ni gana ni pierde de media **con esa regla de devolución**. Comprobado de dos maneras:

- con los precios de las casas a todos los decimales, la cuota justa del comparador es esa cuota de equilibrio en las 14 selecciones de esas
  líneas (diferencia menor de una milmillonésima), y a esa cuota la ganancia media calculada marcador a marcador es cero;
- con los precios a dos decimales, como los imprime una casa, 56 de los cien casos son de esas líneas y coinciden con las fórmulas.

En esas líneas la «probabilidad» es la del precio (lo que queda al repartir el margen), no la de acertar: es la misma convención del tablero.

## Dos cautelas que añadí

Están dentro de lo aprobado y solo hacen el comparador más prudente. Si no las quieres, se quitan sin tocar ninguna cifra.

1. **Después del saque no se compara** (`fuera_de_plazo`). La referencia vigente es la de antes del partido; una cuota encontrada con el partido
   en juego, comparada con ella, parecería una ganga que no lo es. Lo mismo para un partido aplazado o cancelado.
2. **Una cuota muy por encima de la justa se avisa** (`atypical`). Todo el producto trata un precio que supera en más de un 25 % su precio justo
   como atípico (la puerta de valor lo rechaza, Cuotas lo señala y Mi parlay no lo acepta). Una cuota del lector así de lejos suele ser otra
   línea, otro mercado o un error al escribirla: las cifras se dan igual y la frase le pide comprobarlo. Es el mismo 25 %, leído de un solo
   número que una prueba mantiene igual en los tres sitios.

## La casa del lector

El nombre de la casa no se guarda ni vuelve; solo su estado:

| Estado | Qué significa |
|---|---|
| `cotizada` | Es una casa con licencia en Colombia y una casa de esa marca cotiza esta selección ahora |
| `no_cotizada` | Tiene licencia en Colombia y no está entre las casas que cotizan esta selección: se compara con el consenso de otras |
| `no_licenciada` | No está en la lista de casas con licencia de Coljuegos (lista del 1-oct-2026) |
| `sin_casa` | No dijo ninguna |

`cotizada` no quiere decir «tu casa está en la referencia»: la casa de la misma marca que cotiza el proveedor puede ser su edición internacional,
con otros márgenes. La web no debe redactarlo así.

## Límites que conviene saber

1. La referencia es el consenso de las casas que cotiza el proveedor. Si la casa colombiana del lector pone precios distintos por sistema, la
   distancia lo reflejará siempre, sin que eso sea una oportunidad.
2. Una distancia positiva no es una ventaja. Puede ser una casa lenta, otra regla de liquidación o una referencia antigua. Ninguna frase la
   presenta como ventaja y una prueba lo vigila.
3. La antigüedad de la referencia se dice, pero no hay un máximo: no he inventado uno. Si quieres un tope, es una decisión tuya.
4. El límite es de 30 comparaciones por minuto y cuenta, en cada proceso del servidor: con dos procesos, hasta 60.
5. No está medido en el servidor. En la máquina de trabajo cada llamada tardó entre 9 y 13 milisegundos con el partido de prueba.
6. La web no tiene vista: encenderlo hoy no enseña nada a nadie.

## Cómo se enciende

Solo tú. En `/etc/predigol/app.env`: `FBI_READER_ODDS=1`, con `FBI_MARKET_PROBS` encendido, y recrear la API. Para apagarlo, quitar la línea.
No pregunta nada al proveedor ni usa IA: lee precios ya capturados. Un lector en «solo fútbol» recibe 403, como en cualquier ruta de precios.

## Pruebas

- `tests/unit/test_reader_odds.py` (8): el cálculo, con la cautela del 25 % y su número único.
- `tests/unit/test_reader_odds_service.py` (31): el consenso de cada línea frente a su definición; una casa que cotiza un solo lado; un mercado
  bajo dos identificadores del proveedor; las líneas con devolución frente a su cuota de equilibrio; los cien casos en el servicio; la misma
  cuota justa que el tablero; una selección casi segura (cuota justa 1,000) respondida sin error; el reloj; el interruptor en sus ocho
  combinaciones; lo que se puede enviar; ningún campo ni frase que recomiende; nada escrito, registrado ni guardado.
- `tests/integration/test_reader_odds_api.py` (11), con base de datos real y los precios sembrados como los envía el proveedor (el extractor
  real los lee): los cien casos por la ruta; una sola cifra con el tablero; esta hoja; apagado por defecto; sesión, mismo sitio, 404, 405 y
  límite por cuenta; 403 en «solo fútbol»; validación sin repetir valores; ninguna fila escrita y ningún dato del lector en el registro; el
  reloj.
- `tests/reader_odds_cases.py`: los cien casos y las fórmulas a mano. No importa nada del código que se prueba.
- 28 mutaciones del código, una a una (comparar tras el saque, el 25 % movido o con igualdad, la distancia o el margen al revés, tres casas
  insuficientes, un aplazado comparado, la casa nunca cotizada, mercados mezclados, una casa contada dos veces, metadatos sin referencia,
  redondeos, el servicio o la puerta sin interruptor, un límite común o ninguno, encendido de nacimiento o sin el del tablero, la ruta fuera de
  «solo fútbol», la sesión muda, campos de más, cuotas que no son un número, la línea del visitante): las pruebas detectan las 28.

## Hoja de los cien casos

El criterio del plan: «servidor y prueba coinciden en 100 casos». Coinciden **100 de 100**.

Cómo leerla: en cada cifra, a la izquierda lo que dan las fórmulas a mano y a la derecha lo que respondió el servidor por la ruta real. ↺ marca
las líneas con devolución. El partido es inventado (ninguna cifra es de producción) y sus precios salen de una tabla de marcadores con el margen
de cada casa. De los cien, 91 tienen comparación (11 de ellos, atípica), 2 tienen solo dos casas, 4 no tienen referencia y 3 no son una cuota.

La hoja no envejece: una prueba la reconstruye con lo que responde el servidor y falla si una sola fila difiere
(`FBI_WRITE_READER_ODDS_SHEET=1` la reescribe).

<!-- hoja:inicio -->
| N.º | Mercado | Selección | Cuota del lector | Casa → estado | Casas | Implícita | Cuota justa | Distancia (%) | Margen (pts) | Referencia | ¿Coinciden? |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 1X2 | Local | 1,87 | Betplay → cotizada | 4 | 0,5348 · 0,5348 | 2,074 · 2,074 | -9,85 · -9,85 | 5,27 · 5,27 | suficiente | sí |
| 2 | 1X2 | Local | 2,07 | BETPLAY → cotizada | 4 | 0,4831 · 0,4831 | 2,074 · 2,074 | -0,21 · -0,21 | 0,10 · 0,10 | suficiente | sí |
| 3 | 1X2 | Local | 2,24 | Rush Bet → cotizada | 4 | 0,4464 · 0,4464 | 2,074 · 2,074 | 7,98 · 7,98 | -3,56 · -3,56 | suficiente | sí |
| 4 | 1X2 | Empate | 3,59 | Wplay → no_cotizada | 4 | 0,2786 · 0,2786 | 3,991 · 3,991 | -10,04 · -10,04 | 2,80 · 2,80 | suficiente | sí |
| 5 | 1X2 | Empate | 3,99 | Bet365 → no_licenciada | 4 | 0,2506 · 0,2506 | 3,991 · 3,991 | -0,01 · -0,01 | 0,00 · 0,00 | suficiente | sí |
| 6 | 1X2 | Empate | 5,19 | Betsson → no_cotizada | 4 | 0,1927 · 0,1927 | 3,991 · 3,991 | 30,06 · 30,06 | -5,79 · -5,79 | suficiente, atípica | sí |
| 7 | 1X2 | Visitante | 3,37 | Casa Inventada → no_licenciada | 4 | 0,2967 · 0,2967 | 3,740 · 3,740 | -9,90 · -9,90 | 2,94 · 2,94 | suficiente | sí |
| 8 | 1X2 | Visitante | 3,74 | — → sin_casa | 4 | 0,2674 · 0,2674 | 3,740 · 3,740 | -0,01 · -0,01 | 0,00 · 0,00 | suficiente | sí |
| 9 | 1X2 | Visitante | 4,64 | Betplay → cotizada | 4 | 0,2155 · 0,2155 | 3,740 · 3,740 | 24,05 · 24,05 | -5,18 · -5,18 | suficiente | sí |
| 10 | Goles | Más de 2,5 | 1,82 | BETPLAY → cotizada | 5 | 0,5495 · 0,5495 | 2,025 · 2,025 | -10,12 · -10,12 | 5,56 · 5,56 | suficiente | sí |
| 11 | Goles | Más de 2,5 | 2,02 | Rush Bet → cotizada | 5 | 0,4950 · 0,4950 | 2,025 · 2,025 | -0,24 · -0,24 | 0,12 · 0,12 | suficiente | sí |
| 12 | Goles | Más de 2,5 | 2,19 | Wplay → no_cotizada | 5 | 0,4566 · 0,4566 | 2,025 · 2,025 | 8,15 · 8,15 | -3,72 · -3,72 | suficiente | sí |
| 13 | Goles | Menos de 2,5 | 1,78 | Bet365 → no_licenciada | 5 | 0,5618 · 0,5618 | 1,976 · 1,976 | -9,91 · -9,91 | 5,56 · 5,56 | suficiente | sí |
| 14 | Goles | Menos de 2,5 | 1,98 | Betsson → cotizada | 5 | 0,5051 · 0,5051 | 1,976 · 1,976 | 0,22 · 0,22 | -0,11 · -0,11 | suficiente | sí |
| 15 | Goles | Menos de 2,5 | 2,49 | Casa Inventada → no_licenciada | 5 | 0,4016 · 0,4016 | 1,976 · 1,976 | 26,03 · 26,03 | -10,45 · -10,45 | suficiente, atípica | sí |
| 16 | Goles | Más de 2 ↺ | 1,36 | — → sin_casa | 3 | 0,7353 · 0,7353 | 1,506 · 1,506 | -9,69 · -9,69 | 7,12 · 7,12 | suficiente | sí |
| 17 | Goles | Más de 2 ↺ | 1,51 | Betplay → cotizada | 3 | 0,6623 · 0,6623 | 1,506 · 1,506 | 0,27 · 0,27 | -0,18 · -0,18 | suficiente | sí |
| 18 | Goles | Más de 2 ↺ | 1,63 | BETPLAY → cotizada | 3 | 0,6135 · 0,6135 | 1,506 · 1,506 | 8,24 · 8,24 | -5,06 · -5,06 | suficiente | sí |
| 19 | Goles | Menos de 2 ↺ | 2,68 | Rush Bet → no_cotizada | 3 | 0,3731 · 0,3731 | 2,977 · 2,977 | -9,97 · -9,97 | 3,72 · 3,72 | suficiente | sí |
| 20 | Goles | Menos de 2 ↺ | 2,98 | Wplay → no_cotizada | 3 | 0,3356 · 0,3356 | 2,977 · 2,977 | 0,11 · 0,11 | -0,04 · -0,04 | suficiente | sí |
| 21 | Goles | Menos de 2 ↺ | 3,87 | Bet365 → no_licenciada | 3 | 0,2584 · 0,2584 | 2,977 · 2,977 | 30,01 · 30,01 | -7,75 · -7,75 | suficiente, atípica | sí |
| 22 | Goles | Más de 2,25 ↺ | 1,59 | Betsson → no_cotizada | 3 | 0,6289 · 0,6289 | 1,765 · 1,765 | -9,91 · -9,91 | 6,23 · 6,23 | suficiente | sí |
| 23 | Goles | Más de 2,25 ↺ | 1,76 | Casa Inventada → no_licenciada | 3 | 0,5682 · 0,5682 | 1,765 · 1,765 | -0,27 · -0,27 | 0,16 · 0,16 | suficiente | sí |
| 24 | Goles | Más de 2,25 ↺ | 2,19 | — → sin_casa | 3 | 0,4566 · 0,4566 | 1,765 · 1,765 | 24,09 · 24,09 | -11,00 · -11,00 | suficiente | sí |
| 25 | Goles | Menos de 2,25 ↺ | 2,08 | Betplay → no_cotizada | 3 | 0,4808 · 0,4808 | 2,307 · 2,307 | -9,86 · -9,86 | 4,74 · 4,74 | suficiente | sí |
| 26 | Goles | Menos de 2,25 ↺ | 2,31 | BETPLAY → no_cotizada | 3 | 0,4329 · 0,4329 | 2,307 · 2,307 | 0,11 · 0,11 | -0,05 · -0,05 | suficiente | sí |
| 27 | Goles | Menos de 2,25 ↺ | 2,49 | Rush Bet → cotizada | 3 | 0,4016 · 0,4016 | 2,307 · 2,307 | 7,91 · 7,91 | -3,18 · -3,18 | suficiente | sí |
| 28 | Hándicap asiático | Local -1 ↺ | 2,91 | Wplay → no_cotizada | 3 | 0,3436 · 0,3436 | 3,230 · 3,230 | -9,91 · -9,91 | 3,41 · 3,41 | suficiente | sí |
| 29 | Hándicap asiático | Local -1 ↺ | 3,23 | Bet365 → no_licenciada | 3 | 0,3096 · 0,3096 | 3,230 · 3,230 | -0,00 · -0,00 | 0,00 · 0,00 | suficiente | sí |
| 30 | Hándicap asiático | Local -1 ↺ | 4,07 | Betsson → no_cotizada | 3 | 0,2457 · 0,2457 | 3,230 · 3,230 | 26,00 · 26,00 | -6,39 · -6,39 | suficiente, atípica | sí |
| 31 | Hándicap asiático | Visitante +1 ↺ | 1,30 | Casa Inventada → no_licenciada | 3 | 0,7692 · 0,7692 | 1,448 · 1,448 | -10,25 · -10,25 | 7,88 · 7,88 | suficiente | sí |
| 32 | Hándicap asiático | Visitante +1 ↺ | 1,45 | — → sin_casa | 3 | 0,6897 · 0,6897 | 1,448 · 1,448 | 0,11 · 0,11 | -0,08 · -0,08 | suficiente | sí |
| 33 | Hándicap asiático | Visitante +1 ↺ | 1,56 | Betplay → cotizada | 3 | 0,6410 · 0,6410 | 1,448 · 1,448 | 7,70 · 7,70 | -4,94 · -4,94 | suficiente | sí |
| 34 | Hándicap asiático | Local 0 ↺ | 1,39 | BETPLAY → no_cotizada | 3 | 0,7194 · 0,7194 | 1,549 · 1,549 | -10,24 · -10,24 | 7,37 · 7,37 | suficiente | sí |
| 35 | Hándicap asiático | Local 0 ↺ | 1,55 | Rush Bet → cotizada | 3 | 0,6452 · 0,6452 | 1,549 · 1,549 | 0,09 · 0,09 | -0,06 · -0,06 | suficiente | sí |
| 36 | Hándicap asiático | Local 0 ↺ | 2,01 | Wplay → no_cotizada | 3 | 0,4975 · 0,4975 | 1,549 · 1,549 | 29,79 · 29,79 | -14,82 · -14,82 | suficiente, atípica | sí |
| 37 | Hándicap asiático | Visitante 0 ↺ | 2,54 | Bet365 → no_licenciada | 3 | 0,3937 · 0,3937 | 2,823 · 2,823 | -10,02 · -10,02 | 3,94 · 3,94 | suficiente | sí |
| 38 | Hándicap asiático | Visitante 0 ↺ | 2,82 | Betsson → no_cotizada | 3 | 0,3546 · 0,3546 | 2,823 · 2,823 | -0,10 · -0,10 | 0,03 · 0,03 | suficiente | sí |
| 39 | Hándicap asiático | Visitante 0 ↺ | 3,50 | Casa Inventada → no_licenciada | 3 | 0,2857 · 0,2857 | 2,823 · 2,823 | 23,99 · 23,99 | -6,86 · -6,86 | suficiente | sí |
| 40 | Hándicap asiático | Local -0,25 ↺ | 1,64 | — → sin_casa | 3 | 0,6098 · 0,6098 | 1,824 · 1,824 | -10,07 · -10,07 | 6,14 · 6,14 | suficiente | sí |
| 41 | Hándicap asiático | Local -0,25 ↺ | 1,82 | Betplay → cotizada | 3 | 0,5495 · 0,5495 | 1,824 · 1,824 | -0,20 · -0,20 | 0,11 · 0,11 | suficiente | sí |
| 42 | Hándicap asiático | Local -0,25 ↺ | 1,97 | BETPLAY → cotizada | 3 | 0,5076 · 0,5076 | 1,824 · 1,824 | 8,03 · 8,03 | -4,07 · -4,07 | suficiente | sí |
| 43 | Hándicap asiático | Visitante +0,25 ↺ | 1,99 | Rush Bet → cotizada | 3 | 0,5025 · 0,5025 | 2,214 · 2,214 | -10,12 · -10,12 | 5,09 · 5,09 | suficiente | sí |
| 44 | Hándicap asiático | Visitante +0,25 ↺ | 2,21 | Wplay → no_cotizada | 3 | 0,4525 · 0,4525 | 2,214 · 2,214 | -0,19 · -0,19 | 0,08 · 0,08 | suficiente | sí |
| 45 | Hándicap asiático | Visitante +0,25 ↺ | 2,79 | Bet365 → no_licenciada | 3 | 0,3584 · 0,3584 | 2,214 · 2,214 | 26,01 · 26,01 | -9,32 · -9,32 | suficiente, atípica | sí |
| 46 | Hándicap asiático | Local -0,75 ↺ | 2,23 | Betsson → cotizada | 3 | 0,4484 · 0,4484 | 2,475 · 2,475 | -9,89 · -9,89 | 4,44 · 4,44 | suficiente | sí |
| 47 | Hándicap asiático | Local -0,75 ↺ | 2,47 | Casa Inventada → no_licenciada | 3 | 0,4049 · 0,4049 | 2,475 · 2,475 | -0,20 · -0,20 | 0,08 · 0,08 | suficiente | sí |
| 48 | Hándicap asiático | Local -0,75 ↺ | 2,67 | — → sin_casa | 3 | 0,3745 · 0,3745 | 2,475 · 2,475 | 7,89 · 7,89 | -2,95 · -2,95 | suficiente | sí |
| 49 | Hándicap asiático | Visitante +0,75 ↺ | 1,51 | Betplay → cotizada | 3 | 0,6623 · 0,6623 | 1,678 · 1,678 | -10,01 · -10,01 | 6,63 · 6,63 | suficiente | sí |
| 50 | Hándicap asiático | Visitante +0,75 ↺ | 1,68 | BETPLAY → cotizada | 3 | 0,5952 · 0,5952 | 1,678 · 1,678 | 0,12 · 0,12 | -0,07 · -0,07 | suficiente | sí |
| 51 | Hándicap asiático | Visitante +0,75 ↺ | 2,18 | Rush Bet → no_cotizada | 3 | 0,4587 · 0,4587 | 1,678 · 1,678 | 29,91 · 29,91 | -13,72 · -13,72 | suficiente, atípica | sí |
| 52 | Doble oportunidad | 1X | 1,23 | Wplay → no_cotizada | 3 | 0,8130 · 0,8130 | 1,368 · 1,368 | -10,10 · -10,10 | 8,21 · 8,21 | suficiente | sí |
| 53 | Doble oportunidad | 1X | 1,37 | Bet365 → no_licenciada | 3 | 0,7299 · 0,7299 | 1,368 · 1,368 | 0,13 · 0,13 | -0,09 · -0,09 | suficiente | sí |
| 54 | Doble oportunidad | 1X | 1,70 | Betsson → no_cotizada | 3 | 0,5882 · 0,5882 | 1,368 · 1,368 | 24,25 · 24,25 | -14,26 · -14,26 | suficiente | sí |
| 55 | Doble oportunidad | 12 | 1,21 | Casa Inventada → no_licenciada | 3 | 0,8264 · 0,8264 | 1,340 · 1,340 | -9,70 · -9,70 | 8,01 · 8,01 | suficiente | sí |
| 56 | Doble oportunidad | 12 | 1,34 | — → sin_casa | 3 | 0,7463 · 0,7463 | 1,340 · 1,340 | 0,01 · 0,01 | -0,00 · -0,00 | suficiente | sí |
| 57 | Doble oportunidad | 12 | 1,45 | Betplay → cotizada | 3 | 0,6897 · 0,6897 | 1,340 · 1,340 | 8,22 · 8,22 | -5,67 · -5,67 | suficiente | sí |
| 58 | Doble oportunidad | X2 | 1,72 | BETPLAY → cotizada | 3 | 0,5814 · 0,5814 | 1,913 · 1,913 | -10,07 · -10,07 | 5,86 · 5,86 | suficiente | sí |
| 59 | Doble oportunidad | X2 | 1,91 | Rush Bet → cotizada | 3 | 0,5236 · 0,5236 | 1,913 · 1,913 | -0,14 · -0,14 | 0,07 · 0,07 | suficiente | sí |
| 60 | Doble oportunidad | X2 | 2,41 | Wplay → no_cotizada | 3 | 0,4149 · 0,4149 | 1,913 · 1,913 | 26,00 · 26,00 | -10,79 · -10,79 | suficiente, atípica | sí |
| 61 | Empate no apuesta | Local ↺ | 1,39 | Bet365 → no_licenciada | 3 | 0,7194 · 0,7194 | 1,542 · 1,542 | -9,87 · -9,87 | 7,10 · 7,10 | suficiente | sí |
| 62 | Empate no apuesta | Local ↺ | 1,54 | Betsson → cotizada | 3 | 0,6494 · 0,6494 | 1,542 · 1,542 | -0,15 · -0,15 | 0,10 · 0,10 | suficiente | sí |
| 63 | Empate no apuesta | Local ↺ | 1,67 | Casa Inventada → no_licenciada | 3 | 0,5988 · 0,5988 | 1,542 · 1,542 | 8,28 · 8,28 | -4,96 · -4,96 | suficiente | sí |
| 64 | Empate no apuesta | Visitante ↺ | 2,56 | — → sin_casa | 3 | 0,3906 · 0,3906 | 2,844 · 2,844 | -9,99 · -9,99 | 3,90 · 3,90 | suficiente | sí |
| 65 | Empate no apuesta | Visitante ↺ | 2,84 | Betplay → cotizada | 3 | 0,3521 · 0,3521 | 2,844 · 2,844 | -0,15 · -0,15 | 0,05 · 0,05 | suficiente | sí |
| 66 | Empate no apuesta | Visitante ↺ | 3,70 | BETPLAY → cotizada | 3 | 0,2703 · 0,2703 | 2,844 · 2,844 | 30,09 · 30,09 | -8,13 · -8,13 | suficiente, atípica | sí |
| 67 | Córners, doble oportunidad | 1X | 1,23 | Rush Bet → no_cotizada | 4 | 0,8130 · 0,8130 | 1,367 · 1,367 | -10,02 · -10,02 | 8,15 · 8,15 | suficiente | sí |
| 68 | Córners, doble oportunidad | 1X | 1,37 | Wplay → no_cotizada | 4 | 0,7299 · 0,7299 | 1,367 · 1,367 | 0,22 · 0,22 | -0,16 · -0,16 | suficiente | sí |
| 69 | Córners, doble oportunidad | 1X | 1,70 | Bet365 → no_licenciada | 4 | 0,5882 · 0,5882 | 1,367 · 1,367 | 24,36 · 24,36 | -14,33 · -14,33 | suficiente | sí |
| 70 | Córners, doble oportunidad | 12 | 1,15 | Betsson → cotizada | 4 | 0,8696 · 0,8696 | 1,281 · 1,281 | -10,26 · -10,26 | 8,92 · 8,92 | suficiente | sí |
| 71 | Córners, doble oportunidad | 12 | 1,28 | Casa Inventada → no_licenciada | 4 | 0,7812 · 0,7812 | 1,281 · 1,281 | -0,11 · -0,11 | 0,09 · 0,09 | suficiente | sí |
| 72 | Córners, doble oportunidad | 12 | 1,38 | — → sin_casa | 4 | 0,7246 · 0,7246 | 1,281 · 1,281 | 7,69 · 7,69 | -5,58 · -5,58 | suficiente | sí |
| 73 | Córners, doble oportunidad | X2 | 1,84 | Betplay → cotizada | 4 | 0,5435 · 0,5435 | 2,049 · 2,049 | -10,19 · -10,19 | 5,54 · 5,54 | suficiente | sí |
| 74 | Córners, doble oportunidad | X2 | 2,05 | BETPLAY → cotizada | 4 | 0,4878 · 0,4878 | 2,049 · 2,049 | 0,05 · 0,05 | -0,03 · -0,03 | suficiente | sí |
| 75 | Córners, doble oportunidad | X2 | 2,58 | Rush Bet → no_cotizada | 4 | 0,3876 · 0,3876 | 2,049 · 2,049 | 25,92 · 25,92 | -10,05 · -10,05 | suficiente, atípica | sí |
| 76 | Goles | Más de 2 ↺ | 1,48 | Wplay → no_cotizada | 3 | 0,6757 · 0,6757 | 1,506 · 1,506 | -1,72 · -1,72 | 1,16 · 1,16 | suficiente | sí |
| 77 | Goles | Menos de 2 ↺ | 2,84 | Bet365 → no_licenciada | 3 | 0,3521 · 0,3521 | 2,977 · 2,977 | -4,59 · -4,59 | 1,62 · 1,62 | suficiente | sí |
| 78 | Goles | Más de 2,25 ↺ | 1,73 | Betsson → no_cotizada | 3 | 0,5780 · 0,5780 | 1,765 · 1,765 | -1,97 · -1,97 | 1,14 · 1,14 | suficiente | sí |
| 79 | Goles | Menos de 2,25 ↺ | 2,24 | Casa Inventada → no_licenciada | 3 | 0,4464 · 0,4464 | 2,307 · 2,307 | -2,92 · -2,92 | 1,30 · 1,30 | suficiente | sí |
| 80 | Hándicap asiático | Local -1 ↺ | 3,07 | — → sin_casa | 3 | 0,3257 · 0,3257 | 3,230 · 3,230 | -4,96 · -4,96 | 1,61 · 1,61 | suficiente | sí |
| 81 | Hándicap asiático | Visitante +1 ↺ | 1,43 | Betplay → cotizada | 3 | 0,6993 · 0,6993 | 1,448 · 1,448 | -1,27 · -1,27 | 0,89 · 0,89 | suficiente | sí |
| 82 | Hándicap asiático | Local 0 ↺ | 1,53 | BETPLAY → no_cotizada | 3 | 0,6536 · 0,6536 | 1,549 · 1,549 | -1,20 · -1,20 | 0,79 · 0,79 | suficiente | sí |
| 83 | Hándicap asiático | Visitante 0 ↺ | 2,70 | Rush Bet → cotizada | 3 | 0,3704 · 0,3704 | 2,823 · 2,823 | -4,35 · -4,35 | 1,61 · 1,61 | suficiente | sí |
| 84 | Hándicap asiático | Local -0,25 ↺ | 1,79 | Wplay → no_cotizada | 3 | 0,5587 · 0,5587 | 1,824 · 1,824 | -1,84 · -1,84 | 1,03 · 1,03 | suficiente | sí |
| 85 | Hándicap asiático | Visitante +0,25 ↺ | 2,15 | Bet365 → no_licenciada | 3 | 0,4651 · 0,4651 | 2,214 · 2,214 | -2,90 · -2,90 | 1,35 · 1,35 | suficiente | sí |
| 86 | Hándicap asiático | Local -0,75 ↺ | 2,39 | Betsson → cotizada | 3 | 0,4184 · 0,4184 | 2,475 · 2,475 | -3,43 · -3,43 | 1,43 · 1,43 | suficiente | sí |
| 87 | Hándicap asiático | Visitante +0,75 ↺ | 1,65 | Casa Inventada → no_licenciada | 3 | 0,6061 · 0,6061 | 1,678 · 1,678 | -1,67 · -1,67 | 1,01 · 1,01 | suficiente | sí |
| 88 | Empate no apuesta | Local ↺ | 1,48 | — → sin_casa | 3 | 0,6757 · 0,6757 | 1,542 · 1,542 | -4,04 · -4,04 | 2,73 · 2,73 | suficiente | sí |
| 89 | Empate no apuesta | Visitante ↺ | 2,61 | Betplay → cotizada | 3 | 0,3831 · 0,3831 | 2,844 · 2,844 | -8,23 · -8,23 | 3,15 · 3,15 | suficiente | sí |
| 90 | Ambos marcan | Sí | 1,85 | BETPLAY → cotizada | 2 | 0,5405 · 0,5405 | — · — | — · — | — · — | insuficiente | sí |
| 91 | Goles | Más de 3,5 | 3,40 | Rush Bet → no_cotizada | 2 | 0,2941 · 0,2941 | — · — | — · — | — · — | insuficiente | sí |
| 92 | Goles | Más de 4,5 | 6,50 | Wplay → no_cotizada | 0 | 0,1538 · 0,1538 | — · — | — · — | — · — | sin_dato | sí |
| 93 | Goles | Más de 7,5 | 41,00 | Bet365 → no_licenciada | 0 | 0,0244 · 0,0244 | — · — | — · — | — · — | sin_dato | sí |
| 94 | Córners | Más de 9,5 | 1,90 | Betsson → no_cotizada | 0 | 0,5263 · 0,5263 | — · — | — · — | — · — | sin_dato | sí |
| 95 | 1X2 | 1X | 1,30 | Casa Inventada → no_licenciada | 0 | 0,7692 · 0,7692 | — · — | — · — | — · — | sin_dato | sí |
| 96 | 1X2 | Local | 1,00 | — → sin_casa | 0 | — · — | — · — | — · — | — · — | cuota_invalida | sí |
| 97 | Goles | Más de 2,5 | 1000,50 | Betplay → cotizada | 0 | — · — | — · — | — · — | — · — | cuota_invalida | sí |
| 98 | Hándicap asiático | Local -1 ↺ | 0,50 | BETPLAY → cotizada | 0 | — · — | — · — | — · — | — · — | cuota_invalida | sí |
| 99 | 1X2 | Visitante | 1,01 | Rush Bet → cotizada | 4 | 0,9901 · 0,9901 | 3,740 · 3,740 | -73,00 · -73,00 | 72,28 · 72,28 | suficiente | sí |
| 100 | 1X2 | Empate | 1000,00 | Wplay → no_cotizada | 4 | 0,0010 · 0,0010 | 3,991 · 3,991 | 24959,01 · 24959,01 | -24,96 · -24,96 | suficiente, atípica | sí |
<!-- hoja:fin -->
