# IA-613 · «Apto» solo donde hay reporte de bajas, y los equipos femeninos por su nombre

**Estado (28-dic-2026): escrito y probado. Sin migración ni interruptor. Son dos peticiones de UX.**

## 1. «Apto» solo donde alguien dice quién falta

El proveedor informa de las bajas en 17 de las 242 competiciones que seguimos. En las otras 225 contesta igual, con la lista vacía. PrediGol lo leía como «no falta nadie»: en la ficha de cada jugador salía «Apto · No figura en el parte de bajas».

Desde ahora, sin reporte no se dice nada: `availability` llega `sin_cobertura`. Lo que cuenta un medio de un jugador sigue saliendo, con su nombre.

De dónde sale: `raw.league_coverage.injuries`, lo que el propio proveedor declara de cada competición y temporada. En las 225 no hay guardada ni una baja; en las 17, 25.296.

## 2. «Arsenal Femenino» también en la crónica

UX-550 cambió en las páginas «Arsenal W» por «Arsenal Femenino» y «Chelsea U21» por «Chelsea Sub-21», con el sí del dueño. La crónica de ese partido seguía diciendo «Manchester United W llega invicto en 10 partidos».

Ahora lo dice igual que la página, en la crónica y en el resumen de Inicio. Cambia al salir, como las palabras de Colombia (IA-588): también en las crónicas ya escritas, y sin tocar lo guardado. Solo en los partidos cuyos dos equipos llevan esa marca, y nunca en una inicial («W. Renard»).

## Dónde está

`fbi/api/services/profiles.py` (`_availability_of`), `fbi/core/side_names.py`, `fbi/api/services/reading.py` (`_as_told`, `_first_summary`). Pruebas: `test_profiles_c09.py` y `test_side_names_ia613.py`.
