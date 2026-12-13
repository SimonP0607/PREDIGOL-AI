# IA-351 a IA-353 · El lugar de cada equipo en la tabla lo escribe el código, con su puesto, y un cambio de tabla ya no deja al lector sin crónica (11-dic-2026)

Cuarto lote del frente de crónicas del plan maestro integrado. Cambia el método con el que se intentaba cumplir la puerta de `FBI_CONTEXT_PLACES`: en vez de un control más sobre lo que el modelo escribe de la tabla, **el modelo deja de escribirla**.

**Estado (13-dic): probado en local y medido en el servidor (sección «Comprobado en el servidor»).** Va después de IA-356, que corrige antes la lectura de cinco ligas. Lleva además **IA-357**, un control que salió del laboratorio de este lote (sección «IA-357»).

## Qué encontré

**El noveno laboratorio de plazas** (11-dic, 30 partidos con `FBI_CONTEXT_PLACES=on` solo en el proceso del laboratorio, todas las frases de tabla leídas a mano) dejó **7 crónicas aceptadas de 30 con una afirmación de tabla falsa o sin dato**:

- «Nancy está a cuatro puntos de la zona de playoff», de un 2.º que está cuatro puntos **por encima**;
- «Duisburg está a dos puntos de la plaza de playoff» (dos por encima);
- «el descenso es su principal objetivo» y, en inglés, «play for relegation»;
- «ambos equipos juegan para alejarse de la zona de descenso», de un Arsenal femenino sin ningún dato así;
- «con un punto de ventaja sobre el segundo», sin esa ventaja entre los datos.

Era el noveno laboratorio en cuatro días. Once lotes de controles (IA-300 a IA-334) habían quitado una redacción cada vez, y el siguiente laboratorio traía otra. Los datos eran correctos en todos los casos; lo que fallaba era la frase.

**Y la mayoría de los equipos no tenía puesto.** Solo el dato de la zona decía el puesto, así que de un equipo fuera de toda zona —casi toda la tabla— la crónica no podía decir «es 8.º»: lo impedían los propios controles, con razón, porque ningún dato lo daba.

**Y cada movimiento de la tabla escondía la crónica.** Una crónica solo se muestra mientras los datos del partido son los mismos con los que se escribió, y la tabla es uno de esos datos. Cuando termina **otro** partido de la liga y se mueve una distancia a una zona, la crónica deja de mostrarse hasta que el modelo la escribe otra vez. Y el trabajo no vuelve a pedírsela hasta dos horas después de la última vez que la escribió, con un máximo de tres llamadas al día por partido. En una jornada con partidos seguidos, un lector puede quedarse sin crónica justo en las horas previas al pitido. Es una regla del código, leída en él; cuántas veces pasa se mide en el servidor (pendiente, abajo). Con el puesto de cada equipo en la historia (IA-352) pasaría más: el puesto se mueve con casi cualquier resultado.

**Y el proveedor numera de dos maneras las mitades de una liga partida.** Leído en sus tablas del 6 y el 11-dic: el «Relegation Group» de Ecuador conserva los puestos de la liga (11.º a 16.º); el de Finlandia («Relegration Group», así lo escribe) numera sus seis equipos del 1 al 6. La ficha del partido que ya está en producción decía «5.º» del que en la liga es 11.º.

## Qué cambia

### IA-351 · Una frase por equipo, escrita por el código

Lo que dice una tabla es aritmética y una redacción fija, igual que lo que vale cada resultado en un partido de vuelta (IA-339). Desde este lote:

- **El código escribe una frase por equipo** con los hechos de la historia, al final de la entradilla, en español y en inglés. Sirve a la crónica de lectores (v3) y a la crónica básica.
- **Al modelo ya no se le envían los hechos de la tabla**, y sus instrucciones le dicen que no cuente nada de ella.
- **Una frase del modelo que cite esos hechos o que cuente la tabla se rechaza** (zonas, puestos, puntos de distancia, líder, colista, «se juega el ascenso», «en juego»), salvo que lo diga una noticia que la frase cita.
- **La v4 no cambia**: sus instrucciones son las mismas, palabra por palabra (queda fijado con una prueba), y sigue en laboratorio.

