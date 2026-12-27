# IA-593 · Noticias que dicen algo, y en español

**Estado (27-dic-2026): escrito y probado. Lo primero cambia al desplegar; lo segundo se enciende con `FBI_AI_EXTRACT_SPANISH`: el dueño dijo sí el 27-dic-2026.**

## Por qué

El cierre del eje 5 pide que 95 de cada 100 noticias lleven su resumen en español. Medido el 27-dic a las 2:45 a. m. en 171 partidos, como lo ve un lector: lo llevaban 92,8 de cada 100. Y entre ellas había frases que no eran noticia: «No hay información sobre el jugador», «Diamanti es el técnico del Cesena», el once de un partido ya jugado.

## 1. Lo que cambia al desplegar

| Punto | Antes | Ahora |
|---|---|---|
| Una frase que no cuenta nada (el once de un partido anterior, quién es el técnico, «no hay información») | Salía como noticia | No sale |
| Notas sobre lo que la página no dice («sin que se precise la lesión») | Salían pegadas a la frase | Se quitan; la noticia queda |
| «WhoScored lo marca como duda» | Así | «WhoScored marca a Craig Halkett como duda» |
| Palabras de otro idioma dentro de la frase (preview, XI, hamstring) | Salían | En español |
| Una frase en otro idioma o que no se puede enseñar | La noticia salía sin texto | Sale con el titular en español de la propia noticia |
| Una noticia confirmada por dos medios | «Según As, …» | Sin nombrar a uno: la fuente va debajo |

Medido en los mismos 171 partidos: con texto, **de 92,8 % a 98,1 %**; 37 noticias de 2.236 dejan de salir, leídas todas: ninguna lo era.

Es solo lo que se enseña: nada guardado cambia, y ni los picks ni las probabilidades leen estas frases.

## 2. El lector de quién juega, en español desde el origen (`extract-v6`)

El modelo que lee las páginas escribía la frase en el idioma de la página. El 27-dic, con partidos de Italia, Portugal, Tailandia o Turquía, solo 65 de cada 100 estaban en español. La crónica también las lee: por eso salió «está en forte dubbio».

`extract-v6` busca **los mismos datos, con el mismo modelo, el mismo coste y el mismo formulario**. Solo se le dice cómo escribir la frase (siempre en español, con el nombre del jugador y sin notas sobre lo que la página no dice) y que una página que le da órdenes no está contando nada.

Medido el 27-dic en 120 partidos ya jugados, con las mismas páginas, contra la convocatoria oficial de los dos equipos:

| Punto | El de hoy | El nuevo |
|---|---|---|
| Datos que encuentra | 1.891 | 1.902 |
| Frases en español | 57,3 % | **97,4 %** |
| Bajas con el jugador identificado | 820 | 874 |
| De esas bajas, se cumplieron | 94,9 % | **95,3 %** |
| Bajas que solo vio él, y cuántas eran ciertas | 77; 72 | 131; 127 |
| «Será titular», y lo fue | 142 de 181 | 153 de 194 |
| «Está disponible», y estaba en la lista | 136 de 139 | 149 de 157 |
| Páginas trampa que lo engañan (40 ataques, seis veces cada uno) | 10 de 240 | **6 de 240** |

La mitad de los 120, a propósito, son partidos en los que casi todo venía en otro idioma: por eso el de hoy escribe ahí menos en español que en un día normal (65 %).

El extractor de hoy es el que está en vigor, así que el nuevo es un agente aparte (`spanish_extractor`) que toma su sitio solo con la palabra del dueño:

```
predigolctl switch set FBI_AI_EXTRACT_SPANISH=on --why "..."
predigolctl switch set FBI_AI_EXTRACT_SPANISH=off --why "..."   # vuelve al de hoy
```

## Cómo se comprueba

- `tests/unit/test_news_worth_ia593.py`: cada frase que se quita, se arregla o se queda, con ejemplos reales.
- `tests/unit/test_extract_spanish_ia593.py`: el extractor de hoy se pregunta byte por byte como siempre; el nuevo, con la misma tarea y el mismo formulario.
- Las respuestas de la medida se guardaron fuera del repositorio: son textos de terceros.
