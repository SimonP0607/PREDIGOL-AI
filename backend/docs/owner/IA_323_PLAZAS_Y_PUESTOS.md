# IA-323 · La crónica ya no pone a un equipo en una plaza ni en un puesto que sus datos no le dan (8-dic-2026)

**Qué pasó.** El 8-dic, entre las 07:18 y las 08:12 UTC, el interruptor `FBI_CONTEXT_PLACES` estuvo encendido. Con él, los datos de la tabla dicen qué plaza concreta hay arriba y abajo de cada equipo: ascenso directo, playoff, descenso o playoff de descenso. En esa hora se escribieron 19 crónicas de lectores. 8 eran de segundas divisiones, y en 4 de ellas había frases falsas:

- «El Benevento ocupa una plaza de playoff por el ascenso a 3 puntos de distancia»: está 3 puntos **por debajo** del playoff.
- «Blackburn ocupa la plaza de playoff de ascenso con un punto menos que la zona de ascenso directo»: está 1 punto por debajo del playoff.
- «Mantova está en la zona de promoción por el ascenso directo»: es 3.º y está en el playoff, no en el ascenso directo.
- «Bolton ocupa la sexta posición»: ningún dato le da un puesto. Está 5 puntos por debajo del playoff.
- «Watford está a un punto de la zona de descenso y lucha por salir de ella»: está por encima.
- «… mientras Bolton es quinto... no, Bolton está a 5 puntos…»: la frase se corrige a sí misma.

A las 08:12 devolví el interruptor a sombra con el kit. Esas crónicas se reescriben en su siguiente turno.

**Por qué, comprobado.**

- Cuando un equipo está *a N puntos* de una zona, el dato lleva la plaza de esa zona, la de arriba o la de abajo. El modelo la leyó como la plaza del propio equipo.
- Las instrucciones no decían de quién es esa plaza ni qué significa cada código (`promotion`, `playoff`).
- Ninguna comprobación miraba si un equipo «ocupa una plaza de playoff» ni los puestos escritos con palabras («sexta»). Los puestos en cifras («13.º») sí se comprobaban.
- El mismo error pasa sin el interruptor, con menos detalle: en 7 días en sombra, las crónicas de lectores dijeron 11 veces que un equipo «ocupa una plaza de ascenso» o «la zona de ascenso directo» estando por debajo de ella.

**Qué cambia.**

1. **Instrucciones.** En una distancia, la plaza es la de la zona de arriba o la de abajo, nunca la del equipo. Ahora se explica cada plaza:
   - `promotion` es ascenso directo;
   - `playoff` es una plaza de playoff, nunca ascenso directo;
   - `relegation` es descenso directo.

   Solo el dato de zona mete a un equipo en una zona, y solo su puesto da una posición.
2. **Comprobaciones nuevas** sobre cada frase, en español y en inglés:
   - **Plazas.** Una frase que mete a un equipo en una plaza que ningún dato citado le da se rechaza, siempre que otro dato citado muestre que está fuera: una distancia hasta esa plaza o, con el interruptor encendido, la zona de otra plaza. Son frases como «ocupa / está en / dentro de la plaza (zona, puestos, posición) de…», con cuatro clases de plaza:
     - playoff;
     - ascenso directo;
     - ascenso sin más («zona de ascenso», «plaza de promoción»);
     - playoff de descenso.
   - **A quién se refiere.** La frase habla del último equipo nombrado antes: por su nombre, por una palabra propia de su nombre («Ceuta», «Sporting») o por «el local» / «los visitantes». Si no se nombra a ninguno, se toman los dos equipos juntos. Con «ambos» delante, la plaza tiene que ser de los dos.
   - **Puestos.** Un puesto escrito con palabras («ocupa la sexta posición», «es tercero», «quinto clasificado», «are sixth») se comprueba como «13.º»: contra el puesto que el dato de zona da a ese equipo.
   - **Salir de la zona.** «Zona de descenso… salir de ella» exige un equipo en la zona de descenso, como ya pasaba con «salir de la zona de descenso» (IA-315).
   - **Autocorrección.** Una frase que se corrige a sí misma («... no,») no se muestra.

**Lo que no cambia.**

