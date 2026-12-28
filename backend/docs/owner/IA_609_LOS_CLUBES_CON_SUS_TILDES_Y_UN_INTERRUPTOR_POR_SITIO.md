# IA-609 · Los clubes con sus tildes, y un interruptor por sitio

**Estado (27-dic-2026): escrito y probado. Son dos peticiones de UX del mismo día.**

## 1. Los clubes con sus tildes

### Qué veía el lector

«Penarol», «U. Catolica», «Atletico San Luis – U.N.A.M. - Pumas». El proveedor quita las tildes y recorta los nombres. En una página en español parece descuido. En diciembre se corrigieron los de Colombia (IA-516).

### Qué cambia

- **150 clubes más** de España, Portugal y América Latina llevan el nombre con que los escriben su liga y su prensa: «Peñarol», «Universidad Católica», «Pumas UNAM», «São Paulo», «Newell's Old Boys».
- **Los nueve filiales de España** se llaman como juegan: «Real Madrid Castilla» y no «Real Madrid II»; «Bilbao Athletic», «Deportivo Fabril», «Betis Deportivo», «Villarreal B».
- Cada nombre se leyó en una página pública. La página está en su línea de `config/api_football/club_names.yaml`, que ya tiene 235 clubes.

Se miraron uno por uno los 603 clubes de las ligas que seguimos en esos países, más diez de temporadas pasadas.

### Cuatro que no son como los pidió UX

| Club | Pedido | Puesto | Por qué |
|---|---|---|---|
| 1157, de Ecuador | Universidad Católica | Universidad Católica de Quito | La de Chile lleva el mismo nombre y han coincidido en ocho copas desde 2019 |
| 1179, de Paraguay | Libertad | Libertad Asunción | Ecuador tiene otro Libertad, que juega la Sudamericana |
| 1175, de Paraguay | Nacional de Asunción | Nacional Asunción | Así lo escriben ESPN y su federación |
| 434, de Argentina | Gimnasia de La Plata | Gimnasia La Plata | Así lo escribe ESPN |

América de Quito (1990) se queda como estaba: no se encontró una página que lo escriba.

### Qué no se rompe

Todo lo que compara nombres lo hace sin tildes y conoce los otros nombres de cada club. Con los nombres nuevos se volvieron a casar los partidos que Kalshi, Polymarket y Smarkets tenían el 27-dic: los que casaban siguen casando. Las noticias encuentran al club escrito con tilde o sin ella.

### Cuándo se ve

El trabajo de la noche (`catalogue_refresh`) pone el nombre en los clubes guardados. Los partidos nuevos llegan ya con él. Las crónicas ya publicadas conservan el nombre con que se escribieron.

## 2. Un interruptor por sitio

La vista de UX enseña Kalshi, Polymarket y Smarkets. Ahora se puede dejar fuera uno sin tocar los otros dos:

```
predigolctl switch set FBI_EXCHANGE_KALSHI=off --why "..."
predigolctl switch set FBI_EXCHANGE_KALSHI=on --why "..."
```

Igual con `FBI_EXCHANGE_POLYMARKET` y `FBI_EXCHANGE_SMARKETS`. Los tres nacen encendidos. Uno apagado no sale en `GET /matches/{id}/exchanges`; se sigue leyendo y guardando. Sin `FBI_EXCHANGES=on` no sale ninguno.

## Dónde está

`config/api_football/club_names.yaml`, `fbi/ingestion/club_names.py`, `fbi/competitions/reserves.py` (los filiales con nombre propio), `fbi/api/switches.py` (`exchange_shown`), `fbi/api/services/exchanges.py`. Pruebas: `test_club_names_ia609.py` y `test_exchanges_ia603.py`.
