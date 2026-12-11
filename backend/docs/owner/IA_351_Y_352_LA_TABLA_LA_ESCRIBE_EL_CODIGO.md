# IA-351 e IA-352 · El lugar de cada equipo en la tabla lo escribe el código, y con su puesto (11-dic-2026)

Cuarto lote del frente de crónicas del plan maestro integrado. Cambia el método con el que se intentaba cumplir la puerta de `FBI_CONTEXT_PLACES`: en vez de un control más sobre lo que el modelo escribe de la tabla, **el modelo deja de escribirla**.

**Estado: escrito y probado en local. Sin subir, sin CI, sin fusionar, sin desplegar.** Las mediciones sobre producción (sección «Pendiente antes de fusionar») no están hechas: el servidor no era alcanzable cuando se escribió.

## Qué encontré

**El noveno laboratorio de plazas** (11-dic, 30 partidos con `FBI_CONTEXT_PLACES=on` solo en el proceso del laboratorio, todas las frases de tabla leídas a mano) dejó **7 crónicas aceptadas de 30 con una afirmación de tabla falsa o sin dato**:

- «Nancy está a cuatro puntos de la zona de playoff», de un 2.º que está cuatro puntos **por encima**;
- «Duisburg está a dos puntos de la plaza de playoff» (dos por encima);
- «el descenso es su principal objetivo» y, en inglés, «play for relegation»;
- «ambos equipos juegan para alejarse de la zona de descenso», de un Arsenal femenino sin ningún dato así;
- «con un punto de ventaja sobre el segundo», sin esa ventaja entre los datos.

Era el noveno laboratorio en cuatro días. Once lotes de controles (IA-300 a IA-334) habían quitado una redacción cada vez, y el siguiente laboratorio traía otra. Los datos eran correctos en todos los casos; lo que fallaba era la frase.

**Y la mayoría de los equipos no tenía puesto.** Solo el dato de la zona decía el puesto, así que de un equipo fuera de toda zona —casi toda la tabla— la crónica no podía decir «es 8.º»: lo impedían los propios controles, con razón, porque ningún dato lo daba.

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

Con las plazas exactas hay una más: de un equipo que ya ocupa una plaza internacional no se cuenta la distancia a «las plazas internacionales» sin nombre. El proveedor describe así, sin decir la competición, algunas plazas («Qualifying» y «Play-offs», el 4.º y el 6.º de la Ligue 1), y la frase habría dicho «es 2.º, en puestos de Champions League, con 4 puntos de margen sobre las plazas internacionales», como si la suya no lo fuera. Lo encontré leyendo, con las palabras reales del proveedor de 85 tablas (auditoría del 6-dic) y puntos simulados, las 155 correspondencias distintas entre lo que dice el proveedor y lo que dice la frase.

### IA-352 · El puesto de cada equipo

- **Cada hecho de la tabla de un equipo lleva su puesto** (`rank`), no solo el de la zona. La frase empieza por él: «X es 8.º en la tabla, a 3 puntos de las plazas internacionales.»; «X es 12.º en la tabla.» (ejemplos de forma: los puestos reales se verán en la pasada del servidor).
- **El margen sobre el descenso de un equipo sin zona se cuenta hasta 6 puntos** (dos victorias, la misma regla con la que la ficha dice qué presiona a un equipo), no hasta 9. «Arsenal W tiene 9 puntos de margen sobre los puestos de playoff de permanencia» era cierto y no era noticia: es uno de los primeros de una tabla cuyos primeros puestos el proveedor no describe. Ahora se lee su puesto.
- **De un equipo sin partidos ni puntos en su tabla no se dice nada de ella.** Antes del primer partido, el orden de una tabla no sale de ningún resultado. (Una fase que empieza con los puntos de la anterior sí tiene tabla desde el primer día.)
- **En los puestos que dan paso a la siguiente fase del propio torneo** (liguilla, cuadrangulares, playoffs), un equipo que ya no puede salir de ellos **no se da por «sin nada en juego» mientras su puesto pueda cambiar**: ahí el puesto decide el cruce, quién cierra en casa, el desempate por la tabla (Liga MX) o ser cabeza de grupo (Colombia). Tampoco se dice que «pelea por un puesto» que ya tiene. De ese equipo no se cuenta nada hasta que su puesto sea definitivo.
- A la v4 no se le envía el parámetro nuevo: su modelo recibe lo mismo que antes.

## Comprobado en local (sin servidor)

- **Las formas reales, leídas a mano.** 128 combinaciones distintas de hechos de tabla que producción tuvo del 4 al 11-dic (54 con zonas, 74 con plazas exactas), cada una con la frase que el código escribe, leída contra sus hechos: 118 tienen frase y 10 no. Quedan como prueba del CI. *Límite:* las frases se leyeron contra sus hechos, no contra la tabla del proveedor; eso es lo que falta medir en el servidor.
- **Las frases del código pasan los controles de un modelo.** Cada frase, juzgada como si la hubiera escrito un modelo citando los mismos hechos (plaza, dirección de la distancia, líder, números, los dos idiomas): 532 frases de equipos reales y 1.000 combinaciones sintéticas con y sin puesto, ningún rechazo. También es prueba del CI.
- **Lo que se rechaza al modelo**, sobre las 4.631 frases de los laboratorios del 8 al 11-dic:
  - de las 114 que citaban un hecho de tabla, todas se rechazan por la cita; 108 también por sus palabras (las otras 6 hablaban de bajas);
  - de las 1.940 frases de crónicas enteras de los laboratorios de partidos pasados y goleadores, el control de palabras rechaza 10, y las 10 cuentan la tabla. Ninguna otra;
  - en los laboratorios de eliminatorias (1.681 frases), 5 que hablan de «la tabla»; «el pase en juego» de una eliminatoria no se toca.
