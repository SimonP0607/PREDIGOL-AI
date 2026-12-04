# IA-273 · Batería de contradicciones entre módulos (`coherence-v1`)

*Plan de ejecución de la segunda auditoría, requisito C-20 (primera parte). 4-dic-2026. Solo lectura; sin interruptor.*

## Qué pasaba

La auditoría vio un partido en el que Picks decía «gana el local» y un parlay del día llevaba la doble oportunidad del rival. Cada módulo decidía por su cuenta, y un lector que ve los dos recibe dos cosas opuestas.

## Qué es una contradicción

Dos selecciones del mismo partido que **no pueden ganar a la vez con ningún marcador**. Se comprueba con la misma regla de liquidación del producto (`fbi.picks.settlement.market_outcome`) sobre todos los marcadores de 0 a 9 goles por lado; una media victoria cuenta como victoria. No hay ninguna tabla de mercados escrita a mano.

- Son contradicción: «Local» y «X2»; «Más de 2,5» y «Menos de 1,5»; «Ambos marcan: sí» y «no».
- No lo son: «Más de 2,5» y «Menos de 3,5» (ganan las dos con tres goles), ni «Local» y «Más de 1,5».

Un mercado que la liquidación no conoce (córners, por ejemplo) se cuenta aparte y no se juzga.

## Qué mira

Por día de Bogotá:

- los picks de los partidos del día;
- las patas de los parlays del día y de los multidía.

Hay dos niveles:

- **Lector:** picks calificados o publicados (o liquidados que se publicaron) y parlays calificados.
- **Dueño:** además, la evaluación.

Cada contradicción se lista una vez, con los módulos y las referencias de cada lado, y se marca si cruza módulos.

Consola: `GET /admin/intelligence/coherence?day=AAAA-MM-DD&limit=100`.

## Aceptación (auditoría)

0 contradicciones en el nivel del lector durante 7 días seguidos. La segunda parte de C-20 (un veredicto de elegibilidad único que lean todos los módulos) se apoya en lo que esta batería encuentre.

## Vuelta atrás

Revertir el commit.
