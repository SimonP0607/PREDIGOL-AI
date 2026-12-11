# IA-335 a IA-341 · Lo que la crónica cuenta de partidos pasados, las eliminatorias y la cobertura (10-dic-2026)

Primer lote del plan maestro integrado (frente 3, crónicas). Salió de leer a mano, entera y no solo sus frases de tabla, una muestra de crónicas de lectores.

## Qué encontré

El 10-dic hice un LAB de 20 partidos sin pasada (para IA-335) y leí cada frase aceptada contra sus datos. **10 de las 20 crónicas tenían al menos una frase falsa**, de tipos que ningún control miraba:

- **La sede de un enfrentamiento anterior** (7 de 20): «terminó 0-1 con victoria de Ironi como visitante» de un partido que Ironi jugó en casa; «Al-Hilal ganó 6-0 como visitante» de un 6-0 en su estadio.
- **El orden de los últimos resultados** (5 de 20): «su último resultado fue un empate 1-1 ante Emirates Club, antes de ganar 4-1» (la victoria fue antes); «su último partido fue una derrota 3-4 ante el Galatasaray» (era el quinto hacia atrás).
- **El registro de local o visitante** (1 de 20): «en su casa tiene una victoria, un empate y tres derrotas» del equipo visitante, cuyo dato es su registro fuera.

Lo medí después en producción, sin llamar a ningún modelo: en las 635 crónicas de lectores de 7 días con la misma huella de entrada (17.168 frases), **327 crónicas (51 %) tenían al menos una de estas frases**. Ejemplos que vio un lector:

- Newcastle–Sunderland (6-dic): «su último resultado fue una victoria 1-0 en casa ante el Chelsea». Era de un mes antes; el Sunderland venía de perder con Liverpool y Tottenham.
- Tottenham–Arsenal (6-dic): «ganó 2-0 al Crystal Palace en su último partido de la Premier League». El último había sido un 1-1 con el Fulham.
- Deportivo Cali–América y Santa Fe–Medellín (Primera A): «victoria 2-1 de América de Cali como visitante», «lo ganó Independiente Medellín 1-0 como visitante de Santa Fe». Los dos se jugaron en casa del que ganó.

Aparte, leí las 25 crónicas de **partidos de vuelta** de 21 días: **12 decían algo falso o que ningún dato dice** sobre la eliminatoria.

- Cruz Azul–Toluca: «un empate de 1-1 deja la serie igualada» (Toluca ganó la ida 2-1: con empate queda por delante Toluca).
- Colo Colo–O'Higgins (10-dic, la que estaba a la vista durante el partido): «O'Higgins necesita ganar por al menos dos goles para avanzar» tras perder la ida 2-5.
- Real Cartagena–Envigado, **final de la Primera B de Colombia**: «Envigado ganó 1-0 como visitante en la ida». La ida fue en casa de Envigado.
- «Monterrey pasa en caso de empate», «forzar la prórroga»: reglas que ningún dato da.

## La causa

1. Los datos se entregaban con códigos fáciles de leer al revés. En un enfrentamiento, `winner: away` quiere decir «ganó el visitante de hoy» y el modelo leía «ganó fuera»; `home_was` (dónde jugó el local de hoy) no estaba explicado. En los resultados, `order: 1` es el más reciente, pero la forma viene de más antiguo a más reciente, y el modelo mezclaba los dos sentidos.
2. Los controles comprobaban que cada número estuviera en los datos citados, no que estuviera bien contado: «6-0» y «como visitante» pasaban aunque el 6-0 fuera en casa.
3. Lo que vale cada resultado en una eliminatoria es una cuenta, y se la dejábamos al modelo.
4. Un control nuevo solo protegía las crónicas escritas desde ese día. Las que ya estaban a la vista seguían igual hasta que cambiara su historia, y después del pitido para siempre.

## Qué cambia

**IA-335 · Se narra el partido que ninguna pasada analizó.** Un partido sin mercado se prepara (tiene paquetes, rehechos cada pocas horas) pero Intelligence no lo analiza, así que nunca se intentaba su crónica: 16 partidos en diez días. Ahora, cuatro horas antes del pitido, basta su paquete. En esos diez días, 970 de 986 primeras pasadas terminaron con cuatro horas o más de margen.

**IA-336 · La sede de un enfrentamiento anterior.** Se comprueba de quién se dice, de qué enfrentamiento (el marcador contado justo antes, su «hace N meses» y quién ganó) y si ese equipo lo jugó ahí. Cuenta como sede «en casa», «como visitante», «jugaba fuera», «X, que era visitante» y el campo dicho por el nombre de su dueño («terminó 2-2 en Košice», «won 2-1 at NAC Breda»). Solo se juzga cuando el nombre más cercano es el de uno de los dos equipos, escrito con mayúscula: una palabra con mayúscula que no es de ninguno («el Oporto», «el United») no se da por nadie y la frase no se juzga. Un enfrentamiento cuyo dato no trae la sede no tiene sede que contar.

