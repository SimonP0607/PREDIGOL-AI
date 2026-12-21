# IA-487 · Zonas revisadas de 24 ligas (primer eje, 4.1)

**Estado (21-dic): probado en local. Sin interruptor ni migración.**

## Qué pasaba

La crónica solo cuenta las zonas de una temporada (ascenso, descenso, plazas, siguiente fase) si alguien leyó las palabras del proveedor contra el reglamento de esa temporada (IA-375). En la revisión del primer eje faltaban 53 ligas. De ellas, 24 siguen jugando esta temporada; las otras 29 ya terminaron y se revisarán cuando el proveedor abra su temporada 2027.

## Qué hace ahora

Las 24 pasan a la lista de revisadas, con las palabras del proveedor del día de la revisión (`fbi.ai.reviewed_words`). Si el proveedor cambia esas palabras, la crónica vuelve a decir solo el puesto.

| Liga | Veredicto | Lo que cuenta la crónica |
|---|---|---|
| Chipre, Israel, Rumanía, Austria, Serbia, Bulgaria | Correctas | El líder; los dos grupos tras la división no son plazas |
| Premier League rusa | Correctas | 13.º y 14.º, playoff de descenso; 15.º y 16.º, descenso |
| Liga MX | Correctas | Del 1.º al 8.º, cuartos de final (sin repechaje desde el Apertura 2026; sin descenso) |
| Liga de Expansión MX | Correctas | Del 1.º al 8.º, cuartos de final; no hay ascenso |
| J2 | Correctas | Dos ascensos, del 3.º al 6.º playoff, tres descensos |
| Stars League de Catar | Plazas de la AFC retenidas | El líder; 11.º playoff de descenso; 12.º descenso |
| J3 | Descenso retenido | Dos ascensos y playoff del 3.º al 6.º |
| Superliga de Dinamarca | Descenso retenido | Del 1.º al 6.º, grupo por el título |
| 1. Division de Dinamarca | Ascenso y descenso retenidos | Nada |
| Super League de Suiza | Descenso retenido | Del 1.º al 6.º, grupo por el título |
| Isthmian, Northern, Southern Central, Southern South, I-League, Primera de Arabia Saudí, Premiership de Sudáfrica, segunda de Catar, 2. liga de Eslovaquia | El proveedor no marca zonas | Nada |

Por qué se retienen:

- **Catar:** la AFC no ha fijado las plazas de 2027/28 y la Wikipedia de la temporada da otro orden que el proveedor.
- **J3:** el intercambio con la JFL depende de cuántos clubes de la JFL admita la J.League (ninguno, uno o dos), y no se sabe aún.
- **Dinamarca (Superliga):** el proveedor marca del 7.º al 12.º «Relegation Playoffs», pero el 11.º y el 12.º descienden directo; no hay playoff.
- **Dinamarca (1. Division):** suben dos y bajan dos; las fuentes no coinciden sobre los playoffs del 3.º y del 10.º.
- **Suiza:** el 12.º desciende directo y solo el 11.º juega el playoff; con las palabras del proveedor el 12.º se contaría «playoff de descenso».

## Fuentes (leídas el 21-dic-2026)

- Chipre: CFA, noticia 53532 (10-jul-2026) y bases 2026/2027, art. 5 y 7: 14 equipos, 6 y 8 tras 26 jornadas, puntos conservados, bajan los tres últimos del segundo grupo.
- Israel: he.wikipedia, temporada 2026/2027 (6 y 8 tras 26 jornadas); ynet, 4-jul-2025 (la liga sigue con 14).
- Rumanía: en.wikipedia «2026–27 Liga I» (puntos a la mitad, 6 y 10); eurosport.ro, 9-nov-2026.
- Austria: wirfussballfans.com, 15-oct-2025 (desde 2026/27 no se dividen los puntos); en.wikipedia «2026–27 Austrian Football Bundesliga».
- Serbia: danas.rs, 16-jul-2026 (del 11.º al 14.º descienden; se suprime el playoff de permanencia).
- Bulgaria: reglamento de la BFU de 24-jun-2026 (grupos de 4, 4 y 6; el 14.º desciende; 12.º y 13.º, barrage).
- Rusia: en.wikipedia «2026–27 Russian Premier League».
- Liga MX y Expansión: en.wikipedia de la temporada 2026–27; Infobae, 16-jul-2026 (sin descenso ni ascenso).
- J2 y J3: jleague.jp/outline/j2/ y /j3/.
- Catar: en.wikipedia «2026–27 Qatar Stars League»; New Straits Times, 21-abr-2026; The Peninsula, 5-may-2026 (segunda división sustituida por la QSL 2).
- Dinamarca: en.wikipedia «2026–27 Danish Superliga» y «2026–27 Danish 1st Division»; tvfodbold.dk, 17-nov-2026.
- Suiza: en.wikipedia «2026–27 Swiss Super League»; fclugano.com, 28-nov-2025.
- Ligas inglesas de nivel 7: isthmian.co.uk «Dates for your diary: 26-27»; en.wikipedia de la NPL y la Southern League 2026–27.
- I-League: en.wikipedia «2026–27 Indian Football League» (Mohammedan retirado el 1-dic-2026).
- Arabia Saudí: ar.wikipedia de la temporada; Sudáfrica: en.wikipedia «2026–27 South African Premiership»; Eslovaquia: futbalspravy.sk, 9-nov-2026.

## Comprobado

- En local, las pruebas nuevas (`tests/unit/test_reviewed_zones_ia487.py`): lo que la lectura cuenta de cada fila de las 15 ligas con palabras, con sus palabras reales; y que una tabla revisada sin palabras no cuenta nada aunque el proveedor añada una después.
- Las pruebas de temporadas revisadas (IA-375), de sus palabras (IA-379), de las filas (IA-391) y de las ligas partidas (IA-356).

## Lo que no hace

- No escribe las zonas que el proveedor no marca (las nueve sin palabras): eso es contar las zonas desde el reglamento, del segundo eje.
- No revisa las 29 ligas cuya temporada 2026 terminó: su temporada 2027 se revisa cuando el proveedor la abra.
