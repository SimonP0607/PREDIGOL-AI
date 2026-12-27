# IA-574 · Marcador exacto, hándicap europeo y goles par o impar

**Estado (26-dic-2026): construido y probado. Interruptor nuevo `FBI_SCORE_MARKETS`, apagado por defecto. Sin migración.**

Sexto eje del dueño, punto 9.1: «hándicap asiático y europeo», «marcador exacto» y «cualquier otro mercado real del catálogo que permita una evaluación válida».

## Qué ve el lector

Tres mercados más en «Mercados», con el mismo diseño que los demás:

| Mercado | Cómo sale |
|---|---|
| Hándicap europeo | Una línea por fila: «Valencia −1», «Empate (Valencia −1)», «Betis +1». No hay devolución: si el local gana justo por uno, acierta el empate |
| Goles: par o impar | Dos opciones |
| Marcador exacto | Los seis marcadores más probables y «Ver N marcadores más» |

Cada cuota lleva su probabilidad si pasó su prueba, igual que las demás (IA-571).

## De dónde salen

**Las cuotas.** De la última respuesta de las casas que ya se guarda para «Cuotas». No se piden otra vez ni se guardan en la serie de precios: un marcador exacto son unas 90 cuotas por respuesta y ninguna decisión lee su historia.

**La probabilidad.** De la misma distribución de marcadores que da las demás cifras de los goles, que dice al dígito el pronóstico calibrado del partido. Por eso nada se contradice: los marcadores donde gana el local suman su probabilidad de ganar, y el hándicap europeo −1 del local es su hándicap asiático −1,5.

**La probabilidad de las casas** no sale en el marcador exacto: cada casa publica los marcadores que quiere y ninguna vende «cualquier otro», así que su margen no se puede quitar sin adivinar.

## La prueba

Con 4.346 partidos jugados desde noviembre y los mismos límites de IA-571:

| Mercado | Pasan | Distancia mayor |
|---|---|---|
| Hándicap europeo, de −5 a +5 | 10 de 10 líneas | 1,0 puntos |
| Goles par o impar | 1 de 1 | 0,4 |
| Marcador exacto, hasta 5 goles por lado | 34 de 36 marcadores | 0,8 |

Los marcadores más frecuentes: 1-1 se dice el 10,0 % y ocurrió el 10,8 %; 1-0, 9,0 % y 9,5 %; 2-1, 8,8 % y 8,0 %; 0-0, 6,2 % y 5,6 %. No pasan 1-5 y 3-5, que ocurren menos de una vez en cien y se dijeron la mitad de lo que ocurrió. Con más de cinco goles de un equipo sale solo la cuota (desde IA-597, «<1 %»).

El par o impar dice siempre entre 48 % y 52 %: es la cifra correcta, casi una moneda al aire.

## Lo que no hace

- **Mi parlay no los acepta todavía.** Sus piernas se valoran y se siguen con la serie de precios guardada, y estos no están en ella. El botón dice «Mi parlay aún no acepta este mercado».
- La crónica, los picks y las decisiones no los leen.

## Encender y apagar

```
predigolctl switch set FBI_SCORE_MARKETS=on --why "…"
predigolctl switch off FBI_SCORE_MARKETS
```

Necesita el libro de precios vigentes (`FBI_ODDS_BOOK` y `FBI_ODDS_BOOK_REFRESH`), que ya está encendido.

## Dónde está

- `src/fbi/odds/quote_taxonomy.py` (`SHOWN`): los tres tipos de apuesta que se leen del libro y no se guardan.
- `src/fbi/odds/book_catalog.py` y `src/fbi/market/in_force.py` (`shown`): quién los pide.
- `src/fbi/api/services/reader_lines.py` (`Goals.exactly`, `Goals.european`, `Goals.parity`): su probabilidad.
- `src/fbi/picks/count_settlement.py`: con qué se comprueba cada uno.
- `src/fbi/market/reader_lines.json`: la medición, marcador por marcador.
- `web/src/product/match/marketCatalog.ts`: cómo se leen en la página.
