# IA-527 · Una prórroga solo se cuenta si se jugó, y con el marcador final

**Estado (23-dic-2026): probado en local y medido en producción, en solo lectura. Sin interruptor, sin migración y sin gasto de Claude.**

## Qué pasaba

La crónica decía «tras la prórroga» de enfrentamientos pasados que no la tuvieron, y daba el marcador de los 90 minutos como si fuera el final.

> «El último duelo, hace 1 mes en la League Cup, terminó 1-1 tras la prórroga.» La Copa de la Liga inglesa va directa a los penaltis.

> «El más reciente, hace 8 meses en la DFB Pokal, terminó 1-1 en el campo del Stuttgart tras la prórroga.» El Stuttgart la ganó 2-1 en la prórroga.

Dos causas:

1. El paquete marcaba `after_extra_time` en todo partido decidido en los penaltis (`PEN`). Muchas copas van a los penaltis nada más acabar los 90 minutos: la Copa de la Liga y el Trophy ingleses, la FA Trophy, la Libertadores o la Copa Colombia. Y el proveedor deja la prórroga vacía o escribe 0-0, igual que cuando se juega y acaba sin goles.
2. El marcador del enfrentamiento era el de los 90 minutos, que es el que usan los mercados.

Lo encontró UX el 23-dic en la vuelta de la final de la Copa Colombia: terminada a las 2 h 09 min del saque, con la tanda incluida, y la página decía «Tiempo extra».

## Cuánto

| Qué se miró (23-dic, solo lectura) | Resultado |
|---|---|
| Frases del modelo con una prórroga, en 45 días | 52, en 38 crónicas |
| … de un partido del que no consta que la tuviera | 25 |
| … con el marcador de los 90 minutos en lugar del final | 16 |
| Partidos terminados en penaltis en 185 días | 413 |
| … con prórroga demostrada | 123 |
| Partidos terminados en los 90 minutos con algún evento posterior | 45 de 21.948 |

## Qué hace ahora

- **Una prórroga se da por jugada solo si los datos la enseñan:** el proveedor dice `AET`, hubo goles en ella, o hay dos eventos o más después del minuto 90 que no son de la tanda. Uno solo puede ser un error del proveedor. Del resto no se sabe, y no se dice nada. La regla está en un solo sitio: `fbi.core.match_state.extra_time_sql`.
- **El enfrentamiento se cuenta como terminó:** «Stuttgart ganó 2-1 tras la prórroga». El registro («3 victorias, 2 empates…») sigue contando los 90 minutos, y así lo dice.
- **Un control nuevo:** se quita una frase que cuenta la prórroga de un partido si ninguno de los que cita la tiene demostrada.
- **La página:** la eliminatoria usa la misma regla (`tie.legs_list[].extra_time`). La lista de enfrentamientos sigue enseñando la tanda de penaltis.

## Comprobado

- **En los 207 partidos de los próximos siete días:** 17 enfrentamientos se contaban con prórroga y quedan 8. Cambian 11 partidos, y en 3 cambia el marcador (por ejemplo, 1-1 pasa a 2-1). Los pesos del cara a cara no cambian.
- **Pruebas:** los dos casos publicados, en los dos idiomas; la regla en una base de datos real, con cada combinación de lo que da el proveedor.

## Lo que queda

Los últimos resultados de cada equipo siguen contando los 90 minutos: una eliminatoria ganada 2-1 en la prórroga sale como un empate a uno, y nadie dice quién pasó en los penaltis. Toca la forma y las rachas, así que se corrige entero en el tercer eje (crónicas).
