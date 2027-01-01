# IA-672 · La cuenta del partido

**Estado (31-dic-2026): escrita, probada con 140 partidos de verdad y fusionada.** Va junto con el sello (IA-668): sin un antes guardado no hay con qué comparar. No gasta: la hace el código y ningún modelo de lenguaje juzga un partido.

## Qué es

Cuando termina un partido, PrediGol pone **lo que se esperaba al lado de lo que pasó**, en una sola hoja:

| Bloque | Qué dice |
|---|---|
| Lo que pasó | El marcador, las cifras de los dos equipos, cuántos minutos fue ganando cada uno, cada gol, expulsión, penalti y cambio con su minuto y el marcador de ese momento, y lo que hizo cada jugador |
| Lo que se esperaba | Lo que la página nombraba (resultado, goles, córners, tarjetas, goles antes del descanso): qué cifra le daba, qué decían las casas, si se dio, qué hubo y **cada cuánto pasa algo así**, con el mismo número que la página pone al lado del pronóstico (IA-693) |
| Línea por línea | Cada cuota del sello con cómo quedó; y por mercado, cuántas se dieron y cuántas se esperaban |
| La lectura | Qué ideas se sostuvieron y qué razones se cumplieron, **en todos los partidos** y no solo en los que tuvieron pick |
| Los picks | Cómo quedó cada uno |
| La crónica | Quién la escribió, cuántas horas antes, con cuántas noticias, con alineación o sin ella, qué le rechazaron las comprobaciones, y cuánto de lo que anunció se cumplió |
| La titularidad | El once esperado contra el oficial, qué pasó con cada baja anunciada, los titulares que faltaron **sin que nadie lo dijera**, y los goles de los que entraron |

## Cuándo sale

- **Provisional**, alrededor de una hora después del pitazo final.
- **Firme**, al día siguiente, cuando el proveedor ya volvió a leer el partido. Las tarjetas se cuentan ahí.
- **Corregida**, si un dato cambia después: dice qué era y qué es. Ninguna cuenta se escribe encima de otra.

## Lo inesperado

Un partido es inesperado cuando **pasó algo a lo que la página daba 20 de cada 100 o menos**. La regla quedó escrita antes de mirar ninguna cuenta. Vale la cifra que enseña la página, en puntos enteros: un empate al «20 %» que se da es inesperado (IA-692; la primera cuenta de producción decía «20 %» y «no» a la vez por los decimales). En los 6.301 partidos del 15 de octubre al 30 de diciembre fueron 518: ocho de cada cien, unos siete al día.

Sus ocho preguntas se contestan **en todos los partidos**, con un hecho o con «no se sabe»: expulsiones, bajas importantes, gol temprano, si dominó, si el rival aprovechó pocas ocasiones, si había señales previas, si la cifra estaba inflada y si faltó alguna variable. Un hecho que aparece igual en los dos lados no explica nada, y solo se ve si se cuentan los dos.

Aparte, y solo en los inesperados, van las **hipótesis**: qué se vio, y cada cuánto se ve lo mismo entre los favoritos que perdieron y entre los que ganaron. Por ejemplo: «Preston marcó al menos un gol más de los que daban sus ocasiones. Se ve en 41 de cada 100 derrotas de un favorito claro y en 5 de cada 100 de sus victorias.»

**Ninguna frase dice por qué terminó así.** Una prueba del código revisa cada una, en los dos idiomas, y rechaza «porque», «por eso», «debido a», «suerte», «mereció» y las demás.

## Probada con 140 partidos

- Sin un solo error; 8 inesperados entre los 125 que tenían cifra.
- El West Brom 0-6 Preston del ejemplo sale igual que en el documento que usted aprobó, y añade algo que no sabíamos: un titular al que se esperaba con 86 % no estuvo ni en la lista, y nadie lo había dicho.
- Una hoja ocupa unos 4,5 KB: menos de 1 GB al año.

## Lo que corregí al leerlas

El 31 de diciembre leí las 140 cuentas de corrido, como las va a leer usted, antes de que salga la muestra. Cuatro cosas estaban mal dichas (IA-676):

| Qué decía | Qué pasaba | Cómo queda |
|---|---|---|
| «Faltó C. Taylor; en su lugar, C. Taylor», en 17 de 153 onces | El proveedor da a unos pocos jugadores un número en la alineación y otro en sus estadísticas, y se tomaban por dos hombres | Se juntan por su nombre dentro de la lista de ese partido, y sus cifras se cuentan una vez |
| «Sí, el rival aprovechó pocas ocasiones: marcó un gol. Sus ocasiones daban para 2,3» | La regla solo miraba los tiros al arco | Compara los goles con lo que valían sus ocasiones. Un autogol se dice aparte |
| «Ninguna baja conocida», en ligas donde nadie publica las bajas | No tener noticia de una baja no es saber que no la hubo | Sin alineación oficial y sin una baja conocida de ninguno de los dos, «no se sabe» |
| «Apuntaban a Treasure Beach: 4 datos a su favor y 4 a favor de Humble Lion» | Decide el peso de cada dato, no cuántos son, y no se decía | «… y 4 a favor de Humble Lion, de menos peso» |

Las cuentas de las primeras horas se vuelven a hacer con la versión corregida.

## Lo que se contradecía (1 de enero, IA-716)

