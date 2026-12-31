# IA-671 · Qué se mantiene en un club: el estudio y su respuesta

Protocolo `SA-IA671-CLUB` (`proto-sa-ia671-club-v1`), registrado el 31-dic-2026 antes de abrir los datos. Código: `scripts/ia_club_lines.py`, con las mismas funciones que arman la hoja de un club (`fbi/stats/club_lines.py`, `fbi/stats/club_history.py`): lo que se demostró es lo que se dice. La respuesta vive en `club_lines.PROVEN`.

## La pregunta

De lo que la hoja de un club dice que se aparta de su liga, ¿cuánto queda en sus diez partidos siguientes? Solo una clase de línea a la que le quede la mitad o más (con el extremo bajo de su intervalo del 99 % en 0,30 o más) puede llamarse **tendencia**.

## Los datos

167.353 partidos terminados del 1-jul-2023 al 30-dic-2026 y los onces desde julio de 2024, sacados de producción en solo lectura. Solo ligas de ocho clubes o más.

- **Exploración** (cortes anteriores al 1-jul-2025): eligió una sola cosa, el peso de la temporada anterior: la mitad cada seis meses (correlación media 0,2373; sin ella 0,2315; tres meses 0,2348; doce 0,2367).
- **Confirmación** (cortes desde el 1-jul-2025), mirada una vez: 173.254 líneas de 11.316 hojas.

## La respuesta

| Línea | Marcadas | R: cuánto queda | Intervalo del 99 % | |
|---|---:|---:|---|---|
| Ocasiones que crea | 552 | **0,67** | 0,58 a 0,75 | Tendencia |
| Ocasiones que concede | 455 | **0,62** | 0,53 a 0,71 | Tendencia |
| Cuando marca primero | 804 | 0,56 | 0,47 a 0,65 | Pasa los números y no se usa |
| Cuando recibe primero | 737 | 0,54 | 0,45 a 0,62 | Pasa los números y no se usa |
| Tarjetas sobre su liga | 219 | 0,25 | 0,12 a 0,37 | No |
| Más de 3,5 goles | 418 | 0,21 | 0,11 a 0,31 | No |
| Más de 2,5 goles | 465 | 0,20 | 0,11 a 0,30 | No |
| Córners sobre su liga | 210 | 0,18 | 0,04 a 0,34 | No |
| Más de 1,5 goles | 321 | 0,14 | 0,04 a 0,24 | No |
| Gol antes del descanso | 350 | 0,08 | −0,02 a 0,18 | No |
| Marcan los dos | 351 | 0,05 | −0,04 a 0,14 | No |
| Sin un titular habitual | 1.011 | −0,02 | −0,08 a 0,04 | No |

Sin muestra para juzgarse (menos de 200 líneas marcadas): el tercio alto (122), el bajo (150), en casa y fuera (178), con tres días de descanso o menos (40) y el cambio de los últimos cinco partidos (75 y 67). Las seis dieron cerca de cero.

**Los controles salieron como debían**: los puntos por partido se mantienen (0,64) y que los goles sean pares no (−0,00).

**Por qué no se usan las de quién marca primero**: en 93 a 96 de cada 100 casos, lo que se apartaba tenía el signo contrario al nivel del club. Un club bueno suma mucho siempre, y por eso «suma poco más cuando marca primero». Lo que se mantiene ahí es lo bueno que es el club, y no una costumbre suya.

## La palabra de cada línea es la de sus dos cifras (IA-690, `club-sheet-v2`)

El estudio preguntó qué **añade** un club en un caso sobre lo que hace siempre («contra el tercio alto suma menos que en el resto, y menos de lo que baja su liga»). La hoja enseña otra cosa: los puntos del club en ese caso y los de su liga en el mismo. La primera versión ponía al lado de esas dos cifras la palabra de la pregunta del estudio, y muchas veces decía lo contrario: «cuando recibe primero, 0,42 puntos por partido; en su liga, 0,52: indicio», o «fuera, 0,14; en su liga, 1,18: lo normal».

