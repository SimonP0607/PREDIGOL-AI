# IA-482 · El lector no ve un rango junto a la probabilidad de cada cuota ni junto a la de un pick

*Intelligence, 19-dic-2026. Punto 2 de la cola aprobada por el dueño el 18-dic. Sigue a IA-476.*

## Qué pasaba

- El 17-dic UX avisó de que el 1X2 llegaba al lector con un rango de menos de un punto («56,2–56,5 %»). IA-476 lo quitó del pronóstico del partido.
- El mismo rango seguía saliendo en otros dos sitios que ve el lector: la probabilidad junto a cada cuota (contrato C-14) y la cifra y el valor esperado de un pick publicado (contrato C-02).

## Por qué se quita

Ese rango es el del modelo, pasado por el calibrador con el precio quieto. No mide la incertidumbre de la cifra que se muestra: es más estrecho. Enseñarlo daría una seguridad que no está medida.

## Qué cambia

- En la respuesta del lector, la cifra llega igual y su rango llega como «sin dato». La web ya lo rotula «sin rango medido».
- La vista del dueño en la consola conserva el rango.
- No cambia ninguna probabilidad, cuota, pick ni contrato: el campo ya admitía venir vacío.

## Despliegue

Sin migración ni interruptor. Actúa al desplegarse. La respuesta de cuotas se guarda unos segundos en caché, así que el cambio se ve tras el reinicio de la API.
