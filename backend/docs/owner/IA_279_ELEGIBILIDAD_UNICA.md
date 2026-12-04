# IA-279 · Una regla de elegibilidad para todos los módulos

*Segunda auditoría, C-20 (segunda parte). 4-dic-2026. Nace apagado (`FBI_SHARED_ELIGIBILITY`).*

## Qué pasaba

Picks, Inicio, los parlays del día y el armador elegían cada uno con su propia regla entre los mismos candidatos. Un partido podía enseñar «gana el local» como pick y la doble oportunidad del rival como pata de un parlay. La batería de IA-273 (`/admin/intelligence/coherence?day=`) lo mide.

## Qué cambia

`fbi.picks.eligibility` (`eligibility-v1`) se aplica a los candidatos **antes** de que cada módulo elija:

- entre las selecciones de un partido, dos que no pueden ganar a la vez (la regla única de liquidación, `fbi.picks.coherence`) nunca son ambas elegibles;
- se queda la que PrediGol valora más (el valor esperado al mejor precio de ahora y, después, su probabilidad), y la otra queda fuera para todos los módulos por igual;
- las que pueden ganar juntas (por ejemplo, gana el local y más de 1,5 goles) no se tocan;
- un mercado que la liquidación no conoce no se juzga.

Se aplica en el tablero de Picks (que también alimenta Inicio y la pestaña del partido), en el parlay del día y el multidía, en el armador y en los parlays guardados.

## Interruptor

`FBI_SHARED_ELIGIBILITY` admite tres valores:

- `off` (de nacimiento): nada cambia.
- `shadow`: la regla se calcula y el registro cuenta lo que dejaría fuera (`eligibility.shadow`); nada cambia para nadie.
- `on`: todos los módulos leen los candidatos filtrados.

El plan exige 7 días seguidos con 0 contradicciones en el nivel del lector (batería de IA-273) antes de pasar a `on`.

## Vuelta atrás

`FBI_SHARED_ELIGIBILITY=off` o revertir el commit.
