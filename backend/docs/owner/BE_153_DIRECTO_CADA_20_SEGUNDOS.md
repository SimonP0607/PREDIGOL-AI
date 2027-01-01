# El directo, cada 20 segundos (BE-153, `FBI_LIVE_SCORE`)

Orden del dueño del 28-dic-2026, para aprovechar las peticiones que la fuente nos deja cada día. Apagado por defecto.

## Qué cambia

| | Apagado (como hasta ahora) | Encendido |
|---|---|---|
| Cada cuánto se mira lo que está en juego | 60 segundos | 20 segundos |
| Un gol, una tarjeta, un cambio o el final | hasta 60 segundos en guardarse | hasta 20 |
| Estadísticas, alineaciones y jugadores | una vez por minuto | igual, y además cuando algo se mueve |
| Peticiones al día | una por cada 20 partidos y minuto | esas, más 3 por minuto mientras haya algo en juego y una por cada 20 partidos en que algo se movió: de 3.000 a 5.000 más |

El mismo trabajo (`live_match`) despierta cada 20 segundos y empieza con **una sola petición**, `/fixtures?live=all`: el estado, el marcador y los
eventos de todo lo que se juega en el mundo. La compara con lo que tenemos y lee solo los partidos en que algo cambió. Una vez por minuto los lee
todos enteros, como siempre. La lista no se guarda ni se escribe nada con ella: lo que se guarda sale de la lectura de siempre
(`/fixtures?ids=`) y pasa por los mismos escritores.

## Una lectura de antes no quita un gol

La fuente responde desde varias copias que no van siempre a la vez. El 28-dic-2026, en una prueba de seis peticiones, un partido dijo 1-1 y, 25
segundos después, 0-0 otra vez, mientras la lista decía 1-1 las dos veces. En los 30 días anteriores el marcador guardado retrocedió 772 veces; en
218 de ellas (3.190 partidos) el gol estaba de vuelta antes de cinco minutos, dos de media: el lector veía desaparecer un gol y volver.

Con el interruptor encendido, una lectura con menos goles que los que la lista dice en ese mismo momento se descarta y se repite 20 segundos después.
Un gol anulado de verdad se cree cuando la lista lo dice en dos respuestas seguidas, y una lectura que contradice a la lista tres veces seguidas se
cree también: ninguna de las dos se queda sin resolver.

**Dos respuestas, y no la misma dos veces (BE-157).** Con 40 partidos en juego, cuatro de cada diez miradas reciben la misma respuesta de la vez anterior,
letra por letra. El 29-dic-2026 a las 20:30 UTC una atrasada llegó dos veces y quitó dos goles durante 20 segundos. Ahora la segunda no cuenta: hace falta
otra respuesta, o tres miradas (en un descanso puede no cambiar nada en minutos).

## Las filas de un partido, juntas (BE-159)

El 29-dic-2026, con 50 partidos de ligas grandes en juego, la lectura del minuto tardó 10 segundos de mediana y hasta 157, y la lista esperó por ella.
Repetida en la nube con las respuestas reales de las 20:21 a las 20:23, sola tarda menos de uno. Mandaba a la base 5.693 órdenes, una por fila, y esperaba
la respuesta de cada una: si otro trabajo del worker está ocupado, cada espera cuesta un turno.

Ahora las filas de un partido van juntas: 900 órdenes, y las mismas con 11 jugadores por equipo que con 23. Con otro trabajo ocupado todo el tiempo, esa
lectura baja de 72 segundos a 17. Lo que queda guardado es igual, fila por fila.

## Turnos cortos entre los trabajos (BE-160)

Con eso en producción, el 30-dic-2026 y con 30 partidos en juego, guardar cada tanda de 20 seguía tardando 3,7 segundos de mediana y 11 en el peor 5 %. La
fuente contesta en 0,3: el resto era esperar turno detrás del trabajo que calculaba en ese momento. En el worker, el que espera pide paso a las 5 milésimas,
y el directo lo pide cientos de veces. Ahora lo pide a la milésima. En la nube, con un trabajo ocupado todo el tiempo, guardar 50 partidos tarda ocho
veces menos, y con tres, seis veces menos. Cuatro trabajos distintos a la vez tardan en total lo mismo que antes.

## Lo que ya estaba decidido (BE-161)

Con los turnos cortos en producción se vio en qué se iba el resto. De los 2,6 segundos de una lectura con 14 partidos, uno era para decidir otra vez si el
campo es neutral: con un solo partido de copa o continental en la tanda, contaba los estadios de todos los partidos de liga jugados, 237.000. Esa
decisión se toma días antes y se revisa con el resultado final: de las que se escribieron en doce días, solo dos son de un partido en juego. Ahora el
directo decide únicamente la del partido que no la tenga.

