# IA-237 · Registro de cobertura de la investigación (RP-5.3, primer tramo)

Qué es: una tabla nueva que dice, partido por partido y pasada por pasada, si se buscó en la web, cuándo, cuántas búsquedas y páginas, qué
hechos nuevos salieron por categoría y, si no se buscó, por qué. Añade una fila para cada partido con mercado que empezó sin ninguna pasada.
Un informe diario y una ruta privada la leen.

Qué no es: no decide nada. Ningún ciclo, pick, pronóstico ni página la lee, y no cambia qué partidos se investigan ni cuánto se gasta. Tampoco
es todavía la unificación de los dos circuitos ni la lectura de hechos de investigación desde C-06: eso es el segundo tramo de RP-5.3 y depende
de RP-4.1 y RP-5.1.

**Estado a 29-nov-2026: escrito y probado; apagado (`FBI_RESEARCH_COVERAGE`). Nada desplegado, la migración 0186 no está aplicada en producción y
no hay ninguna cifra de producción.**

## Por qué

Saber si un partido se buscó, cuándo y con qué resultado solo se podía reconstruir partido a partido (el diagnóstico de IA-019, bajo demanda).
Y el motivo por el que una pasada **no** buscó era un dato interno de la pasada que se perdía, salvo cuando el partido había pedido
investigación. Nada contestaba «¿qué partidos con mercado se investigaron ayer y por qué no los demás?», y un texto podía decir que hubo
investigación sin nada contra lo que comprobarlo (hallazgos H12 y H33).

## Qué guarda

`ai.research_coverage`, una fila por partido, día y pasada (`first`, `pre`, `final`) o `none` (partido con mercado sin ninguna pasada):

| Columna | Qué es |
|---|---|
| `level` | Nivel del partido en el orden de investigación: A (competición prioritaria), B (primera o segunda división) o C (con mercado) |
| `at` | Cuándo terminó la pasada; en una fila `none`, el saque |
| `searched` | Si la pasada leyó la web: una búsqueda respondida, nueva o de la caché (la misma regla que ve el lector) |
| `searches`, `sources_read` | Búsquedas respondidas y páginas leídas. Páginas vacío = la pasada no las contó; nunca un cero inventado |
| `facts` | Hechos nuevos de la web de esa pasada, por categoría (bajas, alineación, entrenador, noticias…). Lo que la investigación v2 escribe en sombra no cuenta |
| `reason` | Por qué no se buscó; vacío si se buscó |

Solo se añade: la tabla rechaza modificar o borrar, y una fila que se contradiga (buscada y con motivo, `none` buscada…). Es única por partido,
día y pasada, así que escribir dos veces no duplica.

## Los motivos

| Motivo | Cuándo |
|---|---|
| `pasada_sin_busqueda` | La pasada final nunca busca: lee lo que ya hay |
| `sin_cupo` | El partido no tuvo sitio entre las búsquedas del día |
| `cerca_del_presupuesto` | Cerca del tope del día, un partido sin candidata pierde su parte de pago |
| `presupuesto_de_la_pasada` | Se agotó la parte del presupuesto de esa pasada |
| `presupuesto_agotado` | El presupuesto del día no permite buscar |
| `sobre_de_busquedas_agotado` | Se agotó el sobre del buscador (del mes o del día) |
| `busqueda_sin_configurar` | Falta el buscador o el modelo |
| `busqueda_fallida` | El buscador falló o la investigación no pudo correr |
| `motivo_no_registrado` | Pasada anterior al registro (o con él apagado): no guardó su motivo y **no se adivina** |
| `sin_pasada` | Partido con mercado que empezó sin que ninguna pasada llegara a él |
| `aplazado_o_cancelado` | Partido con mercado que, a su hora, ya no se jugaba |

El motivo es siempre una palabra de esta lista, nunca el texto de un error. Una prueba lee las palabras del propio ciclo y falla si aparece una
que el registro no conoce.

## Apagado y encendido

- **Apagado (como nace):** el ciclo escribe exactamente lo de siempre. Ninguna clave nueva en las pasadas, ninguna fila en el registro.
- **Encendido (`FBI_RESEARCH_COVERAGE=on` en el worker):** (1) cada pasada guarda en sus contadores por qué no leyó la web; (2) al terminar
  cada ciclo de análisis se escriben las filas que falten de hoy y de ayer. Si el registro falla, el ciclo sigue y queda marcado como
  parcial con el error; ninguna pasada se pierde.

## El indicador del plan

