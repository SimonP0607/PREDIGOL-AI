# IA-308 · El tipo de una noticia desde su título (C-15, 6-dic-2026)

Las búsquedas de cada partido ya guardan sus páginas en el banco de noticias, en sombra y solo como enlace: no se publica nada. Cada página recibe un tipo leído de su título (bajas, alineaciones, convocatorias, declaraciones…). Ese tipo agrupa las historias y decide qué fuente puede informar de qué.

**Medido.** Etiqueté a mano, por el título, las 128 páginas que el banco guardó para partidos del grupo 1 desde el 5-dic. Antes, 70 páginas se quedaban sin tipo, porque las reglas solo entendían bien el español y el inglés: «probabili formazioni», «Pressekonferenz», «onze provável», «point presse» o «could miss» no se reconocían.

| | Bien tipadas | Sin tipo («contexto») | Con un tipo equivocado |
| --- | --- | --- | --- |
| Antes | 65 de 128 | 70 | 7 |
| Con IA-308 | 110 de 128 | 27 | 3 |

Todas las páginas a las que IA-308 da un tipo nuevo lo tienen bien: alineaciones, bajas, convocatorias y declaraciones. Una cita entre comillas en el título («Zanetti: "Dobbiamo dare il massimo"») se tipa como declaración cuando ninguna otra regla la reconoce.

**Límites.**

- Las reglas se escribieron sobre las mismas 128 páginas con que se miden. Se volverá a medir con páginas nuevas antes de usar el tipo para algo visible.
- Una previa sigue sin tipo propio hasta que exista ese tipo (diseño de C-15).
- Nada cambia para el lector: las historias de noticias siguen en sombra (`FBI_NEWS_STORIES=shadow`) y su publicación sigue esperando los derechos de cada fuente.
