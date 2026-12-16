# IA-399 · Los experimentos del triaje, con su protocolo firmado antes de mirar

*Intelligence, 15-dic-2026. Decisión del dueño del mismo día: «apruebo el triaje f8d12bf5».*

## Qué pasaba

El triaje mandó cinco hipótesis a experimento. Un experimento no empieza sin su protocolo: qué pregunta, con qué datos, cómo se mide y cuándo cuenta como éxito o como abandono, escrito antes de mirar los datos. Sin protocolo, el monitor del ciclo de investigación las cuenta como «aceptadas sin experimento». Ya contaba así cuatro hipótesis de señales aceptadas el 27-nov.

## Qué hace

Registra tres protocolos el 16-dic-2026 (`SIGNATURE_TRIAGE`). Solo cuenta lo que se juega desde esa fecha. Los datos de los que salieron las hipótesis solo sirven para validar.

| Protocolo | Pregunta | Responde a | Muestra y cuándo se mira |
| --- | --- | --- | --- |
| EXP-E9 · Señales de la revisión como filtro | ¿Las selecciones con una señal de la revisión por reglas pierden más valor frente al cierre que las demás del mismo día? | 564 (rumor en contra) y 61 (datos no listos), del triaje; 187, 188, 295 y 373, aceptadas el 27-nov; 114 (el revisor penaliza de más), con dos de sus segmentos | Una sola vez, a las ocho semanas (56 días de Bogotá con selecciones, hacia el 10-feb-2027), con 200 selecciones por señal |
| EXP-E10 · Ausencias no avisadas de titulares | ¿Contar los titulares habituales que faltan en la alineación sin baja avisada mejora la pérdida logarítmica del 1X2? | 22 | 1.500 partidos con alineación y pronóstico, de ellos 300 con una ausencia así |
| EXP-E11 · Menos de y Ambos No cuando el modelo se aleja del mercado | Si el modelo en bruto supera al mercado en más de 0,25, ¿contraer su probabilidad a medio camino mejora la que se publica? | 535 | 150 pronósticos |

Los números de hipótesis son los de producción. En el código, cada hipótesis se reconoce por su clave (`dedup_key`), que es la misma en cualquier base.

## Lo que encontré al medir (solo conteos, sin mirar resultados)

Ritmos de los 14 días anteriores a la firma:

- **EXP-E9, selecciones por señal y día:**
  - rumor en contra: 28;
  - mercado muy en contra: 24;
  - riesgo de rotación: 11;
  - mercado disperso: 5;
  - nada en juego: 4;
  - datos no listos para el modelo: 0,8.

  A ese ritmo, **la hipótesis 61 no llegará a 200 casos en esta temporada**. Su segmento quedará «insuficiente». Propongo archivarla por falta de muestra en el próximo triaje.
- **Hipótesis 114.** Cuando hay rumor en contra o mercado muy en contra, el revisor combinado aprobó 16 selecciones de 696. Comparar las aprobadas con las rechazadas no daría muestra. Por eso la responde EXP-E9: si las selecciones con esas señales no pierden más valor que las demás, el revisor penaliza de más.
- **EXP-E10.** En las dos primeras semanas de diciembre hubo 1.117 partidos con alineación y pronóstico antes del saque, unos 75 al día. La muestra estará en unas tres semanas.
- **EXP-E11.** En las dos primeras semanas de diciembre hubo 40 pronósticos así, unos 3 al día. La muestra estará en unas ocho semanas. **La probabilidad publicada no se alejó del mercado más de 0,25 en ninguno de los 1.425 partidos**: la calibración ya contrae. Si el experimento termina en abandono, la respuesta será que lo que pide la hipótesis ya se hace.
- **Ocho hipótesis aceptadas en octubre y noviembre siguen sin experimento:** 1, 2, 3, 4, 5, 19, 20 y 160. Algunas pueden estar respondidas por trabajo ya hecho; por ejemplo, la 2 por el consenso de cierre. Este PR no las toca: van al próximo triaje.

## Qué no hace

- **No calcula ningún resultado.** Los contadores cuentan días, partidos y pronósticos. Los corredores llegarán en su propio cambio, antes de que se alcance cada muestra, y sin ellos el lanzador nunca arranca un experimento.
- **No cambia ninguna regla, ningún modelo ni ningún pick.** Un éxito solo propone; la decisión es del dueño.
- **No cambia los ocho protocolos del plan.** Sus huellas siguen iguales y cuentan desde su propia firma (26-nov).

## Pruebas

- **Unitarias (`test_exp_protocol.py`):**
  - las huellas de los tres protocolos, fijadas;
  - la firma, posterior a la de los ocho;
  - las claves de las hipótesis de la IA, comprobadas con la fórmula de `evolution.propose`;
  - los segmentos de EXP-E9 son las señales, en el mismo orden;
  - los umbrales coinciden con el texto de cada protocolo;
  - un veredicto anterior a la firma se rechaza.
- **De integración (`test_exp_triage_ia399.py`):**
  - con una base vacía, cada contador da 0 y ninguno toca;
  - cada contador cuenta solo lo que nombra su protocolo, con seis casos de exclusión en EXP-E9, cuatro en EXP-E10 y siete en EXP-E11;
  - el monitor deja de contar una hipótesis cubierta y sigue contando una que no lo está.
- **Pruebas existentes:** las que usaban «EXP-E9» como ejemplo de experimento sin protocolo pasan a usar «EXP-E12».

## Despliegue

Sin interruptor ni migración. Después del despliegue, `python -m scripts.exp_run --status` lista los tres con su muestra. El monitor del ciclo deja de contar como «sin experimento» las nueve hipótesis cubiertas. Las otras ocho siguen contando: van al próximo triaje.
