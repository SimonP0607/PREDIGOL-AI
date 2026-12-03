# IA-263 · Noticias: decir exactamente por qué un partido aún no tiene noticias

Primera parte de la entrega C del encargo del 3-dic-2026 (investigación de noticias). La segunda parte (ampliar cobertura y adelantar la búsqueda) necesita una decisión de presupuesto del dueño: ver «Diagnóstico» más abajo.

## Diagnóstico del caso Tottenham–Fulham (3-dic, 20:00 UTC)

Medido en producción el 3-dic a las 04:38 UTC con el diagnóstico del dueño (`/admin/…/news-diagnosis`): el partido **está en la cobertura garantizada** (grupo 1, Premier League), tiene mercado y el presupuesto de Exa lo permite. No tenía noticias porque **su día aún no había abierto**: el circuito busca noticias solo **el día del partido**, desde las 00:05 de Bogotá (05:05 UTC). Las previas de Opta, Dave.Sport, el club o DAZN de la captura se publicaron el día anterior. No es un fallo de nombres, filtros ni lectura: es el horario.

## Cobertura real (191 partidos seguidos del 30-nov al 2-dic)

| Veredicto | Partidos | % |
|---|---:|---:|
| Buscados | 77 | 40 % |
| Fuera de la cobertura garantizada y sin hueco ese día | 103 | 54 % |
| Cerca del límite de presupuesto | 5 | 3 % |
| Sin mercado | 6 | 3 % |

La cobertura garantizada son los grupos 1–3 del dueño (Champions y las seis grandes ligas europeas, copas continentales, selecciones). El resto solo se busca si queda presupuesto ese día. Ejemplos: Serie A de Brasil 0 de 10, Copa del Rey 7 de 22, Primera División de Bolivia 0 de 6, Premiership de Escocia 0 de 6, Primera A de Colombia 0 de 4, MLS 0 de 2, Coppa Italia 0 de 2.

**El límite es el presupuesto**: Exa tiene 35 US$ al mes. En noviembre se gastaron 33,60 US$ en 1.036 partidos (≈ 0,035 US$ por partido; ~2,3 búsquedas cada uno). Cubrir los ~50 partidos diarios que hoy quedan fuera costaría ≈ 1,75 US$ al día más (≈ 52 US$ al mes). Adelantar una búsqueda de previa la víspera para el grupo 1 costaría ≈ 0,5 US$ al día.

## Qué cambia en este PR

Al lector, «Aún no se ha buscado ninguna noticia de este partido. Buscamos el día del partido» se decía **también** de los partidos que ese día no entran en la cobertura y que nunca se buscarían. Ahora la respuesta (`search.plan`) dice exactamente por qué:

- `scheduled`: se buscará, con la hora (`planned_from`): «La búsqueda empieza el …».
- `outside_coverage`: hoy no entra en la cobertura diaria; la lectura con los datos del partido sigue disponible.
- `budget`: el presupuesto de búsquedas del mes está agotado o casi.
- `no_market`, `not_tracked`, `kicked_off`.

Sale del mismo diagnóstico que ve el dueño (una sola regla). Si ese diagnóstico no se puede leer, la respuesta queda como antes: nunca rompe las noticias. Contrato compatible (dos campos opcionales).

## Pruebas

Con base real: un partido no buscado dice por qué y solo promete búsqueda cuando la hay; un fallo del diagnóstico no rompe las noticias. Web: cada motivo con su frase y una API antigua conserva la de siempre (2.825 pruebas web).

## Vuelta atrás

Revertir el PR.
