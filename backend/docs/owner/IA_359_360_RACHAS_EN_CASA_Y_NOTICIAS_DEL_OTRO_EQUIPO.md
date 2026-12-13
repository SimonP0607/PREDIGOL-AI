# IA-359 e IA-360 · Rachas en casa o fuera, y noticias del otro equipo del club

**Estado (13-dic): probado en local; medido en el servidor (sección «Comprobado»).** Los dos salen de leer a mano la muestra de la crónica v4 del laboratorio de IA-355 (13-dic, 30 partidos). Los dos errores también estaban en crónicas que ven los lectores.

## IA-359 · Una racha de todos los partidos no es una racha en casa o fuera

**Qué pasaba.** El modelo tomaba una racha de todos los partidos y la contaba como si fuera de un campo:

- «Conviene observar si el KV Mechelen corta su racha de 4 partidos sin ganar en casa»: en casa ganó 3 de sus últimos 5; los 4 sin ganar son de todos sus partidos.
- «Otro punto a seguir es si Jagiellonia mantiene su racha de cuatro partidos sin perder fuera de casa»: dos de esos cuatro fueron en casa.
- «Albirex Niigata … lleva cuatro partidos sin perder como visitante», en una crónica de lectores.

**Por qué ningún control lo veía.** Los datos de racha cuentan todos los partidos. El único dato de un campo es el registro del equipo donde juega hoy: el local en casa y el visitante fuera. Ese registro dice cuántos partidos ganó, empató y perdió, pero no en qué orden.

**Qué hace ahora.** Una racha dicha de un campo («sin ganar en casa», «sin perder como visitante», «victorias seguidas como local») solo se acepta si la frase cita ese registro y el registro no tiene nada de lo que la racha excluye: ninguna victoria para «sin ganar», ninguna derrota para «sin perder», solo victorias para «victorias seguidas». Además, el registro tiene que cubrir al menos los partidos que se cuentan. Si no, la frase se rechaza (y la crónica se salva sin ella, como siempre).

**Lo que no cambia.** Una racha y un registro uno junto al otro son dos datos y se quedan: «Lleva cuatro partidos sin perder y en casa ha ganado sus cinco últimos encuentros». Tampoco cambia una frase en la que el campo es el del partido: «…sin ganar antes de jugar en casa ante el líder».

**De paso: «como local» no se leía.** La lista de palabras de campo que usan los controles de crónicas buscaba «como locales?», que solo encuentra «locale» y «locales», y nunca «como local». Se corrigió y se midió antes de dejarlo en este PR, con las mismas crónicas de siete días: rechaza 24 frases más (23 que antes pasaban y una que ya se rechazaba por otro motivo), en 23 crónicas, y ninguna era cierta.

- 18 cuentan «como local» un enfrentamiento que ese equipo jugó fuera (control de IA-336). Por ejemplo, «Hace dos meses Barrow ganó 2-1 a Tamworth como local» de un Tamworth 1-2 Barrow del 10-oct-2026, o «Brackley Town ganó 2-1 al AFC Telford United como local» de un Telford 1-2 Brackley del 8-ago-2026. Estos dos se comprobaron también en fuentes públicas (ESPN, Sky Sports y FotMob).
- 5 cuentan el registro fuera de casa del visitante como si fuera «como local» (control de IA-338): «Como local ha ganado 1 de sus últimos 4 partidos» del Górnik Zabrze, que hoy juega fuera.
- 1 habla de los propios datos y no dice nada al lector: «El registro del Blackpool como local no forma parte de este partido…».

## IA-360 · Las noticias del equipo masculino del club no son del femenino

**Qué pasaba.** La crónica de lectores de Stuttgart W – RB Leipzig W decía: «Maxime Estève y Castello Lukeba aparecen como bajas de RB Leipzig W». Venía de un artículo de bundesliga.com sobre el RB Leipzig masculino, que la investigación había unido al equipo femenino. La misma frase aparecía en las dos versiones de la v4 del laboratorio.

**Medido en 60 días de las ocho competiciones femeninas que seguimos.** 13 afirmaciones unidas a un equipo femenino nombraban a un jugador de la plantilla masculina del club (el equipo del mismo nombre sin « W», del mismo país) y a ninguna jugadora de la plantilla femenina. Las 13 eran del equipo masculino:

- Hoffenheim: Wimmer, Prass, Hajdari, Gendrey, Conté y Engelns.
- RB Leipzig: Lukeba, Estève y Koné.
- Werder Bremen: Deman y Schmetgens.
- Toulouse: Dønnum.

**Qué hace ahora.** Esas afirmaciones no entran en el paquete del partido. Por eso no llegan a la lectura, a las crónicas ni a la revisión de picks. Quedan apuntadas en las fuentes del paquete (`of_the_other_side`).

**Lo que no cambia.** Si un apellido está en las dos plantillas y la afirmación nombra a una jugadora de la femenina, se queda: Lauren James y Reece James, Irene Paredes y Pau Cubarsí Paredes (22 afirmaciones en esos días, todas del equipo femenino). Un equipo femenino cuyo club no tiene equipo masculino aquí, o sin plantilla, se lee como antes.

**Límite conocido.** Un jugador del masculino que falte en su plantilla no se detecta. En los 60 días hubo dos así (Hranáč y De Cat, del Hoffenheim).

## Comprobado

- **En local:** prueba unitaria de IA-359 con las frases reales (las falsas se rechazan; las ciertas, las de dos datos y el nombre de un club se quedan; los últimos resultados citados en orden también sostienen una racha) y prueba de integración de IA-360 con el caso del RB Leipzig. Batería de crónicas, historia, lectura, paquete y tabla aprobada (1.978 pruebas unitarias y 615 de integración). `ruff` y `mypy` limpios.
- **En el servidor:** IA-359 sobre siete días de crónicas de lectores (13-dic, solo lectura, con el paquete de la rama): de 1.255 crónicas y 2.630 frases con una palabra de racha, rechaza 12 frases en 8 crónicas, todas leídas a mano. 7 son falsas según el registro citado, por ejemplo «Lyon no ha ganado en sus últimos cuatro partidos en casa, con dos empates» (ganó uno de esos cuatro) o «Cambridge United are winless away … with 1 win». Las otras 5 no las sostiene ningún dato citado: un registro que no dice el orden («cinco partidos sin perder como local» con una derrota entre los seis últimos en casa) o ningún registro. Ninguna era cierta. Una primera versión rechazaba también tres frases con el nombre de un club («…al Folkestone Invicta en casa»); se corrigió antes del PR. IA-360 se midió con consultas de solo lectura sobre 60 días (sección de arriba).