Qué dice la frase, y solo esto:

| Qué | Ejemplo |
| --- | --- |
| Puesto y zona | «Sivasspor es 18.º, en zona de descenso.» |
| La plaza exacta, cuando se encienda `FBI_CONTEXT_PLACES` | «MSV Duisburg es 2.º, en puestos de ascenso directo, con 2 puntos de margen sobre los puestos de playoff de ascenso.» |
| Los puntos hasta la zona de arriba (hasta 9) | «Rot-Weiß Essen es 3.º, en puestos de playoff de ascenso, a 2 puntos de los puestos de ascenso directo.» |
| El líder, su ventaja y la distancia a él | «Rapid Vienna es líder de la tabla.» · «…, a 1 punto del líder.» |
| Que ya nada puede cambiar (solo cuando está calculado, IA-347) | «…, y ya no puede salir de ella.» · «… y ya no puede ser alcanzado.» |
| La siguiente fase del propio torneo (liguilla, playoffs) | «… pelea por un puesto en la siguiente fase del torneo.» |

Lo que **no** dice: qué «se juega» un equipo más allá de esas distancias, distancias de más de 9 puntos, distancias de un lado a otro de la tabla (un equipo en descenso y las plazas internacionales), ni nada de una tabla que no se sabe leer (una zona sin puesto, una plaza que ninguna tabla nombra). En esos casos no hay frase.

Con las plazas exactas hay una más: de un equipo que ya ocupa una plaza internacional no se cuenta la distancia a «las plazas internacionales» sin nombre. El proveedor describe así, sin decir la competición, algunas plazas («Qualifying» y «Play-offs», el 4.º y el 6.º de la Ligue 1), y la frase habría dicho «es 2.º, en puestos de Champions League, con 4 puntos de margen sobre las plazas internacionales», como si la suya no lo fuera. Lo encontré leyendo, con las palabras reales del proveedor de 85 tablas (auditoría del 6-dic) y puntos simulados, las correspondencias entre lo que dice el proveedor y lo que dice la frase.

### IA-352 · El puesto de cada equipo

- **El puesto de cada equipo es un hecho de la historia de la crónica.** Sale del paquete, de la tabla de la propia fase del partido, para todo equipo cuya tabla se lee: también cuando el equipo no tiene ninguna zona cerca o el proveedor no describe ninguna zona en esa tabla (Sudáfrica, las ligas regionales inglesas). La frase empieza por él: «Kaizer Chiefs es 5.º en la tabla.»; «Excelsior es 10.º en la tabla, a 7 puntos de las plazas internacionales y con 6 puntos de margen sobre la zona de descenso.» (tablas reales del 11-dic). **A ningún modelo se le envía: lo escribe el código.**
- **La ficha del partido que consume la web no cambia de forma:** ni código nuevo ni parámetro nuevo. La primera versión de este lote ponía el puesto como parámetro en los hechos de distancia; la cambié porque dejaba sin puesto a 37 de 152 equipos reales y era un cambio de contrato que no hacía falta.
- **El margen sobre el descenso de un equipo sin zona se cuenta hasta 6 puntos** (dos victorias, la misma regla con la que la ficha dice qué presiona a un equipo), no hasta 9. «Arsenal W tiene 9 puntos de margen sobre los puestos de playoff de permanencia» era cierto y no era noticia: es uno de los primeros de una tabla cuyos primeros puestos el proveedor no describe. Ahora se lee su puesto.
- **De un equipo sin partidos ni puntos en su tabla no se dice nada de ella.** Antes del primer partido, el orden de una tabla no sale de ningún resultado. (Una fase que empieza con los puntos de la anterior sí tiene tabla desde el primer día.)
- **En la mitad baja de una liga partida, un puesto que puede ser el de la mitad no se cuenta.** En una tabla que por su nombre es una mitad baja (descenso, «Placement», grupos y playoffs europeos de media tabla), un puesto que cabe dentro del número de equipos de esa mitad no se dice: ni en la frase, ni en el dato de zona de la ficha, que llega sin puesto (la web ya sabe mostrarlo así: «está en la zona de descenso»), ni en los puestos que dejaría cada resultado («si gana, queda entre el 1.º y el 2.º»), que en esas tablas no se envían. La zona y las distancias, que son de la mitad, se mantienen. Ecuador, con puestos del 11 al 16 en una mitad de seis, se cuenta. **Esto corrige también un dato que ya estaba ante lectores** (el «5.º» de Finlandia). La mitad alta («Championship Group») es la cabeza de la liga y no se toca.
- **En los puestos que dan paso a la siguiente fase del propio torneo** (liguilla, cuadrangulares, playoffs), un equipo que ya no puede salir de ellos **no se da por «sin nada en juego» mientras su puesto pueda cambiar**: ahí el puesto decide el cruce, quién cierra en casa, el desempate por la tabla (Liga MX) o ser cabeza de grupo (Colombia). Tampoco se dice que «pelea por un puesto» que ya tiene. De ese equipo se cuenta su puesto, sin ninguna de esas dos frases, hasta que sea definitivo.
- **La v4 y el plan de contenidos no reciben el hecho nuevo:** se escriben de la misma historia que antes.

