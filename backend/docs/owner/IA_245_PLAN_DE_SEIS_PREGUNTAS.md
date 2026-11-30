# IA-245 · El plan de contenido de seis preguntas, hecho por código (RP-7.1, primer tramo)

Qué es: la regla que dice, para un partido en un momento dado, **qué hechos responden a cada una de las seis preguntas** de la lectura que
aprobaste en el plan maestro: qué observamos, por qué importa, qué lo respalda, qué puede salir mal, qué precio existe y qué conclusión
corresponde. Lo hace el código. Ningún modelo de lenguaje elige un hecho, una cifra ni una conclusión: los dos niveles de la narrativa (la
lectura rápida de cuatro líneas, por plantilla, y el análisis completo de seis apartados) se escribirán a partir de este plan. Es
`content-plan-v2`.

Qué no es: no escribe ningún texto, no elige de qué selección se habla, no decide ni aprueba nada y no calcula ninguna cifra nueva. No
sustituye al plan actual de la crónica (`content-plan-v1`, ocho secciones), que no se ha tocado y sigue siendo el de la crónica vigente hasta
la comparación de RP-7.4. No lee la base de datos: este tramo es la regla pura. Alimentarla con los datos reales de cada partido es la pieza
siguiente.

**Estado a 30-nov-2026: escrito y probado en local; sin subir y sin desplegar; nada de producción lo llama; no hay ninguna cifra de
producción.** Sin interruptor, sin migración, sin contrato y sin ruta.

## Por qué deja de estar bloqueada

La ficha depende de RP-4.1, RP-5.3, RP-6.2 y RP-10.1, y figuraba como bloqueada por dos de ellas: el registro de si se buscó en la web para
cada partido (RP-5.3) y la referencia de mercado con cuota justa (RP-10.1). Las dos tienen ya su parte escrita (IA-237 e IA-232, en ramas
locales, sin desplegar). Este tramo no necesita que estén en producción: recibe lo que dicen como **entradas**, y con eso se puede escribir y
probar la regla entera. Lo que sí depende de que estén desplegadas es alimentarla con datos reales.

## Las seis respuestas

| Pregunta | Qué contiene | De dónde sale |
| --- | --- | --- |
| Qué observamos | Dos o tres hechos estadísticos con su muestra y la referencia de su liga: las tendencias de los dos equipos que se apartan de su liga. Con una selección, las que van a su favor; sin ella, las de más peso. Nunca tres del mismo equipo, y una misma tendencia de un equipo se cuenta una sola vez, por su lectura de más peso | Los hechos citables de RP-6.2 |
| Por qué importa | Qué se juega cada uno (hasta 2 hechos) y quién falta o qué hay de nuevo (hasta 3) | Los hechos de contexto que el plan actual ya admite: el motor de escenarios, la tabla, la eliminatoria, las ausencias **por su estado, nunca un diagnóstico**, y las noticias por referencia |
| Qué lo respalda | La fuente, la fecha y la muestra de cada hecho contado, de la cifra y del precio | Atributos de cada hecho |
| Qué puede salir mal | El hecho estadístico de más peso **en contra** de la selección, obligatorio siempre que exista; las dudas, los rumores (llamados rumores) y lo que aún no se sabe (hasta 3); y la probabilidad complementaria | Elección por código |
| Qué precio existe | La referencia de mercado de la selección: el consenso sin margen, la cuota justa, cuántas casas y con qué antigüedad | El tablero de precios (C-14) |
| Qué conclusión corresponde | El **código de una plantilla**, según el estado de la decisión y el nivel de evidencia. No es una frase: la frase la pondrá la plantilla de RP-7.2 | Regla de este documento |

El plan dice además si se buscó en la web para el partido: «con búsqueda», «sin búsqueda» o «sin registro». «Sin registro» significa que
nadie lo anotó, y no se cuenta como búsqueda.

El mismo partido con los mismos datos da siempre el mismo plan, con la misma huella. La hora a la que se pide no cambia la huella.

## Lo que el plan nunca hace

- **Nunca rellena.** Una respuesta sin hechos queda vacía y lo dice con su código: «sin contexto», «sin dato contrario», «sin precio», «sin
  selección». En «qué observamos» hay tres silencios distintos y cada uno tiene su palabra: no llegó ninguna estadística; hay estadísticas y
  ninguna se aparta de su liga; hay tendencias que se apartan y ninguna va a favor de la selección.
