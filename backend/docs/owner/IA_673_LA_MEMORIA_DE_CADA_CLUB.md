# IA-673 · La memoria de cada club

**Estado (31-dic-2026): escrita y probada en local con 555 hojas de 468 clubes de verdad. Falta publicarla.** Es su cuarta decisión del octavo eje. No gasta: la hace el código con los partidos terminados, y ningún modelo de lenguaje la escribe.

## Qué es

Una hoja por club, competición y temporada. Se rehace entera cada mañana a las 6:20 (hora de Colombia) con los partidos que ya terminaron, y no con los picks de antes. Ocho bloques:

| Bloque | Qué dice |
|---|---|
| Rivales | Cómo le va contra el tercio alto, el medio y el bajo de la tabla |
| En casa y fuera | Resultados y ocasiones de cada lado |
| Mercados | Cuántas veces hubo más de 1,5, 2,5 y 3,5 goles, marcaron los dos, hubo gol antes del descanso, y más córners y tarjetas que la mitad de los partidos de su liga |
| Según cómo va el partido | Cuando marca primero, cuando recibe primero, con un hombre menos y con tres días de descanso o menos |
| El técnico | Desde cuándo está en esa competición, y los números de antes de él y con él. Quien lo reemplazó uno o dos partidos no cuenta como técnico nuevo |
| Ocasiones a favor y en contra | Cuántos goles valen las ocasiones que crea y las que concede, de cinco en cinco partidos |
| Titulares | Cómo le va con cada titular habitual y sin él |
| Lo que la página esperaba | Cuántas veces se dio lo más probable, cómo le fue de favorito, y sus partidos inesperados uno por uno |

## Las palabras

Cada línea lleva **cuántos partidos tiene detrás**, **lo normal en su liga** en esos mismos días y una de estas palabras:

- **Tendencia**: se aparta de su liga, lo dicen las dos mitades de sus partidos, y se demostró que esa clase de línea se mantiene.
- **Indicio**: se aparta, pero esa clase de línea no se mantiene, o solo lo dice una mitad. Se cuenta tal como es («10 de 24 partidos»).
- **Lo normal**: no se aparta.
- **Sin muestra**: pocos partidos para decirlo.

La palabra habla siempre de las dos cifras que tiene al lado, la del club y la de su liga en ese mismo caso. En la primera versión no era así contra los rivales, en casa y fuera y según cómo va el partido: comparaba con lo que el club hace en todos sus partidos, y podía decir «indicio» con dos cifras casi iguales. Corregido antes de su revisión del 22 de enero (IA-690).

**Una cifra se redondea una sola vez** (IA-717, 1 de enero). Revisé las 4.196 hojas línea por línea: en 357 líneas los puntos no salían de las victorias y los empates de al lado. «Ganó 4, empató 6 y perdió 3: 1,39 puntos por partido» son 18 puntos en 13 partidos, 1,38: la hoja guardaba 1,385 y la frase volvía a redondear. Ahora los puntos salen de lo que se dice al lado, y la hoja guarda seis decimales. En la hoja de Wolves que usted ya tiene había una línea así.

## Qué puede llamarse tendencia

La pregunta quedó escrita antes de mirar los datos: de lo que un club hace distinto a su liga, ¿cuánto queda en sus diez partidos siguientes? Se midió con 167.353 partidos, 11.316 hojas y 173.254 líneas. Para llamarse tendencia tenía que quedar la mitad o más.

| Clase de línea | Cuánto queda | Se llama |
|---|---:|---|
| Ocasiones que crea | 67 % | **Tendencia** |
| Ocasiones que concede | 62 % | **Tendencia** |
| Tarjetas por encima de su liga | 25 % | Indicio |
| Más de 2,5 goles | 20 % | Indicio |
| Córners por encima de su liga | 18 % | Indicio |
| Gol antes del descanso | 8 % | Indicio |
| Marcan los dos | 5 % | Indicio |
| Sin un titular habitual | nada | Indicio |

Un club que «en sus partidos siempre marcan los dos» es casi siempre una coincidencia: en los diez siguientes queda el 5 % de esa diferencia. Local y visitante, los tercios de la tabla, el descanso corto y el cambio de los últimos cinco no tuvieron muestra para juzgarse: tampoco pueden llamarse tendencia.

**En las copas y los torneos de selecciones** la hoja existe, pero sin el bloque de rivales (no hay una tabla de todos contra todos) y sin tendencias: el estudio se hizo con ligas y solo vale para ellas. De los amistosos no se hace hoja.

## La temporada anterior

La memoria de un club son las hojas de lo que juega hoy. La de una división que dejó no se enseña (IA-709); fuera de temporada se ven las de la que terminó.

Cuenta para la palabra, cada vez menos: la mitad cada seis meses. Y **no cuenta** cuando el club cambió de técnico o cuando más de la mitad de las titularidades son de jugadores nuevos; la hoja lo dice. Los conteos son siempre de esta temporada, salvo el del técnico y el de los titulares, que avisan cuando toman las dos. Una línea sin ningún partido de esta temporada es «Sin muestra», diga lo que diga la anterior (IA-709).

## Lo que deja para la crónica del próximo partido

De cada equipo, frases ya escritas: su último partido como hecho («Viene de perder 0-6 con Preston, en casa. Era favorito, con 67 %. Tiró 14 veces, 2 al arco, y tuvo la pelota el 67 % del tiempo.»), sus tendencias por su nombre, y como conteo simple las dos líneas que más se apartan y cómo le va contra los equipos que están donde está su rival. Ninguna dice por qué pasó algo.

**Y de los dos juntos, la última vez que se enfrentaron** (IA-705), si fue en el último año; un amistoso, solo si no se vieron en otra cosa: «Se enfrentaron el 28 de diciembre, en casa de Costa Verde, que ganó 2-1. La página veía favorito a Puerto Azul, con 61 %. Fue un partido inesperado: la página le daba un 17 % a que ganara Costa Verde. Las ocasiones de Costa Verde daban para 0,90 goles y las de Puerto Azul, para 2,10.» A quién veía favorito y si fue inesperado salen de la cuenta de aquel partido, que la tienen los jugados desde el 31 de diciembre de 2026; lo demás, de cualquiera que trajera estadísticas. De los 251 partidos de las 36 horas siguientes al 1 de enero, en 215 los dos se habían enfrentado en el último año. Al equipo que no ha vuelto a jugar desde entonces no se le cuenta dos veces.

## En la lectura de los picks

Las dos únicas tendencias, las ocasiones que un equipo crea y las que concede, ya son razones de la lectura desde el 30 de diciembre. No se suman otra vez desde la hoja: sería contar dos veces el mismo dato. De los indicios, «marcan los dos» y los goles de sus últimos partidos también cuentan hoy como razón de una idea de goles. Si añaden algo a la cifra de la página lo contesta la prueba de los hechos de la lectura (IA-675); si no añaden nada, le llega como propuesta que dejen de sumar.

## Qué no hace

No mueve ninguna probabilidad ni ningún pick: eso pide su propia prueba. El lector no la ve; primero la revisa usted.

## Lo que sigue

- Cinco hojas para que usted las revise (22 de enero).
- La vista de UX sobre los contratos C-21 (la hoja) y C-22 (lo que va con la crónica del próximo partido, en su vista: 26 de enero).

## Mirarla a mano

En el servidor, solo lectura: `python -m scripts.club_sheets look --team <id>` y `coverage --days 3` (de los clubes que juegan, cuántos tienen hoja). Para apagarla: `predigolctl switch off FBI_CLUB_SHEETS`. El estudio se repite con `python -m scripts.ia_club_lines`.
