# IA-591 · Los mercados de predicción, leídos cada día y guardados aparte

**Estado (27-dic-2026): escrito y probado en local. Nace apagado; se enciende en sombra el 31-dic-2026. Nadie ve estos precios: ninguna página, pick, parlay ni decisión los lee.**

## Qué pidió el dueño

26-dic-2026: conectar al sistema los mercados de predicción, «como Kalshi y polymarket que tambien traen futbol», e investigar cuáles hay parecidos. El documento con lo que hay, sus condiciones y sus tres decisiones: «Mercados de predicción en PrediGol: qué hay y cómo conectarlos».

## Qué hace

Una vez al día, a las 5:37 a. m. (hora de Colombia), pide a The Odds API el ganador del partido a 90 minutos en ocho sitios y lo guarda con el partido de PrediGol al que corresponde:

| Clase | Sitios | Para qué |
|---|---|---|
| Mercado de predicción | Kalshi, Polymarket (el internacional y el de Estados Unidos), Limitless | Lo que pidió el dueño |
| Bolsa de apuestas | Smarkets, Betfair Exchange, Matchbook | Vienen en la misma llamada y no cuestan más |
| Casa de referencia | Pinnacle | Con qué compararlos en el mismo momento |

Las competiciones son las once en las que Kalshi tiene partidos (medido el 27-dic-2026): Premier League, Championship, LaLiga, Serie A, Bundesliga, Ligue 1, Portugal, Bélgica, Escocia, Arabia Saudita y Australia. Están en `config/market/prediction_markets.yaml`; añadir una es una línea.

## Cuánto cuesta

Nada en dinero: usa el plan gratis que ya tiene la cuenta, 500 créditos al mes. Cada competición es un crédito, así que un mes son unos 340. El código se niega a pasar de 450, y una competición sin partidos en los ocho días siguientes no se pide.

## Cómo se guarda

| Tabla | Qué lleva |
|---|---|
| `market.prediction_reads` | Cada llamada: cuándo, cómo terminó, qué costó, cuántos partidos trajo y los nombres de los que PrediGol no reconoce |
| `market.prediction_quotes` | Los tres precios de cada partido en cada sitio |

- Son tablas nuevas y solo admiten añadir. Las cuotas de la página están en otra (`market.odds_snapshots`) y ahí no entra ninguno de estos precios.
- Un partido se empareja con las reglas de cualquier segunda fuente: los dos equipos en su lado, a menos de dos horas y un solo partido que cumpla. Si no, el precio se guarda sin partido y su nombre queda escrito para añadir el alias (hoy hay seis: QPR, Hearts, Dundee United, Brest, Sporting y Al-Qadsiah).
- Si el proveedor falla en una competición, las demás siguen y la fila lo dice. Reiniciar el sistema no paga el día dos veces.

## Qué falta para enseñarlos

1. **16-ene-2027:** la primera comparación (`python -m scripts.ia_prediction_markets score --days 21`): en los mismos partidos y con los precios del mismo momento, quién estuvo más cerca de lo que pasó, los mercados de predicción, las casas o PrediGol. No se dice que uno acierta más mientras el margen de error no lo separe.
2. **Las tres decisiones del dueño** del documento: la vía, enseñarlos con su nombre y sin enlaces, y el plan de 30 dólares al mes desde el día en que se muestren.

`python -m scripts.ia_prediction_markets coverage --days 7` dice qué ha traído cada lectura y los nombres sin partido.

## Reglas

| Regla | Detalle |
|---|---|
| Interruptor | `FBI_PREDICTION_MARKETS`: `off` (de serie) o `shadow`. No existe `on`: enseñarlos es otra decisión y otro cambio |
| La clave | La que el dueño puso el 9-nov-2026, solo en el worker. Viaja en la dirección de la llamada, así que ninguna dirección ni texto del proveedor se escribe en un registro |
| Vuelta atrás | `predigolctl switch off FBI_PREDICTION_MARKETS`. Las tablas se quedan |
