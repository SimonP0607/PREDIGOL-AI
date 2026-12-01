# IA-238 · Medición de la reutilización de búsquedas (RP-5.5, primer tramo)

Qué es: un informe de solo lectura con las dos cifras que el plan pide para RP-5.5 y que no existían (hallazgo H27): cuánto de lo que las
pasadas preguntan a la web lo responde la caché, y cuántas búsquedas idénticas se pagaron dos veces dentro de la vigencia de su propia
respuesta. El criterio del plan es **cero** de las segundas en siete días.

Qué no es: no cambia qué se busca, cuándo ni cuánto se gasta. No aplica todavía la regla de vigencia del plan («un hecho de equipo vigente
sirve para su siguiente partido»): esa regla usa la vigencia del esquema único de hechos y espera a RP-4.1.

**Estado a 29-nov-2026: escrito y probado en local; sin desplegar; no hay ninguna cifra de producción.** No tiene interruptor porque no
cambia nada: solo lee.

## Las dos cifras

1. **Tasa de reutilización.** De las búsquedas que las pasadas pidieron (`web_asked` en los contadores de cada pasada), cuántas respondió la
   caché sin pagar (`web_asked` menos `web_searches`). Se da para la ventana entera, por tipo de pasada y por día. La investigación v2 lleva
   sus propias cuentas en las mismas filas y se dicen aparte: pedidas, pagadas, respondidas por la caché y las que ni se preguntaron porque
   la respuesta de la entidad seguía vigente.
2. **Búsquedas repetidas.** Cada búsqueda pagada es una fila del libro de gasto (`ai.usage`) con la clave de su respuesta en la caché. La
   clave lleva la consulta, el nivel y el tramo del partido (las últimas doce horas antes del saque, o antes), así que dos pagos de la misma
   clave son la misma pregunta para el mismo momento del mismo partido. La respuesta del primero se guardó cuatro horas (tramo final) o un
   día (antes): un segundo pago dentro de ese tiempo es una búsqueda que la caché debía haber respondido.

## Lo que puede ser un par de pagos de la misma clave

| Palabra | Qué significa | Cuenta para el criterio |
|---|---|---|
| `repetida` | Pagada otra vez dentro de la vigencia de la primera respuesta | Sí: es lo único que lo incumple |
| `por_comprobar_v2` | La investigación v2 volvió a pagar a las cuatro horas o más, dentro del día de vigencia. Su regla lo permite si un equipo del partido tenía otro partido más cercano; el libro no lo dice | No; se lista para comprobarlo a mano |
| `saque_cambiado` | Con la hora de saque de hoy, los dos pagos caen en tramos distintos, y una misma clave no puede: el partido cambió de hora | No; se lista |
| `sin_partido` | El libro ya no conoce el partido de uno de los dos pagos (se borró) y la vigencia no se puede reconstruir | No; se lista |

El informe dice «se cumple» solo con cero repetidas y cero pares por comprobar. Con pares por comprobar y ninguna repetida dice «sin
veredicto», nunca «se cumple».

## Por qué puede haber repeticiones (hipótesis, sin medir)

La caché se consulta antes de cada búsqueda, así que una pasada que termina bien no repite. Pero el libro de gasto escribe por su propia
conexión y la respuesta guardada en la caché va en la transacción de la pasada. Si una pasada falla después de pagar, el pago queda en el
libro y la respuesta se pierde, y la pasada siguiente paga la misma búsqueda otra vez. **Si eso ocurre en producción, y cuántas veces, no lo
sé: es justo lo que este informe mide.** Si la cifra sale distinta de cero, el arreglo (guardar la respuesta fuera de la transacción de la
pasada) es el siguiente paso de RP-5.5, con su propio cambio.

## Cómo se lee

```
python -m scripts.ia_search_reuse [--days 7] [--until 2026-12-07T00:00:00+00:00] [--json]
```

Por defecto, los siete días que terminan ahora. Abre la base en modo de solo lectura. Dice primero el criterio, después las repetidas con
su coste, las búsquedas pagadas, la tasa de reutilización y, al final, el estado de la caché **en este momento** (no es de la ventana: una
fila de la caché se sobrescribe al refrescarse).

El plan pide un informe semanal: es este mismo comando. No añade ningún trabajo al planificador; quién lo corre cada semana es cosa de
Infraestructura o tuya.

## Límites que conviene saber

1. El libro no guarda el tramo del partido: se reconstruye con la hora de saque que el partido tiene hoy. Un partido reprogramado sale como
   `saque_cambiado` y hay que mirarlo a mano.
2. Para la investigación v2, un segundo pago a las cuatro horas o más no se puede juzgar desde el libro (`por_comprobar_v2`).
3. Una pasada que pagó sin contar lo que preguntó queda fuera de la tasa y el informe dice cuántas son. Ocurre con pasadas anteriores a ese
   contador y cuando v2 sustituye a v1 (entonces la tasa que vale es la de v2).
4. La tasa cuenta búsquedas, no páginas: una página ya leída que no se vuelve a leer es otro ahorro y no está en esta cifra.
5. No mide búsquedas «casi iguales» (el mismo equipo para su siguiente partido): eso es la regla de vigencia, que espera a RP-4.1.
6. Una búsqueda que lances a mano desde la consola («Ejecutar ahora») se paga y está en el libro, así que cuenta entre las pagadas y puede
   salir como repetida; pero no es una pasada, así que no entra en la tasa.
7. No hay cifras de producción.

## Pruebas

- `tests/unit/test_search_reuse.py` (34): la vigencia es la de los colectores, leída de su código; cada caso de un segundo pago; la tasa (y
  «sin dato» cuando no se preguntó nada, nunca un cero); el informe; solo lee y nada que decida lo importa.
- `tests/integration/test_search_reuse.py` (6), con base de datos real: un mundo con repeticiones en los dos tramos, un pago de v2, un par que
  cruza el inicio de la ventana, un partido movido, un pago sin partido y lo que no es un pago (búsqueda fallida, otro propósito, fila sin
  clave); la tasa de las pasadas; la caché; ventanas más cortas y vacías; el informe no escribe nada.
- 32 mutaciones del código, una a una (límites de la vigencia, la regla de v2, el prefijo, los bordes de la ventana, la tasa, el veredicto
  y el informe): las pruebas detectan las 32.
