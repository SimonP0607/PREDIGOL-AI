# IA-638 · El buscador pone primero al equipo del país del lector

Petición de UX del 28-dic-2026. En Colombia, «nacional» traía quinto a Atlético Nacional, detrás de los de Portugal, Uruguay, Paraguay y Bolivia, y «america», segundo al América de Cali. El bot de Telegram ya lo hacía bien (UX-578).

## Qué cambia

`GET /search/v2` acepta un parámetro opcional, `country`: el código del país («CO», «GB-ENG»), su nombre o la zona horaria del lector («America/Bogota»), que es lo que la página sabe de él. Con él, **un equipo de ese país va primero si cumple tres cosas**:

1. juega en la primera división de su país;
2. lo que se escribió es una palabra entera de su nombre;
3. es el primer equipo del club, no el femenino, ni un filial, ni uno de juveniles.

Así, «boca» sigue siendo el de Buenos Aires también en Colombia, y no el Boca Juniors de Cali, que juega en la segunda. «inter» no es «Internacional de Bogotá». Los demás equipos quedan en el orden de siempre.

La respuesta dice de qué país fue (`country: "CO"`). Un país que no conocemos no cambia nada ni da error. Es el contrato C-10, que pasa a **1.2.0**: aditivo.

## Una sola regla

Vive en `fbi/core/own_country.py`, y la leen el buscador y el bot. Los dos ordenan los nombres en la misma escala, así que pesa lo mismo en los dos. El bot, que tiene que elegir uno solo, da además un poco a los otros equipos del país, para deshacer un empate; el buscador, que los enseña todos, no.

## Qué falta para que se vea

Que la web mande la zona horaria del lector: es de UX, y `v1.searchV2(q, country)` ya lo admite. Mientras no la mande, el buscador responde como hoy. De qué país es cada zona lo dice una sola tabla, la del bot (`own_country.HOME`): una zona que no está en ella no cambia nada.

## Lo que cuesta

Sin `country`, nada nuevo se lee: la condición corta antes de empezar. Con él, los partidos en casa de los pocos equipos del país cuyo nombre cumple, de uno en uno y por su índice.

## Cómo se comprobó

- `backend/tests/integration/test_search_own_country_ia638.py`: «nacional» en Colombia, Uruguay y Paraguay; «américa» en Colombia, México y Brasil; «boca» e «inter» en Colombia; sin país, la respuesta de siempre, campo a campo; y qué lee la consulta en cada caso.
- `backend/tests/unit/test_own_country_ia638.py`: cada país por su código y por sus nombres, y ninguno con dos.
- Las pruebas del bot (UX-578), sin tocar.

**Falta mirar en producción,** antes de fusionar y en solo lectura: «nacional», «america», «boca», «junior» y «independiente» con `CO`, y el tiempo de la respuesta.

## Cómo volver atrás

Revertir el PR. No hay dato guardado que deshacer.
