# IA-598 · Córners, tarjetas y tiros un día antes: lo que PrediGol sabe y las casas todavía no

**Estado (27-dic-2026): regla escrita y protocolo registrado antes de sus datos. No cambia nada que vea un lector ni ningún pick. Sin migración y sin interruptor.**

Sexto eje del dueño: «seguir intentar superar al mercado, no tan ampliamente, sino un poquito». Hasta hoy un candidato nacía donde un modelo de goles sin calibrar se separaba de la cuota, y lo que ocurría seguía a la cuota. Esto mira otros mercados y otra hora.

## Lo que se vio

Partidos del 1-oct al 25-dic con córners, tarjetas o tiros cotizados por tres casas o más. Nuestra cifra es la de cada cuenta con su partido (IA-582), calculada semana a semana solo con lo anterior. Las cuotas son las que seguían en pie en cada respuesta del proveedor, entre 60 y 15 horas antes del inicio.

**Cuanto más nos separamos de las casas, más se acerca lo ocurrido a lo nuestro:**

| Nuestra cifra menos la de las casas | Cuotas | Dijimos | Casas | Ocurrió |
|---|---|---|---|---|
| 8 puntos menos o más lejos | 4.018 | 42,3 % | 53,3 % | 46,5 % |
| De 4 a 8 menos | 11.541 | 47,9 % | 53,5 % | 49,2 % |
| Hasta 4 menos | 25.902 | 51,1 % | 53,0 % | 51,4 % |
| Hasta 4 más | 24.903 | 53,6 % | 51,8 % | 53,4 % |
| De 4 a 8 más | 10.283 | 56,6 % | 50,9 % | 54,8 % |
| De 8 a 12 más | 2.544 | 59,3 % | 49,8 % | 57,1 % |
| 12 más o más lejos | 914 | 65,3 % | 49,7 % | 57,0 % |

**Elegidas con una regla** (`counts-ahead-v1`: seis partes de nuestra cifra y cuatro de la de las casas; si juntas dicen que la mejor cuota paga un 2 % de más, se toma la primera que aparece, una por partido):

| Qué | Resultado |
|---|---|
| Partidos | 2.881 en 84 días, 34 al día |
| Cuota media | 2,03 |
| Las casas decían | 48,7 % |
| Ocurrió | 53,5 %: 4,7 puntos más, con un error de 0,9 |
| Rendimiento a la mejor cuota | +7,4 %, con un error de 1,9 |
| Rendimiento a la segunda mejor | +1,7 %, con un error de 1,8 |
| Todas las cuotas, sin elegir | −4,5 % |
| Hacia dónde se movieron las casas hasta el cierre | 1,3 puntos hacia nosotros, con un error de 0,05 |

En las últimas horas casi no queda nada: a la segunda mejor cuota, cero.

## Por qué todavía no es un pick

- **Se encontró en los mismos partidos que lo cuentan**, después de mirar de varias maneras. Lo encontrado así casi siempre sale mejor de lo que es.
- La mejor cuota puede ser la de una casa que ya la cambió cuando alguien llega. Con la segunda mejor queda bastante menos.
- Un pick necesita además su argumento escrito y las noticias leídas, como pide el dueño.

## El protocolo: `SA-IA598-COUNTS`

Registrado el 27-dic-2026, antes de su primer partido. Huella `43b60063…`.

| Qué | Cómo |
|---|---|
| Partidos | Solo los que empiezan desde el 29-dic a las 00:00 de Colombia |
| Medida principal | Lo que acierta menos lo que decían las casas |
| Pasa | Si esa diferencia supera 2,80 veces su error a los 450 partidos, o 1,98 a los 900, y el rendimiento y el valor al cierre son mayores que cero |
| No pasa | Si a los 900 no llega. Entonces se dice y la regla no se usa |
| Entre medias | Solo se cuenta cuántos van, nunca cómo van |
| Si pasa | No publica nada. Permite proponerle al dueño que sean candidatas de su pick del día |

Con el ritmo de octubre a diciembre, 450 partidos son unas dos semanas y 900 unas cuatro. En enero, con menos ligas, algo más.

## Usarlo (solo lectura)

```
python -m scripts.ia_counts_ahead ahead       # lo que elige hoy, con su cuota, nuestra cifra y la de las casas
python -m scripts.ia_counts_ahead progress    # cuántos partidos van
python -m scripts.ia_counts_ahead look        # una de las dos miradas; se niega hasta que toca
```

## Dónde está

- `src/fbi/picks/counts_ahead.py`: la regla, pura.
- `src/fbi/research/protocol.py`: el protocolo, con su huella fijada en las pruebas.
- `scripts/ia_counts_ahead.py`: la lectura. Usa las cifras y las cuotas ya guardadas, que nunca se reescriben: quien la repita lee lo mismo.
