# IA-565 · El informe de la mañana dice «ayer» y «hoy»

**Estado (26-dic-2026): hecho en código y probado en local. Sin interruptor ni migración. Solo cambia el texto de un mensaje de Telegram al dueño; ninguna cifra cambia.**

El dueño, 26-dic-2026: «Me llegó esta notificación de Telegram del bot y dice 9 partidos cuando hay más de 130 en el día, ¿qué pasó?».

## Qué pasó

El mensaje de las 12:20 a. m. (hora de Colombia) es la cuenta del día que acaba de cerrar. Su última línea era del día que empieza. Nada decía de qué día era cada cifra:

| Lo que decía | De qué día era |
|---|---|
| Título: «Investigación web del día» | Del 25-dic (el día cerrado) |
| «Partidos con cuota: 9» | Del 25-dic: Navidad, 9 partidos con cuota |
| «Hoy: 137 partidos · nivel A 35 · B 99 · C 3 · D 0» | Del 26-dic |

Las dos cifras eran correctas. El 25-dic se investigaron los 9 partidos de la mañana; antes del partido, 7 tuvieron su búsqueda y 1 se quedó sin ella por tope.

## Qué cambia

El mismo mensaje del 26-dic, con el texto nuevo:

```
Investigación web de ayer

AYER, 25-12-2026 (día de Bogotá) · investigación web
Ayer hubo 9 partidos con cuota.
1) Investigación de la mañana: 9 de 9. Sin ella por presupuesto o tope: 0 · sin pasada: 0 · otros motivos: 0.
2) Búsqueda antes del partido, la que actualiza las noticias: 7 la tuvieron · 1 se quedó sin ella por presupuesto o tope.
Exa gastó US$ 0,68 ayer.
Ningún partido se quedó sin su investigación de la mañana por presupuesto.
Presupuesto del mes · Claude: US$ 89,35 de 200,00; al ritmo del calendario cerraría en unos US$ 98,09. Exa: US$ 42,22 de 100,00.

HOY, 26-12-2026: 137 partidos · nivel A 35 · B 99 · C 3 · D 0. Lo que se investigue hoy se cuenta en el informe de mañana.

De ayer, investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope:
· Pro League: Al-Jazira - Al-Dhafra (07:50, nivel A, tope de partidos)
```

| Parte | Antes | Ahora |
|---|---|---|
| Título | «Investigación web del día» | «Investigación web de ayer» |
| Primera línea | «Investigación web del 25-12-2026» | «AYER, 25-12-2026 · investigación web» |
| Partidos | «Partidos con cuota: 9.» | «Ayer hubo 9 partidos con cuota.» |
| Gasto | «Exa gastó US$ 0,68 ese día.» | «Exa gastó US$ 0,68 ayer.» |
| El día que empieza | «Hoy: 137 partidos…», pegado al resto | Línea aparte: «HOY, 26-12-2026: 137 partidos…», y dice que su cuenta llega mañana |
| Las dos listas | «Sin ninguna investigación…», «Investigados por la mañana…» | «De ayer, sin ninguna investigación…», «De ayer, investigados por la mañana…» |
| Un solo partido | «1 se quedaron sin ella» | «1 se quedó sin ella» |

## Lo que no cambia

- Las cifras: las mismas cuentas, del mismo registro. Una prueba compara todos los números del mensaje de antes y del de ahora: solo se añade la fecha de hoy.
- La hora (12:20 a. m. de Colombia), a quién llega y el aviso de corte de Exa.
- El mensaje sigue cabiendo en uno de Telegram, con «HOY» antes de las listas para que nunca se corte.
- Un informe pedido a mano otro día (no la mañana siguiente) sale con la fecha sola, como antes.

## Dónde está

- `backend/src/fbi/ai/exa_cuts.py`: el texto (`exa-cuts-v3`).
- `backend/apps/worker/scheduler.py`: el título del mensaje.
- Pruebas: `backend/tests/unit/test_exa_cuts_ia565.py`, `backend/tests/unit/test_exa_cuts_ia402.py` y `backend/tests/integration/test_exa_cuts_ia402.py`.
