# IA-577 · Los demás mercados que cotizan las casas

**Estado (26-dic-2026): construido y probado. Va con el mismo interruptor que IA-574, `FBI_SCORE_MARKETS`, apagado por defecto. Sin migración.**

Sexto eje del dueño, punto 9.1: «cualquier otro mercado real del catálogo que permita una evaluación válida».

## Por qué

Las casas mandan sus precios de todos los mercados y PrediGol ya los guarda. De 31 de ellos no leía nada: el hándicap asiático de córners y el marcador exacto del primer tiempo, con cuatro casas cada uno, y muchos con dos. Ahora los lee todos, sin pedir nada más a las casas.

## Qué ve el lector

En «Mercados», con el mismo diseño, cada uno en su familia:

| Familia | Mercados nuevos |
|---|---|
| Goles | Resultado y ambos marcan · Resultado y total de goles · Total de goles y ambos marcan · Gana sin recibir gol · Portería a cero · Diferencia de goles · Número exacto de goles (partido y cada equipo) · Goles por tramos · Par o impar de cada equipo |
| Por tiempos | Hándicap europeo, marcador exacto y número exacto de goles de cada tiempo · Gana las dos mitades · Gana al menos una mitad · Hay gol en las dos mitades · Ambos marcan en las dos mitades |
| Córners | Hándicap asiático y europeo · Más, exacto o menos · Par o impar |
| Tarjetas | Hándicap asiático y europeo |

Cada cuota lleva la probabilidad de PrediGol si esa opción pasó su prueba.

## La prueba

Con los mismos límites que las demás (IA-571): 3.000 partidos o más, y lo dicho a no más de punto y medio de lo ocurrido.

| Mercado | Partidos | Pasan | Lo que no pasa |
|---|---|---|---|
| Resultado y ambos marcan | 4.346 | 5 de 6 opciones | Empate con goles: se dijo 16,8 % y ocurrió 18,4 % |
| Resultado y total | 4.346 | 22 de 24 | Local y más de 1,5; empate y más de 1,5 |
| Total y ambos marcan | 4.346 | 13 de 16 | Dos opciones de 1,5 y una de 4,5 |
| Portería a cero, gana sin recibir gol | 4.346 | 4 de 4 | — |
| Número exacto de goles, del partido y de cada tiempo | 4.346 y 4.223 | 50 de 51 | Un gol justo del local: 30,8 % y 32,7 % |
| Goles por tramos | 4.346 | 26 de 26 | — |
| Diferencia de goles | 4.346 | 9 de 10 | Empate con goles |
| Par o impar de cada equipo | 4.346 | 1 de 2 | El del local: 46,6 % y 48,7 % |
| Hándicap europeo de cada tiempo | 4.223 | 12 de 12 líneas | — |
| Marcador exacto de cada tiempo | 4.223 | 29 de 32 | 1-1, 3-2 y 3-3 del primero |
| Gana las dos, gana al menos una, gol en las dos, ambos en las dos | 4.223 | 7 de 8 | El visitante gana al menos una |
| Hándicap de córners, asiático y europeo | 8.292 | 47 de 47 líneas | — |
| Córners: más, exacto o menos; par o impar | 9.186 | 12 de 12 | — |
| Hándicap de tarjetas, asiático y europeo | 7.058 | 25 de 25 líneas | — |

Lo que no pasa se enseña con su cuota y sin porcentaje.

## Los dos equipos no van cada uno por su lado

El primer intento restaba los córners de un equipo a los del otro como si no tuvieran que ver. No pasaba en 17 de 35 líneas: que el local saque cinco córners más que el visitante se decía el 17,8 % de las veces y ocurría el 20,3 %. Quien domina saca los córners que el otro no saca. En las tarjetas es al revés: un partido áspero tiene más para los dos.

Cuánto van juntos es un solo número por conteo, medido en los partidos ya jugados: **−0,585 en los córners y +0,884 en las tarjetas**, en una escala de −1 a 1. Cada mitad de los partidos se juzgó con lo aprendido en la otra. Con él pasan todas las líneas.

No mueve nada más: los córners de cada equipo siguen siendo los de su modelo, y quién saca más es lo que ya dice la página.

### 28-dic-2026 (IA-629): quién saca más sale de esa misma cuenta

«Quién saca más córners» y «quién recibe más tarjetas» seguían restando los dos conteos como si no tuvieran que ver. En las tarjetas, el empate se decía 1,5 puntos menos de lo que ocurre: por una centésima no pasaba su prueba, y de ella cuelgan todos sus hándicaps, que salían con su cuota sola.

Ahora el resultado y los hándicaps se leen de la misma diferencia, con dos números por conteo: cuánto van juntos los dos equipos y cuánto más o menos de lo que eso da acaban empatados. Cada mitad de los partidos se juzgó con lo aprendido en la otra.

| | Se decía | Ocurrió | Ahora se dice |
|---|---:|---:|---:|
| Córners, 18.774 partidos: el local saca más | 53,9 % | 53,9 % | 53,8 % |
| …los mismos los dos | 10,1 % | 9,0 % | 9,0 % |
| …el visitante saca más | 36,0 % | 37,1 % | 37,2 % |
| Tarjetas, 18.590 partidos: el local recibe más | — | 33,7 % | 34,1 % |
| …las mismas los dos | — | 21,2 % | 21,2 % |
| …el visitante recibe más | — | 45,1 % | 44,7 % |

- La distancia media en los hándicaps de córners baja de 0,34 a 0,14 puntos; en los de tarjetas, de 0,34 a 0,22.
- Entran quién recibe más tarjetas, su doble oportunidad y los hándicaps de tarjetas. Pasan **966 de 1.001 líneas**; ninguna sale.
- Vale en todas partes: el pronóstico, «Mercados» y la crónica leen esa cifra. Una línea que el dueño firmó y que aquí no se puede medir conserva la suya.

## Por qué nada se contradice

- **Los goles** salen de la misma distribución de marcadores que las demás cifras (IA-571). «Gana el local y ambos marcan» más «gana el local y no marcan ambos» es, exacto, lo que gana el local.
- **Una sola definición** dice lo que pide cada opción. Con ella se calcula su probabilidad y con ella se comprueba al acabar el partido.

## Lo que no hace

- Mi parlay no los acepta todavía; el botón lo dice. Es del décimo eje.
- La crónica, los picks y las decisiones no los leen.
- «Gana sin recibir gol», «gana las dos mitades» y «gana al menos una» no dicen la probabilidad de las casas: sus dos opciones no cubren todo lo que puede pasar, así que su margen no se puede quitar.

## Encender y apagar

```
predigolctl switch set FBI_SCORE_MARKETS=on --why "…"
predigolctl switch off FBI_SCORE_MARKETS
```

La ficha del dueño los lee siempre, con el interruptor apagado también.

## Dónde está

- `src/fbi/market/score_events.py`: qué pide cada opción.
- `src/fbi/market/count_difference.py`: la diferencia de córners y de tarjetas.
- `src/fbi/odds/quote_taxonomy.py` (`SHOWN`): los tipos de apuesta que se leen.
- `src/fbi/api/services/reader_lines.py`: su probabilidad.
- `src/fbi/market/reader_lines.json`: la medición, opción por opción (`together`: cuánto van juntos los dos equipos).
- `scripts/ia_reader_lines.py`: cómo se mide.
- `web/src/product/match/scoreSelections.ts`: cómo se dicen.
