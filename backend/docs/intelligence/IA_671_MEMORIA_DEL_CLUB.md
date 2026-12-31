# IA-671 · Qué se mantiene en un club: el estudio y su respuesta

Protocolo `SA-IA671-CLUB` (`proto-sa-ia671-club-v1`), registrado el 31-dic-2026 antes de abrir los datos. Código: `scripts/ia_club_lines.py`, con las mismas funciones que arman la hoja de un club (`fbi/stats/club_lines.py`, `fbi/stats/club_history.py`): lo que se demostró es lo que se dice. La respuesta vive en `club_lines.PROVEN`.

## La pregunta

De lo que la hoja de un club dice que se aparta de su liga, ¿cuánto queda en sus diez partidos siguientes? Solo una clase de línea a la que le quede la mitad o más (con el extremo bajo de su intervalo del 99 % en 0,30 o más) puede llamarse **tendencia**.

## Los datos

167.353 partidos terminados del 1-jul-2023 al 30-dic-2026 y los onces desde julio de 2024, sacados de producción en solo lectura. Solo ligas de ocho clubes o más.

- **Exploración** (cortes anteriores al 1-jul-2025): eligió una sola cosa, el peso de la temporada anterior: la mitad cada seis meses (correlación media 0,2373; sin ella 0,2315; tres meses 0,2348; doce 0,2367).
- **Confirmación** (cortes desde el 1-jul-2025), mirada una vez: 173.254 líneas de 11.316 hojas.

## La respuesta

| Línea | Marcadas | R: cuánto queda | Intervalo del 99 % | |
|---|---:|---:|---|---|
| Ocasiones que crea | 552 | **0,67** | 0,58 a 0,75 | Tendencia |
| Ocasiones que concede | 455 | **0,62** | 0,53 a 0,71 | Tendencia |
| Cuando marca primero | 804 | 0,56 | 0,47 a 0,65 | Pasa los números y no se usa |
| Cuando recibe primero | 737 | 0,54 | 0,45 a 0,62 | Pasa los números y no se usa |
| Tarjetas sobre su liga | 219 | 0,25 | 0,12 a 0,37 | No |
| Más de 3,5 goles | 418 | 0,21 | 0,11 a 0,31 | No |
| Más de 2,5 goles | 465 | 0,20 | 0,11 a 0,30 | No |
| Córners sobre su liga | 210 | 0,18 | 0,04 a 0,34 | No |
| Más de 1,5 goles | 321 | 0,14 | 0,04 a 0,24 | No |
| Gol antes del descanso | 350 | 0,08 | −0,02 a 0,18 | No |
| Marcan los dos | 351 | 0,05 | −0,04 a 0,14 | No |
| Sin un titular habitual | 1.011 | −0,02 | −0,08 a 0,04 | No |

Sin muestra para juzgarse (menos de 200 líneas marcadas): el tercio alto (122), el bajo (150), en casa y fuera (178), con tres días de descanso o menos (40) y el cambio de los últimos cinco partidos (75 y 67). Las seis dieron cerca de cero.

**Los controles salieron como debían**: los puntos por partido se mantienen (0,64) y que los goles sean pares no (−0,00).

**Por qué no se usan las de quién marca primero**: en 93 a 96 de cada 100 casos, lo que se apartaba tenía el signo contrario al nivel del club. Un club bueno suma mucho siempre, y por eso «suma poco más cuando marca primero». Lo que se mantiene ahí es lo bueno que es el club, y no una costumbre suya.

## Para repetirlo

`python -m scripts.ia_club_lines simulate` (datos inventados: lo que se pone a propósito vuelve y lo que es azar da cero) · `export --out DIR` en el servidor, solo lectura · `explore` · `confirm`. La versión del repositorio se corrió el 31-dic-2026 sobre los mismos datos y da las mismas 173.254 líneas y las mismas cifras. Otra confirmación necesita partidos que esta no vio y una versión nueva del protocolo que diga cuáles.
