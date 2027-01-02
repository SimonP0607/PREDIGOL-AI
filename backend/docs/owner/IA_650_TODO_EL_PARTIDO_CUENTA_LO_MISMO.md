# IA-650 · Todo el partido cuenta lo mismo, y una revisión que lo comprueba sola

**Estado (30-dic-2026): probado en local y, en solo lectura, contra los partidos de esta tarde. Sin interruptor nuevo y sin migración. Va con los picks nuevos (`FBI_PICK_IDEAS`).**

## Qué pasaba

El 30 de diciembre una persona encontró, leyendo, tres cosas que no cuadraban: una crónica que daba por fuera a seis jugadores que sus clubes tenían en duda, un pick que nombraba una casa donde Mercados nombraba otra, y un parlay del método anterior al lado de los picks nuevos. Cada una tiene su arreglo (IA-647, IA-648 e IA-649). Lo que faltaba era no depender de que alguien lea: hay unos 150 partidos al día.

## Qué cambia

### 1. La revisión

Cada media hora, después de la pasada de los picks, se leen los partidos de las próximas 12 horas tal como los ve un lector, y a cada parte de la página se le hacen las mismas preguntas. Nada decide quién tiene la razón: si dos partes no dicen lo mismo, queda anotado, con desde cuándo.

| Pregunta | Partes que la contestan |
|---|---|
| ¿Quién está fuera, en duda o convocado? | Crónica, lista de bajas, prensa, convocatoria oficial, pick e ideas de la lectura |
| ¿Qué probabilidad tiene? | Análisis, pronóstico, Mercados y pick. Y la crónica, que la dice en palabras |
| ¿Cuál es la mejor cuota y de qué casa? | Mercados y pick |
| ¿Qué dicen las casas? | Análisis y pick |
| ¿En qué puesto va y con cuántos puntos? | Análisis, crónica, tabla, pick e ideas de la lectura |
| ¿Cómo llegan? ¿Y entre los dos? | Análisis, últimos partidos, pick e ideas de la lectura |
| ¿Cuántos goles se esperan de cada uno? | Análisis, pick e ideas de la lectura |
| ¿Para cuántos goles dan las ocasiones de los dos? | Análisis, ideas de goles e ideas de tiros (IA-720) |
| ¿La crónica es de los datos de ahora? | Crónica y análisis |
| ¿Falta la alineación oficial? | Pick y convocatoria oficial (IA-653) |
| ¿Qué picks hay hoy? | Inicio y Picks, y todos de un solo método |

Probada contra los 35 partidos de las próximas horas el 30 de diciembre a la 1:51 p. m., hizo 428 comparaciones y encontró sola 13 diferencias: los mismos errores que se habían encontrado a mano (Barcola, Van Dijk y Gakpo dados por fuera con la prensa en duda, la casa del pick de Kilmarnock y los dos parlays) y ninguno más. Tardó 50 segundos.

**Qué recibe el dueño.** Un aviso por Telegram cuando algo no cuadra y nadie lo ha corregido: a los 25 minutos si el partido empieza en menos de dos horas, a la hora y cuarto si falta más. Uno por partido y una sola vez; si son más de tres partidos, uno para todos. Y cada mañana, en el resumen, una línea: cuántos partidos se revisaron el día anterior y en cuántos no cuadró algo.

**Se puede pedir a mano:** `python -m scripts.ia_pick_ideas pages` mira ahora, y con `--days 1` cuenta lo que encontraron las revisiones del último día.

### 2. La crónica no espera a la convocatoria oficial: la sigue

La convocatoria oficial llega a PrediGol unos 19 minutos antes de empezar. De 167 partidos del 25 al 30 de diciembre, en 137 los datos del análisis no se volvieron a leer después, así que la crónica no sabía quién jugaba; en 35 de 171 seguía dando por fuera o en duda a alguien sobre quien la convocatoria ya había decidido.

Ahora, cada diez minutos y antes de escribir crónicas, el partido que empieza en menos de tres horas vuelve a leer sus datos si entró una convocatoria o cambió su lista de bajas, y su crónica se escribe en esa misma pasada: pasa delante de las demás, no espera las dos horas que separan una crónica de otra y tiene una llamada más si ya gastó las del día. Son unas 7 crónicas más al día, a US$ 0,004 cada una.

