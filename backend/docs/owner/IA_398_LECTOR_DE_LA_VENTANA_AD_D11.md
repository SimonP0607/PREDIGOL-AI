# IA-398 · El lector de la ventana de AD-D11 (retiro condicionado de la revisión con modelo)

*Sesión Intelligence, 15-dic-2026. Código: `fbi.ai.review_retirement_readers` (`review-retire-pairs-v1`) y la orden `python -m scripts.ia_review_retire`. Solo lee.*

## Para qué sirve

Tu decisión 9 del 15-dic-2026, sobre la revisión de picks con el modelo: «hazlo siempre y cuando sea a mejorar el sistema, reducirla a una muestra».

Reducir la revisión a una muestra es el paso `sample` de `FBI_REVIEW_V2`: el modelo solo revisa un 20 % fijo de las selecciones, que sirve de grupo de control. El protocolo AD-D11 que firmaste el 19-nov (decisión DM-10; la firma quedó registrada el 20-nov a las 08:53 UTC) solo permite dar ese paso si el camino nuevo no es peor frente al cierre. El camino nuevo es decision-v2, con las reglas y el Consejo reducido. La comparación (`compare`) existía, pero nada la leía de la base. Este cambio la lee.

## Qué lee (el protocolo, palabra por palabra)

- **Población.** Las selecciones que review-v2 revisó con modelo (`ai.pick_reviews`, motor `llm`, estado `ok`, antes del saque) y que decision-v2 decidió en sombra, con su evaluación `eval-sel-v1` y su precio de cierre (`clv-v1`).
- **Referencia.** review-v2 se queda con la selección cuando la revisión combinada más reciente antes del saque es APPROVE.
- **Camino nuevo.** Se queda con la selección cuando decision-v2 la tomó.
- **Ventana.** Las cuatro semanas siguientes a la firma: del 20-nov a las 08:53 UTC al 18-dic a las 08:53 UTC. Nada anterior a la firma cuenta, ni un partido ni una revisión.
- **Día de cada par.** El día de Bogotá del saque. El intervalo vuelve a muestrear días enteros.

## Qué dice y cuándo

- **Mientras la ventana está abierta,** dice solo cuántos pares y días hay, sin veredicto. Un criterio que se lee mientras crece la muestra, y se usa en la primera lectura favorable, ya no es el criterio firmado.
- **Hasta hoy** (15-dic, solo el tamaño, sin mirar resultados): 1.582 pares en 26 días. El mínimo del protocolo es 300 selecciones y 14 días.
- **Cuando la ventana cierre** dará la comparación:
  - la diferencia pareada frente al cierre, con su intervalo del 95 %;
  - el veredicto: `NO_INFERIOR` si el extremo inferior es mayor o igual que −0,005; `INFERIOR` si no; `INSUFICIENTE` si falta muestra.
- **Cuándo la corro:** el 18-dic por la tarde (UTC), cuando estén liquidados los partidos del 17-dic.

```
python -m scripts.ia_review_retire
```

## Qué pasa después

Un veredicto no enciende nada. Cada paso de `FBI_REVIEW_V2` es tuyo, firmado, y además hoy `FBI_REVIEW_V2` no está en la lista de palabras que el kit puede cambiar.

- **Si sale `NO_INFERIOR`:** te propongo el paso `sample` con dos datos.
  - La medida de lo que cambia en la revisión combinada sin el modelo (`effect_of_removal`).
  - Su ahorro: la revisión con modelo costaba de US$ 1,8 a 3,9 al día en diciembre.
  - Para darlo hay que añadir la palabra al kit junto con Seguridad.
- **Si sale `INFERIOR` o `INSUFICIENTE`:** la revisión sigue como está y te explico por qué.

## Pruebas

`tests/integration/test_review_retirement_readers_ia398.py` cubre lo siguiente:

- sin firma no hay ventana, y la ventana dura cuatro semanas desde la firma vigente;
- la población excluye lo que el protocolo excluye: lo revisado solo por reglas, la revisión fallida, lo anterior a la firma, la revisión posterior al saque, lo que no tiene cierre, lo que queda fuera de la ventana y decision-v1;
- con la ventana abierta solo da el tamaño, y con la ventana cerrada da la comparación sin decidir nada;
- la orden en solo lectura.

`tests/unit/test_protocol_signatures.py` añade este lector a la lista cerrada de lectores del registro de firmas.
