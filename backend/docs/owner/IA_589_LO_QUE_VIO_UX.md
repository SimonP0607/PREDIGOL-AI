# IA-589 · Lo que UX vio leyendo las crónicas como un lector

*27-dic-2026. Respuesta a los puntos 1, 2, 3, 5, 6, 7, 8, 10, 11, 15, 21, 22 y 26 de la lista de UX del 24 al 26-dic. Sin interruptor y sin migración.*

## Qué cambia para un lector

| Qué veía | Qué ve ahora |
|---|---|
| Un partido sin crónica durante unos minutos cada vez que cambian sus datos, y hasta media hora tras un despliegue | La crónica anterior, con su hora, hasta que está la nueva (`refreshing: true`) |
| Una crónica escrita con el partido ya empezado en el sitio de la que había leído antes | La de antes del saque |
| «No cuenta con O. McBurnie (por una lesión de pierna)… O. McBurnie ha marcado 7 goles en 8 partidos recientes.» | «Le falta O. McBurnie, que ha marcado 7 goles en 8 partidos recientes, baja por una lesión de pierna.» |
| La misma ausencia contada en el párrafo de su equipo y otra vez en los riesgos, a veces con otra seguridad | Una vez |
| «El momento de los dos equipos va en esa dirección: Rangers ha ganado sus últimos 6 partidos y Kilmarnock ha ganado 3 de sus últimos 6.» | «El momento de Rangers va en esa dirección: ha ganado sus últimos 6 partidos.» |
| «Leeds, en plazas internacionales, tiene 2 puntos más que Aston Villa, que está fuera de ellas», justo después del puesto de cada uno | Nada, si la distancia ya está dicha; si no, «A los dos equipos los separan 2 puntos.» |
| «Su goleador» en un jugador con un gol | Desde tres goles, como ya pedía la web |
| «53 %» en el Resumen y «52 %» en el pronóstico, del mismo resultado | La misma cifra: la lectura manda la probabilidad entera, no redondeada a tres decimales |

## Lo que se midió antes

Todo en producción, solo lectura, el 27-dic-2026:

- **Sin crónica.** De los 38 partidos de las 24 horas siguientes con análisis: 9 no la tenían a las 05:17 UTC, 11 a las 05:20 y 14 a las 05:30, uno de ellos a 47 minutos del saque. A esa hora se abre el día en Bogotá y cambian los datos de casi todos. La pasada que las escribe corre cada diez minutos.
- **Tras arrancar el servidor**, la pasada vuelve a leer los partidos de tres días: la de las 04:08 UTC dejó 64 de 94 para la siguiente y la de las 04:18, 30. Ahora tiene dos minutos por pasada en vez de uno.
- **Con el partido empezado** se escribieron 28 crónicas en diez días. Todas tenían ya una de antes del saque. Ya no se piden: era dinero gastado en cambiarle el texto al lector.
- **La misma ausencia dos veces.** 93 de las 1.021 crónicas de catorce días, 117 frases. Se leyeron a mano 42, al azar: las 42 repiten lo dicho. En 13 crónicas el párrafo de riesgos se queda sin nada y no sale.
- **El goleador.** 17 de las 27 marcas de los partidos de tres días eran de jugadores con uno o dos goles.

## Cómo se hace

- `fbi.api.services.reading`: `PREVIOUS_SQL` elige la crónica de la historia anterior mientras la nueva no tiene ninguna. Nunca una que los controles retiraron, y nunca cuando el código ya rechazó la historia nueva (no viene otra). `KEPT_SQL` va primero cuando el partido ha empezado.
- `fbi.api.services.told_once` (`told-once-v1`): al servir la crónica, quita de los riesgos la frase que solo dice de un jugador lo que ya dijo el párrafo de su equipo. Se queda si nombra a alguien más, si cuenta que puede volver, si habla de resultados o de alineaciones, o si la escribió el código. Lo guardado no cambia.
- `fbi.narrative.basic` y `fbi.narrative.job` (`_absent`, `_missed`, `_moment`, `_beside_their_places`): las frases que escribe el código. Las referencias de cada frase siguen siendo las de los hechos que cuenta.
- `absence-importance-v2`: la marca de goleador, desde tres goles.

## Para la consola

- «medellin» encuentra a Independiente Medellín en el buscador de partidos, en la memoria de partidos y en las notas de las competiciones: las tres comparan como los demás buscadores (`names.holds`).
- `quality_sweep` tiene su nombre, y también las tareas que el servidor repone al arrancar (`…_catch_up`, `…_resume`).
- Una serie de citas al final de una frase («…confirmadas las alineaciones,,,.») desaparece entera (`fbi.ai.text.plain`).

## Para UX

Dos campos nuevos, aditivos:

- `narrative.refreshing` en `GET /matches/{id}/reading`: verdadero mientras se escribe la crónica nueva. Se puede decir «Estamos actualizando esta crónica» o no decir nada.
- `confirmed_by` en cada noticia de `GET /matches/{id}/news`: `official`, `list` o `media`; nulo si no está confirmada.

## Vuelta atrás

Revertir el commit. No hay datos que deshacer.
