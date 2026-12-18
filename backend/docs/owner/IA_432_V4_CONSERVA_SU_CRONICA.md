# IA-432 · La v4 conserva su crónica cuando solo cambia la tabla

*Intelligence, 17-dic-2026. Es uno de los requisitos de la v4 antes de los lectores: el «traslado de IA-353». La crónica de lectores (v3) no cambia.*

## Qué pasaba

- Desde IA-351, el modelo no recibe la tabla: la escribe el código. Cuando un resultado de otro partido mueve la tabla, lo que recibiría el modelo es lo mismo.
- La v3 ya lo aprovecha (IA-353): vuelve a comprobar su crónica con los datos de ahora, el código reescribe sus frases de tabla y la guarda como la crónica nueva, sin llamar al modelo.
- La v4 no: cada vez que la tabla cambiaba, volvía a pagar una llamada al modelo para escribir lo mismo.
- Además, el repaso (`rechecked`) solo sabía leer una crónica v3. Leída así, una v4 se quedaba sin la mayoría de sus párrafos.

## Qué hace

- `rechecked`, `recheck` y `carry` reciben la versión de la crónica (`Spec`). Una v4 se lee como v4 (`v4.stored_out`) y se juzga con sus párrafos, sus controles propios (las comillas, la prensa con su fuente…) y sus palabras.
- Los párrafos de una v4 que pueden quedarse fuera son la disponibilidad, la prensa, el cara a cara y los riesgos (`v4.MAY_GO`). El contexto, la forma y el cierre, no: esa crónica se vuelve a escribir.
- La v4 conserva su crónica cuando solo cambia la tabla, como la v3: sin llamar al modelo, sin pagar y sin contar como llamada del día.
- El repaso de las crónicas a la vista sigue siendo solo de la v3, que es la que ven los lectores. Cuando la v4 pase a lectores, ese repaso se le pasará con su versión (`recheck(..., spec=v4.SPEC)`), que ya está preparado.

## Medido

- La v4 no corre en producción (`FBI_USER_NARRATIVE_VERSION=v3`), así que hoy no ahorra nada. Como referencia, antes de IA-353 la v3 hizo 5 llamadas en 7 días solo porque había cambiado la tabla.
- Pruebas: la v4 de un partido se conserva cuando solo cambia la tabla (sin la corrección, el trabajo llamaba al modelo); una v4 guardada se juzga con los controles de la v4 (una cita entre comillas se quita); las pruebas de la v3 siguen igual.

## Despliegue

Sin interruptor ni migración. No cambia la entrada del modelo ni sus instrucciones. Para UX no cambia nada.