### 3. Un pick se mira siempre con la alineación oficial (IA-653)

El 30 de diciembre, a cuatro minutos de empezar Crystal Palace - Bournemouth, sus dos picks decían «Falta la alineación oficial: cuando salga, lo volvemos a mirar», con la alineación ya en la pestaña de al lado. La pasada de los picks la lee de los datos del análisis, y esos datos se habían reunido 23 segundos antes de que llegara.

Ahora la pasada de los picks, cada 15 minutos, empieza por volver a leer los partidos a los que les entró una convocatoria: el pick queda «Confirmado con la alineación oficial» o se retira, y dice quién cambió. La revisión avisa si alguno sigue esperando una que ya salió. Y el criterio de cierre del eje 7 (al menos 95 de cada 100 picks mirados con la alineación) cuenta ahora todos los partidos que la tuvieron 15 minutos antes de empezar: antes dejaba fuera justo los que nadie había vuelto a mirar.

### 4. Las noticias dicen de cada jugador lo mismo que la crónica (IA-654)

Aston Villa - Liverpool, 30 de diciembre, 2:57 p. m. La crónica se volvió a escribir con la convocatoria ya puesta y dijo bien que Van Dijk y Gravenberch no jugaban. Dos párrafos más abajo, con una noticia de la mañana, decía: «Virgil van Dijk es duda e Iraola no lo descarta». La lista de bajas se había leído con la convocatoria, y las noticias no.

Ahora una noticia de quién juega solo entra en la crónica si dice lo mismo que la respuesta única sobre ese jugador:

| Cuándo | Qué noticias quedan |
|---|---|
| Con la convocatoria oficial puesta | Que está fuera, de quien no está en ella; que vuelve, de quien sí está. Las dudas, los «se espera que sea titular», las bajas de otro partido y lo que dijo el técnico sobre quién podría jugar ya tienen respuesta en la pestaña de al lado |
| Antes de ella | De un jugador que se da por fuera, solo que está fuera. De uno en duda, todo lo que se sabe |

La revisión automática lo vigila también: lee las noticias que cita cada crónica y las compara con la lista de bajas y con la convocatoria.

### 5. La convocatoria oficial contesta también a las noticias (IA-655)

En el mismo partido, con el balón ya rodando, la pestaña Noticias seguía diciendo «En duda: Van Dijk, Gravenberch, Gakpo» y «Wirtz probable titular». La alineación oficial, en la pestaña de al lado, dejaba fuera a los tres primeros y traía a Wirtz de titular.

Con la convocatoria puesta, una noticia que ella ya contestó pasa a «Desactualizadas»: una duda, un «se espera que sea titular», una baja de alguien que sí está convocado y lo que el técnico aún no sabía. Se quedan como estaban las bajas de quien no está en ella y las vueltas de quien sí. Pasa en la pestaña Noticias del partido, en Inicio y en la página Noticias, y el pick deja de contarlas. Lo guardado no cambia: se vuelve a leer cada vez.

La revisión automática mira también esa pestaña.

### 6. Un solo nombre para cada jugador y para cada mercado (IA-656)

Dos cosas pequeñas de la misma tarde, vistas en la página:

- La ficha de los dos picks de córners decía «En las casas se llama «CORNERS_OU»: Over», con el nombre que usamos por dentro. La lista de picks daba el del mercado y la ficha del pick, el interno. Ahora las dos dan el mismo, y la página escribe «Más/menos córners» y «Más córners (1X2)».
- La lista de bajas trae a casi todos con el nombre corto de las alineaciones («N. Sangui»), y a unos pocos con todos sus nombres: «Zak Norton Sturge» en las bajas y «Z. Sturge» en la alineación de al lado. En los últimos 40 días, 17 de 2.834. Ahora el que tiene nombre corto en su ficha sale con él en la crónica, en las bajas y en los picks; el que no lo tiene, como «Ali Al Hamadi», se queda igual.

### 7. Una declaración se va de las noticias solo si la alineación la contestó (IA-657)

