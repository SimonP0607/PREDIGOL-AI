# A8 · Membresía

Plan Maestro UX, fase A8 (migración **0099**; el plan la numeró 0098, que tomó A7). La puerta nace **apagada**
(`FBI_MEMBERSHIP_ENFORCE`): hasta que la enciendas, una membresía terminada no limita nada; los estados se calculan y se
muestran tal como son.

## 1. Qué es

Un solo plan completo, **prueba de 15 días** (eran 20 hasta el 31-dic-2026), **150.000 COP o 50 USD al mes** (a elección del cliente) y siete estados calculados por fecha (nunca guardados):

| Estado | Cuándo | Acceso |
| --- | --- | --- |
| En prueba | La prueba corre y le quedan más de 3 días | Completo |
| Activa | Un periodo pagado o una cortesía, más de 7 días por delante | Completo |
| Próxima a vencer | 7 días o menos (3 en la prueba) | Completo, con un aviso discreto |
| En gracia | Terminó hace menos de 3 días | Completo, con un aviso fijo |
| Vencida | Terminó la gracia | Limitado: perfil, Mis picks en lectura, ayuda, textos legales y descarga de sus datos |
| Renovada | Un pago que sigue a otro pago, durante 7 días | Completo |
| Suspendida | Tú la suspendes con un motivo | Limitado, como vencida (la sesión sigue: no es desactivar) |

El primer pago después de la prueba deja la cuenta **Activa** llegue cuando llegue. Vencer nunca borra nada. Tus
cuentas SUPER_ADMIN y la cuenta sintética no tienen membresía. Una cuenta sin ningún periodo (las de antes de A8)
sale en la consola como «sin periodo» y conserva el acceso completo.

## 2. Cuándo empieza la prueba

- **Invitación (A7):** al activar la cuenta. Al invitar eliges los días de prueba (7 a 20); si no, `FBI_TRIAL_DAYS` (15).
- **Cuenta creada con contraseña temporal (respaldo):** al crearla.
- **Cuentas de antes:** desde la consola, «Membresía» → «Empezar prueba» (una sola prueba por cuenta).

## 3. Renovar en menos de un minuto (Consola → Usuarios → Membresía)

1. El cliente paga por el medio acordado (P6).
2. Pulsas **Membresía** en su fila → «Registrar pago y extender»: importe, moneda, medio, una referencia en texto
   («Nequi, 25 oct» o los 4 últimos dígitos) y los meses. **Nunca números de cuenta o tarjeta:** la referencia rechaza
   cualquier serie de 10 dígitos o más.
3. El periodo nuevo empieza al final del vigente, o hoy si ya terminó. Un doble clic registra un solo pago (clave de
   idempotencia).

También desde ahí: **cortesía** (días y motivo), **suspender** y **levantar** (con motivo) y **«no renovará»** (con su
motivo; detiene los correos de vencimiento, nunca los avisos de la app). Todo queda en el registro de auditoría
(`membership.*`) y en la historia de la cuenta. La lista de Usuarios tiene el filtro **Vencimientos** (próximas a
vencer, en gracia y vencidas).

## 4. Qué recibe el cliente

- **App:** desde 7 días antes (3 en la prueba) un aviso discreto arriba («Tu membresía termina el…»), la víspera
  «Mañana termina…», durante la gracia un aviso fijo, y con acceso limitado una página que dice qué puede hacer y cómo
  renovar. En el perfil, el bloque Membresía con el estado, la fecha, los días que quedan, cómo renovar y los periodos.
- **Correo (con A5 encendido):** 7 días antes (3 en la prueba) y el día que termina («tienes 3 días de gracia con
  todo»), una sola vez cada uno por periodo; cómo renovar por WhatsApp (P7, `FBI_SUPPORT_WHATSAPP`) o respondiendo al
  correo (`FBI_EMAIL_REPLY_TO`). El cliente puede apagar los correos de membresía en su perfil; «no renovará» también
  los detiene.
- Sin cuentas atrás, ofertas ni colores de alarma: son avisos del servicio contratado.

## 4 bis. Descuentos y cupones (UX-005)

