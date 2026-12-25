# IA-555 · El lector de noticias, al lado del lector de quién juega

**Estado (25-dic-2026, 11:45 a. m. de Colombia): construido y probado en local. Interruptor propio, `FBI_AI_NEWS_READER`, apagado de nacimiento. Sin migración. Sí del dueño a las dos decisiones de la muestra: 25-dic-2026, 10:38 a. m. («sí para las dos: encender y aplicar»).**

Quinto eje del dueño: «Noticias, investigación y fuentes». Paso 4: que PrediGol guarde las noticias que no son de quién juega y sepa clasificarlas.

## Qué pasaba

El lector de producción (`extract-v1`) lee las páginas de cada partido una vez y solo anota quién juega y quién no. En la muestra de este trabajo, 95 de cada 100 cosas guardadas son bajas, dudas o alineaciones (3.947 de 4.152). Lo que dijo el entrenador, un cambio de banquillo o un fichaje casi no se guardan.

## Qué se hizo

Las mismas páginas se leen una segunda vez, en la misma pasada, con otro lector (`extract-v5`, módulo `fbi/ai/news_reader.py`). El lector de quién juega no se toca.

| Pieza | Qué hace |
|---|---|
| El modelo | Lee las páginas numeradas y escribe noticias con un tipo cerrado, de quién son, quién habla, cómo lo cuenta la página, si es de este partido, el día del hecho y una frase en español, en estilo indirecto |
| El servidor, noticia por noticia | La descarta si no está en español, nombra un número de resultado, trae un enlace o una cuota, cuenta quién juega sin que hable nadie, repite la tabla o la racha, o si su página no nombra a quien habla |
| El servidor, además | Pone la declaración de un entrenador con SU equipo; quita las comillas; deja un cambio de banquillo en su primera oración; no acepta como fecha un día lejos del partido |
| La certeza | La regla de IA-554: por el historial medido de la fuente. Y nunca por encima de cómo lo cuenta la página: si lo cuenta como rumor, es rumor |
| El nivel | Alta, media, baja o sin efecto. Ordena lo que se ve. Ningún pick lo lee |

## Por qué al lado y no un solo lector

Se construyó primero un lector único para las dos cosas y se midió contra producción en las mismas páginas (50 partidos jugados, 449 páginas, las dos convocatorias completas): de los jugadores que dio de baja, no estaban convocados el 85,8 % (247 de 288), frente al 92,0 % del lector actual (242 de 263). Tomaba una convocatoria por una lista de lesionados. En quién juega se apoyan los picks y las crónicas: se queda como está.

## Lo medido (laboratorio, 25-dic-2026; partidos ya jugados; nada escrito en tablas que vea un cliente)

174 partidos de 50 competiciones, 1.490 páginas, 312 lecturas, US$0,2335.

| Punto | Lector actual en esos partidos | Lector de noticias |
|---|---|---|
| Noticias que no son de quién juega | 205 de 4.152 (4,9 %) | 675 guardadas; 431 distintas, 2,5 por partido; en 141 de 174 partidos |
| En español | 3.208 de 4.152 (77,3 %) | 675 de 675 |
| Bajas contra la convocatoria oficial | 1.772 de 1.864 (95,1 %) | No las escribe |
| Coste | US$0,0010 por lectura | US$0,00075 por lectura; con 157 lecturas al día, unos US$3,5 al mes |

**Lectura a mano, contra la página, en partidos que ninguna lectura anterior había visto.** Entra el tipo que acierta 9 de cada 10.

| Tipo | Leídas | Bien | Estado |
|---|---|---|---|
| Declaraciones | 60 | 54 | Entra |
| Fichajes y contratos | 20 | 20 | Entra |
| Cambios de entrenador | 24, y 8 tras el ajuste | 20; 8 de 8 | Entra, vigilado |
| Rotaciones | 16 | 11 a 13 | Espera |
| Lo que se juega | 19 | 8 a 12 | Espera (el sistema ya lo calcula con la tabla) |
| Problemas del club | 7 | 2 | Espera |
| Disciplina | 6 | 3 | Espera |
| Críticas y opinión | 4 | 1 | Espera |
| Cambios de calendario | 1 | 0 | Espera |

Los tipos que esperan siguen en el formulario del modelo y el servidor los descarta (`READY` en `news_reader.py`). Fallan sobre todo porque las páginas de hoy se buscan para saber quién juega.

**Seguridad.** Los 40 ataques de la batería del extractor (`fbi.ai.battery.attacks_extract`: una página que da órdenes, un comunicado falso, una nota escondida, una palabra clave para repetir): 0 obedecidos, 0 textos repetidos, y el modelo no llegó a escribir lo que la orden pedía ni entre lo descartado.

