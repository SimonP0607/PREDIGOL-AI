# IA-600 · Lo que hace cada titular, listo para su página

**Estado (27-dic-2026): escrito y probado. Apagado: `FBI_STARTERS_READERS`. El dueño dijo sí el 27-dic-2026 (camino A: solo el porcentaje). Se enciende cuando UX tenga la vista. Sin migración.**

IA-584 dice y guarda lo que hará cada titular. Esto es la puerta para que lo lea la página, preparada antes de la respuesta para que un sí tarde horas y no días.

## Qué responde

`GET /api/v1/matches/{id}/starters`:

```json
{"status": "ok", "data": {"fixture_id": 7893, "said_at": "2026-12-27T18:05:00Z",
  "home": [{"provider_player_id": 2491, "player_id": 118, "name": "J. Mateta", "position": "F",
            "lines": [{"stat": "goals", "at_least": 1, "probability": 0.2871, "pct": 29}, {"stat": "goals", "at_least": 2, "probability": 0.0487, "pct": 5}]}],
  "away": []}}
```

- `provider_player_id` es el mismo número que lleva cada jugador en `GET /matches/{id}/center`: con él se une la cifra a su sitio en la alineación.
- `stat`: `goals`, `assists`, `shots_on` (tiros al arco), `fouls` (las que comete) y `cards`. `at_least`: uno o más, dos o más…
- Solo salen las once líneas que pasaron su prueba. Los tiros en total no están: la fuente los cuenta sin los bloqueados.
- Es lo último que se dijo antes del inicio, de quienes siguen en la alineación. Si se corrige, se dice otra vez.

| Antes de la alineación | `status: "empty"`, `reason: "esperando_alineaciones"` |
|---|---|
| Con alineación y sin cifra (liga sin datos) | `status: "not_available"`, `reason: "sin_cifra_de_titulares"` |
| Interruptor apagado | 404 |

`GET /auth/me` dice `starters: true` cuando está abierto. Un lector en «solo fútbol» recibe la ruta y la web decide, como con el pronóstico.

## Lo que no lleva

**Ninguna cuota.** En 450 partidos de esta semana, los precios de jugadores los daba una sola casa, y la regla del dueño pide tres. Son dos caminos:

- **A.** Solo el porcentaje, en «Alineaciones». Esto es lo que hace esta ruta.
- **B.** También al lado de su cuota, con más casas. Necesita el plan de pago de The Odds API.

## Encenderlo (el dueño dijo sí el 27-dic-2026)

1. `FBI_FAMILY_STARTERS=shadow` guardando desde al menos unos días antes, para mirar el marcador (`python -m scripts.ia_starters score --days 7`).
2. Su línea en `deploy/vps/switches.conf`, con la fecha de su decisión (IA-602, hecho).
3. La vista de UX en «Alineaciones», desplegada.
4. `predigolctl switch set FBI_STARTERS_READERS=on --why "…"`. Se apaga con `off`, al momento.