La parte 5 quitaba toda declaración con una palabra de quién juega. De las 391 de los 105 partidos del 27 al 30 de diciembre con la convocatoria puesta, se iban 186. Muchas tenían que irse. Otras no: «Rashford puede ser decisivo para salvar al Manchester United del descenso, y descarta que el jugador deje el club en enero», la polémica por la sanción de Balogun en el Mundial, o que Marco Palestra estará varias semanas fuera, que es igual de cierto con la alineación que sin ella. Y una que debía irse se quedaba: «no sabe con certeza su situación para el partido contra el Villa», de Gravenberch y Van Dijk.

Ahora se mira qué dice la frase:

| Qué dice | Con la convocatoria puesta |
|---|---|
| Lo que estaba por verse: una duda, una prueba, una decisión de última hora, lo que el técnico espera | Se va: ya tiene respuesta |
| Que alguien está fuera, dado por seguro | Se queda, salvo que esté convocado |
| Que alguien vuelve, dado por seguro | Se queda si está convocado |
| Otra cosa, aunque use una de esas palabras | Se queda |

Con esas mismas 391, se van 89 y otras 72 dependen de si el jugador está en la convocatoria. Las otras 230 se quedan.

### 8. Un pick dice lo mismo en su título, en su texto y en su cifra (IA-658)

Leídos los textos de los 647 picks de la prueba hacia atrás (24 de octubre a 30 de diciembre), sus números y sus rachas cuadran entre sí. Tres frases no:

- **Llamar superior a quien damos por perdedor.** «Vemos a AC Milan superior… Le damos 28 %»: así empezaban 41 de las 100 ideas en estudio. Una idea en estudio paga más de 3,00, o sea que nuestra cifra la da menos de una vez de cada tres. Ahora dice «La lectura del partido favorece a AC Milan».
- **El título y el texto.** La ficha escribía encima «Bournemouth es superior» aunque el texto dijera «favorece a Bournemouth». El título sale ahora de lo que se guardó con el pick.
- **«La liga no trae estadísticas» al lado de «a favor: estadísticas».** Unas son las de cada partido y las otras, las de la tabla. Ahora dice qué falta: «De los partidos de esta liga no tenemos tiros ni ocasiones, y sin esos datos no hay pick».

Los picks ya dados conservan su texto.

### 9. Un partido se nombra por las reglas de su día, y si se queda sin crónica alguien se entera (IA-659)

El 30 de diciembre, a una hora de empezar, la ida de la Gran Final de Costa Rica (Cartaginés - Saprissa) no tenía crónica, y su página decía «Final de la segunda ronda · Decide quién juega la Gran Final». Era el partido que empezaba a decidir el título.

- **Por qué decía eso.** El proveedor guardó la Gran Final con el mismo nombre que la final de la fase anterior («Apertura - Final»). El reglamento tiene ahora una versión para cada serie, por sus fechas: hasta el 28 de diciembre ese nombre es la final de la segunda fase, y desde el 29, la Gran Final, que decide el título. La cabecera de cada partido lee la versión de su día.
- **Por qué no tenía crónica.** La primera frase la escribe el código con las palabras del reglamento, y decía «la final de la segunda ronda». Las comprobaciones de la crónica leyeron «segunda ronda» como una ronda de copa que no era la del partido, la rechazaron, y una crónica sin primera frase no se enseña. Pasó tres veces en tres días y nadie se enteró.
- **Qué cambia.** El nombre que el reglamento da a una eliminatoria cuenta como nombre, igual que el de un equipo: no se lee como otra ronda, ni como un número, ni como la tabla. Una prueba recorre todas las eliminatorias de todos los reglamentos y falla si la primera frase de alguna no pasa: encontró 31 que no pasaban en algún idioma (la A-League, la Copa de Israel, la Supercopa Emiratos-Catar, la Sudamericana, la Copa Colombia, la Copa de Brasil, la Libertadores…). Ninguna tenía partido estos días.
- **La revisión de cada media hora pregunta una cosa más:** ¿este partido tiene sus datos y no tiene crónica a la vista? Si dura, le llega el aviso por Telegram, como cualquier otra diferencia.

### 10. Dos frases que no seguían a lo demás (IA-660)

