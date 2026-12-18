# IA-359 a IA-361 · Rachas en casa o fuera, noticias del otro equipo del club y crónicas sin cara a cara

**Estado (13-dic): probado en local; medido en el servidor (sección «Comprobado»).** IA-359 e IA-360 salen de leer a mano la muestra de la crónica v4 del laboratorio de IA-355 (13-dic, 30 partidos); los dos errores también estaban en crónicas que ven los lectores. IA-361 sale de buscar por qué 45 partidos de una semana se quedaron sin crónica.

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

## IA-361 · Un cara a cara mal contado no deja al partido sin crónica

**Qué pasaba.** Del 6 al 13-dic, 45 partidos se quedaron sin crónica de lectores antes del pitido porque todas sus crónicas fueron rechazadas por los controles. En 12, el cara a cara tenía frases rechazadas, y en 5 eran las únicas. El caso típico: «Es el único antecedente directo registrado, por lo que el historial no permite sacar una tendencia», que se rechaza porque cuenta un dato descriptivo con una palabra de causa («por lo que», «así que», «favorece»; es la regla de Intelligence, que no se toca), y la otra frase del párrafo con otras cifras en inglés que en español. Al quitar las dos frases, el párrafo se quedaba vacío. El rescate (IA-264) exige que cada párrafo conserve al menos una frase, así que el lector se quedaba sin crónica entera por dos frases del cara a cara.

**Qué hace ahora.** En la crónica de lectores, si el cara a cara pierde todas sus frases, llega vacío o tiene una frase más en un idioma que en el otro, se quita el párrafo entero y la crónica se juzga sin él. El cara a cara es el único párrafo del que una crónica puede prescindir: existe solo porque los dos equipos se enfrentaron antes, y nada del resto depende de él.

**Lo que no cambia.**

- No se reescribe ninguna frase y no se afloja ningún control. Lo que queda vuelve a pasar todas las comprobaciones.
- Sigue el límite del rescate: si se quita más de una de cada tres frases (contando las del cara a cara), la crónica se rechaza como antes.
- Si falla un párrafo de un equipo o la entradilla, la crónica se rechaza como antes.
- Una crónica ya mostrada sigue con su propia regla (IA-340), el párrafo de riesgos con la suya (IA-319) y la v4 no cambia.

**De paso: qué rechaza esa regla.** Leí las 67 frases del cara a cara que la regla de los datos descriptivos rechazó en siete días. Unas 30 solo advierten de que la muestra es pequeña («…así que dice poco sobre una tendencia») y unas 8 repiten el balance con un «así que» o un «por lo que». Las demás dicen que el historial «favorece» a un equipo, que es justo lo que la regla quiere evitar; dos de ellas, además, contradicen sus propias cifras («no favorece a ninguno» con cuatro victorias contra una). No cambio la regla: es de Intelligence y la crónica solo la lee. Queda anotada una mejora posible: pedir al modelo que no una el cara a cara a ninguna conclusión evitaría la mayoría de esos rechazos. Antes habría que medirla en el laboratorio.

**Cuánto recupera.** Las crónicas rechazadas no guardan el texto del modelo, solo sus fallos, así que el efecto no se puede repetir exacto. Por los fallos guardados: 5 de esos 45 partidos tenían fallos solo en el cara a cara y la tendrían, si lo demás vuelve a pasar los controles. Otros 7 tenían fallos en el cara a cara y en otras frases; la tendrían cuando lo quitado no pase de una de cada tres frases. Tras desplegarlo se cuenta exacto: cada crónica conservada así queda marcada «taken out (IA-361)».

## Comprobado

- **En local (IA-361):** prueba unitaria con los casos de arriba (todas las frases del cara a cara rechazadas, vacío, un idioma más largo; una sola frase rechazada se quita sola, como antes; el límite de una de cada tres; un fallo de estructura en otro párrafo; un párrafo de un equipo vacío). Las 163 pruebas de la crónica de lectores, aprobadas.
- **En local:** prueba unitaria de IA-359 con las frases reales (las falsas se rechazan; las ciertas, las de dos datos y el nombre de un club se quedan; los últimos resultados citados en orden también sostienen una racha) y prueba de integración de IA-360 con el caso del RB Leipzig. Batería de crónicas, historia, lectura, paquete y tabla aprobada (1.978 pruebas unitarias y 615 de integración). `ruff` y `mypy` limpios.
- **En el servidor:** IA-359 sobre siete días de crónicas de lectores (13-dic, solo lectura, con el paquete de la rama): de 1.255 crónicas y 2.630 frases con una palabra de racha, rechaza 12 frases en 8 crónicas, todas leídas a mano. 7 son falsas según el registro citado, por ejemplo «Lyon no ha ganado en sus últimos cuatro partidos en casa, con dos empates» (ganó uno de esos cuatro) o «Cambridge United are winless away … with 1 win». Las otras 5 no las sostiene ningún dato citado: un registro que no dice el orden («cinco partidos sin perder como local» con una derrota entre los seis últimos en casa) o ningún registro. Ninguna era cierta. Una primera versión rechazaba también tres frases con el nombre de un club («…al Folkestone Invicta en casa»); se corrigió antes del PR. IA-360 se midió con consultas de solo lectura sobre 60 días (sección de arriba).
