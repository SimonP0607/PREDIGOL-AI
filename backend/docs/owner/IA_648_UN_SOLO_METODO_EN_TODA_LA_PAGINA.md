# IA-648 · Un solo método de picks en toda la página

**Estado (30-dic-2026): probado en local. Sin interruptor propio y sin migración: cuenta desde que los picks nuevos se ven (`FBI_PICK_IDEAS=on`), y solo en la vista del dueño.**

## Qué pasaba

Con el «Modo de evaluación» encendido, Picks e Inicio ya muestran los picks nuevos, los que nacen de la lectura de cada partido. Pero otras seis partes de la página seguían contando los del método anterior. El mismo partido podía tener un pick a favor de un equipo y, en otra pestaña, uno en contra.

## Qué cambia

| Dónde | Antes, con los picks nuevos encendidos | Ahora |
|---|---|---|
| Inicio y Picks, «Parlay del día» y «Parlay de varios días» | Los del método anterior | No salen: todavía no se arma ninguno con los nuevos |
| Parlays (el tablero y «armar uno») | Armados con picks del método anterior | Ninguno, y lo dice |
| Postpartido de cada partido | Cómo terminaron los picks del método anterior | Cómo terminaron los que la página mostró antes del partido |
| Pronóstico del partido, «valor» y «picks» | Los del método anterior | No salen: los picks del partido ya tienen su sitio |
| Lectura previa de un partido ya empezado | Las tarjetas en evaluación del método anterior | Lo mismo que ve un lector |
| Mis picks, «Cómo vas», la cuenta de PrediGol | Los resultados del método anterior | Los de los cinco del día que muestra la página |

- **El método anterior sigue midiéndose por debajo.** Se guarda igual que antes y nadie lo ve en estas páginas. Sus cifras siguen en la consola.
- **Los lectores no notan nada.** Su página no cambia, y la del dueño con el interruptor apagado tampoco.
- **Los parlays con los picks nuevos** son un eje aparte (el décimo). Hasta entonces no se arma ninguno.

## Lo que no cubre

- La pestaña «Avanzado», solo de administración, enseña ahora la vista de un lector donde antes ponía las tarjetas en evaluación.
- Que la crónica, las bajas, las noticias, el porcentaje y la cuota de cada pick digan lo mismo entre sí se revisa aparte, partido por partido (IA-649).
