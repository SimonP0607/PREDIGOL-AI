# IA-532 · Cobertura de las crónicas: antes, más honesta y medida por nivel

**Estado (23-dic-2026): probado en local y medido en producción, en solo lectura. Sin interruptor y sin migración.**

Es el punto 6.2 del tercer eje («cero partidos elegibles sin una lectura prepartido útil») y la parte del nivel C que pide decir qué falta.

## Qué pasaba

| Qué se miró (14 días, 23-dic) | Resultado |
|---|---|
| Partidos con crónica del modelo antes del pitido | 96 % |
| La mitad de esas crónicas salía | 8 h antes o menos |
| Crónica básica, la que escribe el código | 26 h antes |
| Partidos con «información insuficiente» | 34 (un equipo con menos de 2 resultados) |
| Respuestas del modelo anuladas por traer un campo de más | 11 de 2.138 |

## Qué hace ahora

- **La crónica básica sale tres días antes**, no uno. No cuesta nada: la escribe el código. Quien mira los partidos de pasado mañana ya tiene una lectura; la del modelo la reemplaza cuando llega.
- **Un partido con poco dato tiene una crónica breve que lo dice.** Antes, si un equipo tenía menos de dos resultados no se escribía nada. Ahora se cuenta qué partido es, lo que se sabe de cada equipo y, del que falta: «PrediGol no tiene resultados recientes de QFC en las competiciones que sigue: no puede decirse cómo llega.»
- **«Información insuficiente» queda para el partido del que no se puede comprobar nada** (ni un resultado, ni una tabla, ni un enfrentamiento). No se muestra como crónica y el motivo queda guardado en su fila.
- **Un campo de más en la respuesta del modelo ya no la anula.** Se descarta el campo y se juzga lo demás, frase por frase, como siempre.
- **La cobertura se mide por nivel:** avanzada (cita prensa), contextual (sin prensa), básica, información insuficiente y sin crónica. Y por anticipación: a cuántas horas del pitido estaba lista.

## Medido con esta versión, sin escribir nada

| Qué | Resultado |
|---|---|
| Partidos de los próximos tres días | 176 |
| … con crónica básica | 173 |
| … con crónica breve | 2 |
| … sin nada que comprobar | 1 |
| Partidos de 14 días que no tuvieron ninguna crónica | 19 |
| … que ahora tendrían la breve | 15 |
| … que siguen sin nada que comprobar | 3 (amistosos de clubes) |

## Dónde se ve

Consola de administración, «IA de los lectores»: la línea de cobertura añade los niveles y la anticipación. También con:

    python -m fbi.api.services.chronicle_coverage 14

## Lo que no cubre

- **La crónica del modelo sigue saliendo cuando Intelligence ha analizado el partido** (unas 8 h antes). Adelantarla cuesta llamadas; se decide con el presupuesto.
- **La web no distingue todavía avanzada de contextual.** El dato está en la medición; el contrato de la ficha no cambia.
