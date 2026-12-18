# IA-477 · El pick del día se elige por su argumento

*Intelligence, 17-dic-2026. Orden del dueño del 17-dic-2026 sobre los puntos 7, 8, 10 y 11 del Plan Maestro: «hay que realizar un cambio urgente a la hora de seleccionar los picks».*

## Qué pasaba

Las tarjetas «En evaluación» de Picks son el set del día de la vista del dueño. Ningún lector las ve: nunca se ha publicado un pick. Las elegía la regla `daily-set-v5`, que toma las selecciones donde el modelo **sin calibrar** da más probabilidad que el mercado y las ordena por cuánto dice ese modelo que rinden. No leía la investigación ni la explicación.

Medido en producción el 17-dic, solo lectura, sobre los 326 picks del día del 11-oct al 17-dic:

| | Picks | Acertó | El modelo decía | El mercado decía | Balance |
| --- | --- | --- | --- | --- | --- |
| Todos | 326 | 41,0 % | 55,7 % | 42,0 % | −18,4 u |
| Cuota 1,50–2,20 | 111 | 52,7 % | 65,2 % | 51,9 % | −0,6 u |
| Cuota 2,20–3,00 | 209 | 35,1 % | 51,4 % | 37,4 % | −20,1 u |

- **El resultado sigue al mercado, no al modelo.** Con 326 picks el balance no separa la suerte de la regla; lo que sí está claro es que el 55,7 % del modelo sin calibrar no se cumple.
- **Valor al cierre: −3,1 %** (error típico 0,3). Es la cuota tomada por la probabilidad del mercado justo antes del partido, menos 1. Solo 70 de los 326 valían al cierre más de lo que se pagó. Si la selección fuera por delante de las noticias, sería positivo.
- **La decisión de Intelligence no se leía.** Su capa de decisión (cifra calibrada y diez filtros) tenía en RECHAZADO 274 de los 326. En 66 de los 314 que tenían cifra calibrada, esa cifra quedaba por debajo de la del mercado.
- **La investigación no mandaba.** Cádiz – Sporting (17-dic): Exa encontró dos bajas probables del Sporting y un aviso de rotaciones, la revisión dijo REJECT y la selección no tenía ninguna estadística a favor; fue el pick 2 del día. El Mokawloon – Future (16-dic): la revisión dijo que con la cifra calibrada (34,7 %) no había valor frente al mercado (37,2 %); fue el pick 1 enseñando 55,4 %.
- **Solo 19 de los 326 eran de competiciones de nivel 1 del catálogo.**

## Qué cambia

Con `FBI_DAY_PICKS_RULE=argued`, el set de **evaluación** del día se elige con la regla `daily-set-v8` (`fbi.picks.argued`). Cada selección pasa por estas etapas y la que falla una no es pick:

| Etapa | Qué exige |
| --- | --- |
| Cifra | Intelligence decidió la selección y tiene su probabilidad **calibrada**. Es la que juzga el pick, la que se congela y la que enseña la tarjeta. Sin cifra calibrada no hay pick |
| Decisión | Ninguna parada de la propia decisión: datos, modelo, mercado, baja clave del lado elegido o revisión en contra |
| Valor | Con la cifra calibrada y la mejor cuota de **ahora**: precio de dos casas o más, de tres horas como mucho, que no sea un precio suelto, y que valga más que su precio justo |
| Banda | De 1,30 a 2,20 (banda A). De 2,20 a 3,00 (banda B), solo con una noticia a su favor, confirmada o probable. Por debajo de 1,30 o por encima de 3,00 no es pick del día |
| Investigación | El partido tuvo su pasada del día y se buscó en la web; el día se leyó entero; la última revisión no es REJECT ni DOWNGRADE |
| Argumento | Una explicación guardada con al menos un hecho futbolístico a favor que se le pueda contar a un lector, y sin datos viejos ni revisión que la rebajara |
| Noticias | Ninguna noticia en contra del lado elegido, confirmada o probable |
| Peso | Lo que hay a favor pesa más que lo que hay en contra: un solo dato a favor con un dato en contra al lado, y sin noticia a favor, no es pick del día |

**El orden:** primero la banda A; después tus competiciones (`comp-priority-v1`: la Champions y las ligas de Inglaterra, España, Alemania, Francia, Portugal e Italia; después las copas continentales; después las selecciones); después el tamaño del argumento (hechos a favor, más noticias a favor, menos un hecho en contra); después el valor con la cifra calibrada. Cinco como mucho, uno por partido y dos por competición. **Nunca se rellena:** un día sin ninguna selección que lo cumpla no tiene pick.

