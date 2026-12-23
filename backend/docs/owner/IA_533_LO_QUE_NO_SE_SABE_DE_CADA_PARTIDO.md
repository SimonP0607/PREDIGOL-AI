# IA-533 · Lo que no se sabe de cada partido, dicho en la crónica

**Estado (23-dic-2026): probado en local y medido en producción, en solo lectura. Sin interruptor y sin migración.**

Es el punto del tercer eje que pide, en los tres niveles, decir «qué información falta» y «qué no puede concluirse con fiabilidad».

## Qué pasaba

La crónica contaba lo que tenía y callaba lo que no tenía. Una escrita solo con resultados se leía igual que una escrita con prensa, bajas e historial.

| Qué se miró (14 días, 23-dic) | Resultado |
|---|---|
| Crónicas del modelo que no citaban ninguna noticia | 45 % |
| Crónicas del modelo que no citaban ninguna baja del proveedor | 83 % |
| Crónicas que avisaban de que faltaba algo | ninguna |

## Qué hace ahora

Cada crónica termina su párrafo de riesgos con **una frase que escribe el código** con lo que PrediGol no tiene de ese partido. Si la crónica no tenía párrafo de riesgos, lo gana.

> De este partido PrediGol no tiene noticias verificadas ni la lista de bajas de cada equipo: no puede saberse quién falta.

| Qué puede faltar | Cuándo se dice |
|---|---|
| Noticias verificadas | No hay ninguna noticia del partido que se le pueda contar a un lector |
| La lista de bajas | PrediGol no la tiene de esa competición, o no se había consultado, y la crónica no nombra ninguna baja de esa lista |
| Enfrentamientos anteriores | PrediGol no tiene ninguno entre los dos equipos |
| La tabla | Es una jornada de liga y no hay tabla de esa fase |
| Estadísticas de juego | Ninguno de los dos equipos tiene estadísticas de sus últimos partidos |

- **Si no falta nada, no se dice nada.** La frase solo aparece cuando hay un hueco comprobado.
- **«No puede saberse quién falta»** solo se añade cuando no hay ni noticias ni lista de bajas.
- **La frase habla en nombre de PrediGol.** No dice de quién son los datos ni carga lo que falta a nadie más (regla del dueño del 23-dic-2026).
- **Vale para los tres niveles:** la crónica del modelo, la básica del código y la nueva por párrafos (la v4, todavía en laboratorio).
- **Al modelo no se le envía.** No cambia lo que escribe ni lo que cuesta.

## Medido con esta versión, sin escribir nada

| Qué | Resultado |
|---|---|
| Partidos de los próximos tres días con crónica | 171 |
| … sin noticias verificadas todavía | 163 |
| … sin lista de bajas de esa competición | 140 |
| … sin enfrentamientos anteriores | 46 |
| … sin tabla de su fase | 3 |
| Crónicas del modelo que hoy ve un lector (próximas 26 h) | 10 |
| … que conservan su texto y ganan la frase, sin llamar al modelo | 10 |

Las noticias se buscan cerca del partido: a tres días casi ninguno las tiene. Cuando llegan, la crónica se escribe de nuevo y la frase deja de nombrarlas.

## Qué verá el lector el día del despliegue

Las crónicas ya publicadas no se vuelven a pedir al modelo. En la siguiente pasada del trabajo (cada 10 minutos) cada una se guarda de nuevo con sus mismas frases y la del código al final. Coste: cero.

## Lo que no cubre

- **No dice por qué no hay noticias** (no se buscaron o no se encontró nada publicable). Dice que PrediGol no las tiene.
- **Cuando no se sabe si el proveedor da bajas en una competición, la crónica calla.** Solo se afirma un hueco comprobado.
- **La ficha de datos del partido no lista los huecos.** Si UX los quiere fuera de la crónica, es un campo nuevo del contrato.
- **En la tarjeta de un pick** las frases de riesgos salen entre los motivos en contra, y esta puede aparecer ahí. Lleva la referencia `P:missing` por si UX prefiere dejarla fuera.
