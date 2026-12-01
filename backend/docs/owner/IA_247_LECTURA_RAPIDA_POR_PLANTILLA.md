# IA-247 · La lectura rápida de un partido: cuatro líneas por plantilla (RP-7.2)

Qué es: el nivel corto de la narrativa que aprobaste. Cuatro líneas por partido, en español y en inglés, escritas por una **plantilla** a
partir del plan de seis preguntas (IA-245 e IA-246). No interviene ningún modelo de lenguaje: no hay texto libre, así que no hay nada que
verificar frase a frase, y no cuesta nada.

Qué no es: no se enseña a ningún lector, no se guarda en ninguna tabla y no decide nada. No sustituye a la crónica actual. **Publicarla es
una decisión tuya**, y antes hace falta la revisión de 50 lecturas que pide la ficha.

**Estado a 30-nov-2026: escrito y probado en local; sin subir y sin desplegar; no hay ninguna lectura hecha con datos de producción.** Sin
interruptor, sin migración, sin contrato y sin ruta.

## Las cuatro líneas

| Línea | Qué dice | De dónde sale |
| --- | --- | --- |
| La selección | La selección en lenguaje llano y su frecuencia: «unas 6 de cada 10 ocasiones» | La cifra única, solo si se puede enunciar |
| A favor | Hasta dos hechos estadísticos, cada uno con su muestra («13 de 18 partidos») y con lo que hace su liga («en su liga pasa en 45 de cada 100») | Lo que el plan observa a favor |
| En contra | El hecho estadístico de más peso en contra, si existe, y lo que queda de la frecuencia («no se cumple en unas 4 de cada 10 ocasiones») | El dato contrario obligatorio del plan |
| La información | En qué se apoya la lectura: cuántas casas dan precio y su cuota justa, si se buscaron noticias, si las alineaciones están confirmadas, y la frase final | El precio, el registro de búsqueda y el nivel de evidencia del plan |

Un ejemplo, con datos de prueba (no es un partido real):

> Selección: victoria de Getafe. La estimamos en unas 6 de cada 10 ocasiones.
> A favor: Getafe ganó 13 de 18 partidos esta temporada (en su liga pasa en 45 de cada 100); Osasuna perdió 11 de 18 partidos esta temporada (en su liga pasa en 38 de cada 100).
> En contra: Getafe perdió 3 de 5 partidos, los más recientes (en su liga pasa en 29 de cada 100). No se cumple en unas 4 de cada 10 ocasiones.
> Información: referencia de precio de 6 casas (cuota justa 1,818); con búsqueda de noticias; alineaciones sin confirmar. Lectura informativa con respaldo alto: no es una recomendación.

## Las reglas del texto, y cómo se cumple cada una

- **Frecuencias, nunca porcentajes.** La lectura no contiene el signo de porcentaje. La cifra se dice en décimas, redondeada al alza desde
  la mitad. Por encima del 95 % no se dice «10 de cada 10» sino «más de 9 de cada 10», y por debajo del 5 %, «menos de 1 de cada 10»: una
  lectura nunca suena a certeza. Lo que queda es siempre el resto hasta diez de lo que se dijo, así que las dos líneas cuadran.
- **Una racha lleva siempre la referencia de su liga.** Ningún hecho se escribe sin su muestra y sin lo que hace su liga.
- **La cifra en bruto del modelo no es un argumento.** Si el plan no deja enunciar la cifra, la primera línea dice «todavía no hay una cifra
  que se pueda dar» y la tercera no da ningún resto.
- **Sin búsqueda, la cuarta línea lo dice**: «sin búsqueda de noticias para este partido». Y si nadie lo anotó, «no consta si se buscaron
  noticias para este partido»: no se da por hecha.
- **Menos de tres casas no son una referencia.** Se dice «solo 2 casas dan precio: sin referencia de mercado suficiente», sin cuota justa.
  Una referencia de más de tres horas se dice vieja, y una de antigüedad desconocida se dice así: ni reciente ni vieja.
- **Nada se rellena.** Una línea sin hechos dice que no los hay: «no hay estadísticas de estos equipos todavía», «ninguna tendencia de los
  dos equipos respalda esta selección», «ninguna tendencia de los dos equipos va en contra de la selección».
- **Un rumor nunca llega a este nivel, y tampoco una persona.** La lectura rápida no nombra jugadores, bajas ni dudas. Qué se juega cada
  equipo y quién falta necesitan un texto que lo hile: es el análisis completo (RP-7.3).
- **Lista cerrada de palabras prohibidas.** Es la misma del verificador de la crónica (certeza y apuestas: «seguro», «valor», «apuesta»,
  «ganará»…). Las plantillas no las usan y un control lo comprueba en cada lectura.
- **Sin selección, la lectura describe el partido** y lo dice: no pone nada a favor ni en contra.

## El control de cada lectura

Además de las pruebas de la plantilla, cada lectura pasa un control por código contra su propio plan: las cuatro líneas en su orden; cada
hecho que una línea nombra es un hecho del plan; **cada número del texto es un número de los hechos que nombra** (la frecuencia, una
muestra, la referencia de la liga, una línea, las casas, la cuota justa); ningún signo de porcentaje; ninguna palabra prohibida. Los nombres
de los equipos se apartan antes de leer números y palabras, para que «Schalke 04» no cuente como un número.

El informe de IA-246 dice ahora cuántas lecturas se escribieron y cuántas pasan ese control sin ningún reparo. Lo esperado es todas; una
que no pase sale nombrada con su motivo. Un partido cuya lectura no se pudiera escribir se cuenta y se nombra con su error, igual que el
que no tiene plan, y el informe sigue con los demás.

