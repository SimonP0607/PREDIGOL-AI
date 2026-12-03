# IA-262 · Cada competición se lee en su propia confederación

Prioridad 3 del encargo del 3-dic-2026 (corrección crítica: crónicas que hablaban de plazas europeas en ligas sudamericanas).

## Causa (medida en producción, 3-dic)

El código interno con el que PrediGol marca «las plazas que llevan a una competición continental de clubes» se llama `europe` (viene de las primeras ligas cubiertas). El redactor de crónicas recibía ese código con la explicación «europe = international places» y escribía «plazas europeas». En los últimos 30 días, de las crónicas válidas mencionaban Europa o competiciones de la UEFA **20 de 35 brasileñas, 15 de 20 paraguayas y 8 de 16 ecuatorianas** (ejemplos reales: «Fluminense seeking to keep their place in the European places», Serie A de Brasil; «23 points above the europe zone», Clausura de Paraguay). Las plantillas de la lectura estructurada ya decían «plazas internacionales» y no tenían el error.

## Qué cambia

- `fbi.competitions.confederation` (puro): la confederación de cada país según el nombre del proveedor (UEFA, CONMEBOL, CONCACAF, AFC, CAF, OFC); si no se conoce («World»), no se supone nada.
- **Verificador de la crónica**: rechaza una frase que nombre Europa, «europeo/a», la UEFA, la Champions League, la Europa League o la Conference League en una competición de otra confederación (los nombres propios del partido, como «AFC Champions League Elite», se quitan antes). El redactor reescribe con el aviso del rechazo.
- **Glosario del redactor**: `europe` se explica como «plazas para una competición continental de clubes de la confederación de la competición: escribe «plazas internacionales», nunca «europeas» ni el nombre de una competición continental que ningún dato nombre». No cambia lo que se envía al modelo por partido ni el hash de la entrada: no se repaga ninguna crónica ya contestada.
- **API**: una crónica ya escrita con ese error no se muestra (el lector ve los hechos); queda registrado (`reading.narrative_wrong_continent`).

## Lo que no hace todavía

No dice **qué** competición continental corresponde a cada puesto (Libertadores o Sudamericana, por ejemplo): eso es una regla de cada temporada que el motor de contexto competitivo (siguiente entrega) solo afirmará cuando la tenga registrada y verificada.

## Pruebas

24 casos de confederación, la frase rechazada en las dos lenguas para Brasil y aceptada para Inglaterra, «plazas internacionales» aceptada en todas partes, un nombre de competición no se juzga, el país no viaja al modelo ni al hash; 169 pruebas de crónica, lectura e Intelligence del partido.

## Vuelta atrás

Revertir el PR.
