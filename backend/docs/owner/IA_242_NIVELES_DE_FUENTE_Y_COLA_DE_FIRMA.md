# IA-242 · De qué nivel son las fuentes de los hechos web, y qué fuentes esperan tu firma (RP-5.7, primer tramo)

Qué es: un informe de solo lectura con tres cosas que el plan pide para RP-5.7 y que no existían juntas: qué parte de los hechos web llega
con nivel de fuente «desconocido» (el objetivo del plan es el 30 % o menos; el plan lo anotó en el 67 %), por qué, y la cola de fuentes
candidatas a tu firma (decisión D4), ordenada por lo que aportan.

Qué no es: no asigna ningún nivel, no cambia el estado de ninguna fuente y no firma nada. Dar su nivel a las fuentes del directorio es el
segundo tramo de la pieza, con interruptor propio y tu lista firmada. Aquí se mide primero.

**Estado a 30-nov-2026: escrito y probado en local; sin desplegar; no hay ninguna cifra de producción.** No tiene interruptor porque no
cambia nada: solo lee.

## De dónde sale hoy el nivel de un hecho (lo que encontré al leer el código)

- El nivel de un hecho web sale de una lista de 402 dominios. Un dominio que no está en esa lista es «desconocido», y lo que solo dicen
  fuentes desconocidas no pasa de rumor.
- El directorio de fuentes (2.001 fuentes) conoce muchos más dominios y dice de cada una qué es: un club, una liga, una federación, un medio
  o un proveedor de datos. **Nadie lo lee para el nivel.** Ya existía la regla que traduce esa ficha a un nivel; lo que no existía era
  cruzarla con los hechos.
- Con las listas que trae el código (es un dato de los archivos del repositorio, no una cifra de producción): de los 1.281 dominios de
  fuentes pendientes de derechos, 1.076 no tienen nivel; y tampoco lo tiene ninguno de los 3 de las fuentes ya autorizadas. Es decir, casi
  todo lo que el directorio conoce llega hoy como desconocido.

## Las cuatro cosas que dice el informe

1. **El indicador.** De los hechos web recogidos en la ventana (catorce días, el recuento de cierre de la ficha), cuántos tienen nivel
   desconocido, y el reparto por nivel. Con cero hechos dice «sin dato», nunca «se cumple».
2. **Por qué son desconocidos.** Cada hecho desconocido, según dónde está su dominio: en el directorio (con el estado de la fuente y el
   nivel que le daría su ficha), en la lista de exclusión (con su clase) o en ningún registro. Y **cómo quedaría el indicador si las
   fuentes del directorio tuvieran el nivel de su ficha**, en dos lecturas que no se suman: todas las del directorio, y solo las verificadas
   (autorizadas o pendientes de derechos: se sabe quién es la fuente; qué se puede hacer con su texto es otra pregunta). Es una cuenta sobre
   lo guardado, no una medición de algo que haya corrido.
3. **La cola para tu firma.** Las fuentes del directorio que hoy se leen y que la política estricta dejaría de leer, ordenadas por los
   hechos confirmados que dieron en la ventana y después por hechos. Cada una dice qué paso necesita:
   - **«la puedes firmar ya»**: el directorio la dio por autorizada y falta tu firma;
   - **«antes hay que leer sus términos»**: está pendiente de derechos. El código solo deja firmar una fuente que el directorio dio por
     autorizada, así que esta necesita primero esa revisión.

   La política de fuentes está hoy en sombra: solo anota lo que bloquearía. Por eso esas fuentes se leen y lo que dieron está guardado: la
   cola cuenta hechos reales, no una estimación. Una fuente que reserva su texto de la IA no entra nunca en la cola: ninguna firma deja que
   un modelo la lea.
4. **Una comprobación.** Los hechos de la ventana cuya fuente ningún modelo puede leer (reserva su texto de la IA, o es solo de
   referencia). Lo esperado es cero.

Además lista los dominios desconocidos que no están en ningún registro, por número de hechos: son los que habría que mirar para el próximo
directorio.

## Cómo se lee

```
python -m scripts.ia_source_levels [--days 14] [--until 2026-12-14T00:00:00+00:00] [--top 30] [--json]
```

Abre la base en modo de solo lectura. Lee de qué dominio vino cada hecho y el estado que le dio el servidor, nunca su texto. `--top` es
cuántas fuentes de la cola y cuántos dominios escribe; los recuentos son siempre del total.

## Límites que conviene saber

1. El nivel que cuenta es el que quedó guardado en la fila cuando se escribió el hecho. Si la lista de niveles cambió después, los hechos
   anteriores conservan el de entonces.
2. Las dos lecturas «si el directorio…» dicen cuántos hechos dejarían de ser desconocidos. **No dicen qué estado tendrían**: con nivel,
   algunos pasarían de rumor a probable o a confirmado, y eso aquí no se calcula.
3. «Confirmados» depende del nivel de hoy: una fuente de nivel desconocido casi nunca tiene hechos confirmados, así que el primer criterio
   de la cola favorece a las que ya tienen nivel. Por eso el segundo criterio es el número de hechos, y cada fila dice cuántos de sus hechos
   llegaron con nivel desconocido.
4. Un mismo dominio aparece una sola vez en la cola aunque el directorio lo tenga en varias fichas: decide la más estricta, como en la
   política de fuentes.
5. Lo que escribe la investigación v2 en sombra no cuenta, con la misma pregunta que hace cualquier lector de la evidencia.
6. No hay cifras de producción.

## Lo que sigue en RP-5.7 (segundo tramo, sin empezar)

Con la primera lectura en producción: dar a los dominios del directorio el nivel de su ficha, con interruptor propio y solo para la lista
que tú firmes (D4). Cambia el estado de hechos reales (de rumor a probable o confirmado), así que no se hace sin esas cifras delante.

## Pruebas

- `tests/unit/test_source_levels.py` (23): las palabras del informe son las del registro, la política y el almacén, leídas de su código;
  dónde está un dominio; quién entra en la cola (y que la política estricta lo pararía hoy); el indicador y el porqué de cada desconocido;
  las dos lecturas; una fuente sin ficha legible; el orden de la cola y sus empates; el objetivo del 30 %; el informe, sus recortes y «sin
  dato»; la orden rechaza lo que no puede leer antes de conectar; solo lee, no asigna nada y solo su orden lo importa.
- `tests/integration/test_source_levels.py` (7), con base de datos real, el directorio y la lista de exclusión reales y los niveles reales:
  los doce dominios de la prueba son lo que los registros dicen que son; la ventana completa; el registro cargado en tablas da lo mismo que
  el del código, y una firma saca a su fuente de la cola sin cambiar ningún nivel; lo de v2 solo mientras es visible; los bordes de la
  ventana; una transacción de solo lectura que no cambia ni una fila de cinco tablas, con los días y el recorte que se le piden; la orden
  de punta a punta, con su conexión de solo lectura.
- 68 mutaciones del código, una a una. En la primera vuelta las pruebas detectaban 62 de 64: sobrevivían dos de la orden (que `--days` y
  `--top` llegaran de verdad a la lectura). Ahora la orden los pasa por una función que los exige y el informe los repite, con su prueba;
  añadí otras cuatro mutaciones. Detectan las 68.
