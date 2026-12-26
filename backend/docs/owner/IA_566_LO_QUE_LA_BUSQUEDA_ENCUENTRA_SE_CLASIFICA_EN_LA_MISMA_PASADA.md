# IA-566 · Lo que la búsqueda encuentra se clasifica en la misma pasada

**Estado (26-dic-2026): hecho en código y probado en local. Sin interruptor ni migración. No cambia ninguna regla: cambia cuándo se aplica.**

Quinto eje del dueño, «Noticias, investigación y fuentes». Se vio la primera mañana del lector de noticias (IA-555), el 26-dic-2026.

## Qué pasaba

Cada dato que la búsqueda encuentra (una baja, una duda, una declaración) se guarda con una certeza provisional, que solo mira el tipo de fuente: «probable» si es una fuente oficial o un medio de la lista, «rumor» en los demás casos. La certeza de verdad —por el acierto medido de la fuente, por si otro medio lo corrobora, por la lista oficial del partido (IA-554)— se decidía **al empezar el ciclo siguiente**.

Mientras tanto, lo que se escribía con esa pasada —el paquete del partido, del que salen el resumen y la crónica— y el lector de Noticias veían la provisional.

| Día | Datos de la búsqueda | Cambiaron de certeza al clasificarse | Cuánto esperaron |
|---|---|---|---|
| 22-dic | 162 | 41 (25 %) | 15 min |
| 23-dic | 449 | 30 (7 %) | 22 min |
| 24-dic | 242 | 31 (13 %) | 21 min |
| 25-dic | 159 | 106 (67 %) | 11 min |
| 26-dic, apertura con 137 partidos | 1.839 | 1.453 (79 %) | 1 h 40 min |

El 26-dic, de los 1.839 datos (1.527 de quién juega y 312 del lector de noticias):

- 1.184 pasaron de «rumor» a «probable»: prensa local sin historial de fallos, que la regla del 24-dic trata como probable.
- 103 pasaron de «probable» a «confirmado» y 67 de «rumor» a «confirmado».
- 88 pasaron a «desfasado», 8 de «probable» a «rumor» y 3 a «contradicho».

Esa mañana el ciclo de apertura duró 1 h 40 min, y todo ese tiempo estuvieron con la certeza provisional. Lo que se escribió en ese rato la leyó así: el paquete de cada partido, del que salen el resumen y la crónica.

## Qué cambia

En la pasada que busca en la web, justo después de guardar lo encontrado, se ejecuta para ese partido el mismo paso con que empieza cada ciclo. La crónica de esa pasada, el relato del partido y Noticias dicen la certeza ya clasificada desde el primer momento.

## Lo que no cambia

- La regla que decide la certeza (IA-554): es la misma, aplicada antes.
- Lo que va camino de un pick sigue leyendo la certeza de antes de IA-554, como hasta ahora. Qué debe leer un pick es del séptimo eje.
- El coste: es solo base de datos, sin búsquedas ni IA.
- Si ese paso falla en un partido, sus datos se quedan con la certeza provisional y el ciclo siguiente los clasifica, como antes. El ciclo lo dice en su registro.

## Cómo se mide

Cada dato guarda su historia de certezas. La consulta de la medición cuenta, por día, los datos de la búsqueda cuya primera certeza fue la provisional, cuántos cambiaron al clasificarse y cuánto esperaron. Después del despliegue la espera debe ser cero en las pasadas que buscan.

## Dónde está

- `backend/src/fbi/ai/cycle.py`: la pasada (`web_classified` en sus cuentas).
- Pruebas: `backend/tests/integration/test_web_classified_in_the_pass_ia566.py`.