Desde IA-690 la palabra de los rivales, de casa y fuera y de las condiciones sale de las dos cifras que se leen (`club_lines.CASES`). Medido en las 1.611 hojas de clubes de liga del 31-dic-2026, con «se lee como lo normal» a menos de un error de lo de su liga y «se lee fuera de lo normal» a 1,96 errores o más:

| Bloque | Indicios que se leían como lo normal | Ahora | «Lo normal» que se leía fuera de lo normal | Ahora |
|---|---:|---:|---:|---:|
| Rivales | 31 de 112 | 5 de 471 | 360 de 4.027 | 62 de 3.668 |
| Casa y fuera | 23 de 90 | 4 de 479 | 438 de 2.976 | 74 de 2.651 |
| Condiciones | 223 de 384 | 6 de 321 | 165 de 2.955 | 17 de 3.022 |
| Mercados (no cambia) | 4 de 518 | igual | 62 de 8.617 | igual |

Lo que queda viene de la temporada anterior, que pesa en la palabra y no está en la cuenta; la hoja dice cuándo cuenta. Nadie ha estudiado si estas líneas se mantienen: pueden ser un indicio y nunca una tendencia. Lo que el estudio midió y sus dos tendencias no cambian.

## Un técnico con dos números (IA-691)

El proveedor lleva a muchos técnicos con dos números («M. Rose» y «Marco Rose»), y las alineaciones de un mismo club pasan de uno a otro en la misma semana. De los 804 cambios de número entre dos partidos seguidos de 442 equipos (julio a diciembre de 2026), 541 eran el mismo hombre. Contados por el número, la hoja decía «Con Derek McInnes, desde el 26 dic 2026» de quien llevaba toda la temporada, sus partidos de antes pasaban a ser de otro y la temporada anterior dejaba de contar.

La regla está en `fbi/people/one_coach.py` (`one-coach-v1`) y solo mira el banquillo de un mismo club: el mismo apellido, o la inicial y el apellido, y la misma fecha de nacimiento si se conocen las dos; el mismo nombre en otras piezas («Abdel Aal» y «Abdelaal»), o a una letra de distancia («Al Atwi» y «Al Atawi»). Un número que le sirve a dos hombres se queda aparte. En los 5.923 clubes del estudio une 1.795 números; los 21 que añade la regla de la letra se leyeron uno por uno y son todos el mismo hombre. Y quien se sentó uno o dos partidos entre los de otro lo reemplazó: ni es un técnico nuevo ni esos partidos son del titular (`club_history.in_charge`).

| En las 1.611 hojas del 31-dic-2026 | Por el número | Un hombre, un número |
|---|---:|---:|
| Dicen que el técnico llegó en estas dos temporadas, de 917 con técnico | 756 | 566 |
| La temporada anterior no cuenta por el técnico | 456 | 389 |
| La temporada anterior cuenta | 653 | 712 |
| Tendencias: ocasiones que crea y que concede | 133 y 105 | 134 y 108 |

El estudio se repitió ese día con los técnicos unidos sobre los mismos partidos: 175.262 líneas de 11.316 hojas. Las dos tendencias siguen (ocasiones que crea 0,67, de 0,59 a 0,75; que concede 0,64, de 0,54 a 0,72) y ninguna otra línea pasa. No es una confirmación nueva, porque son los mismos datos: comprueba que el arreglo no cambia la respuesta.

## Para repetirlo

`python -m scripts.ia_club_lines simulate` (datos inventados: lo que se pone a propósito vuelve y lo que es azar da cero) · `export --out DIR` en el servidor, solo lectura (desde IA-691 también saca cómo se escribe cada técnico) · `explore` · `confirm`. La versión del repositorio se corrió el 31-dic-2026 sobre los mismos datos y da las mismas 173.254 líneas y las mismas cifras. Otra confirmación necesita partidos que esta no vio y una versión nueva del protocolo que diga cuáles.
