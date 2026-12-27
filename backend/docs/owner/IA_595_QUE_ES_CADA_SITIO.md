# IA-595 · Qué es cada sitio del que salen las noticias, y cómo se llama

**Estado (27-dic-2026): escrito y probado en local. Los puntos 1 y 2 cambian al desplegar. El punto 3, la lista con el nivel de cada sitio, entra con una orden: el dueño dijo sí el 27-dic-2026.**

## 1. Cada medio, por su nombre

La página decía «según lanazione.it» y «según corriereromagna.it». Ahora dice «según La Nazione»: en la pestaña Noticias, en la crónica (en español y en inglés), en sus fuentes, en el motivo de una baja y en las noticias de un pick.

- El nombre sale del directorio de fuentes, de las webs de clubes ya cargadas, de los sitios leídos para la lista de abajo y de unos cuantos escritos a mano. Con eso, 86 de cada 100 noticias de los últimos 14 días tienen el nombre de su medio. Las demás siguen con su dirección, sin «www.».
- Un medio cuyo nombre está escrito en otro alfabeto (árabe, cirílico, tailandés, japonés…) se dice por su dirección.
- Es solo lo que se enseña: lo guardado, lo que leen los controles y la crónica escrita no cambian, así que nada se reescribe ni cuesta.

## 2. Dos periódicos de la misma casa son una sola voz

«Confirmado» quiere decir que lo cuentan dos medios independientes. Pero los periódicos regionales de un grupo publican el mismo texto con varios nombres: el directorio lo dice de Reach. Se contaban como dos.

Ahora se cuenta quién publica, no cuántas direcciones hay: Reach, Newsquest, National World, PRISA, Unidad Editorial, RCS… También bbc.com y bbc.co.uk, que se contaban como dos. Vale para las noticias de un partido, para la portada y para las noticias generales.

Medido en 14 días (727 partidos, 15.349 datos): 46 datos bajan de «Confirmado» a «Probable». Ninguna subida: esta regla solo puede hacer «Confirmado» más difícil.

Los picks no cambian: leen el estado de antes, como hasta hoy (eje 7).

## 3. La lista con el nivel de cada sitio (espera el sí del dueño)

### Por qué

Cada noticia dice quién la cuenta y cuánto vale su palabra. Eso sale de una lista de sitios. En los últimos 14 días, 6 de cada 10 datos venían de sitios que no están en ella: el Yorkshire Post, una web de hinchas y una página de pronósticos se leían los tres como «sin contrastar». El cierre del eje 5 pide que sean 3 de cada 10 o menos.

### De dónde sale lo que se sabe de cada sitio

1. **El directorio de fuentes** aprobado en noviembre: nadie lo leía para esto. Da el nivel de 789 sitios, los que tienen su dirección comprobada.
2. **Un lote leído sitio por sitio** el 27-dic (`config/sources/niveles_2026-12-27.json`): 395 sitios mirados, los que más datos dan y los del directorio que faltaba comprobar; 304 quedan con sus pruebas. Otros 29 son los que la lista de exclusión que usted firmó el 16-dic ya daba por agregadores o bases de datos.

| Qué es | Nivel | Cuántos | Qué puede hacer |
|---|---|---|---|
| Medio con redacción o editor conocido | Medio | 688 del directorio y 193 del lote | Dos medios de casas distintas que cuentan lo mismo lo confirman |
| Liga, federación, tribunal | Oficial o competición | 94 del directorio | Lo confirma solo, si lleva fecha |
| Pronósticos (45), sitios que recogen de otros o escriben con una máquina (41), datos (29), hinchas (25) y 7 páginas de datos del directorio | Agregador | 147 | No confirma nada, como hasta hoy |

### La regla del lote

- **Un medio necesita dos pruebas**, y una tiene que ser una página que no sea suya: Wikipedia, otro periódico, la auditoría de medios, el directorio de prensa. No valen los listados que apuntan cualquier web (Feedspot, Similarweb…).
- **Lo que no confirma nada necesita una**: basta con que el sitio diga lo que es.
- Un sitio de una casa de apuestas o de una red de apuestas nunca es prensa, aunque tenga redacción (germanijak.hr, topmercato.com, soccernews.nl).
- Lo que no se pudo comprobar se queda como está: 46 que parecen medios y no tienen prueba ajena, y 36 de los que no se supo quién los hace.

El código rehace esa cuenta al leer el lote: con una fila que no cumpla, rechaza el lote entero.

### Qué cambia, medido en 14 días (727 partidos, 15.363 datos; solo lectura)

| Punto | Hoy | Con la lista |
|---|---|---|
| Datos de sitios sin nivel | 58,8 % | **20,3 %** |
| El 26-dic, el día con más partidos | 46,9 % | 11,4 % |
| El 27-dic, el peor | 71,7 % | 26,2 % |
| Datos «Confirmado» | 3.101 | 4.476 |
| Datos «Probable» | 10.287 | 9.101 |
| Datos «Rumor» | 752 | 575 |
| Datos que se contradicen | 44 | 95 |

- 1.398 datos pasan de «Probable» a «Confirmado» porque los cuentan dos medios; 171 de «Rumor» a «Probable».
- **¿Se puede creer lo que pasaría a «Confirmado»?** De las bajas con el jugador identificado y la convocatoria oficial completa, se cumplieron **29 de 29**. De las que se quedan en «Probable», 171 de 196 (87 %).
- 123 datos pasan a «Desactualizado» y 52 a «Se contradicen»: un medio más reciente, u otro del mismo peso, dice otra cosa. Antes no se veía, porque el sitio no contaba.

### Lo que no cambia

- Lo ya guardado conserva su nivel: los porcentajes bajan según entran noticias nuevas.
- Una fuente que falla sobre quién juega (menos del 80 % cumplido) no confirma nada, sea el nivel que sea.
- Ningún pick, probabilidad ni presupuesto lee esto.

### Órdenes (dentro del contenedor del worker)

```
python -m scripts.ia_sources_load outlets                            # el plan: no escribe nada
python -m scripts.ia_sources_load outlets --apply --confirm-owner    # con el sí del dueño
python -m scripts.ia_sources_load outlets --revert --confirm-owner   # deshace exactamente lo escrito
```

El lote siguiente es otro archivo, con su huella en `source_registry.OUTLETS`. Uno ya cargado no se edita.

## Cómo se comprueba

- `tests/unit/test_outlet_sources_ia595.py`: la regla del lote, fila por fila; la casa de cada medio; el nombre de cada medio y las frases que lo dicen.
- `tests/unit/test_news_certainty_ia554.py`, `tests/unit/test_news_general_ia585.py` y `tests/unit/test_news_digest.py`: dos periódicos de una casa son una voz, y lo que lee un pick no cambia.
- `tests/integration/test_outlet_sources_ia595.py`: el plan, cargarlo y deshacerlo.
