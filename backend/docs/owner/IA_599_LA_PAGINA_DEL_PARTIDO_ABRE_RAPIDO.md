# IA-599 · La página del partido abre rápido también para el primero que la abre

**Estado (27-dic-2026): solo código. Sin migración y sin interruptor. No cambia nada de lo que se dice: cambia lo que tarda.**

## Lo que se vio

Al preparar la probabilidad al lado de cada cuota se midió cada parte de la página de un partido grande (Crystal Palace – Arsenal, 76 mercados y 36 noticias):

| Parte | Quien la abría primero esperaba | Por qué |
|---|---|---|
| Noticias | 4,5 segundos | «Sin noticia nueva» (IA-572) comparaba cada frase escrita de los dos equipos con sus dos plantillas y volvía a preparar los mismos nombres 342.000 veces |
| Qué datos hay (`availability`) | 3 segundos | Por cada una de las 500 selecciones se juntaban de nuevo todas las cuotas del partido |
| El primer partido abierto tras un despliegue | 1,6 segundos más | Los clásicos, las palabras de las rondas y los nombres de los medios se leían con la primera visita |

La respuesta se guarda después, cinco minutos en Noticias y uno en la otra: con pocos lectores, casi todos eran «el primero».

## Lo que cambia

- La clave de un nombre se calcula una vez y se guarda (`fbi.people.identity.names`). Un texto largo no es un nombre y no se guarda.
- Al buscar a quién nombra una frase solo se mira a quien tiene alguna palabra en ella (`fbi.ai.mentions`). Quien no comparte ninguna no puede estar nombrado.
- Las cuotas de un partido se juntan una vez, y lo que implica cada mercado se calcula una vez (`fbi.coverage.resolve.Priced`).
- El servidor lee esos tres archivos al arrancar, como ya hacía con los reglamentos (`fbi.api.warm.read_words`).

## Comprobado (27-dic-2026, en el servidor, sin escribir)

| Qué | Antes | Ahora |
|---|---|---|
| A quién se refieren 3.596 bajas de 647 partidos | 28,8 s | 1,3 s, y las 3.596 respuestas iguales |
| Disponibilidad de 14 partidos, de media | 500 ms | 105 ms, y las 14 respuestas iguales |
| Noticias de esos 14 partidos, de media | 269 ms | 177 ms, y las 14 respuestas iguales |

La misma búsqueda de nombres la hace el trabajo que lee la prensa: también él gasta menos.
