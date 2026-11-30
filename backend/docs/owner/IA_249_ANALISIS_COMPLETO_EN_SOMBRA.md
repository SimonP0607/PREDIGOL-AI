# IA-249 · El análisis completo de un partido, en sombra (RP-7.3, segundo tramo)

Qué es: el trabajo del worker que escribe el análisis de seis apartados (`analysis-v1`, IA-248) con el modelo pequeño sobre partidos reales y
guarda lo que sale, sin enseñarlo a nadie. Es lo que permite medir lo que el plan aprobó medir: qué parte de los análisis sale completa, qué
frases se quitan y por qué, si los dos idiomas dicen lo mismo y cuánto cuesta.

Qué no es: no lo lee ningún lector, ningún pick, ninguna decisión ni ninguna probabilidad; no cambia la crónica actual (`chronicle-v4` y
`user-narrative-v3` siguen como están) y **nace apagado**.

**Estado a 30-nov-2026: escrito y probado en local; sin subir y sin desplegar; ningún análisis escrito por un modelo real ni con datos de
producción.** Con migración (0187), un interruptor nuevo (apagado), un trabajo del worker y un informe por línea de órdenes. Sin contrato, sin
ruta y sin pantalla.

## Cómo funciona

- **Interruptor `FBI_ANALYSIS_V1`**: `off` (por defecto y cualquier otra palabra) no lee nada, no llama a nada y no gasta nada; `shadow` hace
  que cada hora (`FBI_ANALYSIS_V1_MINUTES`, mínimo 10) el worker tome los partidos que PrediGol Intelligence ya analizó y que juegan dentro de
  un día (o empezaron hace menos de dos horas). **No lo enciendo yo: es tuyo, y se enciende en el servidor con el kit auditado.**
- **Solo partidos de nivel A o B** de la investigación (`fbi.ai.research_order.level_of`): tus competiciones prioritarias, la Primera A de
  Colombia, el resto de las ligas de nivel 1 y 2. Los otros no se investigan y su plan no tendría nada que redactar un modelo. El mercado no
  se mira aquí, así que un partido que solo sube de nivel por seguidores no entra todavía.
- Por partido: el plan de seis preguntas (`content-plan-v2`, `plan_v2_inputs.load`), las afirmaciones de **todas** las noticias del plan (solo
  mientras su fila tenga el hash de contenido que vio el plan) y `analysis.write`: hasta dos llamadas cortas (por qué importa, qué puede salir
  mal) y una de traducción, cada frase comprobada. Tiempo real, sin cola de lotes: el volumen de la sombra no lo justifica.
- **Un intento por entrada.** El mismo plan con las mismas afirmaciones no se pregunta dos veces, ni siquiera si el primer intento falló (un
  proveedor que rechaza un plan no se paga cada hora). Como mucho tres intentos al día por partido y seis partidos por pasada.
- **Dinero.** Tope de **US$ 4 a la semana** (`WEEK_CAP_USD`; `FBI_ANALYSIS_V1_WEEK_USD` solo puede bajarlo): lo gastado en los últimos siete
  días bajo `analysis-` más la estimación de las llamadas del partido (duplicada, por ser tiempo real) tiene que caber. Además tiene capacidad
  propia en el presupuesto por capacidad (`analysis_v1`, producción): **US$ 16 al mes, cifra mía** (cuatro semanas de tope semanal); avisa al
  80 % y el trabajo deja de pedir al 95 % con las llamadas siguientes contadas. Un mes que no se puede leer lo detiene. Después decide el
  presupuesto de Intelligence en cada llamada, como siempre. La suma declarada de producción pasa de US$ 46,90 a US$ 62,90 de los 185.
- **Qué escribe**: solo `ai.analyses` (solo añade: el UPDATE y el DELETE los rechaza la base): el plan, su hash y el de la entrada, el nivel,
  el resultado (`complete`, `incomplete` o `failed`), el análisis en los dos idiomas, por qué no está completo, las frases quitadas con su
  motivo, las medidas, el número de llamadas, las filas del libro de uso de cada llamada y el coste. Nada de Intelligence: ni paquete ni estado
  ni decisión ni pick.
- **Estados.** `complete`: los seis apartados con texto en los dos idiomas y todo lo obligatorio dicho. `incomplete`: dice dónde falta
  (nunca se rellena). `failed`: ninguna llamada dio respuesta; no hay análisis. Además `analysis.check` contrasta cada análisis con su plan y lo
  que encuentra queda en las medidas.
- Las llamadas llevan el propósito `match_brief` y las versiones de petición `analysis-section-v1` y `analysis-translation-v1` en el libro de
  uso; el panel de costes por capacidad las reconoce por ellas.

## Cómo se mide

`python -m scripts.ia_analysis report [--days 7] [--json]` (solo lectura): intentos por resultado y por nivel, parte de análisis completos
(el plan pide 98 % o más; con menos de 30 intentos la cifra se imprime como descripción de esos intentos, nunca como veredicto), frases
quitadas y por qué, apartados que no salieron enteros, igualdad de los dos idiomas, lo que halló `check`, llamadas y coste por análisis (todo
el gasto, también el de los intentos fallidos, entre los análisis hechos).

`python -m scripts.ia_analysis sheet --n 50` imprime una hoja de análisis en español para que la leas tú: los mismos cada vez, elegidos por un
hash de su número y no por cómo salieron. **La firma de esa hoja de 50 es tuya (decisión D3).**

No hay ningún umbral nuevo en esta pieza: el 98 % y los 50 textos son los que aprobaste antes de medir.

## Qué se probó (en local)

- La migración: una tabla, solo añade, sin datos, espera de bloqueo acotada; las palabras de la tabla son las del código.
- El trabajo contra una base real con un modelo falso: un análisis completo con sus tres llamadas y sus tres filas de libro; el mismo
  input no se pregunta dos veces; un intento sin respuesta se guarda como `failed` y no se repite; un apartado sin respuesta deja el análisis
  `incomplete` y dice cuál; nada se llama pasado el tope de la semana ni el del mes de la capacidad; un partido de otro nivel no se toma; con el
  interruptor apagado no se lee ni se llama a nada; como mucho tres intentos al día aunque cambie la entrada.
- Nueve mutaciones del trabajo (sin la regla de un intento, sin el filtro de nivel, sin cada tope, interruptor encendido por defecto, tope
  semanal sin límite, un fallo contado como completo, sin el tope diario, el reloj dentro de la identidad): cada una la rompe una prueba.
- El informe: cuenta lo que hay, no divide por cero y la hoja es siempre la misma.

Batería completa: ver el estado al final de este documento.

## Qué falta y qué es tuyo

1. Subirlo y desplegarlo (cadena de PR en curso).
2. **Encender `FBI_ANALYSIS_V1=shadow`**: decisión tuya, con el kit auditado, de uno en uno y sin tocar los otros cinco. Con la sombra encendida
   hay que mirar a los siete días el informe de arriba y decidir con esos números, no antes.
3. Quién escribe cada apartado (pregunta 13 de la lista pendiente): se confirma con el texto delante, cuando exista.
4. Ningún lector verá este análisis hasta que `FBI_MATCH_INTELLIGENCE` se encienda por su propia puerta.
