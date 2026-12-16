# IA-410 · Córners y amarillas sin calibrador

*Intelligence, 16-dic-2026. Orden del dueño del 16-dic: «Los otros 31 mercados (córners, tarjetas, mitades, descanso/final…) no tienen calibración. TAMBIEN REALIZAR ESTA CALIBRACIÓN CON TODAS LAS FORMULAS … AL MENOS CON LOS PARTIDOS DE PRIMER NIVEL DE LAS LIGAS DE CLASE A … Y CONTINUAR CON LAS DEMAS HACIA ABAJO».*

## Por qué

`family-v1` escribe 31 mercados: 18 de goles por mitad, 5 de córners, 3 de tarjetas y 5 de amarillas. Antes de este PR:

- **Goles por mitad (18).** AD-B11 (IA-407) los midió con el calibrador ajustado con todos los resultados. Pasaron dos; los demás siguen con AD-B12, que los juzga en partidos nuevos.
- **Córners y tarjetas (8).** AD-B07 validó el calibrador de conteos en córners por equipo, tarjetas totales y tarjetas por equipo (esperan tu firma), pero no en córners totales.
- **Sin ningún calibrador:** los córners totales, los córners «quién tiene más» y las cinco de amarillas.

Este PR mide esos siete mercados. Las dos dobles oportunidades (córners y amarillas) se derivan del «quién tiene más» de su conteo y no se miden aparte.

## Qué mide AD-B14 (`proto-ad-b14-v1`)

- **La cifra que se juzga.** La de `family-v1` vigente 12 horas antes del saque, por mercado y línea, como la rama B de AD-B11.
- **Cómo se liquida.** Con el conteo que liquida la apuesta, leído por la puerta de las familias. Los córners usan la regla `corners_ft@v1` y las amarillas `yellow_ft@v1`, con las estadísticas del equipo. Un partido sin el conteo completo no cuenta, y nunca se lee como cero. Solo entran resultados conocidos (6 horas después del saque).
- **Rama D, el calibrador.** El método de AD-B11 sin cambiar nada (`outcome-cal-v1`). Pasa si baja el log loss del modelo sin calibrar (el límite superior del intervalo, remuestreando días, es menor que 0) y cada resultado queda con un ECE de 0,03 o menos.
- **Rama E, la cifra sin ajuste.** Solo donde la rama D no pasa: la pregunta de AD-B12. Pasa si cada resultado de la cifra del modelo tiene un ECE de 0,03 o menos y su log loss es menor que el de la frecuencia de los 28 días previos.
- **Orden fijo.** Primero D y, solo si no pasa, E. Cada mercado y línea tiene como mucho un PASA.
- **Muestra mínima:** 1.500 partidos en 5 días por mercado y línea. Se evalúan partidos del 17-nov al día de la medición.
- **Qué permite un PASA.** No enciende nada. Con un PASA de D puedes firmar que ese mercado y línea use `outcome-cal-v1`. Con uno de E, que la cifra del modelo cuente como calibrada sin ajuste. Para que el lector lo vea hacen falta además el contrato de Intelligence, el diseño de UX y un interruptor apagado.

**Lo que ya se sabía antes de mirar.** La validación de octubre de `family-v1` (FAMILIAS_F10) dio córners totales sin ventaja sobre no saber nada. También vio que las amarillas bajaban mes a mes y que el modelo se pasaba en «más de». AD-B07 midió hasta el 10-nov-2026. Nadie ha mirado estos mercados en los partidos que se evalúan aquí.

## Resultado de la medición

Pendiente: se mide una sola vez, después de subir el protocolo.

## Orden de medición

`python -m scripts.ia_outcome_cal --counts`: solo lectura; da el veredicto de AD-B14 por mercado y línea.

## Firma del protocolo

```
docker exec -w /app predigol-worker python -m scripts.ia_protocols sign --key AD-B14 --fingerprint be60d616ab0d744ed9a31ad81c7ceb20772b15dbcf67643f7b6d1386253bba63 --reason "..." --confirm-owner
```

## Despliegue

Sin migración ni interruptor. El protocolo queda registrado con este PR, antes de la primera medición. La orden solo lee.
