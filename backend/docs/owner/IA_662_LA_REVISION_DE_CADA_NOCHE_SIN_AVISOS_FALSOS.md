# IA-662 · La revisión de cada noche, sin avisos falsos. Y el porqué de un pick nuevo que ya terminó

**Estado (31-dic-2026): IA-662 está en producción desde las 2:09 a. m. IA-663, que termina de mirar los avisos de dos semanas (apartado 3), está probado en local y medido en producción en solo lectura. Sin interruptor y sin migración. Son fallos que encontró el análisis del eje 8 (postpartido y aprendizaje) y que no esperan decisión.**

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

| Noche | Avisos | Qué era |
|---|---|---|
| 17-dic | 0 esa noche, 56 hoy | El club de los partidos citados se corrigió el 31 de diciembre: pasó de «East Bengal II» a «East Bengal». El análisis del 17 nombraba al club de entonces |
| 19, 20 y 21-dic | 3, 8 y 1 esas noches | El marcador del descanso de un partido citado (Bishop's Stortford 2-1 Worcester City, 0-1 al descanso). El proveedor lo dio con el resultado, lo quitó esa noche a las 8:00 p. m. y lo devolvió el 21 a la 1:59 a. m. Los análisis de antes de quitarlo contaban diez partidos con descanso y la noche encontró nueve; los de después contaban nueve y la noche encontró diez. **Desde IA-663 queda explicado** (apartado 3) |
| 22-dic | 2 | El proveedor tenía un amistoso del 19 de diciembre como «Cruz Azul – Necaxa» y el 22, a las 8:01 a. m., lo pasó a «Cruz Azul Hidalgo – Necaxa». Los dos análisis del partido siguiente de Cruz Azul Hidalgo se habían armado antes (12:05 a. m. y 6:51 a. m.) y no podían contarlo; el de las 9:52 a. m. ya lo trae. No es un dato de después ni un análisis sin refrescar: es un partido que cambió de club |

Ninguno es un dato de después del partido. **Lo que la regla todavía no puede explicar es un partido que cambia de club**: el sistema no guarda de qué club era antes un partido, así que no hay prueba que darle. Por eso los dos del 22 siguen como aviso, y por eso, al volver a medir hoy las noches del 19 al 21, salen además los análisis anteriores de ese mismo partido (2, 8 y 3). Desde el 23 de diciembre no hay ninguno.

## 2. El porqué de un pick nuevo que ya terminó

Debajo de un pick nuevo ya terminado, la página del partido decía «El análisis del partido todavía no está: se escribe la noche siguiente». Lo decía para siempre: el análisis de la noche siguiente solo mira los picks del método anterior.

**Qué cambia.** Cuando el partido se vuelve a leer después del final (unas dos horas y media después del saque), el pick nuevo dice lo que pasó en el partido: una expulsión, un penal, un gol antes del minuto 15, lo que generó cada equipo. Se saca con la misma regla que ya usan los otros picks, sin inteligencia artificial y sin juzgar nada. Si no pasó nada fuera de lo normal, lo dice. Si del partido no hay ni goles y tarjetas ni estadísticas, no dice nada.

**Desde IA-665,** ese último caso va marcado: la respuesta dice que el partido ya se volvió a leer y que no trae datos, para que la página pueda decirlo con su propia frase en vez de «todavía no está». La frase la escribe UX; hasta que esté, la página dice lo de ahora.

Lo que fue de cada razón del pick sigue en su ficha. Solo cambia su vista: los lectores todavía no ven los picks nuevos.

## 3. Lo que faltaba por mirar (IA-663)

En esas dos semanas quedaban avisos de otras tres reglas, y los del descanso. Los miramos todos: **ninguno es una fuga.** Tres de las cuatro causas quedan explicadas con prueba en la versión nueva; la cuarta espera la palabra del dueño.

| Regla | Avisos | Qué era | Cómo queda |
|---|---:|---|---|
| El pronóstico que lleva un análisis (`forecast_known`) | 27 en cinco noches: 15, 7, 1, 1 y 3 | El proceso que calcula los pronósticos les pone la hora en que empieza y los guarda todos juntos al terminar: dos minutos después de mediana, y hasta siete. Un análisis armado en ese rato lleva el pronóstico anterior, porque el nuevo todavía no se podía leer. El 17 de diciembre el proceso empezó a las 10:05:33 a. m. y cerró a las 10:09:02; los análisis de las 10:06:34 llevaban el anterior | Explicado cuando el proceso que calculó el pronóstico más nuevo no había cerrado en el momento del análisis. Si ya había cerrado, o ningún proceso responde por ese pronóstico, sigue siendo aviso |
| Los enfrentamientos entre los dos equipos (`h2h_known`) | 1, el 17 | Sunderland y Crystal Palace habían jugado la víspera. El análisis de las 2:56 p. m. decía si el técnico había cambiado desde ese partido; a las 4:36 p. m. el trabajo que relee cada partido al día siguiente lo volvió a leer, y eso cambió la hora de lectura guardada de su alineación | Explicado cuando la alineación de ese partido ya se había visto antes del momento del análisis. Si nadie la había visto, sigue siendo aviso |
| El descanso en los últimos partidos (`tactics_known`) | 3, 8 y 1, el 19, 20 y 21 | El proveedor quitó el marcador del descanso de un partido unas horas después de darlo, y lo devolvió 30 horas más tarde | Explicado cuando el número que dice el análisis es el que había en su momento: el de hoy, menos los descansos que llegaron después y más los que se quitaron después. Lo dice el registro de cambios del resultado. Cualquier otro número sigue siendo aviso |
| Los paquetes que lee la puerta (`slice_known`) | 3 | En los tres, el proveedor adelantó la hora del partido después de escribirse el paquete: por ejemplo, del 17 de diciembre a las 7:30 a. m. al 16 a la misma hora | **Esperaba la palabra del dueño,** porque es una regla que lee la puerta de la capa de inteligencia artificial: apartado 4 |

Cada explicación tiene su compañera, que cuenta los casos y nunca es aviso: `forecast_pass_open_explained`, `h2h_reread_explained` y `tactics_half_time_explained`.

### Medido en producción (solo lectura, 31-dic-2026, de 2:39 a 2:49 a. m.)

Las dos versiones, calculadas hoy sobre los mismos datos, del 17 al 30 de diciembre. No se escribió nada.

| Regla | Noche | Comprobaciones | Avisos antes (hoy) | Avisos ahora | Explicados |
|---|---|---:|---:|---:|---:|
| Pronóstico | 17-dic | 7.471 | 15 | 0 | 15 |
| Pronóstico | 19-dic | 9.218 | 7 | 0 | 7 |
| Pronóstico | 23-dic | 5.960 | 1 | 0 | 1 |
| Pronóstico | 24-dic | 4.691 | 1 | 0 | 1 |
| Pronóstico | 28-dic | 4.888 | 3 | 0 | 3 |
| Enfrentamientos | 17-dic | 13.447 | 1 | 0 | 1 |
| Últimos partidos | 19-dic | 77.075 | 3 | 2 | 1 por el descanso |
| Últimos partidos | 20-dic | 39.649 | 16 | 8 | 8 por el descanso |
| Últimos partidos | 21-dic | 18.388 | 4 | 3 | 1 por el descanso |
| Últimos partidos | 22-dic | 34.408 | 2 | 2 | 0 |
| Últimos partidos | 27-dic | 46.983 | 122 | 0 | 122 por la relectura |

Los que quedan del 19 al 22 (2, 8, 3 y 2) son todos análisis del mismo partido: el del amistoso que cambió de club. En las demás noches las dos versiones dan cero, y todas las noches hacen el mismo número de comprobaciones. Los tres avisos de la noche del 19 ya no salen al medir hoy, porque el marcador del descanso volvió; una prueba sostiene que la regla nueva los explica.

En todo diciembre el marcador del descanso de un partido llegó después del resultado 11 veces, se quitó 8 y se corrigió 29, en 40 partidos.

**Con esto, de los 344 avisos que la revisión marcó en las noches del 17 al 29 de diciembre:** 339 quedan explicados con prueba (172 del puesto; 122 de la relectura y 5 que el trabajo del día siguiente ya explicaba; 12 del descanso; 27 del pronóstico; 1 de los enfrentamientos); 2 son el partido que cambió de club; y 3 esperan la palabra del dueño. Ninguno era un dato de después del partido.

## 4. Los partidos que la liga adelanta (IA-686, novena pregunta del eje 8)

**Estado: escrito y probado. Entra solo con el sí del dueño.**

La puerta de la capa de inteligencia artificial pide cero avisos en catorce noches seguidas. Cada vez que una liga adelanta un partido después de escrito su análisis, la revisión de esa noche lo toma por un dato de después, y la puerta no puede pasar. Pasó tres veces en dos semanas (17, 23 y 25 de diciembre), y ninguna era una fuga: cuando se escribió, el partido seguía por jugar para cualquiera que lo mirara.

- **`leak-audit-v12`** vuelve a decir esa regla (`slice_known`), estado por estado y con la misma función de antes. Al que la regla rechaza se le pregunta otra vez con la hora que el proveedor daba cuando se escribió. Si así todo cuadra, queda explicado (`slice_moved_explained`, que los cuenta y nunca es aviso). Si el cambio ya se había visto antes de escribirlo, o si falla cualquier otra cosa, sigue siendo aviso.
- **La puerta lee la última fila de cada noche, como siempre.** No cambia ningún umbral, ninguna ventana ni ninguna otra regla, y deja escrito qué reemplazó.
- **Las noches de antes** que la puerta todavía mira se vuelven a decir solas, tres por noche. Las filas de la versión de siempre no se tocan.

## Qué no cambia

- Las filas de la versión de siempre de la revisión, y las condiciones de la puerta.
- Los picks, sus probabilidades y sus cuotas. Ninguna forma de ningún contrato.
- El análisis de la noche siguiente del método anterior, que sigue corriendo por debajo.
- La hora que lleva cada pronóstico. Que un pronóstico tarde dos minutos en poder leerse se anota para el sello del partido (eje 8): el sello debe guardar lo que se podía leer, no solo lo que ya estaba calculado.
