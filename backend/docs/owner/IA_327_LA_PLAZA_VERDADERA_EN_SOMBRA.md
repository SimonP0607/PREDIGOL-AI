# IA-327 · Las comprobaciones de plazas conocen la plaza verdadera también en sombra (8-dic-2026)

**Qué pasaba.** Con el interruptor de plazas `FBI_CONTEXT_PLACES` en sombra, que es como está ahora, los datos de la crónica dicen «zona de ascenso» sin distinguir el ascenso directo del playoff. El paquete sí guarda la plaza concreta, pero la crónica no la recibe. Por eso IA-323 no podía juzgar «ascenso directo» en sombra, y el modelo lo inventaba. Crónicas de lectores reescritas el 8-dic:

- «VVV Venlo ocupa la tercera plaza de ascenso directo» (14:09 UTC): VVV es 3.º y está en el playoff. En la Eerste Divisie el ascenso directo es solo para los dos primeros.
- «West Ham está a 1 punto de la zona de ascenso directo» (14:09 UTC): está a 1 punto del playoff.

**Qué cambia.**

1. La entrada de la crónica guarda, para cada equipo, las plazas concretas que trae el paquete: la propia, la de la zona de arriba y la de la de abajo. **No se envían al modelo** ni cuentan para la huella de entrada, así que no se reescribe ninguna crónica por esto.
2. Antes de las comprobaciones de plazas (IA-323), cada dato de zona o de distancia citado recibe esa plaza. Así, en sombra y encendido se comprueba lo mismo:
   - «ocupa la tercera plaza de ascenso directo» se rechaza si la plaza del equipo es el playoff;
   - en las frases de IA-323 también se lee una palabra entre el artículo y la plaza: «la **tercera** plaza de…».
3. Comprobación nueva de distancias. «A N puntos de la zona de ascenso directo» (o «… del playoff») se rechaza si las distancias citadas de ese equipo no son a esa plaza. Un equipo cuyas plazas no se conocen no se juzga.

**Comprobado.**

- **Repetición de solo lectura**, sin llamar a ningún modelo. Abarca las crónicas de lectores aceptadas del 1 al 8-dic hasta las 15:00 UTC: 478 crónicas que se reconstruyen con la misma huella de entrada, con 12.914 frases.
- Frente al código desplegado, IA-327 rechaza **10 frases más, y las 10 son falsas**:
  - 9 cuentan como distancia al ascenso directo lo que es la distancia al playoff, en los dos idiomas. Afecta a Cremonese y Catanzaro, Hellas Verona, Córdoba y Las Palmas, West Ham (tres veces) y Wrexham. Todos están por debajo del playoff.
  - 1 es «VVV Venlo ocupa la tercera plaza de ascenso directo».
- La huella de entrada con y sin las plazas verdaderas es la misma, y el modelo no las recibe: lo comprueba la prueba unitaria `test_the_true_places_are_checked_in_shadow_too_and_a_distance_to_the_right_place_ia327`.
- Pasan las pruebas unitarias de narrativa, crónica, historia, lectura y v4, y 161 de integración de narrativa, crónica y lectura. `ruff check` y `mypy` limpios.

**Riesgo y vuelta atrás.** Solo se añaden lecturas a las comprobaciones. El modelo no ve nada nuevo y la huella de entrada no cambia. Una frase rechazada se quita (rescate IA-264). Vuelta atrás: revertir el commit. `FBI_CONTEXT_PLACES` sigue en sombra.
