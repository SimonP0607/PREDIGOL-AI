# IA-595 · Qué es cada sitio del que salen las noticias

**Estado (27-dic-2026): escrito y probado en local. Desplegarlo no cambia nada: la lista entra con una orden, y solo con el sí del dueño.**

## Por qué

Cada noticia dice quién la cuenta y cuánto vale su palabra. Eso sale de una lista de sitios. El 27-dic, 6 de cada 10 datos de diez días (8.163 de 13.371) venían de 1.038 sitios que no están en ella: el Yorkshire Post, una web de hinchas y una página de pronósticos se leían los tres como «sin contrastar».

El cierre del eje 5 pide que sean 3 de cada 10 o menos.

## De dónde sale lo que se sabe de cada sitio

1. **El directorio de fuentes** que usted aprobó en noviembre: 2.001 fuentes con su dirección y su editor comprobados. Nadie lo leía para esto. Da el nivel de 789 sitios.
2. **Un lote leído sitio por sitio** el 27-dic (`config/sources/niveles_2026-12-27.json`): 253 sitios mirados, los que más datos dan; 191 quedan en el lote con sus pruebas.

| Qué es | Nivel | Cuántos | Qué puede hacer |
|---|---|---|---|
| Medio con redacción o editor conocido | Medio | 688 del directorio y 98 del lote | Dos medios que cuentan lo mismo lo confirman |
| Liga, federación, tribunal | Oficial o competición | 94 del directorio | Lo confirma solo, si lleva fecha |
| Hinchas (21), pronósticos (38), datos (18), sitios que recogen de otros (16) y 7 páginas de datos del directorio | Agregador | 100 | No confirma nada, como hasta hoy |

## La regla del lote

- **Un medio necesita dos pruebas**, y una tiene que ser una página que no sea suya: Wikipedia, otro periódico, la auditoría de medios, el directorio de prensa. No valen los listados que apuntan cualquier web (Feedspot, Similarweb…).
- **Lo que no confirma nada necesita una**: basta con que el sitio diga lo que es.
- Un sitio de una casa de apuestas o de una red de apuestas nunca es prensa, aunque tenga redacción (germanijak.hr, topmercato.com, soccernews.nl).
- Lo que no se pudo comprobar se queda como está: 34 que parecen medios y no tienen prueba ajena, y 21 de los que no se supo quién los hace.

El código rehace esa cuenta al leer el lote: con una fila que no cumpla, rechaza el lote entero.

## Qué cambia, medido en 14 días (722 partidos, 15.341 datos; solo lectura)

| Punto | Hoy | Con la lista |
|---|---|---|
| Datos de sitios sin nivel | 58,7 % | **29,4 %** |
| El 26-dic, el día con más partidos | 46,9 % | 16,2 % |
| Datos «Confirmado» | 3.104 | 4.096 |
| Datos «Probable» | 10.271 | 9.431 |
| Datos «Rumor» | 749 | 629 |
| Datos que se contradicen | 44 | 80 |

- 983 datos pasan de «Probable» a «Confirmado» porque los cuentan dos medios; 117 de «Rumor» a «Probable».
- **¿Se puede creer lo que pasaría a «Confirmado»?** De las bajas con el jugador identificado y la convocatoria oficial completa, se cumplieron **25 de 25**. De las que se quedan en «Probable», 175 de 200 (88 %).
- 95 datos pasan a «Desactualizado» y 36 a «Se contradicen»: un medio más reciente, u otro del mismo peso, dice otra cosa. Antes no se veía, porque el sitio no contaba.

## Lo que no cambia

- Lo ya guardado conserva su nivel: los porcentajes bajan según entran noticias nuevas.
- Una fuente que falla sobre quién juega (menos del 80 % cumplido) no confirma nada, sea el nivel que sea.
- Ningún pick, probabilidad ni presupuesto lee esto.

## Órdenes (dentro del contenedor del worker)

```
python -m scripts.ia_sources_load outlets                            # el plan: no escribe nada
python -m scripts.ia_sources_load outlets --apply --confirm-owner    # con el sí del dueño
python -m scripts.ia_sources_load outlets --revert --confirm-owner   # deshace exactamente lo escrito
```

El lote siguiente es otro archivo, con su huella en `source_registry.OUTLETS`. Uno ya cargado no se edita.
