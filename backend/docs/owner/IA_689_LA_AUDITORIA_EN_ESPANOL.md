# IA-689 · Las auditorías de los datos, en español

**Estado (31-dic-2026): escrito, probado y comprobado con lo que hay guardado en producción. Sin migración ni interruptor.**

UX lo pidió el 31-dic: «Las frases de la auditoría de los datos llegan en inglés (Calidad de los datos y Auditoría de los datos, unas 430). El dueño lee español.»

## Qué cambia

- La API da cada una de esas frases en español al lado de la que ya daba: `claim_es` junto a `claim`, `note_es` junto a `note`. Lo guardado no cambia: es la prueba de lo que se encontró ese día.
- Salen de una sola tabla, `fbi/api/audit_words.py`, como los motivos de IA-594. Unas trescientas frases tipo cubren todo lo que escriben las auditorías.
- La consola ya las usa. En español sale la española; en inglés, la de siempre; y si a una le falta la suya, sale como está escrita.

| Página | Qué se lee en español |
|---|---|
| Registro de evidencia | Lo que se afirma, su causa y su arreglo |
| Hallazgos | El detalle |
| Reparaciones | Por qué se corrigió |
| Los 14 datasets | Por qué un modelo puede usarlo o no, los bloqueos y las notas |
| Gate de modelos | Por qué no se puede valorar un partido |
| Frescura | Los ejemplos |
| Cobertura de cuotas | Las brechas nuestras |
| Calidad de los datos | Las notas de la captura |

## Cómo se dice

| Qué varía | Cómo queda |
|---|---|
| Una hora | La de Colombia: «28 de diciembre de 2026, 3:00 p. m.». En inglés sigue en UTC |
| Un número | Como se escribe aquí: 12.345 y 3,5 |
| Las cifras de un jugador o un equipo | «goles, 3 allí y 2 aquí»: primero la fuente, después nosotros |
| Un país | Por su nombre: España, Costa Rica |
| Una tabla, un archivo o una orden del servidor | No se nombra: sigue en el texto en inglés |

## Reglas

| Regla | Detalle |
|---|---|
| Una frase nueva | Va con su español en la tabla. La prueba lee las frases del código que las escribe y falla si a una le falta |
| Una frase a medias | No existe: si una parte no tiene español, sale entera en inglés |
| Lo que añade el dueño al decidir | Es suyo y no se toca |
| Lo que ya nadie escribe pero sigue guardado | Va aparte (`KEPT`), leído del registro |

## Comprobado con lo guardado

El 31-dic a las 3:41 p. m. se leyeron de producción las 696 frases distintas que enseñan hoy esas páginas (quitándoles las cifras). A 94 les faltaba el español: se escribieron con textos que el código ya no tiene, o a mano. Ya lo tienen todas, en `KEPT`. Tres reparaciones estaban escritas en español desde el principio y salen como están.