Leí enteras las 45 cuentas de la tarde del 1 de enero antes de preparar su muestra. Ningún número estaba mal, pero seis frases negaban otra de la misma cuenta:

| Qué decía | Qué había | Ahora |
|---|---|---|
| Accrington 1-0 Shrewsbury, Grimsby 3-2 Tranmere y Walsall 3-2 Cheltenham: el que ganó «nunca estuvo por delante» | El gol llegó en el añadido, y el marcador se cuenta hasta el minuto 90 | «Solo estuvo por delante en el tiempo añadido» |
| Middlesbrough 7-1 Preston: «que gane Middlesbrough · no dio pick», y debajo el pick, ganado | El pick era del día anterior y seguía en pie; la cuenta miraba solo la última lectura | La idea que dio un pick lo dice, sea cual sea la lectura en que salió |
| Millwall 2-0 Wolves: «gana Millwall a 3,60», entre los picks | Era una idea «en estudio» por su cuota: nunca se dio | Entre los picks van solo los que se dieron |
| AFC Wimbledon 0-3 Peterborough: «dos datos apuntaban a que no marcaran los dos», y citaba dos que decían lo contrario | Se contaban por los goles que hubo, no por lo que pasó: en un 0-3 hubo goles y uno no marcó | Cada dato se cuenta por lo que señalaba |
| Al Ahly, 2-0 en la prórroga: «No hubo goles» | No los hubo en los 90 minutos | «No hubo goles en los 90 minutos» |
| Al Ahly: «de ninguno de los dos se conocía una baja», con cinco en duda en la lista de abajo | Una duda no es una baja | «… una baja segura, había cinco en duda y la alineación oficial no llegó» |

Las cuentas ya hechas se leen así también: lo guardado no se toca, y las frases se escriben al leerlo. El informe de los lunes cuenta las señales de la misma manera.

Y una respuesta que faltaba. En 25 de 55 partidos la cuenta decía de una idea sobre tarjetas o tiros que «no se sabe» si se cumplió, con las tarjetas contadas más arriba: lo que hablaba a su favor («los dos pelean por ascender») no dice desde cuántas son muchas. Ahora se pregunta con lo habitual en su liga, lo que la página ya sabía antes del partido. Vale para las cuentas que se hagan desde que esto entra.

## El mismo número en los dos sitios

Desde el 31 de diciembre la página dice, al lado de un pronóstico, cuántas veces de cada 100 se cumple uno como ese. La cuenta también lo decía, pero de otra manera: miraba el tramo entero de diez puntos. De un 61 %, la página decía 60 y la cuenta 64. Ahora las dos leen el mismo registro, el de «Cómo le va a PrediGol», y de la misma forma: entre lo que se vio en un tramo y en el de al lado. Una prueba del código las compara con los mismos ejemplos (IA-693). Los córners, las tarjetas y los goles antes del descanso, que ese registro no cuenta, salen de lo medido en un año.

## Lo primero que enseñó: ese error también estaba antes del partido

El primer cambio de la tabla no era solo de la cuenta. Miré en el servidor los partidos del 28 al 31 de diciembre, 188 equipos con alineación oficial: en **11 de ellos** la página habría dicho que no estaba en la lista un hombre que sí estaba, y en **4 era su goleador**. Diez de los once eran titulares.

| Partido | Quién | Qué pasaba |
|---|---|---|
| Tranmere (League Two) | David Kamara, su goleador | Dos números distintos para el mismo hombre |
| Cambridge (League One) | Cathal Heffernan, su goleador | Sin número en la alineación |
| El Geish y El Gouna (Egipto) | Mohareb y El Sayed, sus goleadores | Un número en la alineación y otro en las cifras |

Había algo más: en 34 equipos, varios jugadores sin número se sumaban como si fueran uno solo.

Queda corregido en los cuatro sitios que miran la lista oficial antes de un partido (la alineación, las bajas, las noticias de quién juega y los hombres que más pesan), con la misma regla de la cuenta (IA-679): se busca por el nombre dentro de la lista de su equipo, solo si es de un solo hombre, y nunca si los dos números jugaron alguna vez juntos. Dos hombres que se llaman parecido siguen siendo dos: mejor un «no se sabe» que juntar a quien no es.

## Qué no hace

No cambia ninguna probabilidad, ningún umbral ni ningún pick, y nada de lo que se dice antes de un partido la lee (hay una prueba que lo vigila archivo por archivo). El lector tampoco la ve: primero la revisa usted.

## Lo que sigue

- La lista semanal de los inesperados, con las ocho preguntas contadas en los dos lados: sale en el informe de los lunes, el primero el 4 de enero.
- Una muestra de 20 cuentas en Excel para que usted las revise (15 de enero).
- La vista de UX sobre el contrato C-20.

## Mirarla a mano

En el servidor, solo lectura: `python -m scripts.match_account look --fixture <id>`, `coverage --days 7` (cuántas salieron a tiempo; la meta es 95 de cada 100) y `week --days 7` (los inesperados de la semana). Para apagarla: `predigolctl switch off FBI_MATCH_ACCOUNT`.

## Con qué se cierra el eje

Los nueve criterios que usted aprobó se miden con una orden de solo lectura, `python -m scripts.aftermath_criteria --days 14`: pregunta a lo que quedó guardado y dice cuántos partidos, cuentas, frases y tendencias cumplen, y cuáles no. Ocho los contesta ella; el noveno es su revisión de veinte cuentas y cinco hojas de club.
