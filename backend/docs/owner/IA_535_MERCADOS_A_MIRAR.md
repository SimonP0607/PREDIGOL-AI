# IA-535 · «Mercados a mirar» en la crónica

**Estado (23-dic-2026): hecho y probado, APAGADO. No lo ve ningún lector hasta que el dueño apruebe la muestra. Sin migración.**

> **Cambiado por IA-538 el mismo día.** El dueño aprobó el párrafo con tres cambios: sale en todos los partidos, la cifra es la de la liga y la regla queda en 7 de 10. Lo vigente está en `IA_538_MERCADOS_A_MIRAR_POR_LIGA.md`. Esta guía queda como registro de la primera versión.

Es el paso 5 del tercer eje. Del nivel A de la crónica: «mercados que podrían ser interesantes».

## Qué hace

Un párrafo nuevo, escrito por el código, antes de los riesgos. Solo aparece cuando los últimos 10 partidos de **los dos** equipos coinciden en lo mismo.

> En 8 de los últimos 10 partidos de Emirates Club y en 7 de los últimos 10 de Dibba Al Hisn hubo más de 2,5 goles. Desde julio de 2024, en los partidos cuyos dos equipos llegaban así, hubo más de 2,5 goles 62 de cada 100 veces (6.550 partidos); en un partido cualquiera, 52 de cada 100. Son recuentos de partidos ya jugados, de cualquier competición y a los 90 minutos: no son un pronóstico de PrediGol ni dicen que una cuota tenga valor.

| Regla | Detalle |
|---|---|
| Qué se cuenta | Los últimos 10 partidos de cada equipo, de cualquier competición, a los 90 minutos |
| Mercados | Más o menos de 2,5 goles, y si marcan los dos equipos |
| Cuándo se dice | Los dos equipos con 7 o más de 10, o los dos con 3 o menos |
| Cuándo no | Un equipo solo, un equipo con menos de 10 partidos, o un recuento histórico de más de 200 días |
| Qué no dice nunca | Una probabilidad de PrediGol, una cuota, un pick |

## Por qué va con la segunda frase

«8 de 10» se lee como 80 de cada 100, y no lo es. Se contó sobre todos los partidos que PrediGol sigue desde julio de 2024 (83.496):

| Cómo llegaban los dos equipos | Partidos | Qué pasó después | Un partido cualquiera |
|---|---|---|---|
| Los dos con 7 o más de 10 con más de 2,5 goles | 6.550 | Más de 2,5 goles en 62 de cada 100 | 52 de cada 100 |
| Los dos con 3 o menos de 10 | 4.113 | Menos de 2,5 goles en 61 de cada 100 | 48 de cada 100 |
| Los dos con 7 o más de 10 marcando ambos | 5.794 | Marcaron los dos en 59 de cada 100 | 53 de cada 100 |
| Los dos con 3 o menos de 10 | 2.468 | Al menos uno sin marcar en 55 de cada 100 | 47 de cada 100 |

- **La regularidad existe, pero es moderada:** diez puntos sobre lo normal en goles, seis en ambos marcan.
- **Se mantiene en las dos mitades del periodo** (59 y 64 de cada 100 en goles; 59 y 60 en ambos marcan).
- **No dice que una cuota tenga valor.** Las casas ya conocen estos recuentos.
- El recuento sin esa segunda frase no se escribe nunca.

## Medido con esta versión, sin escribir nada

| Qué | Resultado |
|---|---|
| Partidos de los próximos tres días | 170 |
| … que llevarían el párrafo | 36 (1 de cada 5) |
| … por más de 2,5 goles | 12 |
| … por ambos marcan | 11 |
| … por los dos a la vez | 10 |
| … por menos de 2,5 goles o alguno sin marcar | 3 |

## Cómo se enciende

1. El dueño aprueba la muestra.
2. UX añade el párrafo a la ficha (hoy la web no pinta una clave que no conoce): clave `markets`, entre «enfrentamientos» y «riesgos», con su título.
3. Se añade la línea de `FBI_NARRATIVE_MARKETS` a la lista de interruptores y se enciende. Las crónicas a la vista ganan el párrafo en la siguiente pasada, sin llamar al modelo.

Mientras tanto el interruptor no tiene línea en la lista: nadie puede encenderlo.

## Cómo se vuelve a contar

    python -m scripts.market_patterns measure    # solo lectura; imprime el archivo y cada mitad por separado
    python -m scripts.market_patterns check      # lo que la crónica diría hoy y cuántos días le quedan

El archivo es `config/chronicle/market_patterns.yaml`. A los 200 días sin volver a contar, el párrafo deja de escribirse.

## Lo que no cubre

- **Córners y tarjetas.** El expediente guarda la media, no el recuento partido a partido. Va con el eje 6.
- **Qué mercados tienen pronóstico calibrado de PrediGol para ese partido.** Eso ya lo enseña el bloque de pronóstico de la ficha.
- **El cierre «qué partido esperar».** Lo escribe el modelo en la crónica por párrafos (v4), que sigue en laboratorio hasta su revisión.
