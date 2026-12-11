# IA-354 · Lo que este partido cambia en la tabla lo escribe el código (11-dic-2026)

Quinto lote del frente de crónicas del plan maestro integrado (punto 5 del plan: «qué consecuencias tiene ganar, empatar o perder»). Sigue a IA-351 a IA-353 y **va en su propio PR, después del de ese lote**.

**Estado (13-dic): probado en local y medido en el servidor** (sección «Comprobado en el servidor»). Va después del PR de IA-351 a IA-353 (#827).

## Qué encontré

**La crónica dice dónde está cada equipo y nunca qué le cambia este partido.** Desde IA-351 el código escribe «Bromley es 23.º, en zona de descenso». Lo que un lector quiere saber a continuación —«si gana, sale»— no lo decía nadie: ningún hecho de la historia lo daba, así que los controles se lo habrían rechazado al modelo, con razón.

**Y los modelos tampoco lo escribían.** Busqué en las 17.676 cadenas distintas de las crónicas de lectores de siete días y de los laboratorios traídos de producción entre el 6 y el 11-dic las redacciones de un resultado por venir («si gana», «una victoria …ría», «with a win … would»). Salen 64: 62 son de eliminatorias a doble partido (lo que vale cada resultado en la vuelta, que ya escribe el código desde IA-339), una cuenta un enfrentamiento pasado y una es de tabla («necesita sumar para alejarse de ella»), que los controles de IA-351 ya leen. De un partido de liga, ninguna.

**La mitad de la cuenta ya estaba hecha.** El paquete ya calcula los puestos de cada equipo tras cada resultado del partido (bloque de escenarios), pero sin leer qué zona es cada puesto.

**En las tablas reales del 11-dic, uno de cada cinco partidos tiene algo que contar.** De 55 partidos con los dos equipos en la misma tabla, en **12** un resultado del partido, por sí solo, lleva a un equipo a otra zona con certeza. Son 14 movimientos, cada uno leído a mano junto a su tabla:

| Partido | Lo que dice la tabla | La frase |
| --- | --- | --- |
| Doncaster - Bromley (League One) | Bromley, 23.º con 14 puntos; el 19.º tiene 16 | «Con los demás equipos en sus puntos de hoy, Bromley saldría de la zona de descenso si gana.» |
| Dubai United - Al-Jazira (Pro League de EAU) | Al-Jazira, 2.º con 21; el líder tiene 22 | «Con los demás equipos en sus puntos de hoy, Al-Jazira sería líder si gana.» |
| Ittifaq - Forte Virtus (Division 1 de EAU) | Forte Virtus, 3.º con 23, igualado con el 2.º; suben dos | «Con los demás equipos en sus puntos de hoy, Forte Virtus entraría en zona de ascenso si no pierde.» |
| Al Ain - Hatta SC (Pro League de EAU) | Al Ain, 5.º a dos puntos del 3.º; Hatta, último a dos del 12.º | «Con los demás equipos en sus puntos de hoy, Al Ain entraría en plazas internacionales si gana, y Hatta SC saldría de la zona de descenso si gana.» |
| Salisbury - Dorking Wanderers (National League South) | Los dos con 34 puntos, a uno del 7.º | «Con los demás equipos en sus puntos de hoy, el que gane entraría en zona de ascenso.» |

Las 14 son subidas. Ninguna caída, y tiene explicación: para que un equipo caiga con certeza hace falta que su rival de ese día sea el que está justo debajo de la línea, a menos de tres puntos. Es el partido más importante de una jornada y es raro; ese día no había ninguno.

## Qué cambia

### La cuenta: la tabla después de cada resultado, leída por las mismas reglas

Para cada equipo y cada resultado del partido (gana, empata, pierde), el paquete rehace la tabla con los dos equipos en sus puntos nuevos y **todos los demás en los puntos de hoy**, y la lee con las mismas reglas que leen la tabla de hoy (las de las frases de IA-351: mitades de una liga partida, filiales que no pueden ascender, playoffs que no son la plaza a la que llevan). Las palabras del proveedor se quedan con el puesto; los puntos van con el equipo.

Con puntos igualados el orden queda abierto, porque nadie ha contado el desempate. Por eso el equipo se lee **en cada uno de los puestos que sus puntos le permiten**, y solo hay movimiento cuando todos dicen la misma zona.

Solo se hace donde la aritmética es conocida: la tabla de la propia fase del partido, los dos equipos en ella, una tabla ordenada por puntos y que **cuenta tres puntos por victoria y uno por empate** (se comprueba con sus propias filas: victorias y empates contra puntos, con margen para una o dos sanciones). Una tabla con los puntos partidos por la mitad, con punto extra por penaltis o sin el desglose de victorias y empates no tiene cuenta.

### La frase: dos clases que no se mezclan

- **Una subida se cuenta con su condición, siempre.** «Con los demás equipos en sus puntos de hoy, X saldría de la zona de descenso si gana.» Es cierto solo mientras los demás no sumen, y la frase lo dice. Con «si no pierde» cuando el empate basta igual que la victoria. Dos equipos que subirían comparten la frase y la condición; si la victoria lleva a cualquiera de los dos al mismo sitio: «el que gane entraría en zona de ascenso».
- **Una caída se cuenta sin condición, y solo cuando es segura hagan lo que hagan los demás.** «X caería a la zona de descenso si pierde.» Los puntos de los demás solo pueden quitarle más puestos, así que no puede quedar más arriba que su mejor puesto tras perder; para que la frase sea verdad, **todos los puestos desde ese hasta el último** tienen que ser la misma zona. Si el último puesto de la tabla no tiene palabras del proveedor, o hay una plaza internacional más abajo, no se cuenta. Tampoco «saldría de la zona de ascenso» en una tabla con filiales, porque ahí las plazas siguen a los equipos y no a los puestos.
- **Una caída nombra la zona, nunca la plaza exacta.** Con `FBI_CONTEXT_PLACES` encendido, la subida sí dice la plaza («entraría en puestos de playoff de ascenso»), pero la caída dice «caería a la zona de descenso»: quien cae al playoff de permanencia con los demás quietos puede acabar la jornada en descenso directo.

Qué se cuenta: llegar a líder y dejar de serlo; entrar y salir de las plazas internacionales y de la zona de ascenso; salir de la zona de descenso y caer en ella. Como mucho un movimiento por equipo (la caída, si tiene los dos), al final de la entradilla, después de las frases de la tabla y antes de la del partido de vuelta. En la crónica de lectores (v3) y en la básica.

Lo que **no** se cuenta: un movimiento dentro de la misma zona (del playoff al ascenso directo); un resultado que solo iguala a puntos; los puestos de la siguiente fase del propio torneo (liguilla, fase de liga de una competición europea); nada de un equipo que no ha jugado en su tabla ni de la mitad baja de una liga partida numerada desde 1 (las dos reglas de IA-352); nada de una tabla que no se sabe leer.

### Ningún modelo recibe nada de esto

- **El hecho es solo del código.** Como el puesto de IA-352: es un hecho de la historia de la crónica, no de la ficha estructurada. Al modelo de la crónica no se le envía; la v4 y el plan de contenidos se escriben de la misma historia que antes.
- **El bloque del paquete (`table_moves`) no se le da a ningún modelo.** Al escribirlo vi que un bloque nuevo en el paquete habría llegado tal cual al revisor de picks —la llamada más cara y la que pesa en si un pick se muestra— y al brief, que leen el paquete casi entero. Lo cerré antes de confirmar nada: el bloque queda nombrado como «solo para código» (`fbi.ai.views.CODE_BLOCKS`) y se quita de lo que leen los dos. El revisor lee exactamente el paquete que leía y **su huella no cambia, así que el bloque nunca compra una revisión**; los agentes ya solo reciben los bloques que su paquete nombra. Esto describe el partido y ningún experimento ha mostrado que prediga nada: no toca ninguna probabilidad ni ningún pick.
- **La web no cambia de forma:** ni código nuevo ni parámetro nuevo en la ficha. La frase llega dentro de la crónica, como las de IA-351.
- **Sin interruptor nuevo** y sin cambio de versión del paquete: un paquete sin el bloque se lee como antes.

### El día del despliegue no se llama al modelo

La historia de un partido con movimiento cambia al llegar el primer paquete con el bloque. Lo que recibiría el modelo es lo mismo que recibió, así que su crónica se lleva a la historia nueva (IA-353) con la frase añadida: sin llamada, sin coste, en la vuelta siguiente del trabajo. Cuando la tabla se mueve y la subida deja de serlo, la frase se va igual que vino.

## Errores que encontré en mi propio trabajo

1. **La primera versión leía solo el mejor y el peor puesto posibles.** La prueba por conteo (abajo) encontró una tabla en la que los dos eran zona de ascenso y el de en medio no tenía palabras: la frase «entraría en zona de ascenso» podía ser falsa. Ahora se lee cada puesto.
2. **El bloque nuevo habría llegado al revisor de picks y al brief** (punto anterior). Corregido antes de confirmar el código.
3. **Una caída con plaza exacta podía ser falsa** (cae más abajo de esa plaza). Ahora nombra la zona.
4. **Una frase de mi nota de diseño no era verdad:** decía que «si gana, sale del descenso» era una suposición del modelo que los controles rechazaban. Los datos dicen que los modelos no lo escribían. Corregida.
5. **Un error de tipos en una prueba del lote anterior** (IA-352) que habría hecho fallar el CI de ese PR en el paso «mypy de todo el árbol», que yo no había pasado con la caché limpia. Corregido en ese lote.

## Cómo se probó

- **Prueba por conteo.** 700 tablas al azar (de 6 a 8 equipos, palabras con y sin huecos, puntos con empates) y cada hecho que sale de ellas: 481 subidas y 170 caídas. Los puestos posibles se cuentan otra vez desde los puntos, sin usar el código que se prueba. Cada subida tiene que cumplirse en todos sus puestos posibles con los demás quietos; cada caída, en todos sus puestos posibles **para cada combinación** de los demás equipos ganando, empatando o perdiendo un partido propio. 53.179 casos contados, ninguno falso.
- **La prueba detecta el error que busca.** Cambié a propósito la regla de las caídas para que diera por segura cualquiera: la prueba falla. Devuelto a su sitio.
- **Tablas reales.** Las 14 frases de los 12 partidos, con las zonas de hoy y con las plazas exactas, pasadas por las funciones reales y leídas una a una contra su tabla: 14 de 14 ciertas tal como están escritas.
- **Pruebas nuevas:** 11 unitarias y 4 de integración (el paquete con una liga de seis equipos y su última jornada, y sus puestos comparados con los que ya cuenta la ficha; la crónica con su frase, el día del despliegue y el día que la tabla se mueve, sin ninguna llamada al modelo; y el brief, que no recibe el bloque ni se paga de nuevo por él).
- **Las baterías completas** del backend con el entorno del CI: todas las pruebas unitarias aprobadas salvo una que compara las versiones de las librerías con las de mi máquina de pruebas (falla igual sin este cambio); todas las de integración aprobadas salvo una ajena a este cambio que solo falla al correr en paralelo y pasa sola (el CI no corre en paralelo). `ruff` y `mypy` limpios en sus dos pasos, el del árbol completo con la caché limpia.

## Comprobado en el servidor (12 y 13-dic, solo lectura)

- **Cada frase junto a su tabla**, con el paquete y el código de la rama, para todos los partidos de los cinco días siguientes, como está producción y con las plazas encendidas solo en ese proceso. El 13-dic, con IA-356 en la rama: 323 partidos, 283 con tabla, 277 con el bloque y 47 con movimiento; 48 frases (51 subidas y 1 caída). El recuento propio desde las filas de la tabla da 49 bien y 3 para leer: los filiales de la Segunda Liga portuguesa (las plazas de ascenso pasan al siguiente equipo que puede subir) y las palabras del líder de una liga partida; los tres, ciertos.
- **Las 48 frases, leídas a mano contra su tabla en los dos modos: cero falsas.** La caída («Sassuolo W caería a la zona de descenso si pierde») es cierta hagan lo que hagan los demás. Con las plazas encendidas, 35 frases nombran la plaza exacta («puestos de playoff de permanencia», «puestos de ascenso directo»), y solo cuando todas las lecturas coinciden.
- De las cinco ligas que corrige IA-356 no sale ninguna frase, ni antes ni después de la corrección.
- **Coste del despliegue:** las crónicas a la vista se llevan a la historia nueva sin modelo (IA-353), como se comprobó en el ensayo de IA-351.

## Límites que conozco

- **Un modelo podría escribir por su cuenta lo que vale un resultado en la tabla sin que los controles lo lean.** Probé 34 redacciones inventadas por mí («Una victoria sacaría a X del descenso», «X would go top with a win»): los controles rechazan 9 y dejan pasar 25. En los datos reales no ha ocurrido ninguna vez (0 de 17.676, y 0 en las 28 crónicas aceptadas del laboratorio de IA-351 del 13-dic), y desde IA-351 el modelo no recibe la tabla. No añado un control sin frases reales contra las que medirlo: en el próximo laboratorio se buscan esas redacciones y, si aparece alguna, el control se escribe con ellas.
- **«Los puntos de hoy» son los de la tabla que tiene PrediGol.** Si otro partido de la jornada ya se jugó y la tabla aún no lo recoge, la frase cuenta la tabla anterior, igual que las de IA-351. Cuando la tabla se actualiza, la frase se reescribe sola en la vuelta siguiente.
- **La liguilla y las fases siguientes no se cuentan** («entraría en puestos de liguilla»). Es la ampliación natural; necesita sus propias palabras y su propia lectura.
- **En una última jornada, la condición pesa más:** todos juegan a la vez y «con los demás en sus puntos de hoy» es una hipótesis que rara vez se cumple entera. La frase es cierta tal como está escrita, pero dice menos.

## Decisión del propietario

Ninguna pendiente. Si prefiere que no se cuenten las subidas condicionadas y solo las caídas seguras, es un cambio de una línea y lo dejo así.