«100 % de los partidos con mercado tienen fila de cobertura.» El informe y la ruta lo dan para un día: de los partidos con mercado que ya
empezaron, cuántos tienen fila, y la lista de los que no. «Con mercado» es la regla del día de la IA (un consenso de casas dentro de las
36 horas anteriores, en competiciones seguidas), leída en el saque; un partido que tuvo pasada cuenta siempre.

## Cómo se lee

- Informe diario, solo lectura: `python -m scripts.ia_research_coverage [--day AAAA-MM-DD] [--json]` (por defecto, ayer).
- Ruta privada: `GET /api/v1/admin/intelligence/research-coverage?day=AAAA-MM-DD`. Con ella se comprueban los 20 partidos del cierre de la
  pieza: de cada partido, sus pasadas, si se buscó, cuándo, búsquedas, páginas, hechos por categoría y motivos.

## Encenderlo (decisión tuya)

1. Desplegar (la migración 0186 crea la tabla; es aditiva).
2. `FBI_RESEARCH_COVERAGE=on` en el worker, con el kit auditado.
3. Verificación de 24 horas: el informe del día siguiente debe decir que todos los partidos con mercado ya empezados tienen fila; los ciclos
   no deben quedar parciales por `research_coverage`; las filas del día anterior al encendido llevarán `motivo_no_registrado` donde la pasada
   no guardó motivo.
4. Vuelta atrás: quitar la variable. Las filas escritas se quedan (la tabla solo añade) y nada las lee para decidir.

No pregunta nada al proveedor, no busca y no usa IA. Añade una fila por pasada: el mismo orden de tamaño que la tabla de pasadas.

## Límites que conviene saber

1. Al encenderlo se recuperan hoy y ayer. Más atrás no se rellena solo; se puede pedir un día concreto.
2. Los hechos por categoría son los nuevos de origen web de esa pasada: no cuentan los del proveedor ni los ya vistos.
3. Lo que la investigación v2 escribe en sombra no cuenta como hallazgo de una pasada. Sus afirmaciones son filas web de la misma tabla, y el
   registro las deja fuera con la misma pregunta que hace cualquier otro lector de la evidencia: solo cuentan con v2 en `on` **y** su gate en
   PASA. Lo comprueba una prueba con base de datos en los cinco casos (apagada, en sombra, `on` sin gate, gate sin `on` y `on` con gate). La
   fila guarda lo que valía en el momento de escribirse y no se reescribe después.
4. Una búsqueda que lances a mano desde la consola («Ejecutar ahora») no es una pasada: no tiene fila propia en el registro, y los hechos que
   deje fuera de la ventana de una pasada no figuran en los de ninguna.
5. El nivel D (sin mercado) no aparece: el registro es de partidos con mercado.
6. No está probado un ciclo completo con la investigación v2 en modo `on` (hoy está en sombra). En ese modo las búsquedas y las páginas de la
   pasada son las de v2 y el registro las leería igual, pero no lo he comprobado con una prueba.
7. No hay cifras de producción: cuántas filas al día, cuántos partidos sin búsqueda y por qué motivos se sabrá al encenderlo.

## Pruebas

- `tests/unit/test_coverage_registry.py` (48): el interruptor; cada palabra del ciclo y del buscador con su motivo, leídas de su propio
  código; el motivo de una pasada ya guardada; las filas; los hechos de cada pasada por su ventana; la pregunta común al leer la evidencia;
  el día contado; nada lo lee para decidir.
- `tests/integration/test_coverage_registry.py` (10), con base de datos real y tres ciclos reales (primeras pasadas, previas con búsqueda y
  final): apagado no cambia nada; encendido, cada pasada y cada partido con mercado tienen su fila; una búsqueda que falla; un día perdido
  se recupera al siguiente; quién cuenta como partido con mercado; lo que v2 escribe en sombra no es un hallazgo de la pasada; el escritor
  no duplica y la tabla rechaza cambios y filas contradictorias; un fallo del registro no para el ciclo; la ruta privada (403 a un lector)
  y el informe.
- 30 mutaciones del código, una a una. Las pruebas detectaban 24 de las 26 primeras; las dos que sobrevivían (no guardar el motivo del
  buscador; una segunda escritura que diera error en vez de dejar la fila) tienen ahora su prueba. Las cuatro últimas son de la pregunta
  común, y cada una la detecta por sí sola la prueba con base de datos. Detectan las 30.
- La batería completa encontró un fallo de la primera versión que las pruebas de la pieza no veían: el registro leía la tabla de evidencias
  sin la pregunta común, así que habría contado como hallazgos lo que la investigación v2 escribe en sombra. Lo paró la guarda estructural
  de los lectores de la evidencia. Está corregido, y el registro figura como lector en la guía de la fase 2 (`IA_FASE2.md`, sección 5).