- **Nunca inventa un dato contrario.** Si no hay una tendencia en contra a un error estándar o más de su liga, no hay hecho contrario.
- **Un rumor nunca llega a la lectura rápida.** Solo al análisis completo, y llamado rumor.
- **La cifra en bruto del modelo nunca es un argumento.** Se lleva, pero no se enuncia, y entonces tampoco se da su complementaria. Lo mismo
  una cifra que ninguna lectura respalda.
- **Menos de tres casas no son una referencia.** Se dice «referencia insuficiente», con cuántas casas hay, y nunca se pasa una cuota justa.
  Sin precio se dice «sin precio».
- **No tiene palabra para «valor».** El plan no contiene ninguna clave de valor, ventaja ni apuesta. Una prueba lo vigila.
- **Nada posterior al momento del plan.** Una estadística calculada después no se lee, y una sin fecha tampoco. Para el contexto siguen
  valiendo las reglas de fuga del plan actual.
- **Nada de otro equipo.** Solo cuentan los hechos de los dos equipos del partido.

## Cuándo una tendencia va a favor o en contra de la selección

Lo dice una tabla escrita, no un criterio:

- **Gana el local:** a favor, que el local gane más que su liga o que el visitante pierda más que la suya. En contra, que el local empate o
  pierda más, o que el visitante gane o empate más. Para «gana el visitante», lo mismo visto desde el otro lado.
- **Empate:** a favor, que cualquiera de los dos empate más que su liga. En contra, que gane o pierda más.
- **Más de 2,5 goles:** a favor, que los partidos de un equipo pasen de 2,5 más que los de su liga. Para «menos de 2,5», lo contrario. Solo
  cuenta la tendencia de la misma línea (1,5, 2,5 o 3,5).
- **Ambos marcan:** la tendencia de «ambos marcan» de cada equipo.
- **Si la tendencia va a la baja** (el equipo lo hace menos que su liga), el sentido se invierte: que el visitante gane menos que su liga va
  a favor del local.
- Una tendencia que la tabla no relaciona con la selección no es argumento ni a favor ni en contra, y con una selección no se cuenta.

## Dos definiciones que son mías y que te pido confirmar

El plan maestro nombra estas dos cosas y no las define. Las he escrito **antes de mirar ningún dato**, y la primera lleva su propia versión
para que no se pueda cambiar en silencio. No hace falta que decidas ahora. Sí antes de revisar los 50 planes de la ficha y antes de la hoja
de 50 textos (D3).

### 1. El nivel de evidencia (`evidence-level-v1`)

Dice en cuánto se apoya la lectura. Cuenta cuatro apoyos:

1. **Estadística:** el hecho de más peso que se observa (con una selección, el de más peso a su favor) está a 2 errores estándar o más de la
   referencia de su liga.
2. **Contexto:** hay un hecho de contexto cierto: demostrado por el motor de escenarios, una noticia confirmada o una ausencia que da el
   proveedor. Una noticia probable o un objetivo que sigue abierto no cuentan.
3. **Precio:** hay una referencia suficiente (tres casas o más, con cuota justa) y no es vieja: 3 horas o menos, el mismo límite que usa el
   motor de decisión.
4. **Búsqueda:** el registro dice que se buscó en la web para ese partido.

Los tres niveles:

- **Alta:** el apoyo estadístico y dos o tres de los otros, y ningún hecho en contra que pese tanto como el mejor a favor. **Una lectura que
  no observa nada fuerte nunca es «alta»**, por mucho que se sepa alrededor del partido.
- **Media:** dos apoyos, sean cuales sean. También cuando hay más pero un hecho en contra pesa tanto como el mejor a favor.
- **Baja:** uno o ninguno.

**No es una probabilidad, no dice que la selección sea buena y no aprueba nada.** Sirve para elegir el tono de la frase final y para decir
qué falta, por ejemplo «sin búsqueda de noticias para este partido».

Dos umbrales van con la definición: una tendencia cuenta como observación desde 1 error estándar de distancia a su liga, y como apoyo fuerte
desde 2.

### 2. De qué selección habla la lectura

El plan maestro pide «la selección en lenguaje llano» en la lectura rápida, pero no dice cuál es la selección de un partido cuando no hay un
pick. En este tramo **la selección es una entrada**: el plan no la elige. Sin selección, el plan describe el partido (observa, dice por qué
importa y qué lo respalda) y la conclusión dice «sin selección».

