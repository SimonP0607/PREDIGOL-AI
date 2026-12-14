# IA-382 · Zonas revisadas: National League North y Première Ligue

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

Desde IA-375, de una temporada que nadie ha revisado contra su reglamento la crónica dice solo el puesto. El worker apunta cada día las temporadas sin revisar que salen en los paquetes. Dos de ellas tienen muchos partidos antes de marzo y zonas del proveedor:

- **National League North** (Inglaterra, quinta categoría): 182 partidos hasta el 28-feb.
- **Arkema Première Ligue** (primera división femenina de Francia): 30 partidos.

Sus lectores leían «Morecambe es 8.º en la tabla», sin la distancia a los puestos de playoff.

## Qué hace ahora

Las dos temporadas pasan a la lista de revisadas (`fbi.ai.context.REVIEWED_ZONES`), con las palabras que el proveedor usaba al revisarlas (`fbi.ai.reviewed_words`, IA-379). Si el proveedor cambia esas palabras, la crónica vuelve a decir solo el puesto.

## Revisión

- **National League North 2026-27:** 24 equipos, como la National League South (revisada el 13-dic). El campeón asciende; el 2.º y el 3.º van a las semifinales del playoff; del 4.º al 7.º, a los cuartos; los cuatro últimos descienden.
  - Fuente: en.wikipedia, «2026–27 National League», tabla del 9-dic. En 2025-26 descendieron cuatro (Curzon Ashton, Alfreton Town, Peterborough Sports y Leamington).
  - Las palabras del proveedor del 12-dic dicen lo mismo, puesto a puesto: «Promotion - National League» el 1.º, «(Play Offs: Semi-finals)» el 2.º y el 3.º, «(Play Offs: Quarter-finals)» del 4.º al 7.º y «Relegation» del 21.º al 24.º.
- **Arkema Première Ligue 2026-27:** 12 equipos. Las cuatro primeras juegan la fase final (semifinales el 15-may-2027, final el 5-jun); las dos últimas descienden.
  - Fuente: fr.wikipedia, «Championnat de France féminin de football 2026-2027»: «Une phase finale réunissant les quatre premières équipes», «11e et 12e : relégation».
  - Las palabras del proveedor del 13-dic: «Promotion - Premiere Ligue Women (Play Offs: Semi-finals)» del 1.º al 4.º y «Relegation - Seconde Ligue Women» el 11.º y el 12.º.
  - El proveedor no nombra las plazas de Champions femenina, así que la crónica no las cuenta.

## Comprobado

- **En local:** las pruebas de las temporadas revisadas (IA-375) y de sus palabras (IA-379), con las dos nuevas; `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic, en solo lectura: las frases de tabla y de movimiento de los partidos de los seis días siguientes, con `main` (`1c062cca`) y con esta rama, con las plazas encendidas como en producción.
  - Cambian 36 equipos, todos de estas dos ligas: los 24 de la National League North del 19-dic y los 12 de la Première Ligue del 19-dic. Ningún otro equipo ni ninguna frase de movimiento cambia.
  - Las 36 frases, leídas a mano contra su tabla: todas ciertas. Por ejemplo, «Chester es 3.º, en puestos de playoff de ascenso, a 2 puntos de los puestos de ascenso directo», «Brackley Town es 15.º en la tabla, a 8 puntos de los puestos de playoff de ascenso y con 6 puntos de margen sobre los puestos de descenso directo», «Marseille W es 5.º en la tabla, a 2 puntos de la zona de clasificación a la siguiente fase».

## Lo que no hace

- No revisa las ligas partidas que el worker apunta (Chipre, Israel, Rumanía, Austria, Serbia, Bulgaria, Dinamarca, Suiza): con sus palabras, la lectura de las zonas llamaría «plazas internacionales» a todo el grupo por el título y, en varias, «descenso» al 7.º. Revisarlas pide decidir antes qué se cuenta de un grupo, como se hizo con Grecia, donde hoy la crónica dice solo el puesto.
- No revisa todavía la J2, la J3, la Premier League rusa ni la Stars League de Catar: vuelven en enero y febrero, y sus partidos aún no entran en los días que se pueden medir.
