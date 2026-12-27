# IA-581 · La posesión que se espera de cada equipo

**Estado (26-dic-2026): en curso. Sin interruptor y sin migración: solo sale en la ficha del dueño (`scripts/ia_market_sheet.py`). Ningún lector la ve.**

Sexto eje del dueño: la posesión está en su lista (25-dic-2026), y «calcular la probabilidad de todo», con cuota o sin ella. Ninguna de nuestras casas la cotiza.

## Qué dice

De cada partido: el porcentaje de balón que se espera para el local, entre qué valores cae 8 de cada 10 veces, quién la tendrá más y la probabilidad de pasar cada línea.

```
posesión · el local, 58 % (46 a 69 en 8 de cada 10) · la tiene más el local 80 %, iguales 3 %, el visitante 17 % · error 1.0
```

## Cómo se calcula

Con los partidos de su competición de los últimos 18 meses: cuánto retiene la pelota cada equipo frente a los demás, más lo que vale jugar en casa. Los partidos recientes pesan más: uno de hace cuatro meses pesa la mitad. De un equipo visto pocas veces se dice con más margen.

## Cuánto acierta

Medido en 21.759 partidos de un año, cada uno con lo que se sabía al empezar su semana:

| Qué | Resultado |
|---|---|
| Lo dicho y lo ocurrido van juntos | 0,60 (1 sería perfecto, 0 nada) |
| Distancia en cada línea, de 29,5 a 71,5 | 1 punto o menos en todas |
| Los últimos 60 días | 1,8 puntos o menos en todas |
| Quién la tuvo más | Bien 70,5 de cada 100 veces; diciendo siempre el local serían 54,3 |

## Lo que falta para que la vea un lector

Que alguien la use: un sitio en la página del partido o en la crónica («se espera que tenga más la pelota»). No es un mercado de apuestas de nuestras casas, así que no va en «Mercados».

## Dónde está

- `src/fbi/market/possession.py`, `src/fbi/api/services/market_sheet.py` (`ball_of`).
- Pruebas: `tests/unit/test_possession_ia581.py`, `tests/integration/test_possession_ia581.py`.