«El local» y «el visitante» son, en toda la crónica, los equipos de hoy. Dichos a secas de un enfrentamiento que se jugó en el otro campo se leen de dos maneras y una de las dos es falsa: «hace 9 meses el local ganó 4-0» de un 4-0 ganado fuera; «la ida terminó 1-2 a favor del visitante» de una ida que ganó su anfitrión. Se rechaza y se pide el nombre del equipo. No se rechaza «el visitante de hoy», «el local ganó 1-0 como visitante» (ahí la sede está dicha y se comprueba) ni una frase que no cuenta ningún enfrentamiento.

**IA-337 · El orden de los últimos resultados.** Se localiza cada resultado citado por el nombre de su rival. Entre dos contados uno tras otro, las palabras que hacen al segundo anterior o posterior («antes», «había ganado», «tras ganar» / «después», «luego», «antes de ganar») tienen que coincidir con su orden. «Su último partido», sin apellido, es el resultado más reciente; «su último partido de liga», «en casa», «local», «allí», «en esa competición» y «su quinto resultado más reciente» no se juzgan.

**IA-338 · El registro en casa es del local; fuera, del visitante.** Una frase que solo cita los datos de un equipo no puede hablar del otro campo.

**IA-339 · En una vuelta, lo que vale cada resultado lo escribe el código.** La frase se añade al final de la entradilla, en los dos idiomas:

> «En el global, Cruz Azul queda por delante si gana por dos goles o más; si gana por un gol, la eliminatoria queda igualada, y con cualquier otro resultado queda por delante Toluca.»

Al modelo ya no se le envía ese dato, y se rechaza cualquier frase suya que diga qué necesita un equipo, qué vale un empate o una victoria, prórroga o penales. De la ida puede contar el marcador, quién la ganó (se comprueba con el marcador) y dónde se jugó (siempre en casa del visitante de hoy). Qué pasa si el global queda igualado depende del reglamento de cada competición y no se dice hasta tenerlo codificado (frente 1 del plan).

**Los datos se entregan con palabras que no se leen al revés** (IA-336 a IA-339). A cada resultado se le añade cuándo fue («el último partido», «un partido antes del último»…); a cada enfrentamiento, en casa de quién se jugó y quién lo ganó; al registro, «en casa» o «fuera». Solo cambia lo que se envía al modelo: ni los datos de la historia ni la huella de entrada, así que ningún partido se vuelve a pagar por esto.

**IA-340 · La crónica que ya está a la vista se vuelve a comprobar.** Antes de escribir nada, cada vuelta del trabajo (cada diez minutos) repasa **todas** las crónicas que un lector puede ver —partidos de las próximas 26 horas o empezados hace menos de dos— y las juzga otra vez con los controles de hoy, una vez por cada paquete del partido y todas de nuevo tras cada despliegue.

- Si todo sigue en pie, no pasa nada.
- Si alguna frase ya no pasa, guarda la misma crónica sin esa frase. No se reescribe nada, no se llama a ningún modelo, no cuesta. La fila nueva conserva el momento en que se escribió la crónica y dice de qué fila sale; la que el lector vio se queda guardada.
- Si un párrafo se queda sin frases, se quita cuando es el cara a cara o los riesgos (muchas crónicas no los tienen). La entradilla de una vuelta conserva la frase del código.
- Si lo que se cae es el párrafo de un equipo o la entradilla, o más de un tercio de la crónica, se retira (el lector ve los datos) y el partido se escribe de nuevo dentro de sus llamadas del día.

**IA-341 · La cobertura se cuenta sola.** `fbi.api.services.chronicle_coverage` cuenta, por día de Bogotá, los partidos jugados, los que tuvieron crónica aceptada antes del pitido y, del resto, una causa cada uno: sin preparar, retirada, rechazada, respuesta sin forma válida, sin datos mínimos («información insuficiente», que nunca cuenta como crónica) o nunca intentada. También el gasto de lectores en esos partidos y por partido con crónica. Lo sirve la vista de la IA de lectores de la consola (`user_ai.coverage`, campo aditivo) y se puede leer con `python -m fbi.api.services.chronicle_coverage 7`.

## Comprobado

**Repetición de solo lectura de 7 días** (635 crónicas, 17.168 frases, ningún modelo). Los controles nuevos rechazan 782 frases más que el código desplegado (cada idioma cuenta aparte): sede de un enfrentamiento 351, «el local» / «el visitante» a secas 11, orden de los resultados 349, eliminatorias 47, registro 24.

