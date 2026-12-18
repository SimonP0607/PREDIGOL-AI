# IA-481 · Cómo se le pregunta a Exa: los párrafos que hablan de bajas, no el principio de la página

*Intelligence, 18-dic-2026. Orden del dueño del 18-dic: aprovechar mejor Exa, repartir el tipo de búsqueda según el partido y enseñar el resultado del laboratorio.*

## Qué se hacía

Una sola forma de preguntar para todos los partidos: búsqueda `auto`, 8 resultados y los primeros 2.000 caracteres de cada página. Si la página nombraba las bajas en el octavo párrafo, Claude no las leía.

## La prueba

- 30 partidos ya jugados entre el 15 y el 18-dic: 10 con un club grande, 10 de ligas profesionales (nivel 2 de la base), 10 de ligas con poca prensa (niveles 3 y 4).
- La misma pregunta que hace producción, con fecha tope 90 minutos antes del pitido: nada publicado después.
- Las páginas las leyó el extractor de producción (`extract-v1`), con la clave y el presupuesto del laboratorio.
- Cada jugador que salió como «baja» se comparó con la convocatoria confirmada del partido (titulares y banquillo).

| Forma de preguntar | Bajas ciertas | Dijo baja y fue titular | Dijo baja y fue al banquillo | Sin comprobar | Partidos sin ninguna baja cierta | Exa | Claude |
|---|---|---|---|---|---|---|---|
| 1. La de hoy: `auto`, principio de la página | 116 | 1 | 7 | 44 | 9 de 30 | US$ 0,21 | US$ 0,049 |
| 2. `auto` + párrafos elegidos | 131 | 1 | 9 | 48 | 7 de 30 | US$ 0,21 | US$ 0,045 |
| 3. `deep` + 3 preguntas más + párrafos elegidos | 140 | 6 | 8 | 61 | 5 de 30 | US$ 0,36 | US$ 0,050 |
| 4. `lite` + párrafos elegidos | 141 | 4 | 8 | 49 | 8 de 30 | US$ 0,12 | US$ 0,048 |
| 5. `deep`, la lista la escribe Exa (sin Claude) | 173 | 5 | 6 | 33 | 1 de 30 | US$ 0,36 | US$ 0 |

Por grupo (bajas ciertas / dijo baja y fue titular):

| Forma | Club grande | Liga profesional | Poca prensa |
|---|---|---|---|
| 1. La de hoy | 53 / 0 | 30 / 0 | 33 / 1 |
| 2. `auto` + párrafos | 62 / 0 | 38 / 0 | 31 / 1 |
| 3. `deep` + párrafos | 63 / 1 | 50 / 3 | 27 / 2 |
| 4. `lite` + párrafos | 59 / 1 | 44 / 2 | 38 / 1 |
| 5. `deep`, lista de Exa | 59 / 1 | 66 / 3 | 48 / 1 |

Cómo leerla:

- «Sin comprobar»: el nombre no está en la plantilla que guarda la base; puede ser una baja real o un nombre mal escrito.
- «Dijo baja y fue titular» no siempre es un invento: Romanczuk (Jagiellonia) salió como baja en las cinco formas y jugó; la prensa lo daba fuera.
- Es una sola pasada por partido y 30 partidos: las diferencias de 1 a 6 casos no bastan para una regla fina.
- El coste de Claude es solo el de leer las páginas: US$ 0,0016 por partido. Leer lo que trae Exa no es lo caro.
- Exa cobró US$ 0,007 por búsqueda `auto`, 0,012 por `deep` y 0,004 por `lite`. El sistema apunta 0,015 por búsqueda: su cuenta de Exa va por encima de lo que Exa dice cobrar. Queda por confirmar con la factura.

Guion y resultados partido a partido: en el servidor, `/root/labtools/ex481.py` y `/root/labtools/ex481_r1.out`. Gasto de la prueba: US$ 1,26 de Exa y US$ 0,19 de Claude (presupuesto del laboratorio).

## Qué gana

- **Forma 2 para todos los niveles.** Más bajas ciertas que hoy (131 contra 116), el mismo único titular mal dado, el mismo precio y un 22 % menos de texto para Claude.
- **Forma 4 en la pasada de la mañana de las ligas con poca prensa** (niveles C y D). Ahí encontró más (38 contra 33), con el mismo titular mal dado y un 43 % menos de coste en Exa. `lite` no trae páginas en el momento, y eso no se puede medir repitiendo partidos pasados: antes del partido esas ligas se buscan con la forma 2.
- **`deep` con lectura de Claude (forma 3) no gana su precio**: cuesta un 71 % más y dio por baja a 6 titulares.
- **`deep` con la lista hecha por Exa (forma 5) es la que más encuentra** y deja 1 partido sin nada donde hoy quedan 9. No se enciende todavía: cada noticia tiene que llevar su fuente y su fecha, y pasar las mismas pruebas de seguridad que el extractor. Es el siguiente trabajo, en sombra y para el nivel A.

## Qué cambia en el código

- `fbi.analyst.search`: `SearchPlan` (tipo de búsqueda, párrafos elegidos con una guía, preguntas adicionales, antigüedad máxima de la página, fecha tope). Sin plan, la petición es la de siempre, byte a byte.
- `fbi.ai.collectors`: `plan_kind(nivel, pasada)` y `plan_of`. `collect_web(plan=…)` solo cambia la búsqueda que construye él mismo.
- La pasada anota `web_plan_auto_hl` o `web_plan_lite_hl` cuando la usa.

## Lo que no se pudo medir

- La frescura (`maxAgeHours`: volver a traer la página si la copia es vieja). Un partido pasado se leería con la página de hoy. La opción está escrita y no se usa.
- Lo que una página cambió después del partido conservando su fecha de publicación.

## Despliegue

Sin migración. Interruptor `FBI_EXA_PLAN`: ausente o cualquier otra palabra, la búsqueda de siempre; `level`, la forma por nivel. Nace apagado; el worker necesita reinicio. Una búsqueda guardada en caché con la forma anterior sigue valiendo hasta que caduca (4 o 24 horas).
