# IA-590 · La crónica habla también de córners, tarjetas, tiros y primer tiempo

**Estado (27-dic-2026): escrito, probado en local y leído con los partidos de ese día en producción (solo lectura). Sin migración ni interruptor nuevo: vive en los dos párrafos que ya están encendidos.**

## Qué pidió el dueño

26-dic-2026: «que no se te salte nada» y «todo tiene que ir entrelazado, tanto el análisis del mercado, la crónica, las noticias y el pick». «Mercados a mirar» y «Qué puede esperarse» solo hablaban de goles. Fecha prometida: 30-dic-2026.

## Qué dice ahora

**En «Mercados a mirar»**, después de los goles y del ambos marcan, con las reglas que el dueño aprobó el 23-dic (los dos equipos con 7 o más de 10, o los dos con 3 o menos) y una más: los dos tienen que alejarse 15 partidos de cada 100 de lo habitual en su competición. Sin ella, en una liga donde 64 de cada 100 partidos llegan al descanso con un gol o ninguno, «7 de 10» sería lo de siempre.

| Caso | Qué dice |
|---|---|
| Los dos coinciden en un recuento (dos como mucho, los más claros) | En cuántos de los últimos 10 partidos de cada uno pasó, la media por partido, lo habitual en su competición y qué pasó después en partidos así |
| No coinciden en ninguno | Una frase con lo que dejaron de media los últimos 10 partidos de cada uno |
| La competición no da un recuento en 50 partidos o más | De ese recuento, nada |

**En «Qué puede esperarse»**, una frase con el pronóstico calibrado de PrediGol de córners, tarjetas y goles antes del descanso. Es la misma cifra que lleva la cuota en «Mercados», y sale el día que esa cifra se enciende para los lectores (`FBI_READER_LINES`, 28-dic). Si los últimos partidos de los dos equipos apuntan a lo mismo, o a lo contrario, lo dice.

## Con qué línea se compara

Con la de cada competición, no con una para todo el fútbol: la que parte en dos sus partidos del último año. En la A-League son 10,5 córners; en la Serie B italiana, 9,5; en Bélgica, 3,5 tarjetas; en la segunda de Portugal, 5,5. Una sola línea contaría la liga y no a los dos equipos, que es lo que enseñó el recuento de los goles (IA-538).

@@MEDIDO@@

@@MUESTRA@@

## Reglas

| Regla | Detalle |
|---|---|
| Quién lo escribe | El código, en las crónicas del modelo y en las básicas. Ningún modelo recibe estos datos: no cuesta nada |
| Qué se guarda | El bloque `count_form` del paquete del partido (`fbi.ai.count_form`), con la línea, lo habitual y los 10 de cada equipo tal como se conocían en ese momento |
| Un partido con prórroga | Sus córners, tarjetas y tiros no cuentan: el proveedor los da de los 120 minutos y esos mercados acaban a los 90 |
| El recuento de qué pasó después | `config/chronicle/count_patterns.yaml`. Se deja de decir a los 200 días si nadie lo mide otra vez (`python -m scripts.count_patterns measure`), o si se contó sobre menos de 1.000 partidos |
| Lo que no hace | No es un pronóstico ni un juicio sobre la cuota, y la última frase del párrafo lo dice. Ningún pick lee nada de esto |
| Referencias nuevas para la web | `P:markets.corners`, `.cards`, `.shots`, `.goals_1h` y `.counts`; `P:forecast.corners`, `.cards` y `.goals_1h` |
