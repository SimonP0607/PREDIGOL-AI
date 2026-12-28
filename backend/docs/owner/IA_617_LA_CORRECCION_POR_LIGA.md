# IA-617 · Las 43 ligas nuevas, medidas una por una, y la corrección por liga

*Intelligence, 28-dic-2026. Preguntó: «¿Ya se acoplaron a como teníamos las demás ligas, medidas y calibradas?». Su sí a la corrección, el mismo día: «SI HAZLO».*

## Qué cambia para quien lee

Donde ninguna casa tiene cuota de un partido:

- **Más de 2,5 goles y ambos marcan** tienen en cuenta el nivel de cada liga. Túnez pasa de 41 de cada 100 a 32 en «más de 2,5»; ocurrió en 29.
- **Quién gana** también se dice. Hasta hoy, sin cuota no se decía.
- Una liga donde una cifra se aparta de lo que ocurre no enseña esa cifra hasta que pase.

Donde hay cuota de casas no cambia nada.

## Qué se midió

Cada partido se pronostica con lo que se sabía el lunes de su semana: los modelos de producción se ajustan otra vez cada semana, y la corrección usa los 28 días de antes.

**Las 43 ligas nuevas, últimos 12 meses (9.543 partidos).** Con la corrección de antes pasaban 36. No pasaban 7, en «más de 2,5 goles»: Argelia, España (Primera RFEF, grupo 1), Hong Kong, Italia (Serie C, grupo C), Marruecos, Países Bajos (Tweede Divisie) y Túnez, esta también en «ambos marcan».

**Por qué.** La corrección trataba igual a todas las ligas y acercaba cada cifra a la mitad. En una liga de pocos goles eso la aleja de lo que pasa.

**La corrección nueva** separa dos cosas: cuánto pesa el nivel de la liga (su propia frecuencia de los dos últimos años) y cuánto lo que el modelo dice del partido más allá de ese nivel. En «quién gana» usa los dos modelos que ya teníamos, el Elo y el de goles.

| Ligas que se apartan | Corrección de antes | Con el nivel de la liga |
|---|---|---|
| Más de 2,5 goles | 18 de 171 | 4 de 171 |
| Ambos marcan | 10 de 171 | 3 de 171 |
| Quién gana | 28 de 162 (sin corregir) | 4 de 162 |

El azar solo ya dejaría fuera entre 2 y 6.

## La prueba

El año anterior se usó para elegir la forma, así que no sirve para darla por buena. El protocolo `AD-B15` se escribió a las 03:09 UTC del 28-dic, antes de mirar los partidos del 28-dic-2024 al 27-dic-2025. Pide tres cosas a cada mercado, y los tres las cumplen:

| | Más de 2,5 | Ambos marcan | Quién gana |
|---|---|---|---|
| Partidos | 41.489 | 41.489 | 39.246 |
| Error frente a lo de hoy, en milésimas (95 %) | −2,3 (−3,3 a −1,4) | −0,7 (−1,4 a −0,1) | −6,5 (−8,1 a −4,8) |
| Desajuste mayor (tope: 3 puntos) | 0,4 puntos | 0,6 puntos | 0,6 puntos |
| El mismo, en las 43 nuevas | 0,6 | 1,6 | 1,5 |
| Ligas que se apartan (tope: 5 de cada 100) | 1 de 164 | 2 de 164 | 1 de 156 |

En el año que se miró primero, «ambos marcan» mejora 0,8 milésimas, con un margen que llega a cero. Es el que menos gana.

**Lo que no pasa.** Quién gana solo con el Elo, en los partidos que no tienen modelo de goles (copas y amistosos): se desajusta más de 3 puntos. Ahí sigue sin decirse. Desde [IA-619](IA_619_QUIEN_GANA_SIN_CUOTA_SOLO_EN_LIGAS.md), quién gana sin cuota se dice solo en partidos de liga.

## Las que se quedan sin una cifra

| Cifra | Ligas |
|---|---|
| Más de 2,5 goles | Primera B de Colombia, Veikkausliiga (Finlandia), National League (Inglaterra) y Serie C, grupo A (Italia, nueva) |
| Ambos marcan | Liga Profesional Argentina, Veikkausliiga (Finlandia) y Premier League de Singapur (nueva) |
| Quién gana | Premier League (Inglaterra), Eredivisie, Jordania (nueva) y Baréin (nueva) |

Solo cuenta cuando no hay cuota de casas; en la Premier League o la Eredivisie casi siempre la hay. Se vuelve a medir el 4-ene y después cada mes.

## Cómo está hecho

- `fbi.outcomecal.levels`: la forma, el ajuste de cada día y lo que se le aplica a un partido. El trabajo `outcome_cal_fit` (00:15 de Colombia) guarda el ajuste del día en la misma tabla que el anterior, con la versión `outcome-cal-v2`.
- La página del partido y las listas leen lo mismo (`fbi.api.services.forecast`), así que la cifra es una sola.
- `fbi/outcomecal/leagues.json`: las ligas que se apartan, de las dos versiones.
- `scripts/ia_league_levels.py`: la medición completa, para repetirla.

## Firmar, mirar y deshacer

```
python -m scripts.ia_outcome_cal_fit fit --version outcome-cal-v2 --write
python -m scripts.ia_outcome_cal_fit sign --version outcome-cal-v2 --market 1X2 --line 0 --role CHAMPION --signed-by "Simon" --signature "…" --confirm-owner
python -m scripts.ia_outcome_cal_fit status --version outcome-cal-v2
```

Se firma por mercado (`OU` 2,5, `BTTS` 0 y `1X2` 0). Con `--role RETIRED`, ese mercado vuelve a como estaba.