Dos decisiones tuyas del 5-nov-2026. Nada se cobra desde PrediGol (no hay pasarela): el descuento es un número que el
lector ve y que tu consola propone cuando registras el pago.

- **Cupones.** En **Usuarios → Cupones** creas uno cuando quieras: código (3 a 32 letras, números, `-` o `_`), porcentaje
  (1 a 100), una nota solo para ti, hasta qué día se puede guardar y cuántos lectores pueden guardarlo (los dos son
  opcionales). El lector lo escribe en **Perfil → Membresía → «¿Tienes un cupón?»**. Un cupón descuenta **un solo pago**
  del lector que lo guarda. Lo puedes **apagar** (no se borra nunca ni se edita): deja de poder guardarse y de aplicarse,
  también para quien ya lo guardó sin usarlo. Un código que no existe y uno apagado responden lo mismo, y tras 10 códigos
  inválidos en 15 minutos la cuenta espera.
- **Fidelidad.** Quien ha pagado **dos meses o más** (los meses de los pagos que tú registraste: una prueba o una cortesía
  no cuentan) tiene **20% en cada renovación**, desde ahora. Cambia con `FBI_LOYALTY_PERCENT` (`0` o `off` lo apaga) y
  `FBI_LOYALTY_AFTER_MONTHS`.
- **No se suman.** Si el lector tiene fidelidad y un cupón, se aplica el **mayor**; si empatan, el de fidelidad (el cupón
  se queda guardado para después).
- **Al registrar un pago** (Usuarios → Membresía → «Registrar pago y extender») la consola muestra el descuento de ese
  lector y el importe sugerido; la casilla «Registrar este pago con el descuento» viene marcada. El importe que escribes es
  lo que recibiste: el pago guarda además el porcentaje y, si fue cupón, cuál (y el cupón queda usado). Un pago sin la
  casilla no usa ningún descuento.
- Todo queda en el registro de auditoría (`membership.coupon_created`, `membership.coupon_disabled`,
  `membership.coupon_redeemed`) y en la exportación del lector (sus cupones y el descuento de cada pago).

## 5. Qué recibes tú

Cada mañana (desde las 07:00 de Bogotá), si hay algo que decir, un aviso por tu canal con **cuántas** membresías
terminan hoy, cuántas están en gracia, cuántas pasaron a acceso limitado y cuántas dijeron que no renovarán — solo
números; los nombres, en la consola (`/admin/users?membership=due`).

## 6. Privacidad y seguridad

Solo un SUPER_ADMIN registra pagos y cambios. Nunca se guardan números de tarjeta o de cuenta: importe, moneda, medio
y una referencia en texto. Las tablas (`customer.payments`, `customer.membership_periods`,
`customer.membership_events`) solo admiten filas nuevas; el worker de PrediGol Intelligence no puede leerlas. Los pagos
y periodos quedan enlazados a la cuenta aunque se borre (anonimización de A7), por obligación tributaria. El cliente
los ve en su exportación.

## 7. Cómo se enciende (cuando decidas)

1. Antes: cada cliente vivo tiene su periodo (la columna Membresía no muestra «sin periodo» en cuentas de clientes).
2. P6 (decidido: 150.000 COP o 50 USD al mes, con 15 días de prueba) y P7 (WhatsApp Business):
   `FBI_MEMBERSHIP_PRICE_COP`, `FBI_MEMBERSHIP_PRICE_USD` (`0` esconde esa moneda), `FBI_MEMBERSHIP_CURRENCY` (la que
   propone la consola al registrar un pago) y `FBI_SUPPORT_WHATSAPP`. Sin ninguna línea, rigen 150000 y 50. Cambiar un
   precio cambia lo que se dice desde ese momento; los pagos y periodos ya registrados no cambian.
3. Una línea en `/etc/predigol/app.env` (fichero de seguridad: copia fechada, candado de despliegue, ventana propia):
   `FBI_MEMBERSHIP_ENFORCE=1`, y se recrea la API.

## 8. Vuelta atrás

`FBI_MEMBERSHIP_ENFORCE=0` y recrear la API: acceso completo para todos al momento; periodos y pagos se quedan. La
migración 0099 solo se deshace con las tablas vacías.
