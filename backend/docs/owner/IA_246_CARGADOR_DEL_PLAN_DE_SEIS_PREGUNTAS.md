# IA-246 · De dónde saca sus datos el plan de seis preguntas, y el informe que lo mide (RP-7.1, segundo tramo)

Qué es: la pieza que alimenta el plan de seis preguntas (IA-245) con los datos reales de cada partido, leídos de la base, y una orden de solo
lectura que dice, para los partidos con mercado que quedan por jugar, cuántos tienen su plan, qué respuestas quedan vacías y con qué
palabra, y cómo se reparten los niveles de evidencia.

Qué no es: no escribe ningún texto, no guarda ningún plan, no decide ni recomienda nada y no cambia ninguna cifra. Nada de producción lo
llama todavía: solo la orden del informe.

**Estado a 30-nov-2026: escrito y probado en local; sin subir y sin desplegar; no hay ninguna cifra de producción.** Sin interruptor, sin
migración, sin contrato y sin ruta.

## De dónde sale cada cosa

Cada dato se lee de su dueño y tal como estaba en el momento del plan. Lo que falta no se rellena: queda anotado con su motivo y el plan lo
dice con su palabra.

| Parte del plan | De dónde se lee | Si falta |
| --- | --- | --- |
| El contexto (qué se juega cada uno, quién falta, las noticias) | El plan actual de la crónica, construido desde el paquete del partido, **sin cifras**: la cifra viaja con la selección, así el contexto no cambia cuando cambia una cifra | Un partido sin paquete tiene igualmente su plan: sin hechos de contexto, y lo dice |
| Las estadísticas | Los hechos citables (RP-6.2) de **dos documentos por equipo**: toda la temporada, y la temporada en la sede de este partido (el local en casa, el visitante fuera) | Sin documento, o con uno posterior al momento pedido, no hay estadísticas, y lo dice |
| La selección | Según un **modo explícito**, que queda escrito en el plan (ver abajo) | Si los modelos no dan cifra, no hay selección y el plan describe el partido |
| El precio | Los precios en vigor del partido, con las mismas reglas del tablero de precios: un precio por casa, cuota justa solo con tres casas, antigüedad en minutos | Sin precios, o si la selección no se cotiza, «sin precio» |
| Si se buscó en la web | El registro de la investigación (RP-5.3), tal como estaba en ese momento | Sin fila en el registro, «sin registro»: nadie lo anotó, y no se cuenta como búsqueda |
| La decisión | Ninguna: es la lectura informativa | No recomienda nada |

## Tres decisiones de esta pieza, escritas antes de mirar ningún dato

1. **Dos documentos por equipo, y no las ventanas cortas.** Los documentos de «últimos 5, 10 y 20» existen y no se leen. Cinco partidos
   llegan a 2 errores estándar por azar con demasiada facilidad, y cada lectura adicional de la misma tendencia es otra oportunidad de que
   una salga «fuerte». Con datos de producción delante se podrá revisar.
2. **El modo por defecto de la selección es «el resultado más probable del partido»**: de local, empate y visitante, el que más probabilidad
   tiene según la cifra única. Solo si están los tres. Un empate entre dos se resuelve por el orden local, empate, visitante. No mira ningún
   precio y no dice que la selección tenga valor. Los otros dos modos son «ninguna» y «la selección pedida». **Cuál usa la lectura que ve
   el lector es tu decisión** (es la segunda de las dos definiciones que te pedí confirmar en IA-245): con este informe tendrás delante cómo
   sale cada modo.
3. **Un precio posterior al momento del plan no se lee.** Los precios en vigor son los de hoy. Si alguno de los que forman el consenso entró
   en vigor después del momento pedido, la referencia no se da y la nota lo dice. Lo mismo el registro de búsqueda: una fila de una pasada
   posterior, o escrita después, no se lee.

## Lo que depende de algo que está apagado

- **La búsqueda web.** El registro de la investigación (IA-237) está sin desplegar y apagado; encenderlo es una autorización tuya que sigue
  pendiente. Hasta entonces todos los planes dirán «sin registro» y ninguno tendrá el apoyo de «búsqueda». No se suple con otra fuente: el
  plan maestro pide que un texto pregunte al registro antes de decir que un partido se investigó.
- **Los hechos estructurados de contexto** (RP-4.1, RP-4.2 y RP-4.4) siguen apagados: el contexto es el que el plan actual ya admite.

## Cómo se lee