### IA-353 · Un cambio de tabla no pide la crónica otra vez

Desde IA-351 el modelo no recibe la tabla. Si lo único que cambió es la tabla, lo que se le enviaría ahora es exactamente lo que se le envió: sus frases son las mismas.

- **La crónica se conserva.** En la siguiente vuelta del trabajo (cada diez minutos), la crónica anterior se comprueba otra vez entera contra los datos de ahora, el código escribe de nuevo las frases de tabla y el resultado se guarda como la crónica de los datos nuevos.
- **No se llama a ningún modelo, no cuesta nada y no cuenta como una de las tres llamadas del día.**
- **Solo cuando cambia la tabla.** Un resultado nuevo de uno de los dos equipos, una baja, una noticia: eso sí lo recibe el modelo, y la crónica se escribe de nuevo como antes.
- Si los controles de hoy ya no pueden mantener esa crónica, o ya la habían retirado, no se conserva: se escribe de nuevo.
- Hasta esa vuelta (diez minutos como mucho), el lector ve los datos sin crónica, igual que hoy. Nunca ve una frase de tabla atrasada.
- **El día del despliegue no se pierden las crónicas a la vista.** Con el puesto como hecho nuevo, la historia de todos los partidos con tabla cambia a la vez, y ninguna crónica ya escrita es la de la historia nueva. Una crónica de antes es la crónica de esa historia salvo por los puestos, que ningún modelo recibe: en la primera vuelta del trabajo se comprueba entera con los controles de hoy (las frases de tabla que escribió su modelo se quitan, IA-351), el código escribe las suyas y queda guardada como la crónica de la historia nueva. Sin llamadas al modelo. Entre el despliegue y esa vuelta, esos partidos se ven sin crónica.

### IA-357 · Dónde se juega el partido de hoy

El laboratorio de este lote escribió de la vuelta de la final de la Liga MX, que se juega en el estadio de Chivas: «La final del Apertura de la Liga MX es el partido de vuelta de la serie, que se juega en el estadio de Cruz Azul» (la ida fue de Cruz Azul). IA-346 leía los verbos de hoy («recibe a», «visita a»), no el campo en que una frase pone el partido.