- **«Qué puede esperarse», con la alineación ya puesta.** El párrafo cerraba «las alineaciones y lo que ocurra en el campo pueden cambiarlas» también cuando la alineación oficial ya había salido y la crónica se había vuelto a escribir con ella. Ahora, con las dos convocatorias puestas, cierra con la misma frase sin las alineaciones: «Son probabilidades, no un resultado anunciado: lo que ocurra en el campo puede cambiarlas». No dice que la cifra cuente la alineación, porque no la cuenta.
- **El título de los primeros picks.** Cinco de los doce picks del primer día guardaron «Al-Hilal Saudi FC es superior» encima de un texto que abre «La lectura del partido favorece a Al-Hilal Saudi FC». Lo guardado no se toca; al enseñarlos, el título dice lo que abre su texto.

### 11. El mensaje del día dice los picks como los dice la página (IA-661)

UX va a poner «Picks de hoy» en su mensaje de las 7:00. Para que el mensaje y la página de Picks no puedan decir cosas distintas, el mensaje no lee las tablas: recibe los picks ya dichos como los dice la página.

- **Qué recibe.** De los partidos del día: los picks que siguen en pie (partido, hora, la selección con las mismas palabras de la página, la cuota y la cifra de la última mirada, y si espera la alineación oficial o ya se confirmó con ella); los retirados o cambiados, con su porqué; cuántos quedaron en estudio por pagar más de 3,00; y, de los partidos que se leyeron y no dieron pick, cuántos y por qué.
- **El porqué de un partido sin pick** es el de la idea que llegó más lejos. «Lectura clara, sin pick: la mejor cuota no llega a lo justo» dice más de ese partido que la idea por la que nada hablaba.
- **La revisión de cada media hora compara el mensaje con Picks:** los mismos picks en pie, con la misma cuota y la misma cifra. Si no coinciden y dura, le llega el aviso.
- **Y la vigilancia de cada día mira una cosa más.** Lo de la Gran Final de Costa Rica (punto 9) se encontró mirando el partido. Ahora lo busca sola: una fase de eliminación directa con más clubes de los que tiene —tres en una final de dos— y con algún partido de estos días le llega con las competiciones por revisar: «dos series guardadas con el mismo nombre».

### 12. Lo que dan las casas, un solo número (IA-714)

El 1 de enero, hora y media antes de Middlesbrough - Preston, el análisis decía «Para las casas, lo más probable es la victoria de Middlesbrough: 74 %», y el pick y la pestaña Mercados, 72 %. Los dos números eran verdad, cada uno a su hora: el análisis usaba las cuotas de la última captura (unas 24, 12, 6 y 3 horas antes del partido) y Mercados las de ese momento, que se siguen leyendo cada hora.

Mirados los 90 partidos siguientes, 51 de 166 frases daban un porcentaje distinto del de Mercados. Ahora el análisis lee las mismas cuotas que Mercados y que el pick: las 166 dicen el mismo.

Pasa solo antes del partido y solo en lo que se enseña. La crónica no da el número de las casas, y no se vuelve a escribir porque una cuota se mueva.

### 13. Las ideas de la lectura, también (IA-720)

Walsall – Cheltenham, 1 de enero. Entre las razones para que hubiera goles, la lectura decía «ocasiones para 3,16 goles en promedio»; entre las de los tiros, «para 3,01». Era lo mismo, mirado en dos momentos. La revisión no lo vio porque solo preguntaba a las razones de los picks dados, que son unos diez partidos de los setenta de cada mirada.

Ahora pregunta a todas las ideas de la lectura, hayan dado pick o no: puesto, puntos, los seis últimos, las ocasiones de cada uno, quién está por fuera y el total de ocasiones. Las de goles y las de córners, tarjetas y tiros cuentan como dos partes, porque se guardan por separado.

Probada el 1 de enero a las 5:13 p. m. con los 70 partidos siguientes, en solo lectura: 47 segundos, las mismas respuestas en todo y dos diferencias, las dos de esa cifra repetida. El arreglo de la cifra es IA-719.

## Qué no cambia

- El método de los picks, sus probabilidades y sus cuotas. La revisión no toca ninguna página, no pregunta a ningún proveedor y no usa inteligencia artificial.
- La auditoría nocturna de fugas, que comparte la tabla `intel.audit_checks`: sus dos pantallas solo leen sus propias filas.

## Lo que no cubre

- Que un texto esté bien contado. La revisión compara datos, no estilo.
- La pestaña de noticias, más allá de quién juega: una declaración de ayer, con su fecha, no es un error.
- Un partido a más de 12 horas. Entra en la revisión cuando se acerca.