## La hoja de revisión que pide la ficha

La ficha cierra con «0 afirmaciones sin hecho en 50 lecturas revisadas». Esa revisión es de una persona. La orden prepara la hoja:

```
python -m scripts.ia_content_plan --sheet 50 --days 7
```

Toma los 50 primeros partidos con mercado por hora de inicio. **No se eligen.** De cada uno enseña las cuatro líneas en los dos idiomas y,
debajo de cada línea, los hechos que nombra con su fuente, su muestra y su fecha, y una casilla: «¿algo sin hecho?». Bajo el nombre de cada
partido está el nivel de evidencia de su plan con los apoyos de los que sale, para que se pueda comprobar la última frase de la cuarta
línea. Si la lectura de un partido no se pudiera escribir, el partido sale nombrado en su sitio con su error: la hoja no deja fuera
ninguno en silencio.

Para ver la lectura de un partido: `python -m scripts.ia_content_plan --fixture <id>`.

## Dos cosas que dependen de ti y siguen pendientes

1. **La frase final usa el nivel de evidencia** («respaldo alto», «medio» o «bajo»), que es una definición mía pendiente de tu confirmación
   (IA-245). Si la cambias, cambia esa frase y nada más.
2. **De qué selección habla la lectura** (hoy, por defecto, el resultado más probable del partido) también está pendiente de tu confirmación.

## Límites que conviene saber

1. **Las décimas pierden detalle a propósito.** Un 55 % y un 64 % se dicen igual: «unas 6 de cada 10». Es la regla del plan maestro
   («frecuencias antes que porcentajes»). La cifra exacta sigue en la página del partido.
2. **«La estimamos en…» es una estimación del modelo, no una frecuencia observada.** Las líneas «a favor» y «en contra» sí son frecuencias
   observadas, y cada una dice su muestra.
3. **El inglés es una plantilla traducida por mí.** No la ha revisado un hablante nativo.
4. **Con el registro de la investigación apagado, todas las lecturas dirán «no consta si se buscaron noticias».**
5. **No hay ninguna lectura hecha con datos de producción.** No sé cuántas líneas saldrán vacías ni cómo se leen sobre partidos reales.

## Lo que sigue

Subirlo, desplegarlo, correr el informe y sacar la hoja de 50 en producción. Después, el contrato para la web (RP-7.5) y el análisis
completo (RP-7.3), que sí usa un modelo de lenguaje y tiene coste.

## Pruebas

- **66 casos de prueba nuevos: 58 de unidad y 8 con base de datos real.** Comprueban, entre otras cosas: las cuatro líneas en su orden y
  con los mismos hechos en los dos idiomas; la frecuencia en décimas en sus límites exactos y que lo que queda suma siempre diez; que una
  cifra que no se puede enunciar no se dice; cada una de las 17 tendencias con su muestra, su línea y la referencia de su liga; los tres
  silencios de «a favor»; que nunca se inventa un hecho en contra; que un rumor, una duda o una ausencia no llegan a este nivel; el precio
  con una, dos y tres casas, viejo, sin fecha y sin cuota justa; que sin búsqueda la cuarta línea lo dice; la frase final para cada estado y
  cada nivel; que **1.620 planes de formas distintas, en los dos idiomas, pasan todos su propio control**; que ese control detecta un número
  cambiado, un porcentaje, una palabra prohibida (también en mayúsculas y con tilde), un hecho que el plan no tiene y un número sin hecho; y
  que un equipo llamado «Schalke 04» o «Real Valor 1909» no se lee como un número ni como una palabra prohibida. Con base de datos: que lo
  que la lectura dice de un equipo es lo que sale de contar sus partidos en las tablas; que el informe cuenta las lecturas escritas y las
  limpias y nombra la que su control objeta; que la hoja toma los partidos siguientes por hora de inicio, sin elegir, y que la fila de un
  partido es exactamente la de su plan leído de la base; que un partido cuya lectura no se puede escribir se cuenta y se nombra en el
  informe y en la hoja, y los demás siguen; y que todo corre dentro de una transacción de solo lectura.
- **106 cambios deliberados del código, uno a uno: las pruebas detectan los 106**, cada uno con el nombre de la prueba que lo ve. La primera
  vuelta fue de 78 cambios y sobrevivieron cuatro; cada uno llevó a una comprobación que faltaba: una palabra prohibida escrita en mayúsculas
  y con tilde, la hoja sin los hechos de una línea, la hoja con un idioma repetido y la hoja aceptando un modo que necesita una selección
  dada. Después añadí los cambios de la orden y los de la revisión final (el precio sin fecha, tres casas sin cuota justa, el nivel de
  evidencia en la hoja y el partido cuya lectura no se puede escribir). Repetí 23 (los 19 del informe y cuatro de la orden) dejando solo
  las pruebas con base de datos: 22 se detectan también así; el otro (que la hoja diga si un hecho en contra pesa tanto como lo mejor a
  favor) solo se ve en las de unidad, porque la liga de prueba no tiene un caso así.
- **Batería completa del backend en local, como la corre el CI, sobre el commit `dc26d1ee`: 21.613 pruebas pasan, 40 se saltan y ninguna
  falla.** Son 66 más que en el árbol de IA-246: exactamente los 66 casos nuevos. Pasó entera a la primera.

**Todo es evidencia local. No hay ninguna lectura hecha con datos de producción.**
