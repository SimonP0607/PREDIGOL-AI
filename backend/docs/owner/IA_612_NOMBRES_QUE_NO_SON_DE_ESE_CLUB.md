# IA-612 · Nombres que no son de ese club

**Estado (27-dic-2026): escrito y probado. Sin migración ni interruptor.**

## Qué veía el lector

Al buscar «Manchester City» salía también Enisey, de Rusia. Al buscar «Emelec», Instituto de Córdoba. Los demás nombres de cada club vienen de dos registros públicos que cualquiera edita (Reep y Wikidata, IA-071), y algunos están mal.

También estorbaba por dentro: una noticia que nombra al Manchester City tenía dos clubes donde elegir.

## Qué cambia

Se miraron uno por uno los 95 nombres que comparten dos clubes de países distintos. Casi todos son normales: hay dos River Plate y dos Liverpool. Estos no:

| Club | Nombre que no es suyo |
|---|---|
| Enisey (Rusia) | Manchester City |
| Antalyaspor (Turquía) | Santos Laguna |
| Plzen (Chequia) | FC St. Pauli |
| Deportivo Táchira (Venezuela) | Internacional de Bogotá |
| Instituto de Córdoba (Argentina) | Club Sport Emelec |
| Borac Cacak (Serbia) | Los 19 que le da Wikidata: son de Borac Banja Luka, de Bosnia |
| Sporting San José (Costa Rica) | Dos insultos que alguien escribió en Wikidata |

Están en `config/identity/wrong_names.yaml`, uno por línea y con su razón. Se esconden, no se borran, y una carga nueva del registro no los trae de vuelta.

## Tras el despliegue

```
docker exec -w /app predigol-worker python -m scripts.entity_identity sync-core            # simulacro: cuenta
docker exec -w /app predigol-worker python -m scripts.entity_identity sync-core --apply
```

El buscador los pierde al rehacer su índice, cada noche. Para deshacerlo: `entity_identity retire N --note "…" --apply`, con el número de carga que da la orden.

Después de cada tanda de ligas conviene la misma orden: da a los clubes nuevos sus nombres. La primera, el 27-dic, se los dio a los 595 de la tanda 1.

## Dónde está

`fbi/people/identity/wrong_names.py` y `store.py` (`sync_core`, `load_reep`). Pruebas: `test_wrong_names_ia612.py` y `test_entity_identity_store.py`.
