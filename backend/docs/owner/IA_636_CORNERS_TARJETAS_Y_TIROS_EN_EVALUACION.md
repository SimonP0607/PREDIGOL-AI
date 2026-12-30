# IA-636 · Córners, tarjetas y tiros, en evaluación

**Estado (28-dic-2026): construido y probado en local, sin desplegar. Nace apagado (`FBI_PICK_COUNTS=off`) y necesita `FBI_PICK_IDEAS` encendido. Solo los ve el dueño. Ningún lector los ve.**

Séptima decisión del dueño (28-dic-2026): «Córners, tarjetas y tiros, ya en evaluación. Entran como picks en evaluación solo en su vista, aunque los cotice una sola casa, y se miden aparte. Para el lector sigue su regla de tres casas y calibración firmada».

## Qué hace

Es la misma forma de elegir de IA-635, con las mismas reglas: dos razones de capas distintas, más a favor que en contra, la cifra de la página, y la cuota de última. Cambian tres cosas.

| Diferencia | Por qué |
|---|---|
| Al menos una razón tiene que hablar de lo que el mercado cuenta | «Para córners, de córners». Un clásico no dice cuántas tarjetas habrá: acompaña, pero no basta |
| Basta una casa que lo cotice | Los tiros los cotiza una sola en 13 de cada 100 partidos. El pick lo dice como riesgo |
| Se miden aparte | Tienen su catálogo (`counts-v1`) y su protocolo |

## Las ideas y su mercado

| Idea | Mercado | De qué salen las razones |
|---|---|---|
| Muchos o pocos córners | Total de córners | Los últimos diez de cada equipo, cuánto se tira en sus partidos, quién destaca en su tabla, quién tiene que ir a buscarlo |
| Un equipo saca más córners | Quién saca más | Lo que saca y concede cada uno en los últimos diez, y en casa o fuera en los últimos cinco |
| Muchas o pocas tarjetas | Total de tarjetas | Los últimos diez de cada equipo, el árbitro designado, un clásico, dos rivales en la misma pelea |
| Muchos o pocos tiros | Total de tiros | Los últimos diez de cada equipo, las ocasiones que crean y conceden, quién destaca en su tabla |

La línea es siempre la que parte en dos los partidos de esa competición. Nueve córners y medio son muchos en una liga y lo de cada semana en otra. Si nadie cotiza esa línea, se toma la más cercana, a un córner o una tarjeta de distancia como mucho, o a dos tiros. Si paga menos de 1,30, la siguiente.

## Lo que no hace

- **No le quita el sitio a un pick de resultado o de goles.** Un partido da dos picks como mucho, y estos toman el hueco que queda. Así, lo que mide el protocolo de IA-635 no depende de los córners de nadie.
- **No sale en portada ni en el «Pick del día».** Aparece en su partido y en la lista.
- **No es la regla de un día antes** (`counts-ahead-v1`, IA-598). Aquella elige por el precio y tiene su propia prueba. Esta nace de la lectura.
- **No cambia nada de lo que ve un lector.** Para ellos siguen haciendo falta tres casas y la calibración firmada de cada mercado.

## Un ejemplo

Partido armado para las pruebas, con equipos inventados:

> Esperamos un partido de muchos córners: hubo más de 9,5 córners en 8 de los últimos 10 partidos de Costa Verde y en 7 de los de Puerto Azul, cuando lo habitual en esta competencia es 50 de cada 100. Además, en los últimos partidos de los dos se tira mucho: 28,8 tiros en promedio, con 24,5 como referencia de esta competencia. El riesgo: la cotiza una sola casa. Le damos 57 % y la casa que lo cotiza, 53 %; la mejor cuota es 1,95 y lo justo es 1,76. Falta la alineación oficial: cuando salga, lo volvemos a mirar.

## Cómo se liquidan y se miden

Se liquidan con la regla de cada mercado, sobre el recuento del partido. Si nadie lo publicó, el pick espera y a los tres días queda nulo. Un partido con prórroga no cuenta: el proveedor da los 120 minutos y esos mercados acaban a los 90.

La cuota de cierre es la última antes del inicio, sin el margen de la casa. Donde solo cotiza una, es la de esa casa.

Protocolo `SA-IA636-COUNTS`, registrado el 28-dic-2026 antes del primer pick. Huella `8a3cec94…`. Son las dos mismas preguntas que en IA-635: que lo que decimos ocurra y que la cuota tomada aguante el cierre. Muestra de 200 picks con cierre y 21 días, con una sola ampliación a 400.

## Usarlo (solo lectura)

```
python -m scripts.ia_pick_ideas dry --hours 48 --counts   # lo que daría cada partido, con córners, tarjetas y tiros
python -m scripts.ia_pick_ideas look --counts             # la mirada registrada de estos picks
```

## Para encenderlo

| Paso | Quién |
|---|---|
| Que los de resultado y goles lleven unos días bien | Intelligence |
| `dry --counts` sobre partidos reales: cuántos salen, con cuántas casas y cómo se leen | Intelligence |
| `predigolctl switch set FBI_PICK_COUNTS on` | Intelligence, con la decisión ya aprobada. Fecha prometida: 10-ene |

Para volver atrás, `predigolctl switch off FBI_PICK_COUNTS`. Los que ya se dieron se quedan como estaban y se liquidan igual.

## Lo que falta

| Qué | Por qué |
|---|---|
| Medirlo con partidos reales | Hoy solo está probado con partidos armados para las pruebas |
| Córners y tarjetas de un solo equipo | Su cifra existe; entran cuando los totales estén vistos |
| Tiros al arco | El paquete del partido no trae cuántos hubo en los últimos diez contra lo habitual de su competición |
| Guardar uno de estos picks en «Mis picks» | La ruta solo acepta los cinco mercados de siempre |