```
python -m scripts.ia_content_plan [--days 2] [--at 2026-12-01T12:00:00+00:00] [--focus resultado_mas_probable|ninguna] [--json]
python -m scripts.ia_content_plan --fixture 48211 [--market 1X2 --selection Home [--line 0]]     # un partido, para verlo entero
```

Abre la base en modo de solo lectura. La primera forma mira los partidos con mercado que quedan por jugar hoy y mañana y dice:

- cuántos tienen plan (el indicador de la ficha: todos) y, si alguno no se pudo construir, cuál y con qué error;
- **cómo se reparten los niveles de evidencia** (alta, media y baja), qué apoyos tienen los planes y cuántos tienen un dato contrario tan
  fuerte como lo mejor a favor. Es lo primero que hay que mirar antes de usar el nivel para nada, y no mira ningún resultado;
- cuántos planes tienen una selección con cifra que se puede enunciar, cuántos la tienen sin cifra enunciable (la cifra en bruto del modelo)
  y cuántos no tienen selección;
- las seis respuestas: cuántas tienen contenido y cuántas quedan vacías, con cada palabra;
- de dónde salió el contexto (con paquete o sin él), y qué dio cada uno de los cuatro documentos de estadísticas.

La segunda forma enseña el plan de un partido con sus hechos y con las notas de lo que se leyó y lo que faltó. `--fixture` es el
identificador interno del partido.

## Límites que conviene saber

1. **El precio es el de ahora.** Para un momento pasado el plan no reconstruye el tablero de entonces: si los precios cambiaron después,
   dice que no hay referencia. El informe está pensado para correr «ahora».
2. **Los planes no se guardan.** Cada vez que se pide, se construye. Dos lecturas con los mismos datos dan el mismo plan y la misma huella.
3. **«Partidos con mercado»** son los del día de análisis con un consenso de las casas en las últimas 36 horas, la misma regla que usa el
   ciclo de investigación.
4. **El coste por partido es de unas decenas de lecturas.** No hay ninguna llamada a un modelo. El tiempo real en producción no lo sé: lo
   dirá la primera corrida.
5. **No hay ninguna cifra de producción.** No sé cuántos partidos tienen paquete, documentos, cifra o precio a la vez, ni cómo salen los
   niveles.

## Lo que sigue en RP-7.1

Subirlo, desplegarlo y correr el informe en producción. Con esa lectura: confirmar o corregir contigo el nivel de evidencia y el modo de la
selección, y revisar los 50 planes que pide la ficha. Después, RP-7.2: la lectura rápida de cuatro líneas por plantilla.

## Pruebas

- **41 casos de prueba nuevos: 24 de unidad y 17 con base de datos real.** Los de base usan una temporada de noventa partidos escrita
  por la pasada nocturna real de estadísticas, y un partido con su paquete, sus noticias y sus pronósticos reales. Comprueban, entre otras
  cosas: que las victorias que cita el plan de cada equipo, en total y en su sede, son las que salen de contar los partidos en las tablas;
  que no se lee ningún documento de las ventanas cortas ni de la otra sede, aunque existan; que un documento escrito después del momento
  pedido no se lee; que **el precio del plan es, selección a selección, el que da el tablero de precios** para los mismos precios en vigor,
  con tres casas y con dos; que una fila del registro de búsqueda posterior al momento pedido no se lee; que el contexto de un partido con
  paquete es el del plan actual y nunca trae el motivo médico de una ausencia; que el informe cuenta solo los partidos con mercado que
  quedan por jugar y nombra el que no se pudo construir; y que todo corre dentro de una transacción de solo lectura.
- **78 cambios deliberados del código, uno a uno: las pruebas detectan los 78**, cada uno con el nombre de la prueba que lo ve. Los 56 del
  cargador se detectan con las pruebas de unidad; repetí 41 (las reglas de lectura, de fuga y del informe) dejando solo las pruebas con base
  de datos: sobrevivían cinco. Cuatro tienen ahora su comprobación con base de datos; el quinto solo se ve en las de unidad, porque no deja
  rastro en la base (leer la cifra cuando no se pide selección).
- **Batería completa del backend en local, como la corre el CI, sobre el commit `d7b77a65`: 21.547 pruebas pasan, 40 se saltan y ninguna
  falla.** Son 41 más que en el árbol de IA-245: exactamente los 41 casos nuevos. Pasó entera a la primera.

**Todo es evidencia local. No hay ninguna cifra de producción.**
