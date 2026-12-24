# IA-551 · El modelo nombra la competición como la página

**Estado (24-dic-2026): construido, probado en local y medido en laboratorio con partidos reales. Sin interruptor ni migración: va con la redacción nueva de la crónica (`FBI_NARRATIVE_VOICE`), que está encendida.**

Cuarto eje del dueño: «Redacción más humana, futbolística y atractiva». Los nombres, en la crónica que escribe el modelo.

## Qué pasaba

IA-549 dio a la crónica del código los nombres de la página. La crónica del modelo seguía con el nombre del catálogo. Leído en producción el 24-dic-2026, el primer día de la redacción nueva:

| Lo que se leía | El problema |
|---|---|
| «Ceramica Cleopatra recibe a Al Ahly en la Premier League, en la jornada 12.» | Es la liga de Egipto |
| «…ganó 2-1 en el campo del Ghazl El Mehalla. Por su parte, en sus seis últimos compromisos tiene cinco victorias y una derrota…» | «Por su parte» da paso al otro equipo, y aquí sigue hablando del mismo |
| «…en un derbi de Fife. Es el primer derbi de los dos equipos en este recuento, y ambos llegan con trayectorias recientes muy distintas.» (laboratorio) | En un derbi o en una copa la entradilla podía tener dos frases, y el modelo rellenaba la segunda con algo que ningún dato dice |

## Qué hace ahora

| Qué | Cómo | Ejemplo |
|---|---|---|
| El modelo recibe el nombre con el que se dice la competición del partido | Solo cuando no es el del catálogo. Es el mismo nombre que usa la crónica del código (IA-549) | «la Premier League de Egipto», «la Copa del Emperador», «la Segunda División de EAU» |
| Un resultado o un enfrentamiento de esa misma competición, o de un torneo internacional | Recibe el nombre de la página, sin país: la entradilla ya dijo de dónde | «la Copa de Escocia», «la UEFA Conference League» |
| Una entradilla que dice el nombre del catálogo | Se le pide de nuevo al modelo, con el nombre que debe usar | «…en la Premier League» → «…de la Premier League de Egipto» |
| Si el modelo lo vuelve a decir igual | La crónica se queda como se quedaba hasta hoy. Nunca se pierde una crónica por un nombre | — |
| «Por su parte» en el párrafo de un equipo, sin abrir el del visitante | El código quita esas tres palabras. La frase y sus datos quedan iguales | «Por su parte, en sus seis últimos…» → «En sus seis últimos…» |
| La entradilla de un derbi o de una eliminatoria | Una sola frase, como en los demás partidos. El nombre del derbi va en ella, y si falta lo añade el código. Solo el resultado de la ida da derecho a una segunda | «Partick recibe a Queen's Park en un derbi de Glasgow, en la jornada 20 de la Championship de Escocia.» |

## Lo que no cambia

- El dato del partido ni su identidad. Un partido cuya competición ya se decía con el nombre del catálogo («la Championship», «la Serie A») recibe lo mismo que recibía: su crónica no se pide de nuevo.
- Las crónicas que ya están a la vista. Se quedan como están y pasan al nombre nuevo cuando su partido cambia y se escriben otra vez. Si se les quitara la entradilla, quedarían solo las frases de la tabla.
- Un resultado en otra competición del mismo país (la copa, en un partido de liga). El dato no dice de qué país es, y un club puede jugar la copa de otro: se queda con el nombre del catálogo.
- Los amistosos. No son una competición que nombrar: se sigue diciendo «un amistoso», no «los Amistosos de clubes».
- La crónica del código y la web.

## Medido en laboratorio (24-dic-2026)

Dos tandas de 24 partidos reales por jugar, 21 de ellos de competiciones cuyo nombre cambia (ligas de Egipto y de Emiratos, Championship y League One de Escocia, Copa del Emperador). Cada partido se escribió dos veces con el mismo código: como está hoy en producción y con este cambio. Con el presupuesto de laboratorio, US$ 0,16 en total. Ningún lector vio nada.

| Tanda 2 (código final) | Hoy | Con el cambio |
|---|---|---|
| Crónicas aceptadas | 24 de 24 | 24 de 24 |
| Aceptadas a la primera | 11 | 13 |
| Llamadas al modelo | 39 | 37 |
| Entradillas con el nombre de la página, de las 21 que cambian | 1 | 21 |
| Entradillas de dos frases | 3 | 0 |
| Costo | US$ 0,042 | US$ 0,041 |

| Tanda 1 (antes de limitar la entradilla a una frase) | Hoy | Con el cambio |
|---|---|---|
| Crónicas aceptadas | 24 de 24 | 23 de 24 |
| Entradillas con el nombre de la página, de las aceptadas que cambian | 2 de 21 | 20 de 20 |
| «Por su parte» fuera de sitio | 2 | 0 |
| Entradillas de dos frases | 3 | 2 |

La crónica que no pasó en la tanda 1 (Partick – Queen's Park) no falló por el nombre: el modelo escribió tres veces que el local era Queen's Park, y esa comprobación ya existía. En la tanda 2 el mismo partido pasó.

Las tres segundas frases de la entradilla que salieron «hoy» en la tanda 2: «Los dos equipos se han enfrentado ocho veces en el último tiempo…», «Kashima recibe a Yokohama FC en un duelo eliminatorio en el que el perdedor queda fuera» y «Es el primer derbi de los dos equipos en este recuento, y ambos llegan con trayectorias recientes muy distintas».

## Dónde está

- `backend/src/fbi/narrative/job.py`: `competition_named`, `voice_written`, `connectors_placed`, `normalize_voice`, `still_kept`, `Spec.kept_with`, `_VOICE_LEAD_MORE`.
- `backend/src/fbi/api/services/competition_words.py`: `called`.
- Pruebas: `backend/tests/unit/test_competition_named_ia551.py` y `test_the_voices_model_is_asked_for_the_name_of_its_competition_and_the_chronicle_is_never_lost_for_it_ia551` en `backend/tests/integration/test_user_narrative.py`.
