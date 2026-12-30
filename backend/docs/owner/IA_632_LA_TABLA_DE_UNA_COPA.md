# IA-632 · La tabla de una copa se dice como la del torneo

Petición de UX del 28-dic-2026, leyendo como lector la crónica de un partido de copa (7084578): «Al-Arabi SC es 11.º en la tabla. Lusail City es 6.º en la tabla.» **«No dice de qué tabla, y lo dice dos veces igual.»**

## Qué pasaba

| Qué | Por qué |
|---|---|
| En una copa con tabla propia (una fase de liga, una copa de la liga), la crónica decía «es 11.º en la tabla» | La tabla que se lee es siempre la de la fase del propio partido (`story.rank_facts`), pero la frase no lo decía: un lector entiende la tabla de la liga |
| Dos equipos sin zona que contar salían en dos frases iguales, una detrás de otra | Cada equipo tiene su frase (`job.side_table`) y nada las juntaba |

## Qué cambia

1. **En una copa, «en la tabla del torneo».** Cuando la competición está guardada como copa (`core.competitions.type`), un puesto dicho solo es «Al-Arabi SC es 11.º en la tabla del torneo.» En inglés, «in the tournament's table».
2. **Dos puestos solos, una frase.** En liga y en copa: «En la tabla, Leeds es 9.º y Aston Villa es 7.º.» · «En la tabla del torneo, Al-Arabi SC es 11.º y Lusail City es 6.º.» · «En su grupo, …». La frase lleva las referencias de los dos equipos.
3. **Lo demás no cambia.** Una frase que cuenta algo más del equipo (su zona, los puntos a una zona, por qué pelea) es la que era: esas palabras ya dicen de qué tabla se habla. Tampoco cambia la frase de un solo equipo en una liga.

Es código que escribe la crónica (`fbi/narrative/job.py::table_told`); ningún modelo recibe nada nuevo y el dato (`NarrativeInput.cup`) no entra en la identidad de la crónica. Sin interruptor ni migración. Las crónicas ya escritas de los partidos por jugar toman la frase nueva solas, en la primera pasada tras el despliegue: las que escribe el código se comparan con lo que escribiría hoy (IA-537) y las del modelo se revisan otra vez, con las frases del código escritas de nuevo (IA-340). No llama a ningún modelo ni cuesta nada.

## Cómo se comprobó

- Pruebas nuevas: `backend/tests/unit/test_cup_table_ia632.py` (liga, copa, grupo, un equipo solo, una frase que cuenta más, y que el dato no cambia la identidad).
- Las cuatro pruebas que fijaban las dos frases sueltas dicen ahora la frase única.
- **Pendiente antes de fusionar** (se escribió el 28-dic-2026 con el servidor fuera de alcance por el viaje del dueño): contar en producción, en solo lectura, cuántas crónicas de las próximas 72 horas cambian, y leer una muestra de liga y otra de copa.

## Cómo volver atrás

Revertir el PR. No hay dato guardado que deshacer.
