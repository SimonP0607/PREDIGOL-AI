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

## Resultado de la medición (16-dic, 05:04 UTC)

Una sola evaluación, hecha después de subir el protocolo (05:03 UTC). Se evaluaron los partidos del 17-nov al 16-dic: 1.868 con córners y 1.871 con amarillas, en 30 días. **Pasan 8 de las 14 líneas:** 2 con el calibrador y 6 con la cifra del modelo tal cual.

| Mercado y línea | Veredicto | Rama D: calibrada menos sin calibrar (IC 95 %) | ECE calibrada (sin calibrar) | Rama E: sin calibrar menos frecuencia previa (IC 95 %) |
|---|---|---|---|---|
| Córners totales 8,5 | NO PASA | −0,0041 (−0,0082; +0,0002) | 0,025 (0,049) | −0,0034 (−0,0109; +0,0047) |
| Córners totales 9,5 | **PASA (calibrada)** | −0,0030 (−0,0060; −0,0001) | 0,012 (0,038) | — |
| Córners totales 10,5 | NO PASA | −0,0029 (−0,0068; +0,0014) | 0,008 (0,039) | −0,0047 (−0,0125; +0,0032) |
| Córners totales 11,5 | NO PASA | −0,0013 (−0,0056; +0,0021) | 0,011 (0,025) | −0,0083 (−0,0147; +0,0004) |
| Córners totales 12,5 | **PASA (sin ajuste)** | −0,0004 (−0,0041; +0,0029) | 0,016 (0,024) | −0,0090 (−0,0172; −0,0002) |
| Córners «quién tiene más» | **PASA (sin ajuste)** | −0,0003 (−0,0024; +0,0019) | 0,020 (0,020) | −0,0485 (−0,0591; −0,0386) |
| Amarillas totales 2,5 | **PASA (sin ajuste)** | −0,0007 (−0,0041; +0,0026) | 0,016 (0,027) | −0,0274 (−0,0398; −0,0171) |
| Amarillas totales 3,5 | NO PASA | −0,0012 (−0,0037; +0,0017) | 0,026 (0,032) | −0,0325 (−0,0483; −0,0199), pero ECE 0,032 |
| Amarillas totales 4,5 | NO PASA | −0,0029 (−0,0059; +0,0008) | 0,014 (0,041) | −0,0323 (−0,0443; −0,0212), pero ECE 0,041 |
| Amarillas del local 1,5 | **PASA (sin ajuste)** | +0,0008 (−0,0012; +0,0030) | 0,023 (0,014) | −0,0227 (−0,0325; −0,0130) |
| Amarillas del local 2,5 | **PASA (sin ajuste)** | −0,0008 (−0,0034; +0,0018) | 0,016 (0,025) | −0,0202 (−0,0292; −0,0108) |
| Amarillas del visitante 1,5 | **PASA (sin ajuste)** | +0,0008 (−0,0018; +0,0034) | 0,028 (0,027) | −0,0274 (−0,0368; −0,0197) |
| Amarillas del visitante 2,5 | **PASA (calibrada)** | −0,0043 (−0,0070; −0,0015) | 0,024 (0,050) | — |
| Amarillas «quién tiene más» | NO PASA | −0,0015 (−0,0060; +0,0037) | 0,026 (0,033) | −0,0121 (−0,0223; −0,0013), pero ECE 0,033 |

Cómo leerla:

- **Rama D** pasa solo si el calibrador baja el log loss con un intervalo que no toca el 0. En córners 8,5 y 10,5 el calibrador deja el ECE por debajo de 0,03, pero su mejora no es segura (el intervalo llega a +0,0002 y +0,0014). Por eso no pasan.
- **Rama E** solo se mira donde D no pasa. Pasa si la cifra del modelo ya está calibrada (ECE ≤ 0,03) y dice más que la frecuencia de los 28 días previos.
- **Lo que no pasa sigue fuera de la vista del lector:** córners totales 8,5, 10,5 y 11,5; amarillas totales 3,5 y 4,5; y amarillas «quién tiene más». En las amarillas el modelo sabe más que la frecuencia, pero su ECE pasa de 0,03 por poco (0,032 a 0,041), y el calibrador no lo arregla con seguridad. Un intento nuevo para estas líneas sería un protocolo v2, registrado antes de mirar y medido en partidos nuevos.
- **Las dobles oportunidades** (córners y amarillas) no se midieron aparte: se derivan del «quién tiene más». La de córners sale de uno que pasó; la de amarillas, de uno que no.
- **Grupos de prioridad 1 a 3:** unos 305 partidos por línea, apenas por encima de los 300 que se piden para interpretar un tramo. El informe da su diferencia por línea; ninguna cambia el veredicto, que es de todas las ligas como dice el protocolo.

Resultado completo en el servidor: `/root/b14.json`.

## Orden de medición

`python -m scripts.ia_outcome_cal --counts`: solo lectura; da el veredicto de AD-B14 por mercado y línea.

## Firma del protocolo

```
docker exec -w /app predigol-worker python -m scripts.ia_protocols sign --key AD-B14 --fingerprint be60d616ab0d744ed9a31ad81c7ceb20772b15dbcf67643f7b6d1386253bba63 --reason "..." --confirm-owner
```

## Despliegue

Sin migración ni interruptor. El protocolo queda registrado con este PR, antes de la primera medición. La orden solo lee.
