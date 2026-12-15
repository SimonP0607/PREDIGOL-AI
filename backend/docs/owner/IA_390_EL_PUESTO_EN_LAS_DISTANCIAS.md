# IA-390 · El puesto también va en las distancias de la lectura

**Estado (15-dic): probado en local. Sin interruptor ni migración. Lo pidió UX/UI (`claude/RESPUESTA_UX_A_INTELLIGENCE_CONTRATOS_20261215.md`, punto 7).**

## Qué pasaba

- En «Cifras clave», la web lee el puesto de un equipo solo de `stakes_zone`, el hecho de la zona en la que está.
- Un equipo que no está en ninguna zona no tiene ese hecho, y la celda «Puesto» salía «—».
- Ejemplo de UX: Colchester – Port Vale (19844). La crónica dice «Colchester es 22.º en la tabla», pero las cifras clave enseñaban «—».

## Qué hace ahora

- Los hechos de distancia de la lectura (`stakes_gap_up` y `stakes_gap_down`) llevan también el puesto del equipo (`rank`), igual que `stakes_zone`.
- Donde el puesto no se dice (IA-352: el de un equipo en la parte baja de una liga partida que se cuenta desde 1), llega vacío, como en `stakes_zone`.
- Es aditivo: la web lo leerá cuando llegue desplegado. Sin él, sigue enseñando «—».

## Qué no cambia

- Ninguna frase de la crónica: los hechos de la tabla no se envían a ningún modelo (IA-351), y una crónica ya escrita se conserva sin llamar al modelo.
- Ninguna distancia nueva: solo se añade el puesto a las que ya se daban.
