# IA-261 · PrediGol Intelligence no desaparece cuando empieza el partido

Entrega A del encargo del 3-dic-2026 (corrección crítica de persistencia).

## Causa (reproducida en producción, 3-dic)

1. **Interfaz**: antes del saque, el Resumen muestra «PrediGol Intelligence» con la lectura del partido (`/matches/{id}/reading`: crónica o lectura estructurada). En cuanto el partido pasaba a «en juego» o «terminado», el Resumen la **cambiaba por otro bloque** (`AnalysisBlock`, variante de referencia) que lee otra fuente (`/matches/{id}/analysis`, las tarjetas y la «Lectura del día» de la IA). Con la IA en sombra, un lector recibe esa fuente vacía y el bloque **se ocultaba**: el análisis previo desaparecía de la página.
2. **Crónica**: la crónica solo se muestra mientras cuenta la misma historia que los datos más recientes. Si los últimos datos previos al partido traían una novedad (una baja, un resultado, una noticia) y la crónica no se reescribía antes del saque, **después del partido quedaba oculta para siempre**. En producción, de 80 partidos terminados entre el 1 y el 3 de diciembre con crónica escrita, 17 (21 %) la habían perdido así.

La API sí conservaba la lectura previa: no hay paquetes de datos construidos después del saque (0 de 6.392 en 3 días).

## Qué cambia (este PR: la parte de datos)

- **Crónica conservada**: una vez empezado el partido, si la crónica no coincide con la última historia previa, la API devuelve la más reciente escrita antes del saque con datos de antes del saque, marcada `kept_from_before_kickoff`. Antes del saque nada cambia: nunca se muestra la crónica de otra historia.
- **Defensa**: la lectura nunca usa un paquete construido después del saque, aunque algún día existiera.
- Contrato: campo opcional `kept_from_before_kickoff` (por defecto `false`) en `ReadingNarrative`, y su tipo en la web; compatible hacia atrás.

## La parte de interfaz (coordinada con UX/UI, sin pisar su PR)

El PR de UX/UI **#704 (UX-275, «Centro del partido en tres fases»)**, abierto en paralelo, reescribe el Resumen y el Análisis por fase y ya conserva la lectura previa en la pestaña Análisis durante y después del partido. Para no chocar con él, la interfaz de esta corrección va **encima de #704** cuando se fusione: la tarjeta compacta de PrediGol Intelligence en el Resumen en juego y terminado, rotulada «Análisis previo al partido», y la nota «Crónica escrita antes del saque; las últimas novedades previas al partido pueden no estar en ella» cuando `kept_from_before_kickoff` es verdadero. Está preparada y probada en local (2.828 pruebas web en verde sobre `main`).

## Lo que no cambia

Ningún interruptor, ninguna publicación, ningún modelo. El interruptor del dueño (`FBI_USER_NARRATIVE`) sigue decidiendo si el lector ve crónica. Lo restringido a administración o en evaluación sigue sin mostrarse.

## Pruebas

- Base real: la crónica conservada aparece en juego y terminado, no antes del saque; el interruptor sigue mandando; un paquete posterior al saque nunca es la base de la lectura (13 pruebas de la crónica, 196 de lectura, explicación e Intelligence del partido).
- Web: va con la parte de interfaz, encima de #704.
- Tras desplegar: repetir la medición de producción (los 17 partidos deben recuperar su crónica en la API) y revisar la página en 390, 820 y 1440 px.

## Vuelta atrás

Revertir el PR.
