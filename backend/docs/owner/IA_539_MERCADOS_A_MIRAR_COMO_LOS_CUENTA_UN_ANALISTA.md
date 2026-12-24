# IA-539 · «Mercados a mirar», contado como lo cuenta un analista

**Estado (23-dic-2026): probado en local. Lo escribe el código: no cuesta nada. Sin migración ni interruptor nuevo. Cambia cómo se dice, no qué se cuenta.**

Primer cambio del cuarto eje del dueño: «Redacción más humana, futbolística y atractiva». Sale de sus ejemplos del 23-dic-2026 (11 capturas de tres canales de pronósticos) y de lo que dijo del párrafo al aprobarlo: «más cerrada a los equipos».

## Qué cambia

| | Antes (IA-538) | Ahora |
|---|---|---|
| Cómo empieza cada mercado | Con su nombre: «Más de 2,5 goles: pasó en…» | Con la lectura de los dos recuentos: «Los goles son el primer argumento de este partido», «En los goles van en direcciones opuestas», «De los dos, es Standard Liege el que viene de más partidos con goles de lo habitual» |
| Cuando los dos equipos no coinciden (3 de cada 4 partidos) | La regla tal cual: «En ninguno de los dos mercados llegan los dos equipos a 7 de sus últimos 10 partidos…» | Qué dice cada recuento frente a lo habitual en su competición |
| Datos de los dos equipos | Solo el recuento | Cuando coinciden, además lo que hay detrás en esos mismos partidos: goles marcados y encajados, o en cuántos marcó y en cuántos encajó cada uno |
| Qué pasó después | Las dos cifras, sin más | Las dos cifras y lo que vale la diferencia: «el antecedente acompaña, pero no decide el partido», «la diferencia es pequeña» |
| Vocabulario | «partidos» siempre | «partidos», «compromisos» o «encuentros», según el partido; «tantos», «encajar» |
| La cautela | 24 palabras | 22, en una frase al final |

## Lo que no cambia

- Los datos: el recuento de los últimos 10 partidos de cada equipo, lo habitual en su competición en el último año y qué pasó después cuando los dos equipos coinciden (IA-538).
- La regla del dueño: 7 de 10 o más, o 3 de 10 o menos, los dos equipos.
- Ninguna probabilidad, ninguna cuota, ningún pronóstico. La última frase lo dice en todos los párrafos.
- Si de un equipo hay menos de 10 partidos, o de la competición menos de 50, el párrafo da los recuentos y dice que no alcanzan.

## Cómo se decide cada lectura

Las lecturas no son una impresión: son umbrales fijos del código, iguales para todos los partidos.

| Lectura | Cuándo |
|---|---|
| «El primer argumento de este partido», «llega con goles por los dos lados» | Los dos equipos con 7 o más de sus últimos 10 (la regla del dueño) |
| «Vienen de partidos de pocos goles» | Los dos con 3 o menos |
| «Por encima» o «por debajo de lo habitual» | El recuento de un equipo se separa de lo habitual en su competición en 15 de cada 100 o más. Donde la mitad de los partidos pasa de 2,5 goles, 7 de 10 está por encima y 3 de 10 por debajo |
| «No se sale de lo habitual», «no hay un patrón claro» | Ninguno de los dos se separa tanto |
| «El antecedente acompaña, pero no decide el partido» | Los partidos así fueron 5 de cada 100 o más por encima del conjunto |
| «La diferencia es pequeña» | De 1 a 4 de cada 100 |
| «No inclina nada» | Ninguna diferencia |

## Ejemplos (con datos de prueba)

**Coinciden en goles**

> Los goles son el primer argumento de este partido: hubo más de 2,5 goles en 9 de los últimos 10 compromisos de Club Brugge y en 7 de los últimos 10 de Charleroi, por encima de lo habitual en su competición (57 de cada 100 en el último año). En ese tramo, Club Brugge ha marcado 24 tantos y encajado 13; Charleroi, 15 y 16. En competiciones donde eso es igual de frecuente, cuando dos equipos llegaron así hubo más de 2,5 goles en 62 de cada 100 partidos (1.878 desde julio de 2024), por 57 en general: el antecedente acompaña, pero no decide el partido.
>
> En el ambos marcan no hay un patrón claro: marcaron los dos equipos en 6 de los 10 de Club Brugge y en 5 de los 10 de Charleroi (en su competición, 54 de cada 100).
>
> Son partidos ya jugados, a 90 minutos: una guía para mirar el partido, no un pronóstico ni un juicio sobre la cuota.

**No coinciden (lo más frecuente)**

> En los goles ninguno de los dos se sale de lo habitual: hubo más de 2,5 goles en 5 de los últimos 10 compromisos de Club Brugge y en 6 de los últimos 10 de Charleroi (en su competición, 52 de cada 100 en el último año).
>
> En el ambos marcan tampoco hay un patrón: marcaron los dos equipos en 4 de los 10 de Club Brugge y en 6 de los 10 de Charleroi (en su competición, 50 de cada 100).
>
> Son partidos ya jugados, a 90 minutos: una guía para mirar el partido, no un pronóstico ni un juicio sobre la cuota.

## Qué pasa al desplegarlo

- Las crónicas que ya se muestran se vuelven a escribir solas con las palabras nuevas, sin llamar al modelo y sin coste (IA-340 e IA-537).
- La web no cambia: sigue pintando un párrafo por mercado y otro para la nota final (UX-418).
- Un mismo partido se lee siempre igual: la forma de empezar y la palabra para «partido» se eligen por el partido, no al azar.

## Dónde está

- `backend/src/fbi/narrative/job.py`: `markets_told`, `_market_case`, `_market_sentences`, `_MARKET_LEAD`.
- `backend/src/fbi/api/services/story.py`: `market_facts`, `_market_behind`.
- Pruebas: `backend/tests/unit/test_markets_to_watch_ia535.py`.
