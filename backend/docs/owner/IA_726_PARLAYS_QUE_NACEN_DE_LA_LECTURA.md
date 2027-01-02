# IA-726 · Parlays que nacen de la lectura de sus partidos

**Décimo eje.** El dueño, 2-ene-2027: «Ya que se está analizando todo el mercado, sería bueno ver qué más selecciones hay para parlays… va a ganar el City. No importa que no tenga valor la cuota.» Y en el mismo texto: «No deseo que un parlay se construya simplemente sumando picks atractivos.»

Un pick necesita una cuota que pague lo que vale. Una selección de un parlay necesita razones y una cuota que pierda poco. La lectura de cada partido ya dice qué ideas sostiene y por qué no todas son pick: casi siempre, solo por la cuota.

## Lo medido

| Qué se miró | Qué salió |
|---|---|
| Los parlays que PrediGol armó del 4-oct al 1-ene con el método de antes | 3 ganados de 176. El método esperaba 22 y las casas 10. A cada selección le daba 57 %, las casas 43 %, y acertó el 40 % |
| Multiplicar entre partidos distintos (6.301 partidos, 70 días) | Está bien: con 2 a 6 selecciones, a menos de 1 punto de lo que pasó |
| Dos cosas del mismo partido (5.437 partidos, 16 parejas) | Multiplicando se falla hasta en 13 puntos. Contando sobre los goles de la página, todas a 1,2 puntos o menos |
| Tres y cuatro cosas del mismo partido (los mismos partidos, 14 grupos) | Multiplicando se falla hasta en 17 puntos. Contando sobre los goles de la página, todos a 1 punto o menos |
| La cuota final de dos cosas del mismo partido (13.652 cuotas de cinco casas) | Cuota ≈ a × b × (pa × pb ÷ pab). La mitad de las veces a menos de 4,5 %; multiplicando, 12,3 % |
| Lo que se queda una casa en cada selección (32.675 cuotas, diez casas) | De 5,7 de cada 100 en cuotas de 1,10 a 1,20 a 12,1 en las de 3,00 a 4,50. Para llegar a 20 con cuotas de 1,10 a 1,20 hacen falta 22 selecciones y se pierden 73 |
| Lo que dice una cuota frente a las casas (127.595 selecciones, 71 días) | Es lo que da. Donde la página iba 3 puntos o más por debajo de las casas, se perdió 6,3 en vez de 2,4 |
| El armador nuevo, hacia atrás y sin repetir partido | Cuota 2: dijo 48,5 % y salió 52,0 %. Cuota 5: 20,2 y 22,1. Cuota 20: 5,1 y 5,6 |
| Con cuotas reales de diez casas y 15 partidos con razones | Un parlay de cuota 2 deja 0,98 de cada unidad; de 5, 0,95; de 20, 0,86; de 200, 0,67 |

## La regla (`reading-parlays-v1`, `fbi.picks.parlays`)

**De dónde salen.** Cada mirada a un partido (la misma que da sus picks) guarda en `intel.parlay_pool` lo que puede poner en un parlay: resultado, doble oportunidad, ambos marcan y las líneas de medio gol, con la cifra de la página, lo que paga cada casa y las ideas que su lectura sostiene.

**Qué se deja fuera.** Menos de tres casas; una cuota vieja o que paga más de 6 % sobre lo que dicen todas; la cifra de la página 3 puntos o más por debajo de las casas, o hecha antes de que las casas la bajaran; lo que va en contra de una idea de la lectura; una idea que depende de un jugador en duda.

**Cómo se escogen.** Un parlay se arma en una sola casa. Se prueba cada una con sus propias cuotas y se toma la combinación que llega a la cuota pedida y menos le deja a la casa. A igual costo va primero la que tiene más razones.

**Cuáles se dan**, una vez al día, en la primera pasada desde las 6 de la mañana de Bogotá:

| Parlay | Partidos | Cuota final | Selecciones | Tiene que dejar |
|---|---|---|---|---|
| Del día | De hoy | 1,80 a 2,40 | 2 a 4 | 0,92 |
| Del día | De hoy | 4,50 a 6,00 | 2 a 8 | 0,88 |
| Del mismo partido | De hoy | 1,50 a 6,00 | 2 | 0,85 |
| De varios días | De hoy y mañana | 17 a 25 | 3 a 15 | 0,78 |
| De varios días | De hoy y mañana | 170 a 260 | 4 a 20 | 0,62 |

Todas sus selecciones dicen una idea que la lectura sostiene. Un partido no está en dos. Una vez dado no cambia. Un día sin con qué tiene menos, y no se rellena.

**Su unidad:** 0,5 si se espera perder 2 de cada 100 o menos y paga 6 como mucho; 0,25 en otro caso (D3: nunca más de 0,5). Solo la ve el dueño. Cómo les va se cuenta en su informe semanal de las unidades (IA-729), aparte de los picks y por cuota: uno de 200 se pierde casi siempre, y sumado a los demás no dice nada de ninguno.