## Nadie retiene el programa (BE-163)

El 31-dic-2026, con 8 partidos en juego, una lectura tardó 9 segundos. No era la base: el worker entero estuvo parado. Había dos causas que los turnos
cortos no arreglan, porque Python no puede interrumpirlas:

* **Leer muchas filas de golpe.** Los picks leen la historia entera, 322.000 partidos. Convertir esas filas paraba todo casi un segundo. Ahora van de 500
  en 500 y entre tanda y tanda corren los demás.
* **El repaso de la memoria.** Python busca de vez en cuando objetos que ya no usa nadie, y para hacerlo se detiene entero, de 0,2 a 0,5 segundos en el
  servidor. Saltaba tres veces en cada lectura grande. Ahora repasa con menos frecuencia.

Medido en el servidor con esa misma lectura: de nueve paradas de más de una décima, la peor de 0,86 segundos, a una de 0,17. La lectura baja de 10,5
segundos a 7,3. Vale para todos los trabajos del worker y también para la API, que prepara las páginas pesadas de la consola mientras alguien abre un
partido. Está en `fbi/core/turns.py`.

## Mientras se leen los partidos, el directo pasa antes (BE-164)

Guardar 123 partidos, los que coinciden el 2 de enero a las 15:00 UTC, son 2.700 órdenes a la base, y en cada una el directo espera su turno. Con un solo
trabajo calculando al lado le vuelve enseguida; con cinco, después de todos. El 31-dic-2026 a las 15:06 UTC, con cinco a la vez, leer seis partidos tardó
1,9 segundos. A ese paso, 123 no caben en los 20 segundos que hay entre dos miradas a la lista.

Ahora, mientras dura la lectura y solo entonces, los demás ceden a la décima de milésima. Medido en la nube con 123 partidos:

| Al lado del directo | Antes | Ahora |
|---|---|---|
| Un trabajo que calcula | 8,9 s | 2,6 s |
| Uno que lee la historia entera y otro que calcula | 15,7 s | 6,6 s |
| Uno que lee la historia entera y tres que calculan | 41 s | 11 s |

Los demás no salen perdiendo: ceden más a menudo, pero durante la cuarta parte del tiempo. En minuto y medio con dos lecturas de esas, los cuatro
trabajos del último caso hicieron lo mismo que antes, con un 3 % de diferencia. Dejar el turno así todo el día sí les costaría: un tercio de su ritmo.

## Lo que dice lo mismo no se vuelve a guardar (BE-165)

El 1-ene-2027, con 32 partidos en juego, guardar cada partido costaba 62 milésimas por minuto. Dos tercios eran las hojas y los nombres de sus cuarenta
jugadores, escritos encima de lo mismo: de un minuto al siguiente cambia una hoja de cada tres (minutos, nota, pases) y ningún nombre. A ese paso, los
120 partidos de un sábado no caben en los 20 segundos.

Ahora, mientras el partido se juega, solo se escriben las hojas que cambiaron. Un nombre que sigue igual se escribe una vez por hora. La lectura del
final las escribe todas, como siempre, así que quien pregunta qué partidos trajeron estadísticas nuevas (las medias, la corrección de lados) lo ve igual.

Lo único que se nota está en la consola: en un partido en juego, cada hoja dice la respuesta que la trajo, que puede no ser la del último minuto.

Comprobado en la nube con las respuestas reales de 50 partidos, guardadas con el código de antes y con el nuevo: tras cada una de nueve lecturas, las 26
tablas dicen lo mismo, y al acabar los partidos también es igual de qué respuesta viene cada fila. En cada minuto de juego la base escribe en disco la
tercera parte.

## Dónde se ve

* Las lecturas de «solo lo que se movió» son el trabajo `live_score` («Goles y tarjetas al momento»); las del minuto siguen siendo `live_match_capture`.
* Las notas de cada ejecución dicen cuántas lecturas de antes se descartaron.

```sql
SELECT job_type, count(*), sum(api_calls), count(*) FILTER (WHERE notes LIKE '%from before declined%') AS con_lecturas_de_antes
  FROM raw.ingestion_runs WHERE job_type IN ('live_score', 'live_match_capture') AND started_at > now() - interval '1 day' GROUP BY 1;
```

## Vuelta atrás

Apagarlo: el trabajo vuelve a despertar cada minuto y a leer como antes. No hay datos que deshacer ni migración.
