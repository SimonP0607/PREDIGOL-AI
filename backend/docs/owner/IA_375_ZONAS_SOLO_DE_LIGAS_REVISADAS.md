# IA-375 · Las zonas de la tabla, solo de las temporadas revisadas contra su reglamento

**Estado (14-dic): probado en local y medido en producción, en solo lectura. Sin interruptor ni migración.**

## Qué pasaba

El proveedor pone en cada tabla las palabras de sus zonas: «Relegation», «Promotion - Champions League», «Play Offs»… La lectura y la crónica las cuentan, y desde el 13-dic (`FBI_CONTEXT_PLACES=on`) con la plaza exacta.

La revisión del 13-dic (IA-363) leyó las zonas de las 51 ligas con partidos en los cinco días siguientes. Las comparó con el reglamento de 2026-27 y, para las plazas internacionales, con el reparto de 2027-28. En 12 de las 51 las palabras del proveedor no eran las de esta temporada, o ninguna fuente las confirmaba:

- un descenso de más (2. Liga de Austria, segunda de Egipto);
- un playoff que la liga no tiene (Eerste Divisie);
- plazas internacionales de la temporada anterior, o que se quedan cortas (Croacia, Ecuador, Tailandia, EAU, Arabia Saudí, Japón);
- un descenso que la temporada no tiene (Superliga india);
- dos temporadas sin fuente (Division 1 de EAU, Ucrania).

Varias de esas frases ya se habían publicado, por ejemplo «SKN ST. Polten es 13.º en la tabla, con 3 puntos de margen sobre los puestos de descenso directo». Las corrigieron IA-358, IA-362 e IA-363.

**Lo que quedaba abierto.** Una liga que empieza temporada, o que entra por primera vez en los días siguientes, trae las palabras del proveedor sin que nadie las haya leído. Con casi una de cada cuatro ligas mal, eso volvería a publicar plazas falsas. Pasará en enero, cuando empiecen las temporadas nuevas de América y Asia.

## Qué hace ahora

- Hay una lista de las temporadas revisadas, por liga y temporada del proveedor (`fbi.ai.context.REVIEWED_ZONES`). Son 53. Las 51 del 13-dic: las 49 ligas de la medición de esa mañana (IA-363), la 2. Liga de Austria (IA-362) y la Champions africana (IA-368). Las que corrigen `WITHHELD_ZONES` y `ZONE_PLACES` también cuentan como revisadas.
- Y dos leídas hoy, 14-dic: la fase liga de la Champions y la de la Europa League, que vuelven el 19 y el 21-ene. Su reglamento de 2026/27 (artículo 17) dice que del 1.º al 8.º van a octavos, y del 9.º al 24.º a la eliminatoria previa; del 25.º al 36.º quedan fuera. Las palabras del proveedor coinciden.
- De una temporada que no está en la lista no se cuenta ninguna zona. Ni la zona, ni la distancia a ella, ni la pelea por ella, ni la plaza, ni lo que el partido cambia en ella. Solo el puesto de cada equipo, que es la propia tabla del proveedor: «Side es 6.º en la tabla.»
- La siguiente temporada de una liga revisada es otra temporada, y se revisa otra vez: las zonas cambian con la temporada.
- Una temporada se añade a la lista el día que se leen sus zonas contra su propio reglamento, con la fuente en el commit que la añade. Nunca porque las palabras del proveedor parezcan bien.
- Cada día, el worker escribe una vez por temporada `ai.packet.zones_unreviewed`, con la liga, la temporada y la competición. Es la lista de lo que hay que revisar.

## Comprobado

- **En local:**
  - Pruebas unitarias con la tabla real de la Superliga india. Sin revisar quedan el puesto, los puntos y los partidos, ninguna zona, ninguna distancia, ninguna pelea y ninguna plaza.
  - Cada temporada que el código corrige está en la lista; una temporada siguiente no lo está.
  - Prueba de integración con un paquete real: sin revisar, la crónica dice «Side es 6.º en la tabla.» y «Side es 5.º en la tabla.»; revisada, vuelven la zona de descenso y la frase de IA-354.
  - Las pruebas inventan sus ligas, así que en ellas todas cuentan como revisadas (`tests/conftest.py`). Las de esta pieza leen la regla de producción.
  - Toda la batería unitaria pasa, salvo una prueba que compara las versiones instaladas en mi entorno local con las fijadas (`opentelemetry-api`), que no es del código. Pasan también las pruebas de integración de paquete, tabla, lectura, historia y crónica. `ruff` y `mypy`, limpios.
- **Medido en producción** el 14-dic a las 02:50 UTC, en solo lectura, con `main` (`4e8d4353`, ya desplegado) y con la rama, con `on` y con `shadow`. Son 363 equipos de los partidos de los cinco días siguientes.
  - Las frases de tabla de la crónica, en español y en inglés, salen iguales en los 363. También las 34 de lo que cambia el partido.
  - Los hechos de la lectura salen iguales.
  - Solo cambian 14 equipos de tres ligas sin revisar que se parten en dos grupos: la 1. Division de Chipre, la Liga I de Rumanía y la Ligat Ha'al de Israel. Pierden un bloque de plazas que ya estaba vacío (ninguna plaza ni pelea), y su frase sigue siendo el puesto: «Pafos es 6.º en la tabla.».
  - Las demás ligas sin revisar de esos días (la I-League, la Division 1 saudí, la Premier Soccer League sudafricana y cuatro ligas inglesas de séptima división) no traen zonas del proveedor, así que no cambian.

## Riesgo y vuelta atrás

- Solo quita hechos: nunca añade una zona ni cambia un puesto.
- En los partidos de los próximos días no quita ninguna frase ni ningún hecho de la lectura. Lo que quitará es lo de las temporadas que empiecen sin revisar, hasta que alguien las revise.
- No cambia ningún modelo, regla de picks, probabilidad, interruptor ni el diseño. Sin migración.
- Vuelta atrás: revertir el commit.
