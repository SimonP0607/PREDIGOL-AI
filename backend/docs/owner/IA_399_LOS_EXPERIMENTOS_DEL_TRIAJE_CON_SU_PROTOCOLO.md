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

## Las tres cuentas (IA-688, 31-dic-2026)

**Estado: escritas y probadas con partidos inventados, cuya respuesta se conoce. No se ha mirado ningún resultado.** Sin ellas, una prueba con su muestra completa se quedaba esperando. El 30 de diciembre la de las ausencias llevaba 621 partidos de 1.500: los completa hacia mediados de enero.

El protocolo de cada una es el que se firmó el 16 de diciembre, con la misma huella. Esto es lo que dejaba por decir, fijado hoy, antes de calcular nada:

| Prueba | Qué se fija hoy |
| --- | --- |
| **EXP-E10 · ausencias no avisadas** | **Falta** quien no está en la lista oficial de su equipo, ni en el once ni en la banca, que es lo que llamó «ausencia no avisada» el estudio del que salió la hipótesis. Solo se pregunta a una lista vista antes del saque y completa (18 hombres o más). Quien está en ella con otro número no falta. **Avisada:** su baja o su duda estaba guardada antes de ver la lista, del proveedor o de la prensa. **La cifra que se corrige** es la del modelo de la página, antes de calibrar. Las dos versiones, con la variable y sin ella, se ajustan igual y con los mismos partidos anteriores a la firma |
| **EXP-E9 · señales de la revisión** | **Tiene la señal** la selección a la que se la dio en contra la última revisión por reglas antes del saque. Un día en que todas la tienen no hay con quién compararla, y no cuenta |
| **EXP-E11 · Menos de y Ambos No** | Se mide con el resultado de los 90 minutos. Una línea en la que los goles caen justos no cuenta |

- **Se mira una vez.** Los tres protocolos dicen que la espera no se alarga: con la muestra completa, «no alcanza para decidir» también es una respuesta, y la prueba no se repite hasta que salga lo que uno quiere. Antes de tener la muestra completa no se calcula nada.
- **Lo demás se cuenta aparte y nunca decide:** cuánto habría dado una unidad por selección, lo mismo con el precio de las casas en lugar del modelo, y si la variable acerca el modelo al cierre.
- **EXP-E2 (bajas clave en la alineación oficial) reconoce ya a quien tiene dos números.** Contaba como baja a quien era titular con el otro. El 30 de diciembre llevaba 406 casos de 500 y los completa en la primera semana de enero: se corrige antes de que se mire.

## Qué no hace

- **No da una respuesta antes de tiempo.** Los contadores cuentan días, partidos y pronósticos; el lanzador del servidor mira cada día si alguna muestra está completa.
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
  - cada corredor lee lo que dice su protocolo: quién faltaba y qué se había dicho, el último pronóstico antes del saque, las señales de la última revisión (IA-688);
  - cada contador cuenta solo lo que nombra su protocolo, con seis casos de exclusión en EXP-E9, cuatro en EXP-E10 y siete en EXP-E11;
  - el monitor deja de contar una hipótesis cubierta y sigue contando una que no lo está.
- **Pruebas existentes:** las que usaban «EXP-E9» como ejemplo de experimento sin protocolo pasan a usar «EXP-E12».

## Despliegue

Sin interruptor ni migración. Después del despliegue, `python -m scripts.exp_run --status` lista los tres con su muestra. El monitor del ciclo deja de contar como «sin experimento» las nueve hipótesis cubiertas. Las otras ocho siguen contando: van al próximo triaje.
