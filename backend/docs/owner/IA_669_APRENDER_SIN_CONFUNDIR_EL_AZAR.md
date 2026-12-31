# IA-669, IA-670 e IA-671 · Aprender sin confundir el azar con una lección

**Estado (31-dic-2026): escrito y probado con los datos de verdad en local. Falta publicarlo. Sin interruptor y sin migración.** Son sus decisiones 7 y 5 del eje 8, y el estudio que hace falta antes de su decisión 4.

## 1. La alarma de calibración (decisión 7)

El calibrador convierte el número del modelo en la cifra de la página. Una alarma lo retira cuando deja de cumplir. **La de antes retiraba también a los buenos**: promediaba el error de cada día por separado, y con cuarenta partidos en un día hasta un pronóstico perfecto se aparta más de cinco puntos.

La nueva junta todos los partidos de los últimos 28 días y pregunta dos cosas:

1. ¿Se aparta de lo que pasó más de dos puntos **y** más de lo que se apartaría un pronóstico bueno en esos mismos partidos?
2. ¿Acierta menos que el número del modelo sin corregir, por más que el margen de error?

Un partido cuenta como una prueba, no como tantas como líneas tiene: más de 1,5, más de 2,5 y más de 3,5 son los mismos goles contados tres veces.

### Medición de antes y después

Con 148.174 selecciones de 130 días y fallos puestos a propósito. De cada 100 calibradores, cuántos retira la alarma:

| El calibrador | Antes, en 14 días | Ahora, en 14 días | Ahora, en 28 | Ahora, en 42 |
|---|---:|---:|---:|---:|
| Es bueno (falsa alarma) | 96 | 2 | 3 | 4 |
| Dice 3 puntos de más | | 20 | 50 | 69 |
| Dice 5 puntos de más | | 59 | 94 | 99 |
| Dice 8 puntos de más | | 93 | 100 | 100 |
| Exagera la mitad más de lo debido | | 70 | 84 | 88 |
| No mejora al modelo que corrige | | 93 | 100 | 100 |

**Las 74 retiradas de verdad, del 18 de octubre al 30 de diciembre:** ninguna se apartaba más de lo que explica el azar de sus partidos, y ninguna acertaba menos que el modelo. Eran falsas alarmas.

**Los calibradores que mandaron en noviembre y diciembre, mirados día por día con la alarma nueva** (97.740 selecciones): ninguna retirada. Lo que dijeron y lo que pasó, en los que tienen más muestra:

| Mercado | Dijeron | Pasó |
|---|---:|---:|
| Resultado (1X2), los tres modelos | 32,1 · 29,9 · 33,5 | 31,7 · 29,8 · 32,5 |
| Hándicap | 38,9 · 38,7 | 38,3 · 37,6 |
| Ambos marcan | 46,6 · 46,4 | 47,2 · 46,6 |
| Más/menos goles | 40,2 · 40,2 | 40,5 · 40,3 |

La prueba que deja entrar a un calibrador nuevo no cambia.

## 2. Las hipótesis, clasificadas por regla (decisión 5)

Cada noche, sola, la regla que usted aprobó el 31 de diciembre mira las que esperan:

- **Las repetidas se juntan.** Lo que vieron se cuenta junto antes de preguntar por la muestra.
- **La que no tiene muestra mínima se archiva.** El mínimo son 200 partidos: con ellos una diferencia de diez puntos se distingue del azar; con menos, nada que pudiera mostrar se distinguiría. Las que abría el modelo de lenguaje traían entre 6 y 18.
- **Las del método de antes se archivan.**
- La que tiene su prueba escrita antes de mirar los datos va a ella. La que tiene muestra y no tiene prueba espera 31 días, y no más.

**Con las 50 que esperaban:** 35 repiten otra, 14 no llegan a la muestra y una ya está respondida (mezclar el modelo con las casas es lo que hace hoy la cifra de la página). Quedan cero.

Archivar no borra: cada una guarda su razón y se puede volver a abrir. **Lo que usted abra, o saque del archivo, la regla no lo toca.** Y la regla no publica ni promueve nada: eso sigue siendo solo suyo.

También se retira el buscador de patrones de antes, porque leía los picks y las pérdidas del método que usted reemplazó, y a la nota diaria de la inteligencia artificial ya no se le piden hipótesis.

## 3. Qué se mantiene de un club (paso previo a la decisión 4)

Antes de llamar «tendencia» a algo hay que medir si esa clase de cosas se mantiene. Ese estudio quedó escrito y registrado **antes de mirar los datos**, el 31 de diciembre a las 6:51 a. m.: qué líneas se miran, en qué partidos, cuántos hacen falta y qué resultado permite usar la palabra. Ya no se puede ajustar la regla después de ver lo que sale.

## Dónde está

- La alarma: `fbi/intel/calibration_watch.py` (`calib-watch-v1`), y la usan `fbi/intel/calibration.py`, la vigilancia de lo promovido y el aviso de deriva.
- La regla: `fbi/research/triage.py` (`triage-v2`), un paso de la noche de Intelligence. A mano: `python -m scripts.hypothesis_triage look --all` (solo lee), `run` y `reopen`.
- El estudio: `SA-IA671-CLUB` en `fbi/research/protocol.py`.