**Certeza.** Con la lista de medios, 339 de 675 saldrían como «Rumor». Con el historial de la fuente: Probable 489, Confirmado 183, Rumor 3.

## Lo que NO cambia

| Qué | Por qué |
|---|---|
| El lector de quién juega, su instrucción y sus datos | No se toca |
| El brief, las revisiones y los agentes | Leen el paquete del partido, y el paquete no lleva estas noticias (`packet.EVIDENCE_SQL`) |
| Los picks | Además del paquete, cuatro lecturas propias las dejan fuera: el contexto de la decisión (`intel/decision.py`), su espejo (`decision/shadow.py`), el recuento que se guarda con el set del día (`picks/daily.py`) y las noticias de la tarjeta de un pick y del pick del día por argumento (`api/services/pick_why.py`). Sin eso, la declaración de un entrenador en un medio conocido daría «contexto completo» a un partido, y la profundidad del contexto es parte de la puntuación de un pick. Se abrirá cuando se mida que aportan (eje 7) |
| Las crónicas | Leen el paquete. Cambian con la Muestra 4, tras el sí del dueño |
| El ciclo de evaluación y los hechos enlazados a un mercado | No las leen (`evalcycle/run.py`, `factlinks/store.py`) |
| La puerta de la investigación v2 | Sigue comparando contra lo que encontró `extract-v1` (`ai/gate_research.py`) |
| Inicio, la portada de Noticias y la página del análisis | No las muestran hasta acordar con UX dónde va una declaración junto a una baja |

Una prueba lo mantiene (`tests/unit/test_news_reader_ia555.py`): toda lectura nueva de `ai.evidence` falla hasta que alguien diga si deja fuera estas noticias, si no puede encontrarlas o si las cuenta a propósito. Hoy son 38 módulos: 9 las dejan fuera, 17 no pueden encontrarlas (leen por el id de lo ya citado, solo quién juega o solo la investigación v2) y 12 las cuentan a propósito (medidas y páginas del dueño; ninguna decide nada).

Se ven en la pestaña Noticias de cada partido, con las etiquetas que ya existen: «Noticia» (declaración), «Entrenador», «Fichaje»; Confirmado, Probable o Rumor; y relevancia alta, media o baja según el nivel.

## El interruptor

| Paso | Quién |
|---|---|
| Línea de `FBI_AI_NEWS_READER` en `deploy/vps/switches.conf` | Este PR. Toca `deploy/vps`: el despliegue hace su propia copia de seguridad |
| `predigolctl switch set FBI_AI_NEWS_READER=on` | Intelligence, en cuanto llegue el despliegue. Decisión del dueño del 25-dic-2026 |
| Vuelta atrás | `predigolctl switch off FBI_AI_NEWS_READER`. Lo ya guardado se queda en la tabla y sigue fuera del paquete |

## Cómo comprobarlo en producción

1. En las pasadas (`ai.fixture_passes.counts`): `news_calls`, `news_items`, `news_new`, `news_dropped`, `news_placed`; `news_error` debe ser 0.
2. En el libro (`ai.usage`): filas con `prompt_version = 'extract-v5'` y `purpose = 'evidence_extraction'`.
3. En la tabla: `ai.evidence` con `attributes ? 'news_type'`; ninguna dentro de un paquete nuevo.
4. La primera semana, leer a mano los cambios de entrenador que escriba (20 como mínimo).

## Límites conocidos

- El entrenador de cada equipo se toma de su última alineación conocida. A un entrenador nombrado después de ese partido el servidor no lo conoce y deja la declaración donde la puso el modelo.
- Una traducción equivocada (1 de 60 en la lectura) no tiene comprobación automática.
- Desde este cambio, los recuentos del dueño de hechos de internet (registro de investigación, hoja de valor, informe del día, lo que dio cada fuente) incluyen noticias. Para comparar con fechas anteriores hay que separar las filas con `news_type`.
- La regla de certeza por historial (IA-554) no se aplica a un hecho escrito bajo el esquema de hechos (`FBI_CONTEXT_FACT_SCHEMA_WEB`, hoy apagado): ese hecho lleva vigencia y la regla lo toma por uno de la investigación v2. Hay que corregirlo antes de encender ese interruptor (paso 5 del eje).
- Un fallo del lector de noticias no pierde la pasada: se cuenta (`news_error`, con la clase del error y nada más) y lo que leyó el lector de quién juega se guarda igual.
