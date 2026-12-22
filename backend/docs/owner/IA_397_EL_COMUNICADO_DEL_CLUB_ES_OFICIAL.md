# IA-397 · El comunicado oficial de un club cuenta como fuente oficial (de su propio equipo)

*Sesión Intelligence, 15-dic-2026. Código: `fbi.ai.club_sources` (`club-sources-v1`), `fbi.ai.evidence` (`Row.foreign`) y la orden `python -m scripts.ia_sources_load clubs`.*

## La decisión

Tu decisión del 15-dic-2026: «Comunicado oficial de un club: cuenta como fuente oficial, siempre va ser oficial.» Corresponde al punto 4.5 del Plan Maestro: comunicado oficial del club con autoridad de fuente oficial, nunca «rumor».

## Qué pasaba

Datos de producción de los últimos 60 días, medidos el 15-dic:

- **Webs de clubes que la escalera no conocía.** La escalera de estados lee el nivel de cada dominio en `ai.sources`. Esa tabla conocía 90 webs de clubes, y el directorio v2 tiene 407 con la dirección comprobada.
- **Qué les pasaba.** De esas webs llegaron 487 hechos y 377 se quedaron en «rumor» («only unknown sources»).
- **El caso de la quinta muestra de la v4.** Un comunicado de atromitosfc.gr sobre una baja del propio Atromitos se contó como «rumor sin confirmar».
- **El fallo contrario.** De los hechos con equipo de las 90 webs conocidas, 33 de 887 hablaban de **otro** equipo y quedaban como confirmados. Ejemplos: la web del Newcastle sobre el Manchester United, la del Tottenham sobre el Arsenal y la del Milan sobre el Parma. El directorio dice lo contrario: «lesiones: confirma (solo del propio club)».

## Qué cambia

1. **Las webs oficiales de los clubes entran como fuente oficial.** Son las del directorio v2 con la dirección comprobada.
   - Entran en `ai.sources` con nivel `club`, marcadas como tuyas (`added_by = owner`) y con el nombre del club.
   - Las 90 que ya estaban reciben el nombre de su club. Las 26 que el directorio no tiene lo toman de una lista escrita en el código (`SEEDED_NAMES`).
   - Un dominio que ya tiene otro nivel no se toca y aparece en el informe.
   - Se excluye un dominio que el directorio da a varios clubes: dimayor.com.co, que tiene las fichas de clubes en la web de la liga.
2. **Un club confirma solo lo suyo.** Lo que la web de un club dice de otro equipo cuenta como lo de un medio: informa, pero no confirma.
   - **Cómo se sabe de qué equipo habla.** Es su propio equipo cuando uno de los nombres del equipo (con sus alias) es el del club y ninguno del rival lo es. Si no, hace falta que el nombre del club comparta más palabras con el equipo que con el rival. En un derbi el empate no cuenta: la web del City sobre el United habla del otro.
   - **Hechos que no cambian.** Si un hecho no es de ningún equipo (una hora de inicio) o viene de una web de club sin nombre, conserva su estado.
3. **Resultado para un hecho sobre su propio equipo:**
   - Si la página tiene fecha, el hecho queda confirmado solo con ella («an official source (club) with a date»).
   - Si la página no tiene fecha, queda como probable, nunca como rumor. Una página sin fecha puede ser un comunicado viejo.

**Comprobación con los nombres y alias reales de producción, sobre los mismos 60 días:**

| | Web del club sobre su propio equipo | Web del club sobre otro equipo |
| --- | --- | --- |
| Las 90 webs conocidas | 854 | 33 |
| Las nuevas | 459 | 15 |

Revisé a mano los 48 casos de «otro equipo» y todos lo son:

- el Legia sobre la sub-21 de Polonia;
- el Servette sobre el Basilea;
- el Portland Timbers sobre Barbados;
- el Brisbane sobre el Sydney.

## Lo que no cambia

- **Los hechos ya guardados conservan su nivel.** El nivel se fija al guardar el hecho. Lo nuevo empieza a contar desde que se aplica la lista.
- **No cambian las probabilidades, los picks ni las cuotas.**
- **Los derechos no cambian.** Se usa el hecho, nunca el texto de la página, y la crónica lo atribuye («según el club»).
- **Las webs no comprobadas no entran.** Son 50 bloqueadas y 28 sin comprobar.

## Cómo se aplica (después del despliegue)

```
python -m scripts.ia_sources_load clubs                          # plan: qué entraría y qué se nombraría (no escribe)
python -m scripts.ia_sources_load clubs --apply --confirm-owner  # escribe la lista (tu decisión del 15-dic)
python -m scripts.ia_sources_load clubs --revert --confirm-owner # deshace exactamente lo escrito
```

Sin `--confirm-owner` la orden no escribe. `--revert` borra las filas que añadió y quita los nombres que puso. Las encuentra por la nota «IA-397: sitio oficial del club…».

## Pruebas

- `tests/unit/test_club_sources_ia397.py`: de qué equipo habla una web, derbis, alias, el directorio empaquetado (407 webs y un dominio compartido) y la escalera con `foreign`.
- `tests/integration/test_club_sources_ia397.py`: el estado en la base de un hecho propio, de uno ajeno y de uno sin fecha, la investigación v2, los alias, y el plan, la escritura y la reversión con la orden.
