# IA-239 · Reportes de ausencia desmentidos por la alineación (RP-5.6, primer tramo)

Qué es: un informe de solo lectura con el indicador que el plan pide para RP-5.6 y que no existía: cuántos reportes que decían «este jugador
está fuera» fueron desmentidos por la alineación confirmada (salió de titular) y **no fueron sustituidos**. El objetivo del plan es cero en
catorce días.

Qué no es: no vuelve a decidir ningún estado, no cambia ningún texto y no añade el disparo «al llegar la alineación» que pide la ficha. Mide
primero: dice cuánto falla hoy y por dónde, para que el arreglo vaya a la causa.

**Estado a 30-nov-2026: escrito y probado en local; sin desplegar; no hay ninguna cifra de producción.** No tiene interruptor porque no cambia
nada: solo lee.

## Las tres cifras

1. **Lo que juzgó la revisión posterior del partido.** Después de cada partido, la revisión ya compara cada reporte de ausencia que nombra al
   jugador por su identificador con quién salió de titular, y guarda el estado que tenía el reporte en ese momento. Un reporte desmentido está
   **sustituido** si ese estado es «desactualizado» (`OUTDATED`: la regla «un titular confirmado no está ausente, diga lo que diga un reporte
   anterior»), y **sin sustituir** si seguía en pie: quien lo leyó antes del partido lo leyó tal cual. El indicador es la cuenta de los
   segundos. Las dudas sobre un jugador que luego fue titular se dicen aparte: no son reportes falsos.
2. **Si alguna pasada vio la alineación.** Los estados solo se vuelven a decidir cuando una pasada recoge los datos del proveedor, y esa misma
   pasada deja la alineación guardada como evidencia. Un partido con alineación confirmada y sin esa fila antes del saque es un partido cuyos
   reportes nadie volvió a decidir con la alineación delante. Se da sobre los partidos por los que la IA pasó; los demás se cuentan aparte.
3. **Los reportes que nadie puede contrastar.** Los reportes de ausencia que no llevan identificador de jugador: lo que la investigación v1
   lee en la web nombra al jugador solo por su nombre. Ni la regla de los estados ni la revisión posterior los juzgan. Aquí **se cuentan**; no
   se empareja ningún nombre, así que ninguno se da por desmentido ni por confirmado.

## Lo que ya sé del código y lo que no sé

- **Sabido, leyendo el código:** la regla que desactualiza un reporte desmentido existe y funciona con el identificador del jugador. Solo
  corre dentro de una pasada. Si la alineación llega después de la última pasada del partido, nada vuelve a decidir sus reportes.
- **Sabido también:** los reportes web de v1 no llevan identificador, así que para ellos la regla no puede actuar aunque la pasada corra.
- **No sabido (es lo que mide el informe):** cuántos reportes desmentidos quedan sin sustituir en producción, en qué parte de los partidos
  ninguna pasada vio la alineación, y cuántos reportes hay sin identificador. El hallazgo H15 del plan (7 contradicciones registradas en 14
  días frente a 100 selecciones con reporte falso en un día) apunta a que el hueco es grande, pero es una cifra de otra medida y de otra fecha.

## Cómo se lee

```
python -m scripts.ia_denied_reports [--days 14] [--until 2026-12-14T00:00:00+00:00] [--json]
```

Por defecto, los partidos que empezaron en los catorce días que terminan ahora. Abre la base en modo de solo lectura. Dice primero el
indicador, después los desmentidos por origen, los partidos con algún desmentido sin sustituir (por su número, para abrirlos), la parte de
partidos en que una pasada vio la alineación y los reportes sin identificador.

Con ningún partido revisado en la ventana dice «sin dato», nunca «se cumple».

## Límites que conviene saber

1. La primera cifra lee el estado que la revisión guardó **después** del partido. Un reporte sustituido cuenta como sustituido aunque lo
   fuera tarde; el informe no dice todavía cuánto antes del saque ocurrió.
2. Solo se juzgan los reportes con identificador de jugador. Los que no lo llevan están en la tercera cifra, sin juzgar.
3. «Desmentido» es el caso de la ficha: decía «fuera» y fue titular. Un reporte que decía «será titular» de alguien que no lo fue no está
   contado.
4. Lo que la investigación v2 escribe en sombra no entra en la segunda ni en la tercera cifra, con la misma pregunta que hace cualquier lector
   de la evidencia; la primera lee lo que la revisión ya filtró igual.
5. Un partido sin revisión posterior (no terminado, o sin nada que estudiar) no entra en la primera cifra.
6. No hay cifras de producción.

## Lo que sigue en RP-5.6 (segundo tramo, sin empezar)

Con la primera lectura en producción: el disparo que vuelve a decidir los reportes de un partido cuando llega su alineación (hoy solo ocurre
si coincide con una pasada), con interruptor propio; y, aparte, dar identificador a los reportes web por nombre, que es un trabajo de
identidad de jugadores y no de esta pieza. El aviso al texto ya tiene su sitio (la actualización por plantilla tras la alineación), que hoy
corre en sombra.

## Pruebas

- `tests/unit/test_denied_reports.py` (9): las palabras del informe son las de la revisión posterior y las de la regla de los estados,
  leídas de su código; una revisión se lee entrada por entrada y lo que no se puede leer se cuenta aparte; sustituido solo si está
  desactualizado; la parte de partidos vistos y «sin dato» cuando no hay ninguno; el indicador; el informe; solo lee, no empareja nombres y
  nada que decida lo importa.
- `tests/integration/test_denied_reports.py` (8), con base de datos real y **la revisión posterior real** escribiendo lo que el informe lee:
  un desmentido sin sustituir (la alineación llegó después de la única pasada) y otro sustituido; una duda resuelta y un reporte acertado; la
  revisión más reciente de cada partido; qué cuenta como «una pasada vio la alineación»; los reportes sin identificador y lo de v2 (oculto
  por defecto y con `on` sin su gate, visible con su gate); los bordes de la ventana en las tres lecturas; el informe no cambia ni una fila.
- 34 mutaciones del código, una a una. Las pruebas detectaban 30 de las 31 primeras; la que sobrevivía (el borde inferior de la ventana en
  la lectura de alineaciones) tiene ahora su prueba, y añadí otras tres de bordes. Detectan las 34.
- La batería completa encontró una guarda en rojo que las pruebas de la pieza no veían: todo archivo que nombra las tablas de la revisión
  posterior tiene que estar declarado, con su motivo, en la prueba que aísla esa revisión de lo que se decide antes de un partido. El
  informe está ahora declarado ahí como lector de solo lectura, y esa misma prueba comprueba que no escribe nada.
