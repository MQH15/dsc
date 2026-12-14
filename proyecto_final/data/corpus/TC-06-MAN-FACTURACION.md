---
doc_id: TC-06-MAN-FACTURACION
titulo: Manual de facturación y pagos
tipo: manual
categoria: tarjetas
product_id: visa_light, visa_clasica, visa_clasica_latam, visa_oro_latam, visa_platinum_latam, visa_signature_latam, visa_infinite_latam, amex_clasica_latam, amex_oro_latam, amex_platinum_latam, amex_black_latam
version: "2026.2"
vigencia: 2026-12-01
---

# Manual de facturación y pagos

> Documento sintético elaborado para fines académicos. Banco Aurora es una entidad ficticia.

## Ciclo de facturación

El ciclo de facturación es el periodo entre dos fechas de corte consecutivas (aprox. 30 días). En la fecha de corte se emite el estado de cuenta con todas las operaciones del periodo. La fecha de pago es la fecha límite para pagar sin generar mora.

| Día de pago elegido | Fecha de corte |
|---|---|
| 5 | 15 del mes anterior |
| 10 | 20 del mes anterior |
| 15 | 25 del mes anterior |
| 20 | último día del mes anterior |
| 25 | 5 del mismo mes |

Días de pago disponibles por tarjeta:

| Tarjeta | Días de pago |
|---|---|
| Visa Light | 5, 15, 25 |
| Visa Clásica | 5, 10, 15, 20, 25 |
| Visa Clásica LATAM Pass | 5, 10, 15, 20, 25 |
| Visa Oro LATAM Pass | 5, 10, 15, 20, 25 |
| Visa Platinum LATAM Pass | 5, 10, 15, 20, 25 |
| Visa Signature LATAM Pass | 5, 10, 15, 20, 25 |
| Visa Infinite LATAM Pass | 5, 10, 15, 20, 25 |
| American Express Clásica LATAM Pass | 5, 10, 15, 20, 25 |
| American Express Oro LATAM Pass | 5, 10, 15, 20, 25 |
| American Express Platinum LATAM Pass | 5, 10, 15, 20, 25 |
| American Express Black LATAM Pass | 5, 10, 15, 20, 25 |

Si la fecha de pago cae en sábado, domingo o feriado, el pago puede hacerse el siguiente día hábil sin intereses moratorios.

## Estado de cuenta

- Se envía mensualmente en formato electrónico sin costo. El estado de cuenta físico tiene costo según el Tarifario (`TC-02-TARIFARIO`).
- Las tarjetas bimoneda muestran dos columnas: deuda en soles y deuda en dólares, cada una con su pago mínimo y su pago total.
- Contenido: línea de crédito, saldo disponible, deuda total, deuda facturada, pago mínimo, pago total del mes, detalle de movimientos, cuotas pendientes, puntos o millas, TEA aplicadas y fecha de pago.

## Tipos de pago

| Tipo de pago | Qué cubre | Efecto |
|---|---|---|
| Pago total del mes | Toda la deuda facturada en el periodo, incluida la cuota del mes de compras en cuotas | No genera intereses sobre las compras revolventes del periodo |
| Pago mínimo | Intereses + comisiones + seguros del periodo + 1/36 del capital revolvente + cuota del mes de compras en cuotas | Evita la mora, pero el saldo restante genera intereses |
| Pago parcial | Monto entre el mínimo y el total | Reduce intereses; el saldo restante sigue generando intereses |
| Pago total de la deuda | Toda la deuda, incluidas las cuotas futuras | Cancela la deuda; útil antes de una cancelación |

El pago mínimo nunca es menor a S/ 30.00 (o a la deuda total, si esta es menor).

> **Aviso:** Pagar solo el pago mínimo genera intereses sobre el saldo restante y prolonga el plazo de la deuda.

## Compras en cuotas

- Se elige el número de cuotas al momento de la compra (POS o internet) o después en la App Aurora hasta 2 días antes de la fecha de corte.
- Rango de cuotas: Visa Light de 2 a 12; todas las demás tarjetas de 2 a 36.
- Las cuotas se calculan con la TEA de compras de la tarjeta, salvo promociones de cuotas sin intereses.
- Opción "cuota diferida": la primera cuota se paga hasta 3 meses después; los intereses corren desde la compra.

## Orden de aplicación de los pagos

1. Intereses moratorios (si los hay).
2. Comisiones, seguros y gastos.
3. Intereses compensatorios.
4. Cuotas del mes.
5. Capital revolvente, empezando por la deuda con la tasa más alta (disposición de efectivo).

Los pagos en exceso al pago mínimo se aplican primero a la deuda con mayor tasa de interés.

## Pagos en dólares

- La deuda en dólares puede pagarse en dólares o en soles. Si se paga en soles, se aplica el tipo de cambio del banco del día.
- Si el cliente no paga la deuda en dólares, esta no se convierte a soles: genera mora en dólares.

## Canales de pago

- App Aurora y banca web: desde cuenta del banco, inmediato y 24/7.
- Débito automático: pago mínimo o pago total del mes, cargado en la fecha de pago desde una cuenta del banco.
- Agencias, agentes y cajeros automáticos de Banco Aurora.
- Transferencias interbancarias: se reflejan en hasta 1 día hábil; se recomienda pagar con anticipación.
- Ver detalle en el Manual de canales de atención (`TC-11-MAN-CANALES`).

## Ejemplo de pago mínimo (Visa Clásica)

Saldo revolvente del periodo anterior S/ 2,000.00, consumos del periodo S/ 900.00 y cuota del mes de una compra en cuotas S/ 250.00. TEA compras 59.9%, TEM 3.99%.

| Componente | Cálculo | Monto |
|---|---|---|
| Intereses | S/ 2,000.00 × TEM 3.99% | S/ 79.78 |
| Seguro de desgravamen | S/ 3,150.00 × 0.085% | S/ 2.68 |
| 1/36 del capital revolvente | (S/ 2,000.00 + S/ 900.00) / 36 | S/ 80.56 |
| Cuota del mes | - | S/ 250.00 |
| **Pago mínimo** |  | **S/ 413.02** |

Ejemplo simplificado: el cálculo real usa saldos diarios.
