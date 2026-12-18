# IA-408 · El calibrador con todos los resultados, en sombra y con tu firma

*Intelligence, 16-dic-2026. Sigue a IA-407 (AD-B11).*

## Qué hace

AD-B11 dio **PASA** en cuatro mercados y líneas (medición del 16-dic, 03:15 UTC):

| Rama | Mercado | Con qué cifra se ajusta |
|---|---|---|
| A | Más/menos 2,5 sin cuota | `forecast-v1`, 48 h antes del saque |
| A | Ambos marcan sin cuota | `forecast-v1`, 48 h antes del saque |
| B | Mitad con más goles | `family-v1`, 12 h antes del saque |
| B | Mitad con más goles del visitante | `family-v1`, 12 h antes del saque |

Este PR los ajusta cada día en producción con las mismas reglas del protocolo: ventana de 28 días, solo partidos que empezaron al menos 3 horas antes de que comenzara el día de Bogotá, y al menos 500 partidos en 3 días.

- **Dónde se guarda.** En `intel.outcome_calibrators` (migración 0194). Es una tabla propia, porque los lectores de `intel.calibrators` tomarían estos ajustes como suyos.
- **Cuándo corre.** El worker (`outcome_cal_fit`) lo hace a las 05:15 UTC, un cuarto de hora después de empezar el día de Bogotá. Una fila por mercado y día.
- **Interruptor.** `FBI_OUTCOME_CAL`, en `shadow` de serie; `off` lo detiene.
- **Qué no hace.** Nadie lee estos ajustes para mostrar nada. Todavía no cambia lo que ve el lector.

## Tu firma

La firma es por mercado y línea. La base de datos rechaza un CAMPEÓN sin un ajuste con veredicto PASA.

```
docker exec -w /app predigol-worker python -m scripts.ia_outcome_cal_fit sign --market OU --line 2.5 --role CHAMPION --signed-by "Simon" --signature "<tus palabras>" --confirm-owner
docker exec -w /app predigol-worker python -m scripts.ia_outcome_cal_fit sign --market BTTS --line 0 --role CHAMPION --signed-by "Simon" --signature "<tus palabras>" --confirm-owner
docker exec -w /app predigol-worker python -m scripts.ia_outcome_cal_fit sign --market HSH --line 0 --role CHAMPION --signed-by "Simon" --signature "<tus palabras>" --confirm-owner
docker exec -w /app predigol-worker python -m scripts.ia_outcome_cal_fit sign --market HSH_AWAY --line 0 --role CHAMPION --signed-by "Simon" --signature "<tus palabras>" --confirm-owner
```

Con `RETIRED` en lugar de `CHAMPION` se retira. `python -m scripts.ia_outcome_cal_fit status` dice el último ajuste y el papel de cada uno.

## Lo que viene después

Que el lector vea más/menos 2,5 y ambos marcan de los partidos sin cuota va en otro PR. Tendrá su interruptor apagado, que Seguridad añade al kit, y la aceptación de UX para la etiqueta. Los mercados por mitad todavía no tienen pantalla para el lector.

## Despliegue

Lleva la migración **0194** (dos tablas nuevas, sin datos) y las líneas de esas tablas en el manifiesto de permisos (`deploy/vps/db/grants.sql`). El trabajo del worker empieza solo después del despliegue, en sombra.
