# IA-241 · Los hechos que la IA lee en la web, bajo el esquema único (RP-4.1)

Qué es: lo que la IA extrae de la web para cada partido (bajas, dudas, regresos, noticias del equipo) puede escribirse ahora bajo el esquema
único de un hecho de contexto (`context-fact-v1`), igual que ya pueden los reportes del proveedor desde IA-223. Tiene **un interruptor
propio, `FBI_CONTEXT_FACT_SCHEMA_WEB`, apagado de nacimiento**, y una vista previa de solo lectura para saber cuánto cambiaría antes de
encenderlo.

Qué no es: no cambia qué se busca, qué páginas se leen ni qué se extrae de ellas. No cambia el estado de ningún hecho ni lo que ve el paquete
de un partido. No toca ninguna fila ya guardada. No toca el extractor en cuarentena ni la investigación v2, que son otros escritores. Y no es
el interruptor de los hechos del proveedor (`FBI_CONTEXT_FACT_SCHEMA`): cada uno se enciende por separado.

**Estado a 30-nov-2026: escrito y probado en local; sin desplegar; apagado; no hay ninguna cifra de producción.** Encenderlo lo decides tú;
aprobar el plan general no lo enciende.

## La regla: completo, o como antes

Con el interruptor encendido, cada hecho que el extractor saca de una página se escribe de una de dos maneras:

1. **Bajo el esquema**, si tiene los siete atributos: la fuente (su nombre y su dirección), la fecha de la fuente, de quién habla (el partido
   y el equipo), el estado (lo pone siempre el servidor), hasta cuándo vale (hasta el saque del partido), la evidencia (la frase y la
   dirección) y a quién afecta (local o visitante).
2. **Como siempre**, si le falta alguno. No se pierde ningún hecho y no se rellena ningún atributo con una suposición.

Cuatro precisiones:

- **La fecha de la fuente es la de la página, nunca la del momento en que la leímos.** Es la diferencia con el proveedor: su respuesta es su
  propia fecha; el momento en que leemos una página no es el día en que la página lo dijo. Una página sin fecha se escribe como siempre.
- **Una fecha posterior a la lectura no cuenta como fecha.** El almacén nunca guarda una fecha así, y la base de datos rechaza un hecho bajo
  el esquema sin fecha. Lo comprobé con una prueba: sin esa regla, una página con la fecha adelantada habría parado la pasada a la mitad.
- **Una historia que ya tenía filas de antes se queda como estaba** hasta que termina (las historias de la web son por partido). Es la misma
  regla que la del proveedor.
- **Las mismas palabras nunca se guardan dos veces.** Una historia escrita bajo el esquema puede recibir después una página sin fecha, que se
  escribe como siempre; desde ese momento la historia tiene filas de las dos formas. Si entonces se vuelve a leer la página que ya estaba bajo
  el esquema, se reconoce ahí y no se escribe una segunda vez. Este caso no lo cubría la regla del proveedor (allí no puede darse) y tiene su
  propio resultado en los recuentos (`already_stored`).

La fecha de la página es la que v1 ha guardado siempre: la que da el buscador o, si no la da, la que el extractor leyó en la página. El
esquema no la vuelve a comprobar.

## Qué cambia en una fila bajo el esquema

Cuatro columnas que antes iban vacías (la marca del esquema, el lado, la vigencia y la clase de fuente) y, por eso, su huella. **Nada más.**
Lo comprobé leyendo las mismas páginas dos veces, apagado y encendido: todas las demás columnas dicen lo mismo, el servidor decide los
mismos estados y el paquete enseña lo mismo.

La fila sigue en la primera vía (no lleva sujeto tipado): la decide v1 y el paquete la muestra como siempre. La investigación v2 no la lee
como suya.

Un efecto que miré aparte: la clase de fuente es una columna que lee el motor de evidencia (en sombra), y hay una regla suya que esa clase
podría mover. Comprobé con todos los dominios de las listas que no la mueve en ningún caso: un medio que la clase llama «fiable» ya está en
las listas, y las listas se consultan antes.

## La vista previa (antes de encender)

El recolector de la web no se puede repetir en seco: buscaría y llamaría a un modelo. La vista previa recorre los hechos web que v1 **ya
guardó**, historia por historia y en el orden en que se escribieron, con la misma regla del escritor:

```
python -m scripts.ia_fact_schema_preview --web [--days 7] [--json]
```

Abre la base en modo de solo lectura y lee qué atributos tiene cada fila, nunca su texto. Dice:

