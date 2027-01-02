# IA-402 · Todos los partidos, por prioridad, hasta donde alcance el sobre de Exa, y aviso por Telegram cuando se corta

*Intelligence, 16-dic-2026. Decisión del dueño del 16-dic: «la idea son todos los partidos y también ir clasificándolos … saber cuántos se pueden cortar ya para saber cuánto hay que aumentar de presupuesto … lo que sobre en la semana para el fin de semana … no debe sobrar nada»; «que me avises en el telegram cuando se cortan y cuántos partidos faltaron y qué partidos eran».*

## Qué pasaba

Cada día recibía la misma parte del sobre de Exa: lo que le quedaba al mes dividido entre los días que faltaban. El tope del día era el doble de esa parte. Un martes con 40 partidos tenía lo mismo que un sábado con 270.

Cifras de producción del 2 al 15 de diciembre (14 días):

| | Total | Por día |
|---|---|---|
| Partidos con cuota | 1.466 | de 37 a 274 (los sábados, unos 270) |
| Partidos investigados en la web | 539 | de 26 a 58 |
| Gasto de Exa | US$ 20,33 | de 0,73 a 2,21 |

Un partido investigado costó en promedio unos US$ 0,038 de Exa (con las búsquedas de equipos y jugadores incluidas). Del sobre de diciembre (US$ 100) se han gastado US$ 21,35, así que quedan unos US$ 78,65 para 16 días: US$ 4,92 al día. Investigar una vez todos los partidos con cuota costaría, en promedio, unos US$ 4,0 al día. En promedio alcanza; los informes diarios dirán qué días se quedan cortos.

## Qué hace

1. **El dinero sigue a los partidos.** La parte del día es lo que queda del mes entre los días que faltan, multiplicado por el peso del día. El peso es la carga del día frente a la media de los días que quedan: como mínimo la mitad y como máximo el triple. La carga se cuenta como ya la cuenta el presupuesto de producción: el plan de hoy, el calendario de los próximos 7 días y, para el resto, el mismo día de la semana de las 4 semanas anteriores. Lo que un día no gasta se queda en el mes y lo reparten los días siguientes. El sobre del mes no se pasa nunca: esa comprobación no cambia. El tope del día sigue siendo el doble de su parte.
2. **Una reserva del 30 % para las competiciones de prioridad.** Una búsqueda de un partido fuera de las competiciones de prioridad se para al 70 % del tope del día (motivo `day_reserve`). Los partidos de prioridad (nivel A: grupos 1 a 3 y la Primera A) pueden usar el tope entero. Así la primera pasada de las 00:05 no se gasta el día en partidos menores. Las búsquedas de equipos y jugadores también respetan la reserva.
3. **Aviso del corte por Telegram** (trabajo `exa_cut_check`, cada 30 minutos). La primera vez en el día de Bogotá que el sobre de Exa se cierra para el día (`day_cap`) o para el mes (`month_spent`), te llega un mensaje con:
   - la hora;
   - lo gastado hoy frente al tope, y el mes frente al sobre;
   - los partidos del día que faltan por jugarse y no se investigaron, con competición, equipos, hora, nivel y motivo (hasta 40 con nombre; el resto, contados).

   Llega una sola vez al día.
4. **Informe del día** (desde UX-603, el 30-dic-2026, no llega solo: se abre con el botón «Las búsquedas de ayer» de tu bot). Sale del registro de investigación (`ai.research_coverage`):
   - partidos con cuota e investigados;
   - partidos sin investigar por presupuesto o por tope, con sus nombres;
   - partidos sin pasada y partidos con otros motivos;
   - lo que gastó Exa ese día y lo que habría costado investigar los que faltaron (coste por partido investigado × partidos que faltaron).

   Con esto se puede calcular cuánto presupuesto haría falta para cubrirlo todo.

## Lo que no cambia

- El orden de investigación: nivel A, luego B (primer y segundo nivel, o con seguidores), luego C (con cuota).
- El sobre de Exa (US$ 100 al mes) y el presupuesto de Claude de producción, que son independientes.
- Los dos trabajos solo leen. No llaman a ningún modelo, no cambian ningún presupuesto y solo escriben la fila de su propia ejecución.

## Lo que falta después del despliegue

Subir los topes de partidos por pasada para que el único límite sea el dinero. Hoy son 60 en la primera pasada y 24 en la previa (`FBI_AI_MAX_WEB_FIRST`, `FBI_AI_MAX_WEB_PRE`). Se suben con el kit de Seguridad.

Lo que cuesta en Claude leer las páginas es poco: US$ 0,90 en 7 días por 808 lecturas. Lo que más cuesta subir es el tiempo: la primera pasada de un sábado ya tarda cerca de 1 h 40 min.

## Pruebas

- Unitarias (`test_exa_cuts_ia402.py`):
  - textos de los dos mensajes, lista larga y día sin cortes;
  - el corte se avisa una sola vez al día;
  - el informe del día sale para el día anterior de Bogotá;
  - sin canal no se cuenta nada.
- De integración (`test_budget_v3.py`):
  - la parte del día sigue a sus partidos (30 frente a 10: 2,68 veces la media);
  - mínimo la mitad y máximo el triple;
  - la reserva para lo que no es de prioridad (`day_reserve`).
- De integración (`test_exa_cuts_ia402.py`):
  - el informe del día con las cifras y los nombres;
  - el corte, con los partidos que faltan;
  - una ejecución que avisó es la que cuenta.

## Despliegue

Sin migración ni interruptor nuevo: la parte por partidos y la reserva actúan en la siguiente búsqueda, y los dos trabajos se programan al arrancar el worker. Necesita el canal de Telegram del dueño, que ya está configurado.
