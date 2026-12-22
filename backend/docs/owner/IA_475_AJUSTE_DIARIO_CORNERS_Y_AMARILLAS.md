# IA-475 · Córners 9,5 y amarillas del visitante 2,5: el ajuste de cada día, en sombra

*Intelligence, 17-dic-2026. Sigue a IA-410 (AD-B14) y a IA-408. Tu firma del 17-dic: «Firmo AD-B14» — «SI ACEPTO Y FIRMO».*

## Por qué

AD-B14 (medición del 16-dic, 05:04 UTC) pasó 8 líneas de córners y amarillas de `family-v1`:

- **Dos con el calibrador** («PASA (calibrada)»): córners totales 9,5 y amarillas del visitante 2,5. El modelo se pasaba y el calibrador lo corrige: ECE de 0,038 a 0,012 en córners y de 0,050 a 0,024 en amarillas.
- **Seis con la cifra del modelo tal cual** («PASA (sin ajuste)»): córners 12,5, córners «quién tiene más», amarillas totales 2,5, del local 1,5 y 2,5 y del visitante 1,5. No necesitan ajuste.

Antes de que un lector vea la cifra calibrada de las dos primeras, el calibrador tiene que ajustarse cada día con los partidos recientes, como los cuatro de AD-B11 (IA-408). Eso hace este PR.

## Qué hace

- **El mismo ajuste que midió AD-B14**, sin cambiar nada: la cifra de `family-v1` vigente 12 horas antes del saque, ventana de 28 días, solo partidos que empezaron al menos 3 horas antes de que comenzara el día de Bogotá, y al menos 500 partidos en 3 días.
- **Se liquida con el conteo del partido.** Córners con la regla `corners_ft@v1` y amarillas con `yellow_ft@v1`, leídos por la puerta de las familias, tal como se conocían al empezar el día. Un partido sin conteo completo no cuenta, nunca como cero.
- **Dónde se guarda.** En `intel.outcome_calibrators`, la tabla de IA-408, con la rama D. Cada ajuste lleva el sello de AD-B14, su veredicto («PASA (calibrada)») y la hora de la medición.
- **Cuándo corre.** El mismo trabajo del worker (`outcome_cal_fit`, 05:15 UTC), en sombra (`FBI_OUTCOME_CAL`). Una fila por línea y día.
- **Qué no hace.** No cambia lo que ve el lector. Las seis líneas «sin ajuste» no tienen calibrador que ajustar.

## Tu firma

Ya diste tu palabra para las 8 líneas. Para las dos con calibrador, la firma se registra por línea cuando exista su primer ajuste (la base de datos rechaza un CAMPEÓN sin un ajuste con veredicto PASA). Intelligence la registrará con tu frase al día siguiente del despliegue:

```
docker exec -w /app predigol-worker python -m scripts.ia_outcome_cal_fit sign --market CORNERS_OU --line 9.5 --role CHAMPION --signed-by "Simon" --signature "<tu frase>" --confirm-owner
docker exec -w /app predigol-worker python -m scripts.ia_outcome_cal_fit sign --market YELLOW_OU_AWAY --line 2.5 --role CHAMPION --signed-by "Simon" --signature "<tu frase>" --confirm-owner
```

`python -m scripts.ia_outcome_cal_fit status` dice el último ajuste y el papel de cada línea.

## Lo que viene después

Que el lector vea córners y tarjetas va en otro PR, con su interruptor apagado (`FBI_FAMILY_READERS`), cuando UX responda al contrato (`claude/CONTRATO_CORNERS_TARJETAS_PARA_UX_20261216.md`).

## Despliegue

Lleva la migración **0195**: la columna `branch` de `intel.outcome_calibrators` admite también `'D'`. Sin tablas, datos ni permisos nuevos. El primer ajuste de la rama D llega en la vuelta de las 05:15 UTC siguiente al despliegue.
