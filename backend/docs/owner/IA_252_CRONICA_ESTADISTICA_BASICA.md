# IA-252 · La crónica estadística básica de un partido (solo lectura)

Tercer tramo de la corrección pedida tras las capturas del 1-dic-2026 (apartado 2 del encargo: «una crónica estadística básica por partido, sin investigación web»). Diagnóstico: `claude/DIAGNOSTICO_EXPLICACIONES_CAPTURAS_20261201.md`.

## Qué es

Un texto por plantilla, sin modelo de lenguaje y sin web, que describe a los dos equipos con las cifras ya guardadas (documentos C-13, la serie de partidos, la fuerza de los rivales por Elo, las alineaciones del paquete y el precio de consenso). No recomienda, no pronostica y no cambia ninguna probabilidad.

Once secciones, siempre en este orden: **ataque, defensa, forma, casa y fuera, goles, córners, tarjetas, alineaciones, calendario, rivales y mercado.**

## Qué lleva cada línea

Cada línea dice la cifra, su muestra («12 partidos»), la cifra de la liga y dónde se sitúa el equipo entre los de su liga («su cifra supera a la de 60 de cada 100 equipos»: es el percentil de la cifra cruda, **no dice si eso es bueno**). Cada línea lleva su cita: documento, clave, muestra y fecha de cálculo, para poder volver a encontrar la cifra.

## Qué NO hace

* No inventa. Una cifra que el documento no publica, con menos de 3 partidos o sin la referencia de la liga se **deja fuera** y la sección dice por qué (`sin_documento`, `cifra_no_publicada`, `muestra_insuficiente`, `sin_referencia_de_liga`, `sin_partidos`, `pocos_rivales_ubicados`, `sin_precio`, `referencia_insuficiente`). Una sección sin nada dice «sin dato».
* El calendario cuenta los días desde el último partido **en esta competición** y lo dice: otras competiciones no se leen aquí.
* Las alineaciones solo dicen si están confirmadas o no; nunca quién juega.
* El mercado da las cuotas justas solo con tres casas o más; con menos dice que la referencia es insuficiente, y una referencia de más de 180 minutos dice su edad.
* Ningún texto lleva el signo de porcentaje ni las palabras de certeza o de apuesta del verificador (`fbi.narrative.job.FORBIDDEN`).

## El control por código

`check` comprueba: las once secciones en su orden; cada línea con su cita; cada número del texto es uno de los que llenó la plantilla (ninguno propio); sin palabras prohibidas; una sección vacía dice por qué. Si una crónica no pasa, es un defecto que corregir, nunca algo que mostrar.

## Cómo verlo (solo lectura)

    python -m scripts.ia_basic_chronicle --fixture 7821
    python -m scripts.ia_basic_chronicle --sample 20 --days 3

La muestra informa, por sección, en cuántos partidos hay al menos una línea y qué códigos explican las que faltan; es lo primero que hay que leer antes de enseñar nada.

## Estado

Preparada en código y pruebas (15 unitarias, 3 con base real). Sin migración, sin interruptor, sin escritura, sin consumidor: **no la lee ninguna pantalla ni decisión**. Para mostrarla hace falta el contrato con UX/UI (resumen corto + «Ver análisis completo», sin cifras de producción en el lienzo oficial) y la medición del informe de muestra en producción.