**Leí a mano todas las frases rechazadas, no una muestra.** La primera versión rechazaba 777; **31 las di por ciertas** (corrección del 11-dic, al guardarlas como prueba en IA-342: 30 son ciertas y una se lee de dos maneras —«the visitor won 3-2 against Nacional Potosí at home»—, y la regla final de «el visitante» la vuelve a rechazar). Una muestra de 95 que había leído antes no había encontrado ninguna, y por eso las leí todas.

- 18 de sede: «Swansea ganó los dos últimos enfrentamientos con Bolton: 2-0 en casa…» se le atribuía a Bolton; «hace 12 meses VVV ganó 2-1 como visitante», a Waalwijk, porque «VVV» no se leía como VVV Venlo; «Chile» de «Copa Chile», a la Universidad de Chile.
- 12 de «su último partido»: «perdió ante el Alverca en su último partido, cayó ante el Nacional…» (se ataba al resultado siguiente); «su quinto resultado más reciente»; «su último resultado local».
- 1 de orden: «its latest result before the run».

Están corregidas y cada una quedó como prueba. Tras la corrección aparecieron 8 rechazos nuevos; los leí y los 8 son frases falsas.

**Lo que salió de leer el LAB A/B.** Una frase del LAB («terminó 1-2 a favor del visitante», de un partido que ganó el anfitrión) me llevó a la regla de «el local» / «el visitante». Su primera versión rechazaba 36 frases en los 7 días y, leídas todas, **23 eran ciertas o decían ellas mismas dónde jugó cada uno** («Union, who were the away side»). La regla final rechaza 11, las que se leen de dos maneras. Entre las 36 había además cuatro frases falsas que ningún control juzgaba; de ahí salieron tres formas nuevas de decir la sede («jugaba fuera», «X era visitante», el campo por el nombre de su dueño), que rechazan 16 frases más, todas leídas y todas falsas («0-3 en Getafe hace 15 y 19 meses» de dos partidos jugados en Valencia; «13 months ago Torino won 2-1 in Genoa» de un partido en Turín). Dos rechazos más eran falsas alarmas —«el Rio Ave ganó 3-1 en casa» se tomaba por «en Casa Pia»— y quedaron corregidos: una palabra de un nombre solo cuenta como nombre si está escrita con mayúscula.

Del segundo LAB A/B, hecho ya con la rama final, leí las 108 frases de cara a cara: 106 ciertas y 2 falsas, la misma en los dos idiomas («City ganó los dos últimos enfrentamientos con Palace: 5-2 como visitante», de un 5-2 en su campo). No se juzgaba porque «City» a secas no se daba por el Manchester City. Ahora una palabra común de un nombre («City», «United», «Atlético») cuenta como ese equipo cuando solo uno de los dos la lleva, está escrita con mayúscula y no tiene otra mayúscula al lado («Real Madrid» no es la Real Sociedad). En los 7 días eso añade 2 rechazos, los dos falsos («el Athletic ganó 0-1 como visitante» de un partido en San Mamés).

**El inglés.** Unas sesenta frases inglesas decían «its latest result was a 2-1 win over A, before a 0-0 draw with B» de un resultado B más antiguo, donde el español decía «antes». En inglés eso pone B después de A. Se rechazan (cae la pareja en los dos idiomas) y la instrucción al modelo ya lo prohíbe.

**Las 25 crónicas de vuelta de 21 días** (82 frases): se rechazan las 58 que dicen qué vale un resultado o cuentan mal la ida; pasan las 24 que solo cuentan el marcador de la ida. La frase del código, revisada en los cinco casos (ida perdida, empatada, ganada por uno, por dos, por tres).

**Ensayo de solo lectura de IA-340** sobre las mismas 635 crónicas: 262 quedan igual; 366 quedan sin alguna frase (una pareja 222, dos 104, tres 20, cuatro 2; 18 solo cambian «hace 70 meses» por años o un punto decimal por coma); 49 ganan la frase del código; **7 se retirarían** (1,1 %), todas porque el párrafo de un equipo o la entradilla se queda sin frases. En un ensayo anterior del mismo día había tres crónicas a la vista: las dos semifinales de la Copa Chile quedaban limpias y con la frase del código, y una de cinco frases se retiraba para escribirse otra vez.

**Datos de origen.** Comprobé contra la base que el orden de los datos es el correcto (el último del Sunderland era el 1-2 en Liverpool) y que la ida de cada eliminatoria se jugó en casa del visitante de hoy (19 de 19). Varias sedes las contrasté con lo que se sabe de esos partidos (Sparta 3-0 Salzburgo en Praga, Leipzig 3-2 United en Leipzig, Sunderland 1-0 Newcastle en Sunderland).

