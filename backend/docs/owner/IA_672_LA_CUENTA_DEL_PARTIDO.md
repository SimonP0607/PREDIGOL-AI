# IA-672 · La cuenta del partido

**Estado (31-dic-2026): escrita, probada con 140 partidos de verdad y fusionada.** Va junto con el sello (IA-668): sin un antes guardado no hay con qué comparar. No gasta: la hace el código y ningún modelo de lenguaje juzga un partido.

## Qué es

Cuando termina un partido, PrediGol pone **lo que se esperaba al lado de lo que pasó**, en una sola hoja:

| Bloque | Qué dice |
|---|---|
| Lo que pasó | El marcador, todas las cifras de los dos equipos que da el proveedor (quince, desde IA-721), cuántos minutos fue ganando cada uno, cada gol, expulsión, penalti y cambio con su minuto y el marcador de ese momento, y lo que hizo cada jugador |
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

## Lo que la crónica había dicho de quién juega (1 de enero, IA-718)

La cuenta decía: «De los 5 jugadores que dio por fuera, acertó 5». Siempre: 105 de 105 en los 57 partidos que tenían cuenta. No podía ser de otra manera, y por eso no decía nada. Cuando sale la alineación oficial, la página lee en ella quién falta. Si un hombre dado por baja aparece en la lista, deja de estar entre las bajas, y la cuenta ya no lo veía.

Ahora se mira lo que la crónica decía **antes** de que saliera la alineación. En los partidos del 31 de diciembre y el 1 de enero:

| Cómo lo dijo | Dados por fuera | No estuvieron en la lista | Sí estaban |
|---|---|---|---|
| Como cosa segura | 117 | 108 | 9 (5 fueron titulares) |
| Citando al medio que lo decía | 66 | 62 | 4 (1 fue titular) |

Y dice quiénes: «Antes de la alineación oficial dio por fuera a cuatro jugadores, y tres no estuvieron en la lista. R. Hedges fue titular.»

Tres cosas más, del mismo repaso:

- **El once esperado es de la víspera.** Se calcula entre 24 y 12 horas antes, y las noticias de las bajas llegan después. De los 189 titulares esperados que no empezaron, 31 ya los había dado la página por baja o en duda. La cuenta lo dice al lado: «Mukhtar Ali, 75 % la víspera; después se supo que era baja».
- **Cada hombre, con un solo nombre.** La alineación dice «D. Lopy» y la lista de cambios, «Dion Lopy»: en la misma hoja parecían dos. Pasaba con 552 de los 1.673 jugadores de esos 57 partidos. Queda el que trae el nombre entero.
- **Qué cambió entre la cuenta provisional y la firme, en frases:** «Goles que daban las ocasiones: 1,37-0,66; en la cuenta anterior, 1,47-0,66.» Antes solo quedaba el código del dato.

Las cuentas de los últimos siete días se hacen otra vez con esta regla (`account-v3`); las de antes se quedan como están.

### ¿Se puede saber cuáles van a fallar?

Del 18 de diciembre al 1 de enero la crónica dio por fuera como cosa segura a 802 jugadores, y 67 estaban en la lista: 8 de cada 100. En la League One de Inglaterra fueron 35 de 181, 19 de cada 100; en todas las demás juntas, 32 de 621, 5 de cada 100. Busqué una regla que las separara, solo con partidos anteriores a diciembre (5.030 jugadores dados de baja en octubre y noviembre):

| Qué tenía de particular | Jugadores | Estaban en la lista | Qué hago |
|---|---|---|---|
| Su equipo llevaba 18 días o más sin jugar | 94 | 54 (57 %) | Nada: 51 de los 54 son de la misma semana, la del 7 al 12 de octubre. Después, 3 de 32 |
| Faltó al partido anterior, o a los dos anteriores, sin que nadie lo diera de baja | 598 | 106 (18 %) | Nada: cuatro de cada cinco sí faltaron, y decir «es duda» de ellos sería contarlo peor |
| Una lesión muscular, o sin decir cuál | 1.047 | 113 (11 %) | Nada: se parece demasiado a las demás |

Ninguna pasa. Se queda la regla de ahora (IA-647): donde el parte de una liga falla más de una de cada cinco veces, su palabra sola es una duda. La cuenta de cada partido deja escrito quién falló, y con eso se vuelve a mirar cuando haya el doble.