Cada pick congela cómo se eligió: cifra sin calibrar y calibrada, banda, grupo de la competición, hechos, noticias contadas, la explicación y la decisión que se leyeron.

**La hoja «¿Por qué este pick?»** de un pick elegido con la regla nueva enseña la misma cifra calibrada que su tarjeta y juzga con ella si la cuota de ahora sigue valiendo. Un pick de la regla anterior conserva la cifra que tenía.

**Las noticias de cada pick** (`pick-news-v2`): una noticia que dice que el jugador **vuelve** o es titular ya no cuenta como riesgo de su equipo. El 16-dic, «cumplió su sanción y vuelve» se leyó en contra del AEK porque la noticia era de tipo sanción.

## Qué no cambia

- **El lector.** Sigue sin ver picks. Su set (picks calificados) se elige con la regla de antes, esté el interruptor como esté.
- `FBI_PICKS_SOURCE` y `FBI_AI_MODE` no se tocan. En la vista del dueño la revisión pasa a vetar picks; para el lector su puerta científica sigue igual.
- Ninguna probabilidad, modelo, calibrador ni umbral de una puerta.
- Los picks ya congelados de días anteriores quedan como se eligieron.

## Cómo se mide

Protocolo preinscrito **`SA-IA477-PICKS`** (huella `b2b93754…`), registrado antes de que exista el primer pick de la regla nueva:

- **Medida principal:** valor medio al cierre de los picks. La regla anterior daba −3,1 %.
- **Muestra:** 200 picks liquidados y al menos 30 días con algún pick. Una sola evaluación; una única ampliación a 400 si queda inconcluso.
- **Pasa** si el intervalo queda entero por encima de 0. Pasar **no publica nada**: solo permite proponer el protocolo de la puerta de publicación, que sigue siendo del dueño.
- **Aparte se mide tu hipótesis:** los picks con noticia a favor frente a los que no la tienen.
- La tasa de acierto no es la medida principal porque necesita miles de picks para ver una diferencia de dos puntos.

Esto no afirma rentabilidad. Lo que hace la regla es dejar de elegir por la diferencia con el mercado y exigir investigación y argumento.

## Qué esperar los primeros días

**Pocos picks, y muchos días ninguno.** Ensayo en solo lectura del 17-dic a las 23:53 UTC sobre los partidos del día siguiente (con el precio de hasta 12 horas, solo para poder mirar las etapas siguientes): de 1.144 candidatos, 67 selecciones de 26 partidos pasaban la cifra, el valor y la banda; de esas, 57 no tenían ningún dato a favor, 5 tenían datos viejos, 2 tenían noticia en contra y 1 era de banda B sin noticia a favor. Las 2 restantes eran hándicaps de cuarto en la liga saudí y en la segunda de Egipto, cada una con un dato a favor y otro en contra del mismo peso: tampoco son pick.

La causa no es la regla, sino de dónde salen los candidatos: solo entran las selecciones que marcó el escáner antiguo (ver abajo). Mientras eso no cambie, la regla nueva sirve sobre todo para que no salgan picks sin argumento.

## Lo que todavía no hace

- **Candidatos.** Sigue eligiendo entre las selecciones que marcó el escáner (cuota de 1,50 en adelante y modelo sin calibrar por encima del mercado). La franja de 1,30 a 1,50 y los partidos donde el modelo coincide con el mercado necesitan candidatos nuevos, tomados del pronóstico calibrado.
- **Goles.** Una noticia solo cuenta a favor o en contra de un lado (1X2, doble oportunidad, hándicap). En goles y ambos marcan no hay todavía noticia «a favor», así que solo entran en la banda A.
- **Orden de búsqueda en la web.** Sigue priorizando los partidos de la regla anterior.
- **La ficha de las diez respuestas.** Faltan «qué cambiaría la evaluación» y «qué no se sabe todavía».
- **La revisión por reglas** sigue contando un jugador que vuelve como noticia en contra: puede quitar un pick, nunca añadirlo. Se corrige con su propia medición.
- **Los parlays** y la lista «Todas las selecciones que cumplen la regla» siguen con la regla de antes.
- **El embudo de la consola** sigue describiendo `daily-set-v5`. Lo que detuvo a cada selección con la regla nueva queda en el registro `daily.argued` de cada pasada.

## Despliegue

Sin migración. Interruptor `FBI_DAY_PICKS_RULE`: ausente o cualquier otra palabra, la regla anterior; `argued`, la nueva. Lo lee el worker al arrancar. Si alguna lectura de la regla falla, ese pase no añade picks de evaluación y lo registra (`daily.argued_failed`); nunca vuelve a la regla anterior ni detiene el resto del trabajo.
