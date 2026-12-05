# IA-288 · Protocolos preinscritos para encender la guardia y la elegibilidad única

*Auditoría correctiva, 5-dic-2026. Sin interruptor, sin migración, sin gasto: dos protocolos registrados en `fbi.research.protocol` (`SA_GATES`) con su huella fijada por pruebas.*

## Por qué

Dos activaciones pendientes cambian **qué selecciones pasan la puerta de valor** (picks del día, parlays, armador), no solo lo que se muestra:

| Interruptor | `on` hace | Protocolo |
| --- | --- | --- |
| `FBI_PICK_DISPLAY_PROB` (IA-270) | La puerta rechaza una selección 20 puntos o más lejos del mercado (`implausible_gap`) | `SA-IA270-GUARD` · `758ccb9a…` |
| `FBI_SHARED_ELIGIBILITY` (IA-279) | De dos selecciones contradictorias del mismo partido, todos los módulos dejan la de más valor esperado | `SA-IA279-ELIG` · `54ac5727…` |

El Plan Maestro (Fase 4) dice: «Ninguna regla de selección cambia sin su protocolo preinscrito». La evidencia de IA-270 es retrospectiva y ya se miró; estos protocolos la comprueban **solo con selecciones creadas después de su registro** (desde el 5-dic 05:00 UTC), con una sola evaluación.

## Qué fija cada uno

- **Guardia (`SA-IA270-GUARD`).** En la franja de 20 puntos o más: D = aciertos − mercado y M = modelo − aciertos, con bootstrap agrupado por partido. Se enciende si D ≤ 0,02 (extremo superior) y M ≥ 0,10 (extremo inferior). No se enciende si D > 0 con seguridad. Muestra mínima 2.000 selecciones (unos cuatro días).
- **Elegibilidad (`SA-IA279-ELIG`).** Por cada par contradictorio, beneficio por unidad de la que se queda menos la que sale. Se enciende si el extremo inferior es > −0,05 (no tira valor). Muestra mínima 500 pares (dos a tres días).

## Qué no hace

No enciende nada, no toca probabilidades, modelos ni registros pasados. Hasta la evaluación, los dos interruptores siguen en `shadow` y `off`.
