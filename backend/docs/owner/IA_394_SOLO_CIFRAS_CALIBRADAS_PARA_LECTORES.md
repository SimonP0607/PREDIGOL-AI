# IA-394 · El lector solo ve probabilidades calibradas

**Estado (15-dic): probado en local. Sin migración ni interruptor. Orden del dueño del 15-dic-2026: «NO PUBLICAR PROBABILIDADES SIN CALIBRAR». Es también la regla 4 del §21 del plan maestro.**

## Qué pasaba

- El pronóstico del modelo (`forecast-v1`) guarda en cada mercado si se le aplicó un calibrador campeón (`CALIBRATED`) o no (`UNCALIBRATED`).
- El lector veía las dos cifras. La sin calibrar llevaba la etiqueta «estimación preliminar».
- Medido en producción (12 a 15-dic, 3 días):
  - solo tres mercados tienen calibrador: 1X2, ambos marcan y goles más/menos;
  - aun en esos, el 1X2 salió sin calibrar en 558 partidos y calibrado en 306;
  - los otros 31 mercados (córners, tarjetas, mitades, descanso/final…) no tienen calibración.

## Qué cambia

- **Página del partido** (`GET /matches/{id}/forecast`): el lector recibe solo los mercados calibrados.
  - Si ninguno lo está, la sección responde `not_available` con el código nuevo `not_calibrated`.
  - La web, sin un texto propio para ese código, enseña «No disponible para este partido».
- **Listas y Home** (`result_forecasts`, `likely_results`): un partido cuyo último pronóstico no está calibrado se queda sin pronóstico.
  - No se recurre a uno anterior que sí lo estuviera: sería viejo.
- **Lectura del partido, explicaciones y crónica de lectores:** leen el pronóstico tal como lo ve el lector, así que ya no reciben cifras sin calibrar.
  - Ya no sale el riesgo «sin calibrar».
  - Si no hay ninguna cifra calibrada, la lectura dice que no hay pronóstico que mostrar (`forecast_missing` y `no_forecast` con `not_calibrated`).
- **C-14** (las tres marcas de cada precio): la del modelo solo llega al lector calibrada. La sin calibrar pasa a `model_shadow`, que solo ve el dueño.
- **C-01 público:** una cifra sin calibrar queda con `readers_see: false`, fuera de la proyección pública. Los ejemplos del contrato se reescribieron.

## Qué no cambia

- La vista previa del dueño (`preview=shadow`) y las proyecciones privadas siguen viendo todas las cifras, con su etiqueta.
- La probabilidad que dan las cuotas (el mercado) sigue a la vista: no es una cifra del modelo.
- Las crónicas ya guardadas con una cifra sin calibrar se revisan solas, sin coste. La revisión de las crónicas a la vista (IA-340) ya no encuentra esa cifra en la lectura, así que quita la frase o retira la crónica.
- Revisado y ya fuera del alcance del lector: los escenarios (privados), las familias (privadas) y C-04 (tras `FBI_MATCH_INTELLIGENCE`, apagado).

## Para UX

- Código nuevo `not_calibrated` en `match.forecast.reason`. Un texto propio es opcional, por ejemplo: «PrediGol todavía no publica pronóstico de este partido: su cifra no ha pasado la calibración».
- La nota de Transparencia «Mostramos la cifra del modelo y la rotulamos "estimación preliminar"» deja de ser cierta para el pronóstico actual.

## Vuelta atrás

- Revertir el commit. No hay datos que deshacer.
