---
doc_id: TC-14-CAT-EXCEPCIONES
titulo: Catálogo de casos excepcionales
tipo: manual
categoria: tarjetas
product_id: visa_light, visa_clasica, visa_clasica_latam, visa_oro_latam, visa_platinum_latam, visa_signature_latam, visa_infinite_latam, amex_clasica_latam, amex_oro_latam, amex_platinum_latam, amex_black_latam
version: "2026.2"
vigencia: 2026-12-01
---

# Catálogo de casos excepcionales

> Documento sintético elaborado para fines académicos. Banco Aurora es una entidad ficticia.

Casos especiales, errores operativos y escenarios poco frecuentes, con la acción esperada del especialista.

## Casos de pagos y facturación

**CE-01. Pago realizado a la tarjeta equivocada.** El cliente pagó a otra tarjeta del banco (propia o de un tercero). Acción: registrar requerimiento de traslado de pago con la constancia; si la tarjeta destino es de un tercero, se requiere autorización del tercero. Si se generó mora por el error, se revierten los intereses moratorios (primer evento en 12 meses).

**CE-02. Pago duplicado.** El cliente pagó dos veces la misma deuda. El exceso queda como saldo a favor y se aplica a futuros consumos; el cliente puede pedir su devolución a una cuenta en hasta 5 días hábiles.

**CE-03. Saldo a favor tras un extorno.** Si una devolución de un comercio deja la deuda en negativo, el saldo a favor aumenta el saldo disponible. No genera intereses a favor del cliente.

**CE-04. Pago en soles para deuda en dólares sin indicarlo.** Por defecto, el pago se aplica primero a la deuda en soles; el excedente se convierte al tipo de cambio del día y se aplica a la deuda en dólares.

**CE-05. Fecha de pago en feriado.** El pago realizado el siguiente día hábil se considera puntual.

## Casos de membresía y beneficios

**CE-06. Membresía cobrada a pesar de cumplir la exoneración.** Reclamo fundado; extorno de la membresía en el siguiente estado de cuenta (ver ejemplo en `TC-09-MAN-RECLAMOS`).

**CE-07. Upgrade a mitad de año.** Se cobra la membresía de la nueva tarjeta en forma proporcional a los meses restantes y se devuelve la parte no usada de la anterior.

**CE-08. Millas no acreditadas en la cuenta del programa de viajero frecuente.** Si el número de socio del programa está mal registrado, las millas quedan retenidas hasta por 90 días; corregido el número, se transfieren en el siguiente ciclo. Pasados 90 días sin corrección, se pierden.

**CE-09. Consumo de la promoción de cuotas sin intereses cargado como revolvente.** Reclamo por operaciones en cuotas; se reconvierte a cuotas sin intereses y se devuelven los intereses cobrados.

**CE-10. Bono de bienvenida no recibido tras un upgrade.** El bono solo aplica a nuevas emisiones, no a cambios de tarjeta. Reclamo infundado salvo campaña específica.

## Casos de seguridad

**CE-11. Cliente comparte su clave o código por teléfono a un tercero que se hizo pasar por el banco.** Bloquear de inmediato. La operación se presume realizada por el cliente; se registra el reclamo y se evalúa. Si tiene el seguro de protección de tarjeta, revisar cobertura.

**CE-12. Tarjeta retenida por el cajero automático.** Se considera pérdida: bloqueo definitivo y reposición. La reposición no tiene costo en este caso.

**CE-13. Consumo autorizado por el sistema estando la tarjeta apagada (falla del sistema).** Responsabilidad del banco: abono definitivo y revisión técnica.

**CE-14. Cliente fallecido.** Los familiares presentan el acta de defunción. Se bloquea la tarjeta y se activa el seguro de desgravamen, que cubre el saldo deudor a la fecha de fallecimiento. Los puntos o millas no son heredables.

## Casos de solicitud y línea

**CE-15. Cliente con ingreso justo en el mínimo de dos segmentos.** Se evalúa para la tarjeta de mayor segmento; la decisión final es de Riesgos.

**CE-16. Aumento de línea aplicado sin aceptación del cliente.** Error operativo: se revierte de inmediato a la línea anterior y se registra el incidente.

**CE-17. Sobregiro de la línea.** Ocurre por consumos procesados offline (por ejemplo, peajes o vuelos). El exceso se incluye en el pago mínimo del siguiente estado de cuenta; no genera comisión por sobregiro.

**CE-18. Solicitud de American Express Black sin invitación.** No procede; se informa que la emisión es solo por invitación y se ofrece la tarjeta de mayor segmento para la que el cliente sea elegible (por ejemplo, Visa Infinite LATAM Pass con ingreso >= S/ 25,000).

## Casos poco frecuentes

**CE-19. Consumo en moneda distinta a soles o dólares con Visa Infinite o Amex Black.** No se cobra cargo por consumo en el extranjero; solo se aplica el tipo de cambio de la marca.

**CE-20. Cliente que cumple 75 años.** Puede seguir usando y renovando su tarjeta; no puede solicitar nuevas tarjetas titulares.

**CE-21. Cliente que se muda al extranjero.** Puede mantener la tarjeta si mantiene datos de contacto actualizados y paga por canales digitales; la reposición al exterior solo aplica a segmento Platinum o superior.
