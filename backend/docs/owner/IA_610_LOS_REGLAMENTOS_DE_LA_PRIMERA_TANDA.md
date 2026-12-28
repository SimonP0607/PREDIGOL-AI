# IA-610 · Los reglamentos de la primera tanda

**Estado (27-dic-2026): escrito y probado. Sin interruptor ni migración.**

Las 43 ligas que entraron el 27-dic (IA-604) ya tenían partidos, tabla, probabilidades y ficha. Les faltaba lo que tienen 77 de las 104 de antes: su reglamento escrito como datos. Con él, la página dice qué da cada puesto, cómo se desempata y qué se juega cada equipo.

## Qué cambia para el lector

- **25 ligas tienen su reglamento activo.** Cada uno se leyó en el documento oficial de 2026-27, y la tabla que da es la del proveedor, puesto por puesto.
- **Once tablas dicen más, o lo dicen bien.** La Liga F marca el título, la Champions y los dos descensos; antes, solo los descensos. En Albania, Gales e Israel, que parten la liga, se dice quién baja y quién juega la permanencia. En Singapur se deja de contar como plaza continental lo que es el título.
- **La segunda de Chequia y la de Indonesia tienen tabla.** El proveedor no la da; PrediGol la calcula con sus partidos y su reglamento.
- **Las eliminatorias se llaman por lo que son:** «el playoff por una plaza en la League Two», y no «la final».

## Cuáles

| Estado | Ligas |
|---|---|
| **Activas (25)** | Albania, Australia femenina, Azerbaiyán (1.ª y 2.ª), Bélgica femenina, Chequia (2.ª), Escocia (League Two), Eslovenia, España (Liga F y los dos grupos de Primera Federación), Gales, Indonesia (1.ª y 2.ª), Inglaterra (WSL 2), Israel (2.ª), Italia (los tres grupos de Serie C), Jordania, Países Bajos (Tweede Divisie y Vrouwen Eredivisie), Singapur, Suiza (2.ª) y Tailandia (2.ª) |
| **Escritas, en sombra (7)** | Costa Rica, El Salvador, Guatemala, Honduras, Marruecos, Taiwán y Vietnam |
| **Sin documento (11)** | Argelia, Bangladés, Baréin, Grecia (2.ª), Hong Kong, Irlanda del Norte, Jamaica, Malasia, México (Liga Femenil), Myanmar y Túnez |

Las que están en sombra no cambian nada para el lector. Cada una dice qué espera: casi siempre, que el proveedor corrija un partido o una fila. En Guatemala, por ejemplo, contamos como la liga: el 3-0 que ganó Mixco en los despachos, que el proveedor guarda como 1-1.

## Las sanciones de puntos

Quedan escritas con su fuente, y la tabla las cuenta: Crotone (−6), Edinburgh City (−5), Java United e Isenmulang Kalteng (−2 cada uno) y diez clubes de la segunda de Indonesia.

## Cómo se comprobó

- Los 25 activos, contra la tabla del proveedor del 27-dic: iguales en puntos, goles y orden (23), o contra la tabla de la propia liga donde el proveedor no da ninguna (2).
- También en temporadas pasadas, cuando el reglamento era el mismo. En la Primera Federación de 2025-26, el quinto puesto de Real Madrid Castilla solo sale si se vuelve a comparar a los dos que quedan empatados tras un triple empate.
- Los PDF se leyeron por un lector de páginas, y no guardó el original: no llevan huella (`sha256`). Tres eran imágenes y se leyeron con reconocimiento de texto.

## De paso, LaLiga y Segunda

Cuando empatan tres o más, las normas de la RFEF comparan a todos entre sí. Si dos siguen igualados, se comparan solo sus dos partidos. Así lo hizo la propia RFEF en la Primera Federación de 2025-26, con el mismo texto. Nuestras reglas de LaLiga y de Segunda se quedaban con la tabla de los tres; sus versiones nuevas (`v3` y `v2`) lo corrigen. Las nueve temporadas que tenemos de LaLiga dan la misma tabla con las dos lecturas: el cambio solo se notará si se repite un empate así.

## Qué falta

- Las 18 que no están activas tienen fecha en `review_calendar.yaml`: del 29-dic al 5-ene.
- Las etiquetas de las fases que aún no empiezan son las que se esperan del proveedor. La vigilancia diaria avisa si usa otras.

## Tras el despliegue

```
docker exec predigol-worker python -m scripts.ia_rules load
```

Registra las versiones en `core.competition_rules` (solo añade).

## Dónde está

`config/rules/<id>_<nombre>/v1.yaml` y sus `decisions/2026.yaml`, `config/rules/coverage.yaml`, `config/competitions/round_words.yaml`, `fbi/ai/context.py` (`WITHHELD_ZONES`, `ZONE_PLACES`). Pruebas: `test_rulebooks_ia610.py`.
