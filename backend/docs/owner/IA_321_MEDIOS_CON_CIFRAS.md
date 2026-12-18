# IA-321 · Un medio con cifras en su nombre no es una cifra (7-dic-2026)

**Qué pasaba.** Antes de comprobar las cifras de una frase contra los datos que cita, se le quitan los nombres que llevan esos datos: equipos, jugadores, competiciones y medios. El medio 365scores se guarda como `www.365scores.com`. La crónica lo nombra «365scores», así que ese nombre no se quitaba, y su «365» se leía como una cifra que ningún dato tiene.

**Medido (solo lectura).** Desde el 4-dic, 6 frases de crónicas de lectores se quitaron o se rechazaron por ese «365», en 3 crónicas. Lo encontré al revisar en el LAB las 29 frases rechazadas por «cifras que no están en lo que cita». Fue el único falso positivo claro de esas 29.

**Qué cambia.** Si la dirección de un medio lleva cifras, el medio también se reconoce sin «www.» («365scores.com») y sin el final de la dirección («365scores»).

**Lo que no cambia.**

- Las direcciones sin cifras no cambian. «goal» o «marca» también son palabras, y quitarlas de una frase podría esconder otra cosa.
- Una cifra que la frase dice junto al medio se sigue comprobando contra la noticia que cita.
