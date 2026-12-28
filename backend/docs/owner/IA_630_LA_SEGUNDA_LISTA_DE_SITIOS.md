# IA-630 · La segunda lista de sitios de noticias

**Estado (28-dic-2026): en código. Ningún nivel cambia hasta que el dueño diga que sí a la lista y se cargue con su orden. Lo único que vale desde el despliegue es el nombre con que se cita a cada sitio y que dos webs de la misma casa cuentan como una.**

Quinto eje del dueño, 8.2: cada noticia dice de quién viene y cuánto vale. Con la primera lista (IA-595), cargada el 27-dic a las 12:05 p. m., las noticias de sitios sin nivel bajaron de 61 a 26 de cada 100. Esta segunda es lo que quedaba: los 65 sitios sin nivel de los que más noticias llegaron desde entonces, leídos uno por uno.

| Qué son | Cuántos | Ejemplos |
|---|---:|---|
| Prensa, radio o televisión con editor conocido | 24 | detikcom, LincsOnline, Al Bawaba News, France 24, Slough Express, El Meridiano |
| Juntan noticias de otros | 13 | Play Non-League, Dartford Online, Fichajes.net, Pitchero |
| Marcadores y datos | 4 | GOTIFO, SportScore, MatchPal, LigaToday |
| Pronósticos | 3 | Thể Thao 247, Tipster Battle, XEMKETQUA |
| Aficionados | 2 | The Gloverscast, Bulls News |
| **Webs oficiales** | 12 | Isthmian, Southern y Northern Premier League, I.League de Indonesia; Southend, Horsham, Monterrey y cinco clubes más |
| **Fuera de la búsqueda** | 6 | Venden pronósticos o cobran de casas de apuestas: goal.mu, tipmantips.com, accuratestakes.com, esurebet.com, predictable.com.ng, bettingtips4you.com |

Uno queda sin nivel, con su nombre: The Worcester Citizen. Nadie de fuera lo describe como medio.

## Lo que se vio al leerlos

- **Cinco webs locales inglesas son una sola casa** (GOB Media: Dartford Online, Chester Online, Enfield Today, Dulwich Today y St Albans Daily). Escriben con la web del propio club y con ayuda de una inteligencia artificial: no confirman nada y cuentan como una voz.
- **Thể Thao 247** tiene redacción, pero de cada partido publica un pronóstico. Por eso no cuenta como prensa. De ahí salía «tiene la plantilla completa».
- **Una liga también tiene su web oficial.** Las de sexta a octava de Inglaterra cuentan las bajas y los goleadores de sus propios partidos. La lista de webs oficiales admite ya ligas, además de clubes.

## Encender, con el sí del dueño

```
python -m scripts.ia_sources_load outlets --apply --confirm-owner
python -m scripts.ia_sources_load clubs --supplement --apply --confirm-owner
python -m scripts.ia_sources_load load
python -m scripts.ia_sources_load sign-exclusion --reason "…" --confirm-owner
```

Vuelta atrás: `outlets --revert --confirm-owner` y `clubs --supplement --revert --confirm-owner` quitan las dos listas enteras, también la primera; hay que volver a cargarla con el código anterior.

## Dónde está

- `config/sources/niveles_2026-12-28.json`, `clubes_oficiales_2026-12-28.json` y `exclusion_dominios_2026-12-28_v5.csv`: cada sitio con las páginas que lo prueban.
- `src/fbi/ai/source_registry.py`: las tres listas, con su huella.
- `src/fbi/ai/club_sources.py`: una lista oficial puede llevar `tier: competition`.
