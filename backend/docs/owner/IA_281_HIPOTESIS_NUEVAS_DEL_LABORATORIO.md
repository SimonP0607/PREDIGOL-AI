# IA-281 · Seis hipótesis nuevas del laboratorio (C-26)

*Segunda auditoría, 4-dic-2026. `parlay-lab-patterns-v1`; mismas reglas que IA-260.*

## Qué pide la auditoría

«Calidad sobre cantidad»: preguntas nuevas sobre número de selecciones, cuotas, probabilidad y mercados, y ninguna recomendación al usuario sin hallazgo sostenido y firma (D9).

## Las seis

| Clave | Métrica | Grupo frente a referencia | Dirección esperada |
| --- | --- | --- | --- |
| `una_seleccion_menos_optimista_que_dos` | optimismo | 1 selección frente a 2 | menor |
| `largas_mas_optimistas_que_cortas` | optimismo | 6 a 20 frente a 2 a 5 | mayor |
| `conjunta_baja_mas_optimista` | optimismo | conjunta ≤ 10 % frente a ≥ 30 % | mayor |
| `cuota_combinada_baja_acierta_mas` | acierto | cuota < 2,5 frente a 5–10 (control) | mayor |
| `doble_oportunidad_menos_optimista` | optimismo | con doble oportunidad frente a sin ella | menor |
| `pocas_selecciones_mejor_retorno` | retorno hipotético | 1–2 frente a 4 o más | mayor |

Todas sobre combinaciones elegibles. Medido en producción (solo lectura, 4-dic): hoy el laboratorio solo tiene combinaciones de 2 a 5; las de 1 y de 6 a 20 empezarán con `FBI_PARLAY_LAB_LEGS=shadow`. Las hipótesis están escritas **antes** de que exista una sola de esas combinaciones.

## Reglas que no cambian

- Se registran una vez (el trabajo del informe diario, ~05:20 UTC); solo cuentan las combinaciones conocidas después de su registro.
- La unidad de muestra es el grupo independiente (componentes que comparten selección). Umbrales intactos: 200 grupos por lado y 28 días para pasar de «exploratoria»; el criterio de 30 días de C-25 sigue en la consola.
- Benjamini-Hochberg corre sobre todas las hipótesis evaluadas a la vez: con dieciséis, el ajuste de las diez anteriores es **más estricto**, nunca más laxo.
- `sustentada` no promueve nada: va al dueño. Ninguna consecuencia sobre D8; ninguna recomendación a usuarios sin firma (D9).

## Pruebas

`tests/unit/test_parlay_lab_patterns.py` (`test_ia281_*`: columnas conocidas, grupos disjuntos, umbrales), `tests/integration/test_parlay_lab_patterns_db.py` (registro de las dieciséis), ejemplos regenerados en `backend/docs/owner/ejemplos_laboratorio_parlays/`.
