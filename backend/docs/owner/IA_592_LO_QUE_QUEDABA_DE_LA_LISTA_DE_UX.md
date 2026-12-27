# IA-592 · Lo que quedaba de la lista de UX: el nombre del proveedor, «Formato» en español y el contrato del partido

**Estado (27-dic-2026): escrito y probado en local. Sin migración, sin interruptor y sin cambios en ninguna página.**

Sigue a IA-589. Responde a los puntos 13, 19 y 25 de la lista de UX del 23 al 26-dic-2026.

| Punto | Qué pasaba | Qué cambia |
|---|---|---|
| 25 | El nombre del proveedor de datos viajaba al navegador del lector, aunque ninguna página lo pintaba | La ficha de un jugador, la referencia de una competición, las estadísticas de un partido y las de cada mitad dicen `PrediGol` o no dicen nada. Qué llamada trajo cada dato sigue guardado, por su `payload_hash` |
| 13 | En «Formato», 112 títulos de documentos llevaban al lado una nota en inglés («competition outline») | La nota sale en español («bases de la competición»); el título sigue en su idioma. `title_en` lleva la frase en inglés |
| 13 | Los 42 cambios de reglamento llegaban solo en español | `text_en`, los mismos en inglés |
| 19 | El contrato público de un partido (C-01, cerrado todavía) leía solo un pronóstico; la página enseña también el del sello | Lee lo mismo que la página: el día que se abra dirá la misma cifra |

**Dos textos de «Formato» decían «el proveedor aún muestra…»** (la Supercopa de Uruguay y la Recopa). Es lo que el dueño pidió no decir nunca (23-dic-2026: «PrediGol da la cara por el sistema»). Corregidos, y una prueba impide que vuelva a pasar en ese archivo.

## Lo que sigue abierto

| Punto | Qué es | Fecha |
|---|---|---|
| 12 | Que ningún partido de la última fecha de Champions y Europa League llegue al saque sin sus combinaciones | 20-ene-2027 (se juegan el 27 y el 28-ene) |
| 17 y 23 | La cuota de la tarjeta de un pick, y sus noticias | Con el eje 7 |
| 24 | Unos 45 avisos de la consola del dueño, solo en inglés | 5-ene-2027 |

## Reglas

| Regla | Detalle |
|---|---|
| Una nota nueva en inglés | Va con su frase en español en `config/competitions/document_notes.yaml`; la prueba lo pide |
| Un cambio de reglamento nuevo | Lleva `what` y `what_en` en `config/competitions/sheets.yaml`, y nunca dice de quién son los datos |
