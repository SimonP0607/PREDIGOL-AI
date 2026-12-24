# IA-543 · Los motivos de una baja, con las mismas palabras que la página

**Estado (24-dic-2026): construido, probado y medido en el laboratorio sobre los mismos partidos reales, antes y después. Sin interruptor y sin migración.**

Paso 3 del cuarto eje del dueño (redacción más humana). El proveedor escribe en inglés por qué un jugador es baja. La página del partido ya lo enseña en español desde UX-342, por la decisión del dueño del 21-dic-2026: el motivo se muestra como lo da el proveedor. La crónica, en cambio, dependía de cómo lo tradujera el modelo.

## Qué pasaba

| Qué | Medido |
|---|---|
| Motivos que son lesiones y el código leía como «otro» («Wound», «Jumpers Knee», «Muscle Bruise», «Broken …», «Concussion») | 110 de las 941 bajas con nombre de 13 días de partidos; 83 de ellas en League One (Inglaterra) |
| Veces que se rechazó una frase por «llamar lesión a lo que el motivo no dice» | 42 en las cinco muestras del laboratorio del 23-dic (100 partidos) |
| Frases que sí salían, con el inglés del proveedor o una traducción propia del modelo | «…por una herida (wound)», «…por una lesión en la rótula de la rodilla (jumpers knee)», «…por tendinitis (jumpers knee)» |
| Los 14 partidos de League One y Championship del 26-dic con esos motivos | 4 crónicas rechazadas enteras con la instrucción de hoy |

## Qué cambia

| Pieza | Antes | Ahora |
|---|---|---|
| Glosario | El modelo traducía el motivo por su cuenta | Un solo glosario (`absence_words`), con las mismas tablas y las mismas palabras que la página; una prueba las mantiene iguales |
| Qué es cada motivo | Por palabras sueltas («injur», «tendon»…) | Como lo lee el glosario: herida, contusión, fractura, tendinitis rotuliana y conmoción son lesiones |
| Lo que recibe el modelo | El motivo en inglés | Además, la causa ya escrita para la frase, con su preposición: «por una lesión de tobillo» |
| Comprobación nueva | — | Una frase en español no puede llevar el motivo en el inglés del proveedor |

## Cómo se dice cada motivo

| Motivo del proveedor | Antes (frases reales del laboratorio) | Ahora |
|---|---|---|
| Jumpers Knee | «por una lesión en la rótula de la rodilla (jumpers knee)», o la frase se perdía | «por una tendinitis rotuliana» |
| Wound | «por una herida (wound)» | «por una herida» |
| Muscle Bruise | La frase se perdía | «por una contusión muscular» |
| Broken Leg | La frase se perdía | «por una fractura en la pierna» |
| Hamstring Injury | «por una lesión en el isquiotibial» | «por una lesión de isquiotibiales» |
| Calf Injury | «por una lesión en la pantorrilla» | «por una lesión de gemelo» |
| Achilles Tendon Problems | «por problemas en el tendón de Aquiles» | «por molestias en el tendón de Aquiles» |
| Knee Injury - ACL | A criterio del modelo | «por una lesión del ligamento cruzado anterior» |
| Yellow Cards | «por acumulación de tarjetas amarillas» | Igual |
| Surgery | Solo que es baja | «tras una operación» |
| Inactive | Solo que es baja | Igual: el proveedor no da causa |

Un motivo que el glosario no conoce se trata como antes: el modelo lo traduce y la comprobación de siempre lo vigila.

## Medido en el laboratorio (24-dic-2026)

Los mismos 14 partidos reales del 26-dic (12 de League One y 2 de Championship), escritos con el código de hoy y con este cambio. Presupuesto LAB, nada escrito en las tablas de los lectores.

| Medida | Instrucción de hoy, antes | Instrucción de hoy, después | Voz (IA-540), antes | Voz (IA-540), después |
|---|---|---|---|---|
| Crónicas aceptadas sin recortes | 2 | 4 | 4 | 7 |
| Aceptadas con alguna frase retirada | 8 | 7 | 9 | 7 |
| Rechazadas enteras | 4 | 3 | 1 | 0 |
| Intentos con una frase rechazada por el motivo de la baja | 19 | 0 | 9 | 0 |
| Frases que cuentan una baja y se muestran | 17 | 28 | 12 | 22 |
| Frases mostradas con inglés o traducción propia | 3 | 0 | 1 | 0 |
| Llamadas al modelo | 33 | 27 | 31 | 27 |

Una segunda pasada del «después» repitió lo esencial: ninguna frase rechazada por el motivo y ninguna con inglés (31 y 18 frases de bajas mostradas). En esa pasada se probó además una regla para que el modelo no cuente las bajas («cuatro jugadores están de baja»); no cambió nada y no se incluye.

Coste del laboratorio: 0,27 dólares en tres pasadas.

## Qué no cambia y qué queda apuntado

| Punto | Estado |
|---|---|
| Crónicas ya escritas | Ninguna se reescribe por esto hoy: los 14 partidos afectados se juegan el 26-dic y su crónica del modelo se escribe 26 horas antes |
| «Inactive» | 138 de las 941 bajas (84 en League One). El proveedor no da causa y la crónica solo dice que es baja. Cuánto pesa una baja así es del eje 5 |
| Etiquetas de League One | El proveedor las usa con poca precisión: el mismo jugador pasa de «Muscle Injury» a «Muscle Bruise» y vuelve. Se cuentan como las da, igual que la página |
| Contar las bajas | La historia lista como mucho cuatro por equipo, así que «cuatro jugadores están de baja» puede quedarse corto. La comprobación lo sigue rechazando; dar la cifra real al modelo es un cambio de la historia y queda para el siguiente paso |

## Dónde está

- `backend/src/fbi/api/services/absence_words.py`: `read`, `label`, `said`, `kind`.
- `backend/src/fbi/api/services/story.py`: `_reason_kind` y la barra de «Hip/Thigh Injury».
- `backend/src/fbi/narrative/job.py`: `spelled_out` (causa para el modelo), la regla de la instrucción y `reason_untranslated`.
- Pruebas: `backend/tests/unit/test_absence_words_ia543.py`.
