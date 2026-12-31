# IA-662 · La revisión de cada noche, sin avisos falsos. Y el porqué de un pick nuevo que ya terminó

**Estado (31-dic-2026): probado en local y medido en producción en solo lectura. Sin interruptor y sin migración. Son dos de los fallos que encontró el análisis del eje 8 (postpartido y aprendizaje) y que no esperan decisión.**

## 1. La revisión de cada noche

Cada noche el sistema comprueba que nada de lo que se escribió antes de un partido usó datos de después. Es la revisión de fugas. Entre el 22 y el 29 de diciembre dos de sus reglas marcaron 301 avisos. Los revisamos todos: 299 venían de dos causas, y **ninguna es una fuga.** Los otros dos están más abajo.

### Qué eran

| Regla | Avisos | Qué era de verdad |
|---|---:|---|
| El puesto en la tabla (`scenarios_known`) | 172 en ocho noches: 6, 15, 22, 34, 29, 29, 19 y 18 | Desde el 22 de diciembre, entre clubes empatados a puntos PrediGol usa el orden del reglamento de la competición cuando el del proveedor de los datos no lo es (IA-495). La regla seguía pidiendo el puesto del proveedor. Un equipo que es quinto por reglamento y sexto para el proveedor, con los mismos puntos y partidos, contaba como aviso |
| Los últimos partidos de cada equipo (`tactics_known`) | 127 en una noche, la del 27 | Ese día, hacia las 5:21 p. m., se cargaron ligas nuevas con sus partidos anteriores. A las 5:24 se armó el análisis de 26 partidos, que citaban esos partidos. Desde las 5:27 la misma carga volvió a leerlos en lotes más grandes, y eso cambió la hora de lectura guardada. La regla solo sabía reconocer una segunda lectura: la del trabajo que relee cada partido al día siguiente. Los partidos citados se habían jugado entre el 14 de noviembre y el 26 de diciembre |

### Qué cambia

La versión de esa revisión que lee la puerta de la capa de inteligencia artificial (`leak-audit-v9`) **no se toca ni se vuelve a calcular.** Al lado corre una versión nueva (`leak-audit-v11`), después de las otras dos, que vuelve a decir esas dos reglas:

- **El puesto.** Vale el del proveedor o un puesto que los puntos permitan en esa misma tabla: ni mejor que uno más que los clubes con más puntos, ni peor que uno más que los que tienen los mismos o más. Es el mismo intervalo que ya usa el bloque «qué cambia este partido en la tabla». Unos puntos o unos partidos jugados que la tabla no tenga, o un puesto fuera de ese intervalo, siguen siendo aviso.
- **Un partido vuelto a leer.** Una fila escrita después del momento del análisis cuenta como leída a tiempo si el partido ya tenía resultado y sus datos ya estaban guardados: la alineación, por la hora en que se vio por primera vez; los goles y las tarjetas, por una lectura del proveedor que nombre ese partido, hecha entre su saque y el momento del análisis. Sin esa prueba sigue siendo aviso.
- **Nada se calla.** Cada regla tiene una compañera que cuenta cuántos casos se explicaron así y cuáles (`scenarios_rank_explained`, `tactics_reread_explained`). Nunca cuenta como aviso, pero deja el caso a la vista.

En la consola se ve, de cada regla, la última fila de la noche: la de la versión nueva para estas dos, la de siempre para las demás.

### Medido en producción (solo lectura, 31-dic-2026)

Las dos versiones, calculadas hoy sobre los mismos datos. No se escribió nada.

| Noche | Puesto: comprobaciones | Avisos antes | Avisos ahora | Explicados |
|---|---:|---:|---:|---:|
| 22-dic | 3.630 | 6 | 0 | 6 |
| 23-dic | 5.496 | 15 | 0 | 15 |
| 24-dic | 4.473 | 22 | 0 | 22 |
| 25-dic | 6.096 | 34 | 0 | 34 |
| 26-dic | 7.245 | 29 | 0 | 29 |
| 27-dic | 5.532 | 29 | 0 | 29 |
| 28-dic | 4.791 | 19 | 0 | 19 |
| 29-dic | 7.938 | 18 | 0 | 18 |
| 30-dic | 8.115 | sin revisar aún | 0 | 31 |

