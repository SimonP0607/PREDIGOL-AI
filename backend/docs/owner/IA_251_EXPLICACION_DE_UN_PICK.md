# IA-251 · La explicación de un pick, en seis partes (solo lectura)

Segundo tramo de la corrección pedida tras las capturas del 1-dic-2026. Diagnóstico: `claude/DIAGNOSTICO_EXPLICACIONES_CAPTURAS_20261201.md`.

## Qué es

Una explicación de cada pick escrita solo con hechos: el plan de seis preguntas del partido (IA-245/246) construido **con los datos conocidos al elegir el pick**, la lectura rápida (IA-247) y el registro del propio pick. No hay modelo de lenguaje ni texto libre.

| Parte | Contiene |
| --- | --- |
| Selección | la selección en lenguaje llano |
| Fundamento | hasta tres hechos estadísticos a favor, cada uno con su muestra; si no hay ninguno, lo dice (`sin_respaldo`) |
| En contra | el hecho contrario de más peso y los **conflictos**: cifra del pick frente a la cifra única, versiones del modelo en desacuerdo, revisión que la rebajó, datos de más de un día al elegir |
| Cuota | la cuota tomada, lo que implica, la probabilidad justa del mercado (con tres casas o más), la cifra calibrada y la diferencia, con la frase de que una diferencia no prueba por sí sola que la cuota esté mal puesta |
| Límites | si es una selección de evaluación y por qué, si se buscó en la web, la muestra más pequeña, el nivel de evidencia |
| Auditoría | cuándo se eligió y con qué datos, cambios de horario y revisiones en orden. **Nunca es una razón deportiva** |

El veredicto es `explicable`, `en_conflicto` o `sin_respaldo`. Un pick sin respaldo no se justifica con texto de relleno: es candidato a abstenerse.

## La explicación de un parlay

`fbi.chronicle.parlay_explanation` (`parlay-explanation-v1`) responde por qué esas selecciones pueden combinarse y qué riesgo conjunto tienen, con nueve comprobaciones (`cumple`, `no_cumple` o `sin_medir`): selecciones explicables, precios válidos y vigentes al armarse (tres horas), partidos distintos y ningún equipo repetido (como mucho dos por competición), dependencia (los partidos distintos se **suponen** independientes y el texto dice que nadie la midió para ese parlay), probabilidad conjunta (el producto de las probabilidades bajas guardadas: una cota prudente, no una promesa), cuota combinada (producto de las cuotas), conflictos de cada selección visibles, liquidación coherente con las patas y parlay de evaluación no presentado como recomendación. Da el riesgo «1 de cada N», la selección más débil y qué probabilidad y cuota tendría el parlay sin cada selección. Veredicto: `combinable` o `no_combinable` (un partido repetido, una cuota que no es el producto, una liquidación que contradice las patas).

## Cómo verlo (solo lectura)

    python -m scripts.ia_pick_explanations --pick 466697
    python -m scripts.ia_pick_explanations --sample 50 --days 14
    python -m scripts.ia_pick_explanations --parlay 117

La muestra son los picks que entraron en un parlay en los últimos días (los N más nuevos, cada uno una vez, sin mirar su resultado). Informa cuántos se pueden explicar, cuáles contradice la evidencia y con qué conflictos, y cuántos tienen una referencia de mercado de menos de tres casas.

## Qué NO hace

No elige picks, no cambia ninguna probabilidad ni umbral, no se guarda, no tiene contrato, ruta ni interruptor, y nadie lo lee: ni una página, ni una decisión. Mostrarlo en las tarjetas es del siguiente tramo, coordinado con UX/UI, cuando la muestra de 50 salga limpia.

## Despliegue

Sin migración ni interruptor. Nada que encender.