- **24 crónicas enteras** (480 frases) juzgadas de nuevo con este lote: 54 frases rechazadas por la tabla, ninguna que no hable de ella.
- **Instrucciones.** Las de la crónica de lectores quedan unas 1.800 letras más cortas (11.763); las de la v4, idénticas.
- **Pruebas:** 14 unitarias nuevas y 1 de integración nueva; las anteriores sobre frases de tabla del modelo se conservan con una versión cuyo modelo aún la cuenta. Batería unitaria completa e integración de crónicas, lectura y paquete: sin fallos nuevos.

## Pendiente antes de fusionar (necesita el servidor)

1. **Cada frase junto a la tabla del proveedor.** Para todos los equipos de los partidos de los cinco días siguientes: la tabla como la entrega el proveedor, los hechos, la frase, y una comprobación aritmética automática (puesto, puntos, partidos jugados). Dos pasadas: como está producción (zonas) y con las plazas encendidas solo en ese proceso. Se lee a mano cada correspondencia distinta entre palabras del proveedor y palabras de la frase. **Puerta: cero clasificaciones falsas.**
2. **Siete días de crónicas mostradas, juzgadas de nuevo** sin llamar a ningún modelo: qué frases nuevas se rechazan (leídas a mano las que no citan la tabla) y qué pasa con cada crónica a la vista (se queda, pierde frases o se retira para escribirse de nuevo).
3. **Laboratorio A/B** de 30 partidos, dos veces (presupuesto de laboratorio, nunca el de lectores): crónicas aceptadas y llamadas frente al código desplegado.
4. **Cinco dudas anotadas**, que se resuelven con la pasada 1:
   - «pelea por un puesto en la siguiente fase del torneo» sale de descripciones como «Play Offs: Quarter-finals» (Liga MX, MLS, A-League, India). En Polonia y Hungría aparece la misma lectura y hay que ver con qué palabras del proveedor: si son plazas continentales abreviadas, se corrige la clasificación, no la frase;
   - los equipos de una zona «title» que no son primeros;
   - un equipo sin zona por debajo de una zona de descenso (K League 1);
   - filiales y la 1. Division danesa, ya corregidos en lotes anteriores, vistos en paquetes de hoy;
   - los equipos cuya propia fila el proveedor describe con palabras que el código no sabe leer (el «Play Out» de la Serie B, abreviaturas): hoy se cuenta su puesto y sus distancias a las zonas que sí se leen. Si alguna de esas filas es en realidad una plaza, la distancia engaña: se mira caso a caso y, si hace falta, de esos equipos no se cuenta ninguna distancia.

## Qué verá el lector

- Una frase por equipo al final de la entradilla, con su puesto y lo que tiene cerca en la tabla. Los párrafos de cada equipo ya no hablan de la tabla.
- Deja de leer frases de tabla inventadas o al revés.
- En un partido cuya tabla no se sabe leer, o antes de la primera jornada, no lee nada de la tabla.

## Contrato para UX/UI (aditivo, sin cambio visual)

- La entradilla (`summary`) puede traer hasta cinco frases: dos del modelo, dos de tabla y una de la eliminatoria. Llegan como cualquier otra frase, con sus `refs`.
- `stakes_gap_up`, `stakes_gap_down` y `stakes_pressure` llevan un parámetro nuevo, `rank` (el puesto del equipo). La web no lo usa hoy; puede usarlo para mostrar el puesto de todos los equipos.
- Un equipo sin partidos ni puntos en su tabla no trae hechos `stakes_*`. Tampoco trae `stakes_pressure` un equipo ya clasificado a la siguiente fase del torneo cuyo puesto aún puede cambiar (antes llegaba `settled`: «ya no se juega nada en la tabla»).
- Detalle y palabras de cada plaza: `claude/CONTRATOS_INTELLIGENCE_PARA_UX_20261211.md`.

## Lo que no hace

- **No activa plazas.** `FBI_CONTEXT_PLACES` sigue en sombra. Este lote es lo que permite volver a medir la puerta: con la frase escrita por el código, la revisión es una tabla de correspondencias que se lee una vez, no una muestra de frases libres.
- **No da puntos ni partidos jugados** («9.º con 21 puntos en 15 partidos»): el paquete los tiene y la lectura no los entrega como hecho. Es la pieza siguiente, con UX.
- **No da el puesto de un equipo cuya tabla no tiene ninguna zona descrita**: no tiene hechos de tabla que lo lleven. Necesita un hecho nuevo, coordinado con UX.
- **No dice que un equipo está en puestos de liguilla o de cuadrangulares, ni a cuántos puntos está de ellos.** La lectura no entrega esa zona como hecho (solo la presión «pelea por un puesto en la siguiente fase»). En la Primera A de Colombia es lo principal de la tabla durante la fase regular: es la pieza siguiente de este frente, con UX, porque añade un valor de zona que la web hoy no conoce.
- **No cambia la v4.** Adoptará la frase del código antes de su próxima muestra.
- **No cambia cuántas frases puede tener cada párrafo.** Se vigila en el laboratorio que el modelo no rellene el hueco que deja la tabla.

## Riesgo y vuelta atrás

- **La huella de la historia cambia en los partidos de liga** (el puesto en los hechos). Sus crónicas se escriben de nuevo una vez, con el sobre de lectores y su tope diario. Va junto a IA-347 a IA-350, que ya la cambiaban, para que sea una sola vez. El momento de fusionar se elige con el gasto del día a la vista, no en la víspera de una jornada grande.
- Las crónicas cuya historia no cambia se repasan sin modelo (IA-340): pierden sus frases de tabla y ganan las del código.
- Sin interruptores nuevos ni migración. La vuelta atrás es revertir el PR.