**Dos LAB A/B con presupuesto de laboratorio** (código desplegado contra esta rama, los mismos 30 partidos por jugar cada vez): ver «Resultado de los LAB A/B» al final.

**Pruebas.** 8 unitarias nuevas y 5 de integración (narrar sin pasada; crónica revisada y guardada sin la frase; repaso de todas las crónicas a la vista; crónica retirada y vuelta a escribir; cobertura). La «crónica buena» de las pruebas tenía ella misma el error de la sede (decía «como visitante» de un partido jugado en casa): corregida.

## Qué verá el lector

- Crónicas con alguna frase menos donde antes había una falsa, hasta que el modelo, con los datos mejor explicados, deje de escribirlas.
- En los partidos de vuelta, una frase fija y exacta sobre lo que vale cada resultado.
- Las crónicas ya publicadas de partidos por jugar se limpian solas en la primera vuelta del trabajo tras el despliegue.

## Lo que no hace

- No toca las crónicas de partidos empezados hace más de dos horas (el archivo queda como se escribió).
- Una crónica conservada tras el pitido que venía de una historia anterior a la última (IA-261) no se vuelve a juzgar: solo se juzga contra la historia de la que salió.
- No corrige cómo se escribe un marcador cuando el partido se jugó en el otro campo («St. Pölten ganó 0-1 en su casa»: el dato es cierto y el orden del marcador es el de hoy). Anotado.
- Un control solo rechaza lo que puede demostrar falso con los datos citados. Quedan sin control, anotados para el siguiente lote: la sede dicha de un equipo al que no se nombra («with the Czech side as the visitor», «it won as the away side» cuando no se sabe quién es «it»), las cuentas de partidos («los dos partidos de esta eliminatoria» cuando se ha jugado uno), «ninguno ha ganado de local» contra un registro que tiene victorias, posiciones sin dato («a un puesto de…»), un marcador con la palabra equivocada («un empate 4-1») y lo que pasa con un global igualado.
- Dos equipos de una misma ciudad dejan una falsa alarma conocida: «en Sevilla», de un derbi jugado en el otro campo, se lee como el campo del Sevilla y la frase se quita. Cuesta esa frase.

## Riesgo y vuelta atrás

- Más frases rechazadas puede dejar alguna crónica más sin aceptar. Lo mide el LAB A/B y lo seguirá midiendo IA-341 cada día.
- IA-340 escribe filas nuevas (nunca modifica ni borra las anteriores). Una fila «retirada» es una crónica sin texto: la API devuelve «sin crónica» y el lector ve los datos, como hoy cuando una crónica se rechaza.
- No cambia ningún interruptor, ningún modelo, ninguna regla de picks ni el diseño. El campo `user_ai.coverage` es aditivo.
- Vuelta atrás: revertir el commit. Las filas que IA-340 haya escrito se quedan (son crónicas válidas, más cortas).

## Resultado de los LAB A/B

Los dos brazos escriben la crónica de los mismos partidos reales por jugar; nada se guarda para lectores y el gasto va al sobre de laboratorio (US$ 0,17 y US$ 0,13).

| | Primer LAB (rama antes de la regla de «el local») | Segundo LAB (rama final) |
| --- | --- | --- |
| Código desplegado: aceptadas | 29 de 30 (15 enteras, 14 con alguna frase quitada) | 28 de 30 (19 enteras, 9 con alguna frase quitada) |
| Esta rama: aceptadas | 30 de 30 (14 enteras, 16 con alguna frase quitada) | 29 de 30 (20 enteras, 9 con alguna frase quitada) |
| Llamadas (desplegado / rama) | 58 / 54 | 47 / 44 |
| Frases que el código desplegado aceptó y esta rama rechaza | 31 | 40 (28 de sede, 11 de orden, 1 de registro) |
| Frases de sede u orden que la rama tuvo que quitar de lo que escribió el modelo | 18 | 4 de sede, ninguna de orden |

- La rama no acepta menos crónicas ni hace más llamadas. Con los datos dichos con palabras, el modelo escribe muchas menos frases falsas: es la parte del cambio que evita el error en vez de quitarlo.
- Del primer LAB leí las 250 frases en español de la rama sobre partidos pasados: ninguna con la sede o el orden mal. Quedaron tres que ningún control juzgaba; una dio lugar a la regla de «el local» / «el visitante» y las otras dos están anotadas arriba.
- Del segundo leí las 108 frases de cara a cara de la rama en los dos idiomas: 106 ciertas y la pareja de «City», corregida antes del PR.

