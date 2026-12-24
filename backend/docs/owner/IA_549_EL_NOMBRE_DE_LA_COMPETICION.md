# IA-549 · El nombre de la competición, como lo dice la página y con su país

**Estado (24-dic-2026): construido, probado en local y medido en producción en solo lectura con los 178 partidos de las próximas 72 horas. Cambia la entradilla de la crónica que escribe el código (la «básica»). Sin interruptor ni migración.**

Último paso del cuarto eje del dueño: «Redacción más humana, futbolística y atractiva». Los nombres.

## Qué pasaba

La crónica nombraba cada competición con el nombre en inglés que viene del catálogo de datos, y muchos nombres son de varias a la vez.

| Lo que se leía (24-dic-2026) | El problema | Ahora |
|---|---|---|
| «El Gouna FC recibe a Ghazl El Mehalla en la jornada 13 de Premier League.» | Es la liga de Egipto | «…en la jornada 13 de la Premier League de Egipto.» |
| «Emirates Club recibe a Dibba Al Hisn en la jornada 15 de Division 1.» | Es la segunda categoría de Emiratos, y la de Arabia Saudí se llama igual | «…en la jornada 15 de la Segunda División de EAU.» |
| «Al Nasr SC recibe a Itesalat en la jornada 18 de Second League.» | El nombre en inglés del catálogo | «…en la jornada 18 de la Segunda División de Egipto.» |
| «Livingston recibe a Stenhousemuir en la jornada 20 de Championship.» | Es la de Escocia. Sola, es la inglesa | «…en la jornada 20 de la Championship de Escocia.» |
| «…en las semifinales de Emperor Cup.» | La página la llama Copa del Emperador | «…en las semifinales de la Copa del Emperador» |
| «Aston Villa recibe a Leeds en la jornada 17 de Premier League.» | Le falta el artículo | «…en la jornada 17 de la Premier League.» |

También salía «FA Cup» en un partido del Ayr United: es la Copa de Escocia, y ahora se llama así.

Medido el 24-dic-2026 sobre las 200 competiciones que PrediGol sigue: 20 nombres los llevan dos o más. «Super Cup», once; «Primera División», cinco; «Premier League», cuatro (Inglaterra, Egipto, Rusia y Ucrania); «League Cup», cuatro; «FA Cup» y «Cup», tres.

## Qué hace ahora

| Regla | Ejemplo |
|---|---|
| Usa el nombre que ya enseña la página (IA-511). Son las mismas tablas, y una prueba las mantiene iguales | «FA Cup» de Escocia → «la Copa de Escocia»; «UEFA Europa Conference League» → «la UEFA Conference League»; «Cup» de Egipto → «la Copa de Egipto» |
| Si otro país tiene una competición con el mismo nombre, añade el país | «la Premier League de Egipto», «la Serie A de Brasil», «la Bundesliga de Austria», «la Pro League de Arabia Saudí», «la Segunda División de EAU» |
| El nombre solo se queda para la que todo el mundo entiende por él | «la Premier League», «la Championship», «la League One» y «la FA Cup» son las inglesas; «la Serie A» y «la Serie B», las italianas; «la Bundesliga», la alemana |
| En Colombia, el nombre solo es el colombiano | «la Primera B» y «la Superliga» son las de Colombia; las otras son «la Primera B de Chile» y «la Superliga de Dinamarca» |
| Lleva el artículo que le pone el español | «de la Premier League», «del EFL Trophy», «del Mundial», «de las Eliminatorias Sudamericanas», «de La Liga» |
| Lo que la página escribe tras un punto medio se dice con palabras | «las Eliminatorias al Mundial de Europa», «la Primera División de Paraguay (Apertura)» |

Con eso, las 200 competiciones tienen un nombre propio: ninguna comparte nombre con otra, ni en español ni en inglés.

## Lo que no cambia

- El dato del partido. La competición sigue guardada con su nombre de catálogo: cambia solo cómo se dice en la frase, así que ninguna crónica se vuelve a pedir al modelo por esto.
- Las comprobaciones. Ahora reconocen la competición por cualquiera de sus nombres.
- La web: los nombres son los suyos.
- La crónica del modelo. Seguía nombrando la competición a su manera; pasa a estos nombres en el cambio siguiente (IA-551, `IA_551_EL_MODELO_NOMBRA_LA_COMPETICION.md`), medido en laboratorio.

## Medido en producción, en solo lectura (24-dic-2026, 12:53 p. m. hora de Colombia)

Los 178 partidos de las próximas 72 horas, de 26 competiciones, escritos con el código de este cambio. No se guardó nada.

| Qué | Resultado |
|---|---|
| Crónicas que pasan las comprobaciones | 178 de 178 |
| Frases retiradas por una comprobación | 0 |
| Competiciones que cambian de nombre o ganan el país | 7 de 26: las ligas de Egipto (primera y segunda), las de Emiratos (primera y segunda), la Championship y la League One de Escocia y la Copa del Emperador |
| Las demás | Ganan el artículo: «de la Championship», «de la A-League», «de la Serie B» |

## Cómo llega al lector

Al desplegarse, la primera pasada del trabajo vuelve a escribir cada crónica básica de los próximos tres días (IA-537): sin llamada al modelo y sin costo. Cambian todas las entradillas, aunque solo sea por el artículo.

## Dónde está

- `backend/src/fbi/api/services/competition_words.py`: `TOURNAMENT`, `DOMESTIC`, `ALONE`, `own`, `told`, `said`.
- `backend/src/fbi/narrative/basic.py`: `_intro`.
- `backend/src/fbi/narrative/job.py`: `NarrativeInput.competitions`.
- Pruebas: `backend/tests/unit/test_competition_words_ia549.py`.
