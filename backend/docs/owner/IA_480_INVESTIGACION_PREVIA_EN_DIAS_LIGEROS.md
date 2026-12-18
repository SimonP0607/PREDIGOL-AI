# IA-480 · La búsqueda antes del partido ya no se corta en un día con pocos partidos

*Intelligence, 18-dic-2026. Orden del dueño del 18-dic: Real Madrid, Benfica, Everton y cuatro partidos de la Conference League se quedaron sin búsqueda antes del partido el 17-dic.*

## Qué pasó el 17-dic

- Los 38 partidos con cuota tuvieron su investigación de la mañana.
- La búsqueda de antes del partido, la que actualiza las noticias, se cortó en 9 de ellos.
- El corte no fue de Exa (gastó US$ 1,48). Fue del presupuesto diario de Claude, que lee y resume lo que Exa encuentra.

## Por qué

El presupuesto mensual de Claude (US$ 185) se reparte entre los días según los partidos que se esperan. Un día con pocos partidos recibía la mitad de la media.

| Dato del 17-dic | Valor |
|---|---|
| Gastado en el mes | US$ 70,50 de 185 |
| Quedaba para 15 días | US$ 114,50 (US$ 7,63 por día) |
| Lo que recibió el día | US$ 3,51 |
| Tope de la búsqueda previa (75 % del día) | US$ 2,63 |
| Gastado cuando llegó la pasada de las 14:05 UTC | US$ 1,92; llegó a 2,59 tras 14 de 22 partidos |

Había dinero de sobra en el mes. El reparto guardó la mitad del día para fines de semana que ya tienen su propia parte.

## Qué cambia

Mientras la proyección del mes esté dentro del 95 % del sobre, un día no recibe menos que la cifra diaria del dueño (US$ 6), o que la media de lo que queda si es menor. Pasado ese 95 %, vuelve a decidir solo el reparto por partidos, como antes.

- No cambia el sobre mensual (US$ 185) ni la cifra diaria (US$ 6).
- Con la regla nueva, el 17-dic el tope de la búsqueda previa habría sido US$ 4,50 y los 22 partidos de esa pasada habrían cabido.

## Dos cambios más, por orden del dueño del 18-dic

1. **El sobre mensual de Claude sube de US$ 185 a US$ 200** («dejarlo en vez de 185 a 200»). Queda registrado como `envelopes-v4`. La cifra del servidor se cambia con el kit sa12, que solo admite 185 o 200.
2. **Un partido de nivel A o B no pierde su búsqueda por el reparto del día.** Solo lo frenan los cortes duros (el mes o el tope del día agotados) y el sobre de Exa. Nivel A son las competiciones prioritarias; nivel B, las competiciones de primer y segundo nivel.

## Cómo se reparte el dinero entre días

No es a partes iguales. Cada mañana se toma lo que queda del mes y se reparte según los partidos que se esperan cada día: un sábado recibe hasta varias veces la media y un martes, menos. Lo que un día no gasta vuelve al fondo y se reparte entre los días que quedan. El suelo de este cambio solo evita que un día ligero reciba tan poco que corte la búsqueda; lo que no use ese día se guarda igual para el fin de semana.

## Un partido vale lo que valen sus clubes

Orden del dueño del 18-dic: el nivel no puede depender solo de la competición. Ahora un partido toma el mejor de dos niveles, el de su competición y el de sus clubes:

- **Nivel A** si uno de los dos clubes juega en una liga nacional prioritaria (Inglaterra, España, Alemania, Francia, Italia, Portugal y la Primera A de Colombia), sea cual sea la competición del partido.
- **Nivel B** si uno juega en una primera o segunda división.
- Una copa continental no sube a un club: un equipo pequeño que llegó a la Conference League no es un club grande en su copa nacional.

Comprobado con los partidos reales del 17-dic, en solo lectura: Real Ávila – Real Madrid, Granada – Athletic, Fleetwood – Everton, Benfica – Tondela y União de Leiria – Porto pasan a nivel A. Con nivel A se investigan en las dos pasadas aunque no haya tope libre, y el reparto del día no los corta.

## El informe de la mañana

Decía «sin investigar por presupuesto: 0» y debajo una lista de 9 partidos. Ahora separa las dos búsquedas:

```
Partidos con cuota: 38.
1) Investigación de la mañana: 38 de 38. Sin ella por presupuesto o tope: 0 · sin pasada: 0 · otros motivos: 0.
2) Búsqueda antes del partido, la que actualiza las noticias: 28 la tuvieron · 9 se quedaron sin ella por presupuesto o tope.
```

Y la lista se titula «Investigados por la mañana, pero sin actualizar antes del partido por presupuesto o tope».

## Cómo se mide después

Cada mañana, la línea 2 del informe: los partidos sin búsqueda previa por presupuesto deben ser 0 en un día normal. Y el gasto del mes de Claude, que no debe proyectar por encima del sobre.

## El orden fue el correcto

La pasada de las 14:05 UTC tenía 22 partidos. Los 14 que alcanzó a buscar eran de la Conference League (nivel A); se quedaron fuera los cuatro últimos de la Conference y los cuatro de nivel B. El orden por nivel funcionó: faltó dinero del día, no prioridad.
