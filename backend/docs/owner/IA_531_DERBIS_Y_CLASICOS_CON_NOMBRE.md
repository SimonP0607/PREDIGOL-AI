# IA-531 · Los derbis y los clásicos, con su nombre

**Estado (23-dic-2026): probado en local y medido en producción, en solo lectura. Sin interruptor y sin migración.**

## Qué pasaba

Un partido era «derbi» si los dos campos estaban en la misma ciudad. Eso fallaba por los dos lados:

> «Derbi de la Eerste Divisie en la jornada 20 entre el Jong PSV U21 y el FC Eindhoven.»

> «Masr y Petrojet se enfrentan en un derbi de la Premier League.» (Egipto: los dos juegan en El Cairo.)

Y de un Real Madrid – Barcelona, un América – Deportivo Cali o un Inter – Juventus la crónica no decía nada.

## Cuánto

| Partidos de 30 días (23-dic, solo lectura) | Cuántos |
|---|---|
| Con un nombre que un profesional usaría (la lista nueva) | 77 |
| … de ellos, sin la marca de antes | 43 |
| Marcados como derbi solo por compartir ciudad | 74 |
| Crónicas que llamaron derbi a uno de esos | 27 |

## Qué hace ahora

- **Una lista escrita a mano, con la fuente de cada nombre** (`config/competitions/rivalries.yaml`): 350 entradas de más de 50 países, de clubes masculinos. La fuente es Wikidata o una página que los enumera.
- **La crónica llama al partido por su nombre:** «El derbi sevillano llega con…». Si el texto del modelo no lo dice, lo escribe el código: «Es el derbi sevillano.» También en la crónica básica.
- **Un control nuevo** quita la frase que:
  - llama derbi o clásico a un partido que no está en la lista, salvo que lo diga una noticia citada;
  - le pone el nombre de otro («el derbi madrileño» en un Getafe – Leganés).
- **La ficha lo recibe como dato** en `match_kind`: la clase (`derby` o `classic`) y el nombre en los dos idiomas.
- **No cambia ninguna probabilidad ni ningún pick.** Es un nombre, no un factor.

## Cómo se añade uno

Una línea en el archivo, con los identificadores del proveedor, el nombre en español y en inglés y su fuente. Un partido toma la primera entrada que tenga a los dos clubes, así que el nombre propio va antes que el general («el derbi del norte de Londres» antes que «un derbi londinense»).

    python -m scripts.rivalries check          # cada nombre es el de su identificador en la base
    python -m scripts.rivalries next --days 10 # los próximos de la lista

## Lo que no cubre

- **Selecciones, clubes femeninos y filiales.** La lista empieza por los clubes masculinos.
- **Dos clubes de la misma ciudad sin un nombre conocido** se cuentan como un partido normal.
