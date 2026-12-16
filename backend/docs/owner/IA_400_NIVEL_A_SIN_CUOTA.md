# IA-400 · Un partido de prioridad se investiga aunque todavía no tenga cuota

*Intelligence, 16-dic-2026. Orden del dueño del 15-dic: «primero tienes que mirar los partidos del día … y ahí sí hacer el análisis de cada uno»; «enciéndelo todo ya».*

## Qué pasaba

La investigación solo trabajaba con los partidos del día que ya tenían cuota. Un partido sin cuota no tenía pasadas ni búsqueda, ni el día del partido ni la víspera. Pasaba también en los partidos de prioridad, aunque el orden de investigación aprobado (D1) dice que el nivel A se investiga «con o sin mercado».

El caso que lo destapó: la final de la Primera A, Bucaramanga – Santa Fe (16-dic, 19:30 de Bogotá). A las 23:50 UTC del 15-dic no tenía ninguna cuota del proveedor. Sin este cambio no se habría buscado nada de ella.

## Qué hace

Con el orden de investigación encendido (`FBI_AI_RESEARCH_ORDER=on`, encendido el 15-dic), un partido de nivel A recibe sus pasadas aunque no tenga cuota. El nivel A son los grupos 1 a 3 y la Primera A de Colombia. Las pasadas son la primera del día, la previa y la final, y la búsqueda de la víspera.

- `fbi.ai.day.due_passes` acepta `also`: los partidos que reciben pasadas aunque no tengan mercado. El ciclo le pasa el nivel A (`cycle._level_a`).
- El universo del día del ciclo incluye esos partidos.
- `eve_research.eligible(need_market=False)`: la búsqueda de la víspera ya no exige cuota para el grupo 1 y la Primera A.

## Lo que no cambia

- Con el orden apagado, todo sigue como estaba.
- Un partido sin cuota de una competición que no es de prioridad sigue sin investigarse.
- Los picks no cambian: sin cuota no hay candidato, y la cuenta de pasadas de los picks (`picks.daily`) sigue mirando solo los partidos con mercado.
- El sobre de Exa, la parte diaria y los presupuestos se comprueban igual en cada pasada.

## Cuánto mueve

En los 14 días anteriores (planes de día de producción), 1 partido de nivel A abrió su día sin mercado (Rayo Vallecano – Athletic, 9-dic). En el plan preparado del 16-dic, 1 de los 2 partidos de nivel A: la final. Son unos céntimos al mes del sobre de Exa.

## Pruebas

- Unitaria (`test_eve_research.py`): sin precio, el grupo 1 y la Primera A entran en la víspera solo con el orden encendido; un partido de Brasil sigue fuera.
- De integración (`test_level_a_without_market_ia400.py`):
  - la final sin cuota recibe su primera pasada solo con `also`;
  - un partido con cuota recibe su pasada igual que antes;
  - un partido sin cuota y sin prioridad sigue sin pasada.
- Pasan también las pruebas del ciclo, la víspera, la cobertura, el orden de investigación y la decisión.

## Despliegue

Sin interruptor ni migración. Actúa en el siguiente ciclo después del despliegue, porque el orden de investigación ya está encendido.
