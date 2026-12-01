# IA-244 · Las cifras de un equipo según lo fuerte que era el rival (RP-6.3, el corte que faltaba)

Qué es: el corte que le faltaba a la ficha RP-6.3. La ficha pide las cifras de cada equipo en casa y fuera, por mitades y «por tercio de
fuerza del rival». Los tres primeros existen desde IA-183 (26-nov). El de la fuerza del rival quedó anotado como «no está en los
documentos». Esta pieza lo hace: parte los partidos de un equipo en tres grupos, según el rival estuviera entonces entre los fuertes, los
medios o los flojos de su liga, y da las cifras de cada grupo con su muestra.

Qué no es: no es un pronóstico, no decide nada y nada lo lee para decidir. Es privado: no tiene ruta, página ni contrato. No cambia los
documentos de estadísticas ni la pasada nocturna que los escribe.

**Estado a 30-nov-2026: escrito y probado en local; sin desplegar; no hay ninguna cifra de producción.** No tiene interruptor porque no
cambia nada: solo lee.

## Lo que encontré al leer el código antes de construir nada

- Desde el 27-nov este corte figuraba como una entrega pendiente de la sesión de estadísticas (añadirlo a los documentos). **No hacía falta
  tocar los documentos.** Cada documento de equipo ya trae la lista de sus partidos (la «serie»): el rival, la fecha, los goles y los goles
  esperados. Lo único que no trae es lo fuerte que era el rival ese día.
- Eso ya está guardado en otro sitio: el Elo, la misma medida de fuerza que leen los modelos y que usa la nota de «calendario reciente
  desigual» de RP-6.4. De cada equipo se guarda su Elo después de cada partido, así que se puede saber con qué Elo llegaba a cualquier fecha.
- Por eso el corte se calcula al leer, con dos lecturas que ya existían, y no necesita migración, contrato ni cambios en la pasada nocturna.

## Cómo se decide el tercio de un rival

Para cada partido de la serie del documento:

1. **La fuerza del rival es la que tenía al llegar a ese partido:** su Elo tras su último partido anterior. Nunca una posterior: el partido
   que le hizo subir o bajar se jugó contra la fuerza de antes. **Un partido nunca cuenta para sí mismo:** se le nombra por su
   identificador, así que su resultado no entra en la fuerza de su propio rival ni en la de ningún equipo de la liga aunque el Elo lo tenga
   guardado con otra hora (un partido cambiado de hora entre el cálculo del Elo y la pasada de estadísticas).
2. **Se compara con su liga en esa misma fecha:** los equipos de la competición-temporada que ya tenían fuerza medida, ordenados de más a
   menos. El rival está en el tercio fuerte, el medio o el flojo según su puesto. Con 20 equipos: los 7 primeros, los 7 siguientes y los 6
   últimos. Dos equipos con la misma fuerza comparten el mejor puesto.
3. **Un equipo solo cuenta con fuerza medida cuando tiene 10 partidos medidos o más antes de esa fecha.** Con menos, su Elo es todavía casi
   el valor de salida. Es el mismo mínimo que usan los modelos.
4. **Los tercios necesitan 8 equipos con fuerza medida.** Es el mismo mínimo que usan las estadísticas para dar un percentil de liga.

Lo que no se puede colocar **no se adivina: se deja fuera de los tercios y se cuenta con su motivo**:

| Motivo | Qué significa |
| --- | --- |
| el rival no tiene fuerza medida | el Elo nunca ha visto a ese equipo antes de ese partido |
| el rival tenía menos de 10 partidos medidos | por ejemplo, un recién ascendido de una liga que no seguimos, en sus primeras jornadas |
| la liga tenía menos de 8 equipos con fuerza medida | no hay tercios que cortar |
| no hay una corrida de fuerza calculada hasta ese momento | ver «Fugas» más abajo |

## Qué dice cada tercio

De los partidos del equipo contra rivales de ese tercio, por partido: goles a favor, goles en contra y puntos; cuántos ganó, empató y
perdió; y los goles esperados a favor y en contra **solo si los informa el 80 % o más de esos partidos** (la misma regla que aplican los
documentos a cualquier cifra), diciendo en cuántos partidos se midieron.

- La muestra de cada tercio es el número de partidos contra él. **Con menos de 3 queda «muestra insuficiente» y conserva sus cifras**, para
  que se vea lo poco que hay. Es el mismo mínimo de los demás cortes.
- **Un tercio sin ningún partido no tiene cifras.** Nunca un cero.
- Las cifras se redondean igual que en los documentos (tres decimales, el cinco hacia arriba).
- Cada corte cita el documento del que salen los partidos y la corrida de Elo de la que sale la fuerza.

Los partidos son **los mismos de la muestra del documento**: con el ámbito «temporada», todos; con «últimos 5», esos cinco. No se vuelve a
calcular nada del equipo.

## Fugas: qué se sabía en cada momento

- El documento se lee con la regla de siempre: uno escrito después del momento pedido no se lee, y entonces no hay nada que partir. En ese
  caso ni siquiera se consulta el Elo.
- El Elo se lee de **la corrida completa más reciente calculada hasta el momento pedido**. Una corrida posterior no se lee nunca.
- El Elo se recalcula entero en cada refresco y solo se conservan las corridas más recientes. Si se pregunta por un momento pasado cuya
  corrida ya no existe, el corte dice «no hay una corrida de fuerza calculada hasta ese momento». No usa una corrida más nueva.
- Quien corta varios equipos de una liga puede cargar la fuerza una vez y compartirla. Si la que entrega sabe más que el momento pedido, el
  lector la rechaza.

## Cómo se lee

