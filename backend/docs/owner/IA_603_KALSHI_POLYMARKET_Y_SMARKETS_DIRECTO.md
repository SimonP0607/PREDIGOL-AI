# IA-603 · Kalshi, Polymarket y Smarkets, leídos directamente

**Estado (27-dic-2026): escrito y probado. Nace apagado. Primero en sombra: se leen y se guardan. Con `on` los ven los lectores.**

## Qué pidió el dueño

- 26-dic-2026: conectar «algo parecido a las casas de apuesta y son los mercados de predicción como Kalshi y polymarket que también traen fútbol».
- 27-dic-2026: «VAMOS A CONECTAR KALSHI, POLYMARKET Y SMARKETS DIRECTO Y VAMOS A AGREGAR LAS LIGAS FALTANTES QUE ESTOS MUESTRAN».

Este código es la conexión. Las ligas que faltan entran por tandas (`config/expansion.yaml`).

## Qué hace

Cada quince minutos, sin cuenta ni clave, mira en los tres sitios los partidos de los próximos ocho días, reconoce cuáles son nuestros y guarda sus cuotas.

| Sitio | Qué es | Partidos nuestros en ocho días | Selecciones por partido | Lo que tarda |
|---|---|---|---|---|
| Kalshi | Mercado de predicción | 192 de 201 | 6 en las ligas pequeñas, 114 en las grandes | 44 s |
| Polymarket | Mercado de predicción | 210 de 242 | 47, hasta 111 | 16 s |
| Smarkets | Bolsa de apuestas | 251 de 270 | 270, hasta 687: resultado, goles, mitades, córners, tarjetas, tiros, jugadores | 110 partidos en 204 s; admite 20 preguntas de cuotas por minuto, y el resto queda para la pasada siguiente |

Medido en producción el 27-dic-2026, sin escribir nada. Los que no casan son de ligas que aún no seguimos.

- **De quién es cada partido.** La competición la dice el sitio (`config/market/exchanges.yaml`, leída a mano: 180, 176 y 129). Dentro de ella, los mismos dos equipos en su lado y a menos de dos horas. Un solo partido que cumpla, o ninguno. Ningún partido casó dos veces.
- **Con qué nombres.** Cada cuota lleva la clave de nuestro catálogo: mercado, parte del partido, línea y selección. Así una fila de Kalshi va debajo de las casas en la misma línea. En Crystal Palace – Arsenal, 71 selecciones estaban en los tres sitios.
- **Cuándo se lee otra vez.** Cada cuarto de hora en la última hora, cada hora en las seis anteriores, y dos veces al día cuando falta una semana. Cuando el partido empieza no se lee más: queda la última cuota de antes.

## Qué cuota se dice

Lo que cobraría un lector después de la comisión del sitio. Sin ese descuento no se puede comparar con una casa.

| Sitio | Comisión |
|---|---|
| Kalshi | 0,07 × p × (1 − p) por contrato (su tabla del 7-jul-2026) |
| Polymarket | 0,05 × p × (1 − p) en partidos (sus documentos, 27-dic-2026) |
| Smarkets | 2 % de lo ganado (su tarifa normal) |

No todas las cuotas se enseñan (`exchange-price-v1`). Una cuota sale si:

1. hay alguien a los dos lados y están cerca: tres centavos o un tercio del precio;
2. se puede apostar algo a ese precio: cinco, en la moneda del sitio, o algo menos que gane cincuenta;
3. donde las selecciones cubren todo lo que puede pasar, suman lo que deben (del 98 al 120 %).

**Y lo que dicen las casas.** Si el resultado de un sitio está a más de 12 puntos de las casas, es otro partido o los equipos están al revés: se guarda y no se enseña. Medido en los partidos con cuota de las casas (72, 70 y 59), la distancia habitual es de 0,7 a 0,8 puntos.

## Dónde se guarda

| Tabla | Qué lleva |
|---|---|
| `market.exchange_matches` | Los partidos de cada sitio, y cuál de los nuestros es cada uno |
| `market.exchange_book` | La última lectura de un partido, entera |
| `market.exchange_prices` | Los mercados principales cada vez que se mueven un centavo. Solo admite añadir |
| `market.exchange_reads` | Una fila por pasada: cuántos encontró, qué competiciones no conoce y qué nombres no reconoce |

Las cuotas de la página están en otra tabla (`market.odds_snapshots`) y ahí no entra ninguna de estas. Ni el consenso, ni los picks, ni Mi parlay las leen. Tampoco ningún modelo de lenguaje.

## Lo que ve el lector

`GET /api/v1/matches/{id}/exchanges`, con `FBI_EXCHANGES=on`: qué sitios tienen cuota, a qué hora se leyó y lo que paga cada selección. `exchanges` en `/auth/me` dice si está encendido. La vista la dibuja UX, junto a «Comparar casas»: el nombre del sitio, sin enlaces.

## Las diez preguntas del alta (`DISCIPLINA_CONOCIMIENTO_Y_ALTA_PROVEEDORES.md`, §3)

| | Pregunta | Respuesta (27-dic-2026) |
|---|---|---|
| 1 | Editor | Los tres publican sus propias cuotas |
| 2 | Términos | Los suyos. El dueño decidió la conexión directa el 27-dic-2026 |
| 3 | De dónde sale el dato | De lo que se cruzan sus clientes |
| 4 | Precio creíble | Es público y gratis |
| 5 | Necesidad | Más sitios donde comparar una cuota; y medir si dicen más que las casas |
| 6 | Lo da API-Football | No |
| 7 | Alternativa | The Odds API (IA-591): once ligas y solo el ganador |
| 8 | Qué se hace con él | Se enseña con su nombre, sin enlaces ni promoción; no se redistribuye en bloque ni lo lee un modelo de lenguaje |
| 9 | Coste | Cero. Unas 140, 21 y 250 llamadas por pasada completa |
| 10 | Quién lo mantiene | El trabajo `exchange_prices`; sin secretos. Si un sitio dice que no (401, 403, 451), se le deja en paz y queda escrito |

## Qué sigue

- **Cada día:** `python -m scripts.ia_exchanges coverage --days 2` dice qué trajo cada pasada, las competiciones nuevas de los sitios que nadie ha apuntado y los nombres que no reconocemos.
- **16-ene-2027:** `python -m scripts.ia_exchanges score --days 21` los compara con las casas y con el pronóstico de PrediGol en los partidos ya jugados. Hasta entonces no se dice que un sitio acierte más.
- Los tiros de cada jugador, que Smarkets y Polymarket también tienen, no se leen aún: nuestro catálogo los separa por equipo y ellos no dicen de cuál es cada hombre.

## Vuelta atrás

`predigolctl switch off FBI_EXCHANGES`. Las tablas se quedan.
