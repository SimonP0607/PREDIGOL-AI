# IA-538 · «Mercados a mirar» en todos los partidos, con la cifra de la liga

**Estado (23-dic-2026): probado en local y medido en producción en solo lectura. Aprobado por el dueño el 23-dic-2026. El interruptor ya tiene línea y está apagado: se enciende después del despliegue. Sin migración.**

## Qué decidió el dueño

| Pregunta | Respuesta del 23-dic-2026 |
|---|---|
| ¿Se enciende el párrafo? | Sí |
| ¿Con 7 de 10 o con 8 de 10? | Con 7 de 10 |
| ¿En qué partidos sale? | En todos |
| ¿Con qué se compara? | Con la liga y con los equipos, no con todo el fútbol junto |
| Redacción | Mostrará ejemplos: se afina en el eje 4 |

## Qué hace ahora

El párrafo sale en todas las crónicas (las del modelo y las básicas), antes de los riesgos. Lo escribe el código: no cuesta nada.

Dice, de cada mercado (más de 2,5 goles; marcan los dos):

1. En cuántos de los últimos 10 partidos de cada equipo pasó, y en cuántos de cada 100 partidos de esa competición en los últimos 12 meses.
2. Solo si los dos equipos coinciden (los dos con 7 o más de 10, o los dos con 3 o menos): qué pasó después en los partidos que llegaban así, en competiciones donde eso es igual de frecuente.
3. Si no coinciden en ningún mercado, lo dice con la regla tal cual.
4. Al final, siempre: que son recuentos de partidos jugados y no un pronóstico ni una cuota con valor.

Si de un equipo hay menos de 5 partidos recientes, el párrafo dice que no alcanzan y no da recuentos.

## Lo que salió al contar por liga

La primera muestra decía «62 de cada 100, frente a 52 en un partido cualquiera». Al contar por liga, la mitad de esa diferencia era de la liga y no de los dos equipos: los equipos con 7 de 10 partidos de muchos goles juegan casi siempre en ligas donde hay muchos goles.

Contado sobre los partidos desde julio de 2024, agrupando las competiciones por lo frecuente que es cada mercado en ellas:

| Cómo llegaban los dos equipos | En competiciones donde eso pasa en… | Partidos así | Qué pasó después | El conjunto de esas competiciones |
|---|---|---|---|---|
| 7 o más de 10 con más de 2,5 goles | 50 a 55 de cada 100 partidos | 1.287 | 59 de cada 100 | 53 de cada 100 |
| | 55 a 60 de cada 100 | 1.878 | 62 de cada 100 | 57 de cada 100 |
| | 60 a 65 de cada 100 | 1.716 | 65 de cada 100 | 61 de cada 100 |
| 3 o menos de 10 con más de 2,5 goles | menos de 40 de cada 100 | 2.155 | Menos de 2,5 goles en 68 de cada 100 | 64 de cada 100 |
| 7 o más de 10 marcando los dos | 50 a 55 de cada 100 | 1.418 | 57 de cada 100 | 53 de cada 100 |
| | 55 a 60 de cada 100 | 2.377 | 60 de cada 100 | 57 de cada 100 |
| | 60 a 65 de cada 100 | 1.189 | 63 de cada 100 | 59 de cada 100 |

- **Lo que añaden los dos equipos es poco:** unos 5 partidos de cada 100 en goles y 3 o 4 en «marcan los dos». Antes parecía el doble.
- **Los demás casos no se dicen:** se contaron sobre menos de 1.000 partidos y cambiaban varios puntos de una mitad del periodo a la otra. Ahí la crónica dice que hay pocos partidos así. Con «alguno sin marcar» pasa en todos los niveles.
- **No se cuenta cada liga por separado:** ninguna tiene partidos suficientes de este tipo (una liga de 380 partidos da unos 30 al año). Por eso se juntan las competiciones del mismo nivel.

## Muestra: partidos reales de los próximos tres días

**Lamphun Warriors – Ratchaburi** · Thai League 1 · 24-dic (no coinciden)

> Más de 2,5 goles: pasó en 7 de los últimos 10 partidos de Lamphun Warriors y en 4 de los últimos 10 de Ratchaburi; en esta competición, en 51 de cada 100 partidos de los últimos 12 meses. Marcan los dos equipos: pasó en 4 de los últimos 10 partidos de Lamphun Warriors y en 5 de los últimos 10 de Ratchaburi; en esta competición, en 56 de cada 100. En ninguno de los dos mercados llegan los dos equipos a 7 de sus últimos 10 partidos, ni se quedan los dos en 3 o menos. Son recuentos de partidos ya jugados, a los 90 minutos: no son un pronóstico de PrediGol ni dicen que una cuota tenga valor.

**Western Sydney Wanderers – Newcastle Jets** · A-League · 26-dic (coinciden en goles)