- Siguen pasando las distancias («a 3 puntos de la plaza de playoff»), los deseos («pelea por una plaza de playoff», «busca entrar en zona de playoff», «playing for a place in the playoff zone») y las negaciones.
- Con el interruptor en sombra, como ahora, la zona de ascenso de los datos incluye el playoff. Por eso no se juzga «está en zona de playoff» o «en puestos de ascenso directo» de un equipo que está en esa zona.
- Tampoco se juzga el playoff de la Champions, de la A-League ni de otras ligas donde los datos solo dicen por qué juega el equipo. La lectura no tiene un dato de esa zona, y en 7 días 21 frases lo mencionaron. Es una mejora pendiente de la lectura, no de la crónica.

**Comprobado.**

- **Ventana encendida (8-dic, 07:18–08:12).** Reconstruí las 19 crónicas con el mismo paquete; las 19 tienen la misma huella de entrada. Volví a comprobar sus 552 frases y la rama rechaza 9. Son exactamente las frases falsas de la lista: Benevento, Blackburn y Bolton en los dos idiomas, y Mantova, Watford y la frase que se corrige, en español. No rechaza ninguna otra.
- **7 días con el interruptor en sombra (1 al 8-dic).** De 770 crónicas aceptadas, 440 se reconstruyen con la misma huella. Tienen 11.830 frases y la rama rechaza 24 (0,2 %):
  - 11 ponen a un equipo en una plaza de ascenso estando por debajo. Por ejemplo, «Valladolid ocupa una posición de ascenso a cinco puntos de distancia», «West Ham ocupa la posición de ascenso directo con un punto de desventaja» o «Waalwijk ocupa la zona de ascenso directo» a 2 puntos de ella. Las 11 son falsas;
  - 5 dan un puesto que los datos contradicen: «el quinto clasificado de la zona de ascenso» de un equipo 5 puntos por debajo, «el visitante es tercero… a tres puntos de la zona de promoción»;
  - 6 dan un puesto que ningún dato da y que puede ser cierto: Cambuur 5.º, Valladolid 7.º y Buxton 7.º, en los dos idiomas. Se rechazan como se rechazaría «7.º» en cifras: el lector no puede recibir un dato que PrediGol no tiene;
  - 1 frase sin sentido («la jornada que ocupa el primer lugar de su racha reciente»);
  - 1 que se corrige a sí misma («Omonia ganó... no, cayó 0-1»).

  Esas 24 frases están en 19 crónicas. Ninguna sección pierde más de una frase, así que con el rescate de frases (IA-264) las 19 seguirían publicándose.
- **LAB con el interruptor encendido solo en ese proceso** (presupuesto de investigación, US$ 0,228). Son 30 partidos reales de Championship, Serie B, Segunda División, Eerste Divisie, Liga Portugal 2, TFF 1. Lig, Challenger Pro League y Ligue 2, escritos con el código desplegado y con la rama. Revisé a mano las frases sobre la tabla:
  - **Código desplegado:** 30 crónicas, con 6 frases falsas de plazas en 6 de ellas. Por ejemplo, «el AVS ocupa la plaza de playoff de descenso» de un equipo 4 puntos por encima, «Waalwijk… en plaza de playoff» a 2 puntos de ella y «Sampdoria ocupa una posición de plaza de ascenso… a 5 puntos de la zona de playoff».
  - **Rama, primera versión:** 28 crónicas. Las 2 perdidas lo fueron por motivos ajenos a IA-323: un rumor fuera de riesgos con un número de frases distinto entre idiomas, y «Cardiff en puestos de descenso» en la primera frase (IA-304). Tenía 2 frases falsas en una crónica: «AVS también está en la plaza de playoff de permanencia».
  - **Versión final:** de ahí salen la comprobación de a quién se refiere la frase, las plazas de ascenso sin más y el playoff de descenso. Aplicada a las frases aceptadas de los dos brazos, rechaza 5 de las 6 frases falsas del código desplegado, con su inglés, y las 2 de la rama, sin rechazar ninguna frase cierta sobre la tabla. Se escapa una: «Blackburn ocupa la primera plaza fuera de la promoción directa».
- Unitarias de narrativa, crónica, historia, lectura y v4 aprobadas, y también las de integración de narrativa, crónica y lectura. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.**

- Las instrucciones cambian para v3 y v4, pero la huella de entrada no depende de ellas: nada se reescribe por esto.
- Una frase rechazada se quita: unas 24 a la semana con el interruptor en sombra, casi todas falsas.
- Vuelta atrás: revertir el commit. No hay migraciones ni interruptores.
- `FBI_CONTEXT_PLACES` sigue en sombra. Volver a encenderlo exige tres pasos: desplegar esto, abrir una ventana nueva con aviso y revisar crónicas a mano.
