# IA-722 · Unidades y riesgo de cada pick

**Noveno eje.** El dueño, 1-ene-2027: «No es lo mismo un pick que tenga 0.25 unidades a un pick de una unidad, que es bastante confianza. Entonces hay que saber medir eso.» Y en el mismo texto: «no quiero confundir mayor confianza narrativa con una ventaja económica demostrada».

Cada pick nacido de la lectura de su partido lleva desde ahora su unidad: **1, 0,5 o 0,25**. Va dentro del pick con su porqué y solo la ve el dueño. Para un lector sigue cerrada (D8).

## Lo medido

Veintidós riesgos con su corte, escritos antes de mirar, en los partidos del 24 de octubre de 2026 al 1 de enero de 2027.

| Qué se miró | Qué salió |
|---|---|
| Lo que paga la cuota frente a lo que dicen todas las casas juntas | Cada 1 % de más dejó 1,1 % [0,6, 1,6]. 26.514 selecciones de 6.183 partidos; igual en las dos mitades y en los tres mercados |
| Lo que nuestra cifra ve por encima de las casas | Acaban diciendo una vigésima parte. Donde veíamos 1 % de ventaja fallábamos 0,4 puntos; donde 12 % o más, 12,8 |
| Una baja de peso en un solo equipo | Las casas corrigen 0,3 puntos más hasta el partido |
| Pocas casas, copas, ligas de nivel bajo, lectura incompleta | El acierto no baja. Lo que dicen las casas se mueve entre 1,3 y 1,7 veces más |
| Calidad y antigüedad de los datos, rumores, dudas, descanso, partidos seguidos, principio de temporada, modelos que no coinciden | No se ve nada |
| Lo que dejaron antes una liga o un mercado | No se mantiene: las ligas que ganaban hasta noviembre dejaron −4,6 % en diciembre; las que perdían, −2,7 % |

«No se ve» no es «no existe»: con esta muestra solo se ve un riesgo que quite unos 5 puntos de acierto.

`stake-v1`, la regla de antes, ponía un cuarto de Kelly sobre la ventaja que veía nuestra cifra: ponía más donde más se equivocaba.

## La regla (`stake-v2`, `fbi.picks.ideas.units`)

Lo que vale un pick al cierre, en % de lo puesto, es la suma de:

- **su precio:** cuota · casas − 1;
- **nuestra cifra:** una vigésima parte de los puntos que va por encima de las casas, a esa cuota;
- **las bajas:** −0,3 puntos si a su equipo le falta alguien de peso y al rival no; +0,3 al revés.

| Vale | Unidad |
|---|---|
| 0 o más | 1 |
| de −2 a 0 | 0,5 |
| menos de −2 | 0,25 |

**Como mucho 0,5, por prudencia:** de tres a cinco casas; copa, eliminatoria o torneo entre países; liga de nivel 10 o más; parte de la lectura que falta; cuota de más de 2,20; razones solo suficientes.

**Topes:** 1 unidad por partido, 2 por competición y día, 10 por día (Bogotá). El que no cabe baja al escalón que cabe; si no cabe ninguno, queda en 0 y sigue siendo pick. Uno retirado deja su lugar.

**Sin unidad:** córners, tarjetas y tiros (su cifra está en evaluación), lo que paga más de 3,00 (en estudio) y lo que no tiene lo que dicen las casas. La falta de información no se convierte en menos unidades: lo que no se puede evaluar no es pick, y eso se pregunta antes.

## Dónde queda

- `intel.idea_picks.content.stake`, al dar el pick y para siempre: la unidad, lo que suma y lo que resta, qué la sujeta, qué lo haría fallar con la cifra de la página, el lugar que quedaba y el tope que la cortó. Los picks de antes no la tienen.
- Contrato C-19 1.2.0, `stake`, solo en la respuesta privada. La pública no la lleva ni la nombra.
- El informe de los lunes al Telegram del dueño (`owner-stakes-v2`): sus picks con su unidad y a una unidad cada uno. Antes contaba las unidades de `stake-v1` sobre selecciones que ya no son sus picks.
- El mensaje de los picks del día (`fbi.picks.ideas.day.Told.units`), para quien lo escribe.

## Cómo se sabrá si sirve

Tres protocolos registrados antes del primer pick con unidad. Solo cuentan partidos nuevos.

| Protocolo | Pregunta | Muestra |
|---|---|---|
| `SA-IA722-PRECIO` | ¿La cuota que paga más que las casas sigue dejando más? | 60 días y 25.000 selecciones: hacia mediados de marzo |
| `SA-IA722-RAZONES` | ¿Las casas nos dan la razón en los picks más que en el resto? | 200 picks con cierre |
| `SA-IA722-UNITS` | ¿Repartir deja al menos lo mismo que una unidad para cada uno? | 400 picks terminados |

```
python -m scripts.ia_units progress                       # cuántos van, y nada de cómo van
python -m scripts.ia_units judge prices|reasons|shares    # el veredicto, el día que esté la muestra
```

## Lo que no se demostró

- En los 547 picks repetidos hacia atrás, ninguna de seis formas de repartir dejó más que la unidad fija por cada 100 puestas. Con `stake-v2`, −0,7 puntos [−3,6, +2,4].
- En esos picks el orden no salió: los de 0,25 fueron los que más dejaron (+14,7 %, 151 picks). En las 26.514 selecciones las cuotas así dejaron −3,7 %.
- Con unidades se cae menos porque se pone menos. Con lo mismo puesto en total, la regla con sus topes cae igual que la unidad fija (15,4 y 15,3 unidades) y su peor día es menor (4,7 y 7,8).

## Lo que no hace

- No da un pick ni lo quita, no cambia ninguna cifra y no toca ninguna crónica.
- Ningún lector ve una unidad. No se mueve dinero.

## Despliegue

Sin migración ni interruptor. `FBI_STAKES` (las unidades para lectores) sigue apagado.

Guiones y salidas: carpeta del noveno eje de Intelligence (`eje9/medidas/`).