## Quién faltó, de los dos equipos (1 de enero, IA-719)

Volví a leer enteras las cuentas ya en producción, tal como salen en la muestra, y cinco cosas no estaban bien:

| Qué decía | Qué había | Ahora |
|---|---|---|
| Port Vale – Fleetwood, «¿Tenía bajas importantes? Ninguna de peso» (y otras dos como esa: Barnet y Oxford United) | J. Lawrence-Gabriel, de los que más pesan, estaba en duda y no fue a la lista. Solo contaban los dados por fuera | «Sí: Port Vale no tuvo a J. Lawrence-Gabriel, de los que más pesan en el equipo. Estaba en duda.» |
| Al-Nassr 0-1 Al-Hilal: «Ninguna de peso. Dos bajas conocidas en Al-Hilal y ocho en Al-Nassr» | La pregunta es por el que la página veía ganar. De las ocho del otro, cuatro eran de las que más pesan, y no se decía. Pasaba en 24 de 57 partidos | Después se nombra a los del rival: «A Al-Nassr le faltaron cuatro de los que más pesan: …» |
| Flint – Llandudno: «Ninguna de peso» (y otras tres, dos de Gales y una de la liga femenina de Australia) | Allí nadie publica las bajas, y tampoco teníamos un once calculado con el que comparar la alineación | «No se sabe», y por qué |
| Walsall 3-2 Cheltenham: «hay ocasiones para 3,16 goles» en una idea y «para 3,01» en otra | Las ideas de goles y las de tiros se guardan aparte, y una lectura solo se guardaba de nuevo si cambiaba lo que decía, no sus números. De 11 partidos que lo dicen dos veces, 8 daban dos cifras | Se guarda también cuando cambia un número. Vale para la página de antes del partido, no solo para la cuenta |
| Western Sydney 3-1 Macarthur: «Sí, el rival aprovechó pocas ocasiones: marcó un gol y daban para 0,95» | Un gol con ocasiones para uno es lo normal. Otro partido, con 0,90, decía «No» | Con tres tiros al arco o menos hace falta un tercio de gol de más; con más tiros, medio gol, como antes |

Y dos nombres que llegaban rotos del proveedor («Delano McCoy-Splatt\t», «A.Malanda») salen bien en la cuenta, en la crónica y en los goleadores de cada liga. Son 61 jugadores de 248.985.

Las cuentas de los últimos siete días se hacen otra vez con esta regla (`account-v4`).

## Todas las estadísticas (1 de enero, IA-721)

Usted pidió «saber todas sus estadísticas», todas las que nos da el proveedor. La cuenta guardaba diez de cada equipo. Ahora, quince: se añaden los tiros fuera, los bloqueados, los de dentro del área, los pases y los pases acertados. Los de fuera del área son los que faltan hasta el total.

De cada jugador guardaba minutos, goles, asistencias, tiros, faltas, tarjetas, atajadas y calificación. Se añaden pases, pases clave, entradas, duelos, duelos ganados y regates.

Comprobado con los 36 partidos del 31 de diciembre y el 1 de enero que traen estadísticas: los 36 tienen las quince, y en los 72 equipos los tiros al arco, los de fuera y los bloqueados suman los tiros. El proveedor no da «ataques».

Un pase más o menos no cuenta como cambio entre la cuenta provisional y la firme: el proveedor los recuenta durante días. Las cuentas de los últimos siete días se hacen otra vez (`account-v5`).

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
- Una muestra de 20 cuentas en Excel para que usted las revise (2 de enero).
- La vista de UX sobre el contrato C-20.

## Mirarla a mano

En el servidor, solo lectura: `python -m scripts.match_account look --fixture <id>`, `coverage --days 7` (cuántas salieron a tiempo; la meta es 95 de cada 100) y `week --days 7` (los inesperados de la semana). Para apagarla: `predigolctl switch off FBI_MATCH_ACCOUNT`.

## Con qué se cierra el eje

Los nueve criterios que usted aprobó se miden con una orden de solo lectura, `python -m scripts.aftermath_criteria --days 14`: pregunta a lo que quedó guardado y dice cuántos partidos, cuentas, frases y tendencias cumplen, y cuáles no. Ocho los contesta ella; el noveno es su revisión de veinte cuentas y cinco hojas de club.