La pieza siguiente ofrecerá las formas explícitas de elegirla y dejará escrito con cada plan cómo se eligió. Cuál se usa en la lectura que
ve el lector es una decisión de producto tuya.

## Los estados de la conclusión

Sin decisión, la lectura es «informativa»: no recomienda nada. Es el primero de los tres escalones del plan maestro (análisis informativo,
selección en evaluación y pick oficial). Para tu lectura privada, las palabras de los motores de decisión se traducen a cinco estados:
recomendada, cautela, en estudio, rechazada y abstención. Una palabra que el plan no conoce se trata como «en estudio», nunca como
recomendada.

## Límites que conviene saber

1. **Un hecho «fuerte» no es una prueba estadística.** El peso es una distancia descriptiva a la referencia de la liga. Se miran varias
   tendencias de dos equipos a la vez, así que alguna pasará de 2 errores estándar por azar. Por eso el nivel dice en qué se apoya la lectura
   y no si acierta. **No sé cuántos partidos saldrán con cada nivel.** Si casi todos salieran «alta», el nivel no distinguiría nada y habría
   que revisarlo antes de usarlo. Es lo primero que medirá el informe de la pieza siguiente.
2. **El contexto y el precio no tienen sentido a favor o en contra.** El plan sabe si una tendencia va a favor o en contra de la selección.
   De una ausencia o de lo que se juega un equipo solo sabe que es cierto, no a quién favorece. Como apoyos cuentan que el contexto se conoce
   y que hay referencia, no que respalden la selección.
3. **Los hechos de contexto son los del plan actual.** Los hechos estructurados de RP-4.1, RP-4.2 y RP-4.4 están apagados. Entrarán cuando
   se enciendan.
4. **Qué documentos estadísticos valen para un partido** (la temporada, los últimos cinco, en casa) lo decide quien llama al plan. El plan
   solo impide contar dos veces la misma tendencia.
5. **La tabla de tendencias cubre 1X2, ambos marcan y los totales de 1,5, 2,5 y 3,5 goles.** Para otro mercado ninguna tendencia es
   argumento, y el plan lo dice con sus silencios.
6. **No se ha generado ningún plan con datos reales.** La aceptación de la ficha (plan para el 100 % de los partidos con mercado y 50 planes
   revisados) está sin empezar.

## Lo que sigue en RP-7.1

1. El cargador: leer de la base, en solo lectura, las entradas de cada partido (el plan actual, los hechos estadísticos, la cifra, el precio
   y el registro de búsqueda), con un informe de cuántos partidos tienen plan, qué respuestas quedan vacías y por qué, y cómo se reparten los
   niveles.
2. Subirlo, desplegarlo y leer ese informe en producción.
3. Los 50 planes revisados que pide la ficha.

Después viene RP-7.2: la lectura rápida de cuatro líneas por plantilla, en español y en inglés.

## Pruebas

- **89 casos de prueba unitaria.** Cada regla de este documento tiene la suya: el orden de las seis respuestas, la tabla de tendencias caso
  a caso, los topes, los tres silencios, el dato contrario obligatorio y nunca inventado, el rumor fuera del nivel rápido, la cifra en bruto,
  el precio con una, dos y tres casas, las citas, el nivel de evidencia apoyo a apoyo y en sus límites exactos, los estados de la conclusión,
  el plan vacío y la huella. Una prueba comprueba que la pieza es pura (no importa nada que lea la base, el reloj o un modelo) y otra que los
  números que toma prestados son los de sus dueños: las tres casas, las tres horas y las tendencias de los documentos.
- **102 cambios deliberados del código, uno a uno: las pruebas detectan los 102**, cada uno con el nombre de la prueba que lo ve. En la
  primera vuelta detectaban 88 de 90, y los dos que no veían llevaron a cambios: una guarda que solo se ejercía para 1X2 y una exclusión que
  hacía decir «sin estadísticas» cuando sí las había, exactamente en la tasa de la liga.
- **Batería completa del backend en local, como la corre el CI, sobre el commit `c160ddfd`: 21.506 pruebas pasan, 40 se saltan y ninguna
  falla.** Son 89 más que antes de esta pieza: exactamente los 89 casos nuevos. La primera pasada completa encontró un fallo mío que las
  pruebas sueltas no veían: una guarda de IA-237 lista los archivos que nombran el registro de búsquedas, y una nota de este módulo lo
  nombraba sin leerlo. Lo corregí y repetí la batería entera.

**Todo es evidencia local. No hay ninguna cifra de producción y no se ha generado ningún plan con datos reales.**