```
python -m scripts.ia_stats_cuts [--days 7] [--at 2026-12-01T12:00:00+00:00] [--scope season] [--min-sample 3] [--json]
python -m scripts.ia_stats_cuts --team 1137 --season 412      # un equipo, para comprobarlo a mano
```

Abre la base en modo de solo lectura. La primera forma mira los equipos que juegan en los próximos días y dice:

- cuántos de los **seis cortes** puede usar cada equipo (en casa, fuera, por mitades y contra cada tercio), la media por equipo y por
  partido, y cuántos equipos tienen cada corte disponible, con muestra insuficiente, sin datos o sin documento;
- **cómo se repartieron los partidos de las series:** cuántos se colocaron en un tercio, en cuál, y cuántos quedaron fuera por cada motivo.

La segunda forma enseña los cortes de un equipo con sus cifras. `--team` y `--season` son los identificadores internos del equipo y de la
competición-temporada.

## Límites que conviene saber

1. **El Elo mide resultados.** No sabe qué jugadores salieron ese día ni si el rival rotó.
2. **Los tercios son los de la competición-temporada.** En una copa con equipos de varias categorías describen ese cuadro, no una liga.
3. **Un equipo sin historia medida tarda en entrar.** Los partidos contra él en sus primeras jornadas quedan fuera y se cuentan. El informe
   dirá cuántos son en producción.
4. **Las muestras son pequeñas por naturaleza.** Una liga de 20 equipos da unos 12 partidos por tercio en toda la temporada. Con «últimos 5»
   casi ningún tercio llega a tres.
5. **Describe el pasado.** Dice contra quién se hicieron las cifras de un equipo. No dice qué pasará contra el próximo rival.
6. La tabla guarda un solo documento por equipo, el de la última pasada nocturna. Para un momento anterior a esa pasada el corte dice «sin
   documento»: no reconstruye lo que se sabía entonces.
7. No hay cifras de producción.

## Para la sesión de estadísticas (Plan PM / EA)

El corte por nivel del rival que figuraba como entrega vuestra en los documentos **ya no hace falta**: lo calcula Intelligence al leer,
con la serie que el documento ya trae. No se ha tocado `fbi/stats/team.py`, `job.py`, `doc.py` ni el contrato de los documentos. Si en
algún momento preferís llevarlo al documento, avisad antes para no hacerlo dos veces.

## Lo que sigue en RP-6.3

Subirlo, desplegarlo y leer el informe en producción (peldaño 3 de la ficha): cuántos cortes hay disponibles por partido y qué parte de los
partidos de las series se puede colocar en un tercio. Con esa lectura se decide si la pieza queda cerrada.

## Pruebas

- `tests/unit/test_rival_strength.py` (23): los mínimos son los de los modelos y los de las estadísticas; la fuerza con la que un equipo llega
  a un momento solo cuenta lo que empezó antes; un partido nunca cuenta para sí mismo aunque el Elo lo guarde con otra hora, ni mueve la
  liga en la que se ordena a su rival; los tercios de ligas de 8 a 24 equipos; quién se coloca y quién no, con su motivo; los empates de
  fuerza; un rival de fuera de la temporada; solo lee, de dos tablas, y no importa nada que calcule, decida o pronostique.
- `tests/unit/test_stats_rival_cuts.py` (31): la serie partida, con la muestra y las cifras de cada tercio; el mínimo pedido; un tercio sin
  partidos; los partidos sin colocar, contados por motivo; sin corrida; la fuerza en la fecha de cada partido; los goles esperados con la
  cobertura de los documentos; el redondeo; once formas de un punto ilegible; un documento sin serie o que no está en vigor; la fuerza de
  otra temporada; solo se parte la serie del total, nunca la de una sede; un equipo como datos planos.
- `tests/unit/test_ia_stats_cuts_script.py` (19): la orden rechaza lo que no puede leer antes de conectar, conecta en solo lectura, lo que se
  le pide llega a la lectura, y cada estado y cada motivo tiene sus palabras; nada de lo que dice se lee como un consejo.
- `tests/integration/test_stats_rival_strength_db.py` (10), con base de datos real y una temporada de noventa partidos escrita por la pasada
  nocturna real, con resultados distintos partido a partido: el corte de cada equipo, en tres ámbitos, es igual a un recálculo
  independiente hecho en SQL desde las tablas, con fuerzas que se cruzan durante la temporada, un rival que pasa a tener fuerza medida a
  mitad y otro que el Elo no vio nunca; una corrida calculada después del momento pedido no se lee; un partido cambiado de hora no presta
  su resultado a su rival ni mueve la liga; un partido que empieza a la misma hora no cuenta; antes de escribirse los documentos no se
  corta nada ni se consulta el Elo; la fuerza compartida y la que sabe de más; el informe de los próximos partidos suma, dentro de una
  transacción de solo lectura; la orden de punta a punta, con su conexión de solo lectura.
- Dos pruebas que ya existían se pusieron al día: la de IA-183 (sin corrida de Elo el corte lo dice y no coloca nada) y la de fuga temporal
  de IA-189, que ahora comprueba también este corte.
- 126 mutaciones del código, una a una. En la primera vuelta las pruebas detectaban 117 de 118 (sobrevivía una del informe). Después añadí
  la regla «un partido nunca cuenta para sí mismo», que salió al repasar las fugas, con sus pruebas y ocho mutaciones más: 126 de 126.
  Repetí 44 de ellas, las de las reglas de lectura y de fuga, dejando solo las pruebas con base de datos: sobrevivían dos (las filas de la
  liga sin nombrar el partido, y un partido que empieza a la misma hora). Tienen ahora su prueba con base de datos. Detectan las 126, y las
  44 también con la base de datos sola.