| Noche | Últimos partidos: comprobaciones | Avisos antes (hoy) | Avisos ahora | Explicados |
|---|---:|---:|---:|---:|
| 17-dic | 64.870 | 56 | 56 | 0 |
| 19-dic | 77.075 | 3 | 3 | 0 |
| 20-dic | 39.649 | 16 | 16 | 0 |
| 21-dic | 18.388 | 4 | 4 | 0 |
| 22-dic | 34.408 | 2 | 2 | 0 |
| 27-dic | 46.983 | 122 | 0 | 122 |
| 18, 23 a 26, 28 a 30-dic | 37.809 a 81.895 | 0 | 0 | 0 |

Las dos versiones hacen el mismo número de comprobaciones cada noche. La nueva solo explica lo que tiene prueba: en las noches en que la anterior no encontraba nada sigue sin encontrar nada, y lo que la anterior encuentra por otros motivos lo sigue encontrando igual.

**Lo que queda como aviso.** La noche del 27 fueron 127 y hoy son 122: cinco de esos partidos los releyó después el trabajo del día siguiente, que la regla sí reconoce. De los avisos del 17 al 22 de diciembre miramos estos:

| Noche | Avisos | Qué era en los que miramos |
|---|---|---|
| 17-dic | 0 esa noche, 56 hoy | El club de los partidos citados se corrigió el 31 de diciembre: pasó de «East Bengal II» a «East Bengal». El análisis del 17 nombraba al club de entonces |
| 20 y 21-dic | 8 y 1 esas noches, 16 y 4 hoy | El marcador del descanso de un partido citado llegó después: el análisis contó nueve partidos con descanso y hoy son diez |
| 22-dic | 2 | Un análisis que no traía el último partido de un equipo, jugado tres días antes (Cruz Azul Hidalgo – Necaxa, 19 de diciembre). No es un dato de después: es un bloque sin refrescar. **Queda por mirar por qué** |
| 19-dic | 3 | Sin mirar. Los tres de esa noche ya no se marcan; hoy se marcan otros tres |

Ninguno es un dato de después del partido. La regla no puede saber que un dato se corrigió más tarde, y por eso los sigue marcando. Desde el 23 de diciembre no hay ninguno.

**Por mirar todavía.** En esas dos semanas otras tres reglas marcaron avisos que este cambio no toca: 27 de la regla del pronóstico (`forecast_known`), 3 de la regla de los paquetes (`slice_known`, que sí lee la puerta) y 1 de los enfrentamientos (`h2h_known`).

## 2. El porqué de un pick nuevo que ya terminó

Debajo de un pick nuevo ya terminado, la página del partido decía «El análisis del partido todavía no está: se escribe la noche siguiente». Lo decía para siempre: el análisis de la noche siguiente solo mira los picks del método anterior.

**Qué cambia.** Cuando el partido se vuelve a leer después del final (unas dos horas y media después del saque), el pick nuevo dice lo que pasó en el partido: una expulsión, un penal, un gol antes del minuto 15, lo que generó cada equipo. Se saca con la misma regla que ya usan los otros picks, sin inteligencia artificial y sin juzgar nada. Si no pasó nada fuera de lo normal, lo dice. Si del partido no hay ni goles y tarjetas ni estadísticas, no dice nada.

Lo que fue de cada razón del pick sigue en su ficha. Solo cambia su vista: los lectores todavía no ven los picks nuevos.

## Qué no cambia

- La versión de la revisión que lee la puerta, sus filas y la puerta misma.
- Los picks, sus probabilidades y sus cuotas. Ninguna forma de ningún contrato.
- El análisis de la noche siguiente del método anterior, que sigue corriendo por debajo.