**El armador** (`GET /parlays/build`) usa la misma reserva con lo que pida la persona: cuota final (`total_odds`), de 2 a 20 selecciones, la casa (`bookmaker_id`), ligas, mercados, cuota de cada una y solo con razones (`reasoned`). Dice cuál es la más difícil, cada cuántas veces sale y cuántos de los que se pierden caen por una sola. En la página (IA-730) lo primero que se pregunta es a qué cuota se quiere llegar: 2, 5, 20, 200 u otra, y con eso vienen las selecciones y los días que hacen falta; después, si solo con razones o con todo el mercado, y en «Más filtros», la casa. Si no se llega, dice a qué cuota no se llega y qué cambiar.

## Varias selecciones de un mismo partido en Mi parlay

Pedido del dueño: «uno puede combinar cuantas selecciones uno quiera de un partido en especial… y hay que entender bien esa fórmula matemática». Mi parlay solo aceptaba una por partido y diez en total. Ahora acepta hasta 20, de uno o de varios partidos.

Las de un mismo partido son **una sola apuesta**. Mi parlay no multiplica ni sus probabilidades ni sus cuotas:

- **Qué tan probable es que entren juntas**: se cuenta sobre los goles del partido, con la misma cuenta de la que salen las cifras de su página. Con córners y tarjetas se usa lo medido en 59.252 partidos.
- **Qué pagan juntas**: la cuota de la casa que las vende como una sola apuesta, si alguna lo hace. Si ninguna, una aproximada, y la página dice «cerca de».
- **Cómo se liquida**: con esa cuota. Si devuelven una de las dos, la otra paga la suya.

**La cuenta se prueba sola en partidos nuevos (IA-731).** La ve cualquier lector, y los 5.437 partidos de arriba son los mismos con los que se miró. `SA-IA731-JUNTAS`, registrado el 2-ene-2027 antes de leer ninguno nuevo, le pregunta lo mismo que un lector sobre los primeros 3.000 partidos desde el 3 de enero, en 28 días o más: 22 combinaciones de dos y de tres cosas. Pasa si ninguna se aparta más de 2 puntos de lo que pasa. Si alguna se aparta más de 2 puntos y de 3,5 errores, hay que corregir la cuenta. Lo juzga el informe de los lunes, en la segunda quincena de febrero. En solo lectura, `python -m scripts.forward_tests` dice cuántos partidos lleva.

Se rechazan, diciendo cuáles son: dos que no pueden darse a la vez, dos en que una ya incluye a la otra, y dos del mismo conteo que no sea el de goles (córners del partido y de un equipo), porque nadie ha medido cuánto van juntas. No lleva interruptor: cambia lo que Mi parlay acepta, y un parlay de partidos distintos se cuenta como antes.

## Quién lo ve

`FBI_PARLAY_IDEAS`: `off` · `shadow` se dan, se liquidan y se miden sin que nadie los vea · `on` la vista de evaluación del dueño. En Parlays están los cinco, con la misma tarjeta: los del día en una pestaña y los de varios días en la otra. En Inicio, donde cabe uno, el de cuota 5 o el de 2; si del día no hay, el de 20 o el de 200. Cada tarjeta dice en qué casa se arma, cuál es la selección más difícil, cuántos de los que se pierden caen por una sola y su unidad; en el de un mismo partido, lo que pagan juntas frente a multiplicarlas. Si después de darlo la lectura deja de sostener una selección, o depende de un jugador en duda, lo dice al lado, y el parlay no cambia (IA-729). **Ningún lector en ninguno de los tres.** Sin `FBI_PICK_IDEAS` no hace nada.

## Cómo se sabrá si sirve

`SA-IA726-PARLAYS`, registrado antes del primero, con el criterio que el dueño fijó el 27-nov-2026: lo que se dice de un parlay supera en 2 puntos o menos a lo que pasa, con el cero dentro del intervalo, en 30 días y 100 parlays. Cuentan los de cuota 2, los de cuota 5 y los del mismo partido. De 20 y de 200 se cuenta cómo van, y no deciden: cien no dicen nada.

Un día cuenta cuando todos los suyos están decididos: uno perdido se sabe antes que uno ganado.

Al lado de cada uno se guarda otro sacado al azar de los mismos partidos, la misma casa y la misma cuota, que nadie ve. Dirá si las razones de la lectura saben algo que la cuota no.

Lo juzga solo el informe de los lunes.

## Tablas (migración 0222)

`intel.parlay_pool` (se escribe encima y se borra al empezar el partido) · `intel.given_parlays` · `intel.given_parlay_legs` · `intel.given_parlay_results` (solo crecen). Y `picks.user_parlay_legs` pasa de una selección por partido a una por selección.

## Encender y apagar

```
predigolctl switch set FBI_PARLAY_IDEAS=on --why "…"
predigolctl switch off FBI_PARLAY_IDEAS
```

Se ve funcionar en la línea que imprime cada pasada (`offered`, `parlays`). Los primeros parlays salen a la mañana siguiente. En solo lectura: `python -m scripts.ia_parlay_ideas dry` (qué daría ahora), `kept` (los dados y cómo van), `progress` (cuántos lleva la prueba).