- Una frase que pone el partido de hoy en el campo del visitante («en el estadio de», «en casa de», «at … 's ground») se rechaza.
- Se quedan el campo de un partido ya jugado («el último terminó 0-0 en casa de Deportivo Cali»), el de la vuelta cuando hoy es la ida, el del local y los campos neutrales.
- En 8 días de crónicas de lectores (1.330, 36.158 frases) el campo del visitante se nombró 229 veces, todas de partidos pasados: ninguna se habría rechazado.

## Comprobado en local (sin servidor)

- **Las formas reales, leídas a mano.** 128 combinaciones distintas de hechos de tabla que producción tuvo del 4 al 11-dic (54 con zonas, 74 con plazas exactas), cada una con la frase que el código escribe, leída contra sus hechos: 118 tienen frase y 10 no. Quedan como prueba del CI. *Límite:* las frases se leyeron contra sus hechos, no contra la tabla del proveedor; eso es lo que falta medir en el servidor.
- **152 equipos reales con su tabla real.** De una lectura de producción del 11-dic guardada con sus tablas (25 competiciones; puesto, puntos y descripciones del proveedor): **los 152 tienen frase**. Con la primera versión del lote la tenían 115; las 37 nuevas dicen todas «X es N.º en la tabla» y las leí una a una contra el puesto de su tabla; las otras 115 no cambian ni una palabra. Puesto y distancias, comprobados contra la tabla: 151 equipos por programa y 1 a mano (el Torreense, 13.º de la Segunda Liga: la plaza de ascenso que no puede ocupar un filial pasa al siguiente, y la distancia se mide a ese). Ejemplos: «Huddersfield es 2.º, en puestos de ascenso directo, con 1 punto de margen sobre los puestos de playoff de ascenso» (con las plazas encendidas; hoy, «es 2.º, en zona de ascenso»); «Lillestrom es 4.º, en plazas internacionales, y ya no puede salir de ellas»; «Mushuc Runa SC es 12.º en la tabla y ya no se juega nada en ella» (mitad baja de Ecuador, con los puestos de la liga).
- **85 tablas con las palabras reales del proveedor (6-dic) y puntos simulados.** Todos los equipos tienen frase salvo los seis de la mitad baja de Finlandia: de sus dos zonas y de su primero no se dice nada, y del resto solo el margen («X tiene 6 puntos de margen sobre la zona de descenso»), sin puesto.
- **Las frases del código pasan los controles de un modelo.** Cada frase, juzgada como si la hubiera escrito un modelo citando los mismos hechos (plaza, dirección de la distancia, líder, números, los dos idiomas): 532 frases de equipos reales y 1.000 combinaciones sintéticas con y sin puesto, ningún rechazo. También es prueba del CI.
- **Lo que se rechaza al modelo**, sobre las 4.631 frases de los laboratorios del 8 al 11-dic:
  - de las 114 que citaban un hecho de tabla, todas se rechazan por la cita; 108 también por sus palabras (las otras 6 hablaban de bajas);
  - de las 1.940 frases de crónicas enteras de los laboratorios de partidos pasados y goleadores, el control de palabras rechaza 10, y las 10 cuentan la tabla. Ninguna otra;
  - en los laboratorios de eliminatorias (1.681 frases), 5 que hablan de «la tabla»; «el pase en juego» de una eliminatoria no se toca.
- **24 crónicas enteras** (480 frases) juzgadas de nuevo con este lote: 54 frases rechazadas por la tabla, ninguna que no hable de ella.
- **Instrucciones.** Las de la crónica de lectores quedan unas 1.800 letras más cortas (11.763); las de la v4, idénticas.
- **Un cambio de tabla, de extremo a extremo** (prueba de integración con base de datos): se escribe una crónica, la tabla se mueve, la vuelta siguiente la conserva sin llamar al modelo, con la frase de tabla nueva, el resto palabra por palabra y coste cero; si además cambia una baja, no se conserva; si la tabla vuelve atrás, se muestra otra vez la primera.
- **El despliegue, de extremo a extremo** (prueba de integración): una crónica escrita como hoy —su modelo contó la tabla y la historia no tenía puestos— deja de mostrarse al aparecer los puestos; la vuelta siguiente la guarda como crónica de la historia nueva, sin su frase de tabla y con las del código, sin llamar al modelo. Una crónica que los controles habían retirado no se recupera.
- **Pruebas:** 16 unitarias y 6 de integración nuevas; las anteriores sobre frases de tabla del modelo se conservan con una versión cuyo modelo aún la cuenta. Batería unitaria completa e integración de crónicas, lectura y paquete: sin fallos nuevos (los dos de siempre, ajenos al lote: versiones de librerías de este entorno y una prueba inestable en paralelo).

## Comprobado en el servidor (13-dic, solo lectura y laboratorio)

1. **Cada frase junto a la tabla del proveedor** (partidos de los cinco días siguientes, con IA-356 ya en la rama): 326 partidos, 572 equipos, 560 con frase. La comprobación aritmética da 564 bien y 8 para leer: los 8 son de la Segunda Liga portuguesa, donde las plazas de ascenso que no pueden ocupar los filiales pasan al siguiente; leídos uno a uno, verdaderos. Ninguna frase del código la rechazan los controles de una tabla contada por un modelo. Leí a mano todas las correspondencias distintas entre palabras del proveedor y frase (262 como está producción, 267 con las plazas encendidas):
   - **con las plazas encendidas, cero clasificaciones falsas** («Feyenoord es 6.º, en puestos de playoff por una plaza internacional», «Sochaux es 16.º, en puestos de playoff de permanencia, igualado a puntos con los puestos de descenso directo»);
   - **como está producción** (las zonas de stakes-v5, las mismas que hoy recibe el modelo) las plazas de playoff se llaman «zona de ascenso», «zona de descenso» o «plazas internacionales»: es la lectura de hoy, no la empeora, y la corrigen las plazas exactas.
2. **La revisión encontró cinco ligas cuyas palabras se leían mal** (Chequia, Grecia, Bulgaria, Polonia y Hungría), también en las crónicas ya publicadas: «Hradec Králové es 11.º, dentro de la zona de descenso», «Kalamata es octavo, en las plazas internacionales». Lo corrige IA-356, un PR aparte que va antes que este.
3. **Mitades de liga por la estructura de las tablas:** 245 tablas; las que se numeran desde 1 las reconoce la regla de nombres salvo cinco de temporadas pasadas llamadas «Qualifying Round» (Grecia, Bulgaria, Bélgica dos veces y Ecuador), que se añaden.
4. **Laboratorio A/B** (30 partidos, presupuesto de laboratorio, US$0,14): el código desplegado, 30 de 30 crónicas aceptadas con 49 llamadas; la rama, 28 de 30 con 47, ninguna salida inválida. Leí entera cada crónica de la rama: ninguna frase del modelo cuenta la tabla ni un resultado por venir, y una sí era falsa («La final del Apertura de la Liga MX es el partido de vuelta de la serie, que se juega en el estadio de Cruz Azul»: se juega en el de Chivas). La rechaza ahora un control nuevo, **IA-357**, en este PR. (El laboratorio lee la tabla de los paquetes guardados, de antes de IA-356.) La segunda pasada con las plazas encendidas no se hizo: el modelo de la rama no recibe la tabla, así que su entrada es la misma en los dos modos, y las frases del código ya se leyeron en el punto 1.
5. **Cuánto pesa hoy la tabla** (código desplegado): en 7 días, 5 llamadas siguieron a un cambio solo de tabla (US$0,013) y el 12-dic se perdió por eso el 0,01 % de los minutos con crónica. Con este lote el puesto es parte de la historia y cada tabla nueva la cambia: sin IA-353 cada una pediría otra crónica; con IA-353 se rehace solo la frase del código, sin modelo.
6. **El despliegue ensayado:** se repite con IA-347 a IA-350 ya desplegados (la historia de producción debe diferir de la de la rama solo en los puestos). PENDIENTE.

## Qué verá el lector

- Una frase por equipo al final de la entradilla, con su puesto y lo que tiene cerca en la tabla. Los párrafos de cada equipo ya no hablan de la tabla.
- Deja de leer frases de tabla inventadas o al revés.
- En un partido cuya tabla no se sabe leer, o antes de la primera jornada, no lee nada de la tabla.

## Contrato para UX/UI (sin cambio de forma ni visual)

- La entradilla (`summary`) puede traer hasta cinco frases: dos del modelo, dos de tabla y una de la eliminatoria. Llegan como cualquier otra frase, con sus `refs` (la de un equipo sin zona cita `P:stakes.<lado>.rank`).
- Los hechos de la ficha son los de antes: ni códigos ni parámetros nuevos.
- En la mitad baja de una liga partida numerada desde 1, `stakes_zone` llega con `rank: null` (la web ya lo muestra sin puesto) y no llegan los hechos `table_after`.
- Tras un cambio de tabla, `narrative` pasa a `null` y vuelve en la siguiente vuelta del trabajo (diez minutos como mucho, antes hasta dos horas) con la frase de tabla nueva; `written_at` es entonces el momento en que se rehízo.
- Un equipo sin partidos ni puntos en su tabla no trae hechos `stakes_*`. Tampoco trae `stakes_pressure` un equipo ya clasificado a la siguiente fase del torneo cuyo puesto aún puede cambiar (antes llegaba `settled`: «ya no se juega nada en la tabla»).
- Detalle y palabras de cada plaza: `claude/CONTRATOS_INTELLIGENCE_PARA_UX_20261211.md`.

## Lo que no hace

- **No activa plazas.** `FBI_CONTEXT_PLACES` sigue en sombra. Este lote es lo que permite volver a medir la puerta: con la frase escrita por el código, la revisión es una tabla de correspondencias que se lee una vez, no una muestra de frases libres.
- **No da puntos ni partidos jugados** («9.º con 21 puntos en 15 partidos»): el paquete los tiene y la historia no los entrega como hecho. Es la pieza siguiente.
- **No dice «en su grupo».** En una fase de grupos la frase dice «en la tabla», que es la de su grupo. No es falso, pero se puede decir mejor.
- **En la mitad baja numerada de nuevo, no dice la zona de un equipo sin su puesto** («está en zona de descenso»): de ese equipo no escribe nada. Cuando haya una liga así en juego, es una frase más que añadir.
- **No toca el resumen interno de Intelligence** (el expediente de la consola y lo que leen sus agentes en sombra), que en esas mismas mitades sigue poniendo el puesto de la mitad entre paréntesis. No llega al lector. Queda anotado para el siguiente lote, con la consulta del punto 5 a la vista.
- **No dice que un equipo está en puestos de liguilla o de cuadrangulares, ni a cuántos puntos está de ellos.** La lectura no entrega esa zona como hecho (solo la presión «pelea por un puesto en la siguiente fase»). En la Primera A de Colombia es lo principal de la tabla durante la fase regular: es la pieza siguiente de este frente, con UX, porque añade un valor de zona que la web hoy no conoce.
- **No cambia la v4.** Adoptará la frase del código antes de su próxima muestra.
- **No cambia cuántas frases puede tener cada párrafo.** Se vigila en el laboratorio que el modelo no rellene el hueco que deja la tabla.

## Riesgo y vuelta atrás

- **La huella de la historia cambia en todos los partidos con tabla** (el puesto es un hecho nuevo). Las crónicas a la vista se conservan sin modelo en la primera vuelta del trabajo (IA-353); las que los controles de hoy no puedan mantener se escriben de nuevo, con el sobre de lectores y su tope diario. Cuántas son unas y otras se mide antes de fusionar (punto 2). El momento de fusionar se elige fuera de las horas de más partidos.
- **IA-352 no debe salir sin IA-353:** con el puesto en la historia y sin conservar la crónica, cada cambio de puesto la escondería.
- La tabla de crónicas gana una fila sin coste por cada cambio de tabla de un partido con crónica. Es una tabla de solo añadir; las filas son pequeñas.
- Las crónicas cuya historia no cambia se repasan sin modelo (IA-340): pierden sus frases de tabla y ganan las del código.
- Sin interruptores nuevos ni migración. La vuelta atrás es revertir el PR.