- cuántas filas web hay en la ventana y cuántas juzga (las de v1 sin esquema); las que ya están bajo el esquema y las de otro escritor se
  cuentan aparte;
- **cuántas están completas** y qué les falta a las demás (lo esperable es la fecha de la página);
- **dos lecturas, que no se suman**: «encendido al empezar la ventana» (toda historia que ya existía cuenta como historia de antes) y
  «encendido desde siempre» (cómo quedaría la misma ventana cuando las historias de antes hayan terminado). La segunda es la que dice a
  dónde llega; la primera, cómo serían los primeros días;
- el reparto por tipo de hecho.

La cifra que importa para decidir es la parte completa. Si casi ninguna página trae fecha, encender cambia poco y lo que hay que arreglar
es la fecha, no el interruptor.

## Cómo se enciende y qué mirar después

1. Desplegar esta pieza (apagada no cambia nada).
2. Correr la vista previa en producción y leer la parte completa.
3. Si decides encenderlo: `FBI_CONTEXT_FACT_SCHEMA_WEB=on` en el entorno del trabajador y reiniciarlo. Ese paso es de Infra con tu
   autorización; yo no lo hago.
4. Cada pasada que lee la web anota desde entonces cómo escribió sus hechos: `web_fact_new_story`, `web_fact_same_story`,
   `web_fact_old_story`, `web_fact_incomplete` y `web_fact_already_stored`. Apagado no anota nada.

## Vuelta atrás

Apagar el interruptor y reiniciar el trabajador. Lo escrito bajo el esquema se queda como está: son filas válidas de la primera vía.

Un límite que conviene saber: apagado, el escritor no mira cómo está guardada una historia. Si después de apagar se vuelve a leer una página
que estaba guardada bajo el esquema y el extractor da la misma frase, se guarda otra fila con las mismas palabras. Una página no se vuelve a
leer para el mismo partido hasta pasados siete días, así que es raro; y no cambia ningún estado, porque un mismo medio cuenta una sola vez.
Pero el paquete de ese partido enseñaría la frase dos veces. Lo mismo vale para el interruptor del proveedor.

## Límites

1. No hay cifras de producción. Qué parte de los hechos web trae fecha se sabrá al correr la vista previa.
2. La vista previa juzga lo ya guardado con la regla de hoy. No sabe qué habría extraído el modelo otro día.
3. Con el extractor en modo `quarantine` o con la investigación v2 encendida del todo, v1 no escribe hechos web y este interruptor no hace
   nada. Según el registro de sombras (`docs/intelligence/SOMBRAS.md`, leído en el servidor el 26-nov-2026) los dos están en sombra, así que
   v1 es quien escribe.
4. RP-4.1 sigue **parcial**: quedan sin migrar el extractor en cuarentena y lo que escribe la investigación v2, y falta encender y medir en
   producción que todo hecho nuevo queda completo.

## Pruebas

- `tests/unit/test_web_fact_writer.py` (21): el interruptor es propio y solo lee `on`; cada recolector lee el suyo; la regla entera, caso a
  caso; apagado no hace ni una pregunta a la base; la fecha de la página y la del proveedor; fecha posterior a la lectura; lo que no se puede
  completar pasa sin cambios; historia de antes; lo ya guardado bajo el esquema; la clase de fuente no mueve el nivel del motor de evidencia;
  la vista previa (lo que falta, las dos lecturas, el orden de cada historia, el texto) y que no decide ni escribe nada.
- `tests/integration/test_web_fact_schema_writer.py` (13), con base de datos real, el recolector real y el ciclo real: apagado escribe la
  fila y la huella de siempre; encendido añade sus atributos y nada más (columna a columna, estados y paquete); la fila la lee v1 y no la
  investigación v2; la fecha que leyó el extractor; fecha posterior a la lectura (y que la base la rechazaría); historia de antes; las mismas
  palabras nunca dos veces; los recuentos de la pasada solo con el interruptor encendido; la vista previa sobre lo guardado, en una
  transacción de solo lectura, con las historias enteras y los bordes de la ventana; la orden de punta a punta, con su conexión de solo
  lectura.
- 75 mutaciones del código, una a una. En la primera vuelta las pruebas detectaban 71 de 73: sobrevivían dos de la vista previa (leer una
  historia más allá del final de la ventana, y tomar por fuente un nombre en blanco). Tienen ahora su prueba, añadí otras dos mutaciones y una
  prueba de que la conexión de la orden no puede escribir. Detectan las 75.
