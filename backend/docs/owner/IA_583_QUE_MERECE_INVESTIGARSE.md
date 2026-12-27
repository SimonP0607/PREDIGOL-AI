# IA-583 · Qué mercados merecen investigarse

Sexto eje del dueño, punto 9.4, clase 4: «mercados que merecen investigación contextual». Su regla: «la investigación y explicación profunda deben concentrarse donde exista una razón objetiva para hacerlo».

## 1. Qué hace

De cada partido de las próximas horas dice qué líneas merecen gastar en investigar, y por qué. Las cuatro razones:

| Razón | Cuándo | Por qué cuenta |
|---|---|---|
| Cuota con valor | La mejor cuota paga más de lo que vale nuestra cifra con su error ya descontado | Antes de fiarse, hay que saber qué ven las casas |
| Cuota movida | El consenso de las casas se movió 3 puntos o más en un día | Alguien supo algo. Medido en 17.642 líneas de córners y tarjetas: le pasa a una de cada diez, y lo que ocurrió fue 5,7 puntos más hacia ese lado de lo que las casas decían un día antes |
| Faltan habituales | A un equipo le falta el 18 % o más de sus minutos de siempre (dos fijos), según la lista del proveedor, y aún no hay alineación | Nuestra cifra no lo sabe hasta que sale la alineación. Le pasa a uno de cada siete partidos con lista |
| Cambio de entrenador | Una fuente que cuenta lo dice | Lo que el equipo venía haciendo puede no valer |

Una diferencia entre nuestra cifra y la de las casas **no** es una razón: el dueño lo dejó dicho («como si por sí sola demostrara valor real»).

Solo entran líneas con cifra calibrada y con tres casas o más. Cada razón toca los mercados donde puede pesar: quién falta, al resultado, los goles, los córners y los tiros, y no a las tarjetas, donde se midió que no dice nada (IA-578); un entrenador nuevo, al resultado y a los goles.

**Primera lectura en producción** (27-dic-2026, 40 partidos de las 36 horas siguientes): de 30.251 cuotas, 117 merecen investigarse, y 18 de los 40 partidos no tienen ninguna. Por razón: 83 líneas con la cuota movida, en 16 partidos, y 41 con valor, en 17. Ese día la lista de bajas de esos partidos no llegaba al 18 % en ningún equipo, y no había entrenadores nuevos.

## 2. Qué no hace

- No gasta. Dice dónde habría una razón para gastar; el reparto del dinero es de los ejes 11 y 12.
- No la lee ningún pick. Una línea que merece investigarse no es una línea recomendada.
- No la ve ningún lector.

## 3. Cómo se pide

`python -m scripts.ia_market_sheet research --hours 48 --cap 40` (solo lectura). Las reglas están en `fbi.market.sheet` (`REASONS`, `researched`); lo que lee de cada partido, en `scripts/ia_market_sheet.py`.
