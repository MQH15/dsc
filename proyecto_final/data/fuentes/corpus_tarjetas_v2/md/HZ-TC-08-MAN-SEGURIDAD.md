# Manual de seguridad y fraude

**Banco Horizonte** · Documento `HZ-TC-08-MAN-SEGURIDAD` · Versión 2026.2 · Vigencia desde 2026-12-01 · VIGENTE

> Banco Horizonte - documento ficticio para el proyecto integrador DSC

## Principios

- El banco nunca solicita clave, CVV, token, códigos SMS ni contraseñas por teléfono, correo, redes sociales o mensajería.
- Toda tarjeta incluye notificaciones en tiempo real de cada operación en la App Horizonte.
- El cliente puede apagar y encender la tarjeta, y activar o desactivar compras por internet, compras en el extranjero y disposición de efectivo desde la App Horizonte.

## Pérdida o robo

1. Bloquear de inmediato por banca telefónica 24/7 (01) 000-0000 (desde el extranjero +51 1 000-0000), App Horizonte, banca web o agencia.
2. Registrar el número de bloqueo.
3. Revisar los movimientos y, si hay consumos no reconocidos, presentar el reclamo (`HZ-TC-09-MAN-RECLAMOS`).
4. Solicitar la reposición (ver `HZ-TC-05-MAN-OPERACIONES`).

El cliente no responde por operaciones realizadas después del bloqueo.

## Consumos no reconocidos

| Situación | Acción | Responsabilidad del cliente |
|---|---|---|
| Consumo presencial sin clave o con tarjeta clonada | Bloqueo y reclamo | No responde; procede abono provisional |
| Compra por internet sin autenticación reforzada | Bloqueo y reclamo | No responde; procede abono provisional |
| Operación con clave o con autenticación reforzada (token, biometría) | Bloqueo y reclamo; se investiga | Se presume realizada por el cliente salvo prueba en contrario |
| Consumo hecho por un familiar o adicional | No es fraude: el titular es responsable | Responde el titular |
| Cargo recurrente de una suscripción no cancelada | Contactar al comercio; si no responde, reclamo por cargo indebido | Se evalúa caso a caso |

## Operaciones sospechosas y monitoreo

- El sistema de monitoreo evalúa cada operación (monto, país, comercio, horario y patrón de consumo).
- Si la operación es inusual, se rechaza o se retiene y se envía una alerta a la App Horizonte y un SMS para que el cliente la confirme.
- Si el cliente no responde en 24 horas, la tarjeta queda con bloqueo preventivo hasta validar su identidad por banca telefónica.
- Ante una confirmación de fraude, se bloquea la tarjeta de forma definitiva y se emite la reposición sin costo para el cliente, en todas las tarjetas.

## Modalidades de fraude frecuentes

- **Phishing / smishing:** correos o SMS que imitan al banco y piden datos. El banco nunca envía enlaces para "validar" la tarjeta.
- **Vishing:** llamadas de supuestos funcionarios que piden códigos. Ningún funcionario pide códigos.
- **Clonación (skimming):** copia de la banda en dispositivos alterados. Preferir pagos con chip o sin contacto.
- **Cambiazo:** el delincuente cambia la tarjeta en un cajero o comercio. Verificar siempre que la tarjeta devuelta sea la propia.
- **Compras en sitios falsos:** tiendas en línea fraudulentas. Usar la tarjeta digital con límite de compras por internet.

## Viajes al extranjero

- No es necesario avisar el viaje, pero se recomienda registrarlo en la App Horizonte para reducir rechazos preventivos.
- Las compras en el extranjero deben estar activadas en la App Horizonte.
- Ante pérdida en el extranjero: llamar al +51 1 000-0000. Las tarjetas Platinum, Signature, Infinite y Black pueden solicitar reposición de emergencia con envío al exterior en 7 días hábiles.

## Seguro de protección de tarjeta (opcional)

Costo S/ 6.90 mensual. Cubre operaciones fraudulentas realizadas hasta 72 horas antes del bloqueo, incluidas las efectuadas con clave obtenida bajo coacción (robo con violencia), con tope de S/ 10,000 por evento.