> Más de 2,5 goles: pasó en 7 de los últimos 10 partidos de Western Sydney Wanderers y en 7 de los últimos 10 de Newcastle Jets; en esta competición, en 60 de cada 100 partidos de los últimos 12 meses. En competiciones donde eso es igual de frecuente, cuando los dos equipos de un partido llegaban así pasó en 62 de cada 100 partidos (1.878 partidos desde julio de 2024), frente a 57 de cada 100 en el conjunto de sus partidos. Marcan los dos equipos: pasó en 6 de los últimos 10 partidos de Western Sydney Wanderers y en 8 de los últimos 10 de Newcastle Jets; en esta competición, en 64 de cada 100. Son recuentos de partidos ya jugados, a los 90 minutos: no son un pronóstico de PrediGol ni dicen que una cuota tenga valor.

**Ismaily SC – Team** · Second League (Egipto) · 24-dic (coinciden en pocos goles; de «alguno sin marcar» hay pocos partidos)

> Menos de 2,5 goles: pasó en 7 de los últimos 10 partidos de Ismaily SC y en 7 de los últimos 10 de Team; en esta competición, en 65 de cada 100 partidos de los últimos 12 meses. En competiciones donde eso es igual de frecuente, cuando los dos equipos de un partido llegaban así pasó en 68 de cada 100 partidos (2.155 partidos desde julio de 2024), frente a 64 de cada 100 en el conjunto de sus partidos. Al menos uno se queda sin marcar: pasó en 7 de los últimos 10 partidos de Ismaily SC y en 7 de los últimos 10 de Team; en esta competición, en 57 de cada 100. Los dos equipos coinciden en eso, pero en competiciones donde es igual de frecuente hay pocos partidos así para decir qué pasó después. Son recuentos de partidos ya jugados, a los 90 minutos: no son un pronóstico de PrediGol ni dicen que una cuota tenga valor.

**Gaziantep FK – Balıkesirspor** · Copa de Turquía · 24-dic (faltan partidos de un equipo)

> PrediGol no tiene bastantes partidos recientes de Balıkesirspor para contar los mercados de este partido.

Reparto de los 163 partidos de los próximos tres días:

| Qué dice el párrafo | Partidos |
|---|---|
| Los recuentos y que los dos equipos no coinciden | 123 |
| Los recuentos, que coinciden y qué pasó después | 33 |
| Los recuentos, que coinciden y que hay pocos partidos así | 4 |
| Que faltan partidos de un equipo | 3 |
| Sin párrafo | 0 |

El párrafo tiene unas 124 palabras de media. Contar lo normal de la competición cuesta menos de 5 milésimas de segundo por partido.

## Reglas

| Regla | Detalle |
|---|---|
| Qué se cuenta de cada equipo | Sus últimos 10 partidos, de cualquier competición, a los 90 minutos |
| Mínimo para dar el recuento | 5 partidos de cada equipo |
| Cuándo coinciden | Los dos con 7 o más de 10, o los dos con 3 o menos. Solo con 10 partidos cada uno |
| Lo normal en la competición | Sus partidos de los 12 meses anteriores; hacen falta 50. Se dice «tantos de cada 100», sin el número de partidos: ese número cambia con cada partido y haría reescribir la crónica sin que cambie lo que se lee |
| «Igual de frecuente» | La misma franja de 5 en 5 (por ejemplo, de 55 a 60 de cada 100) |
| Qué pasó después | Solo con 1.000 partidos o más así en esa franja |
| Qué no dice nunca | Una probabilidad de PrediGol, una cuota, un pick |

## Cómo se enciende

1. Se despliega este cambio. Trae la línea del interruptor (`FBI_NARRATIVE_MARKETS`, `off` y `on`, con la fecha del sí del dueño), así que ese despliegue hace su copia y su prueba: cerca de hora y media.
2. UX pinta el párrafo en la ficha (clave `markets`, antes de los riesgos, con su título). Hasta entonces la web no lo muestra aunque esté encendido.
3. Se enciende con la orden de interruptores. El dueño recibe el aviso en Telegram.
4. Las crónicas a la vista ganan el párrafo en la siguiente pasada, sin llamar al modelo: las del modelo por la revisión de IA-340 y las básicas por IA-537.

El párrafo necesita que el paquete del partido se haya vuelto a construir con el dato de la competición. Los partidos cercanos lo tienen en minutos; los de dos o tres días, en unas horas.

## Cómo se vuelve a contar

    python -m scripts.market_patterns measure    # solo lectura; imprime el archivo y cada mitad por separado
    python -m scripts.market_patterns check      # lo que la crónica diría hoy y cuántos días le quedan

El archivo es `config/chronicle/market_patterns.yaml`. A los 200 días sin volver a contar (11-jul-2027), el párrafo sigue dando los recuentos y lo normal en la competición, y de los equipos que coinciden dice que no hay un recuento reciente.

## Lo que no cubre

- **Córners y tarjetas.** El expediente guarda la media, no el recuento partido a partido. Va con el eje 6.
- **La redacción final.** Es correcta y completa, pero larga. Se afina en el eje 4 con los ejemplos del dueño.
- **El recuento del equipo solo en su liga, o solo en casa o fuera.** Hoy son sus últimos 10 partidos de cualquier competición, que es con lo que se contó la regla.
- **El cierre «qué partido esperar».** Va con el eje 4.
