# IA-355 · La crónica v4 con la tabla del código (12-dic-2026)

Sexto lote del frente de crónicas del plan maestro integrado (punto 3.3: «v4: corregir lo pendiente, nueva muestra en laboratorio, muestra para tu revisión, activación»). Va encima de IA-354, en su propia rama.

**Estado: escrito y probado en local. Sin subir, sin CI, sin fusionar, sin desplegar.** Los lectores no ven nada de esto: siguen leyendo la v3.

## Qué encontré

**La v4 era la última crónica cuyo modelo contaba la tabla.** La v4 es la crónica por párrafos (contexto, forma, disponibilidad, prensa, cara a cara, riesgos y cierre). Solo se escribe en sombra y en el laboratorio: en producción está apagada (`FBI_USER_NARRATIVE_VERSION=v3`). Cuando IA-351 pasó la frase de tabla de la crónica de lectores al código, la v4 se quedó como estaba, porque así se había revisado su muestra. Su tabla quedó como «su siguiente paso».

**Ahí estaban sus errores de plazas.** La cuarta muestra (6-dic) tenía «en zona de descenso» de un equipo que estaba un punto por encima, y un «playoff de permanencia» que no existe. Los corrigió un control (IA-315), pero es el mismo patrón que dejó 7 de 30 crónicas mal en el noveno laboratorio de la v3: cada control quitaba una redacción y aparecía otra.

**Lo de las eliminatorias ya estaba resuelto.** Desde IA-339 (#823, desplegado el 11-dic), ningún modelo recibe lo que vale cada resultado de una vuelta y el código escribe esa frase al final del primer párrafo, también en la v4. La quinta muestra («pasa si … termina empatada 1-1», cuando le vale cualquier empate) es anterior.

## Qué cambia

- **El modelo de la v4 deja de recibir la tabla**: la zona, las distancias, lo que se juega cada equipo, el puesto y lo que el partido cambia. Una frase suya que cite esos datos o que cuente la tabla se rechaza, con los mismos controles que la v3 desde IA-351.
- **El código escribe al final del párrafo de contexto las mismas frases que cierran la entradilla de la v3**: el puesto de cada equipo (IA-351 e IA-352), lo que el partido cambia en la tabla (IA-354) y lo que vale cada resultado de una vuelta (IA-339). Ejemplo de las pruebas: «Partido de la Premier League, jornada 9. Manchester United es 4.º, en plazas internacionales.»
- **El párrafo de contexto pide al modelo menos frases.** Solo le pide qué partido es, el resultado de la ida si lo hay y lo que viene (próximo partido de cada equipo, árbitro). Antes le pedía hasta dos frases más para la tabla.
- **La instrucción de la v4 cambia en tres frases:** la del párrafo de contexto («Nothing of the table: PrediGol adds each side's place in it at the end of this paragraph»), los ejemplos de «cada dato una vez» y la regla general de la v3 («nada de la tabla: PrediGol la escribe»). Una prueba fija la instrucción nueva: cualquier cambio posterior se verá.

Los controles de una tabla contada por un modelo (IA-300 a IA-334) se quedan en el código, aunque ya ninguna versión los usa, por si alguna crónica volviera a ello.

## Lo que no cambia

- Los lectores leen la v3. La instrucción de la v3 no cambia (una prueba lo comprueba) y no se gasta nada del presupuesto de lectores.
- Ningún interruptor nuevo, ningún cambio en el paquete, en la ficha de la web ni en los contratos con UX.

## Cómo se probó

- **Pruebas nuevas:** el modelo de la v4 no recibe nada de la tabla y la identidad de la entrada sí la tiene. Las frases del código cierran el párrafo de contexto, también cuando el modelo no tiene nada que contar en él. Una frase del modelo que cite la tabla o la cuente se rechaza. Los datos del código no piden ninguna frase al modelo. La instrucción queda fijada.
- **Coherencia entre las dos crónicas**, sobre una base de datos real de pruebas: en el mismo partido, las frases del código en el contexto de la v4 son exactamente las que cierran la entradilla de la v3.
- Las pruebas que usaban la v4 como ejemplo de «un modelo que cuenta la tabla» usan ahora una versión inventada para eso.
- Baterías de crónicas (unitarias e integración), `ruff` y `mypy` limpios. El resultado de las baterías completas va en el PR.

## Antes de activarla para lectores (sin cambios en el método)

1. Una muestra nueva en el laboratorio, con el presupuesto de laboratorio y el código de las ramas IA-347 a IA-355. Hay que leer a mano cada frase de tabla: ahora todas son del código, así que se comprueba que no aparezca ninguna del modelo.
2. Umbrales de la v4: al menos el 90 % aceptadas, como mucho el 3 % inválidas y ningún error deportivo grave en la muestra.
3. Tu revisión de la muestra.

## Límites conocidos

- **La v4 no se conserva cuando solo cambia la tabla.** La v3 la conserva desde IA-353, pero la v4, cuando se escribe, vuelve a pedirse al modelo. Mientras la v4 no se escriba en producción no cuesta nada a los lectores. Antes de activarla hay que darle ese mismo mecanismo.
- **Siguen pendientes dos correcciones de la quinta muestra.** No van aquí porque cada una toca algo que no decido yo solo:
  - Una web de casa de apuestas citada como medio. Depende de tu decisión sobre la lista de exclusión de dominios.
  - Un comunicado de club contado como «rumor». La web del club no figura como fuente oficial; cambiar eso es cambiar la política de fuentes.

## Decisión del propietario

Ninguna nueva.
