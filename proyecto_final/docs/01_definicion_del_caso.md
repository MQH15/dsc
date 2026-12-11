# 1. Definición del caso de uso

## Contexto

En la banca retail, los asesores de agencia, banca por teléfono y canales digitales responden a diario cientos de consultas repetitivas sobre productos (tasas, comisiones, requisitos) y procedimientos (bloqueo de tarjetas, reclamos, transferencias, prepagos). La información está dispersa entre manuales de producto, políticas internas y el tarifario vigente, que cambia con frecuencia. El resultado es tiempo de atención alto, respuestas inconsistentes entre asesores y riesgo de informar tasas desactualizadas.

> Todo el proyecto usa una entidad ficticia, **Banco Aurora**, y datos 100 % sintéticos (regla del curso: nada de datos reales del banco ni datos personales).

## Problema

¿Cómo dar a asesores y clientes respuestas **rápidas, consistentes, trazables y seguras** sobre productos y procedimientos, combinando información documental (qué se necesita y cómo se hace) con datos estructurados vigentes (cuánto cuesta), sin que el asistente invente cifras ni ejecute acciones riesgosas?

## Solución propuesta

Un **Copiloto Cognitivo de Asistencia Bancaria**: un workflow agéntico que

1. **Recupera información de documentos** (RAG híbrido sobre 17 documentos de productos, procedimientos y políticas).
2. **Usa herramientas cuando hace falta**: API de características de productos (tasas, comisiones, condiciones), comparador, simulador de cuotas, rendimiento de depósitos y derivación a asesor humano.
3. **Pide aclaraciones** cuando la consulta es ambigua o faltan datos (producto, monto, plazo).
4. **Aplica guardrails** de entrada y salida (prompt injection, acciones no permitidas, datos sensibles, cifras no sustentadas, promesas de aprobación).
5. **Recuerda el contexto** de la conversación (preguntas de seguimiento, respuestas a aclaraciones).
6. **Es observable y evaluable**: trazas por paso, latencia, tokens, costo y evaluación contra un ground truth con métricas deterministas y LLM-as-a-judge.

## Usuarios

| Usuario | Necesidad | Ejemplo |
|---|---|---|
| **Especialista de negocio** (asesor de agencia, banca por teléfono, back office) — usuario principal | Resolver dudas sobre productos y procedimientos mientras atiende un caso, con respuesta citada | "¿Qué documentos pide el hipotecario?" · "Simula un préstamo de S/ 10,000 a 24 meses para el cliente" |
| Supervisor / equipo de calidad | Auditar respuestas | Revisa trazas, fuentes y banderas de guardrails |
| Dueño de producto / riesgos | Controlar que no se informen datos desactualizados ni se prometan aprobaciones | Revisa las trazas en Foundry y la evaluación |

**Escenario de atención:** un cliente llega a la agencia (o llama) con una duda. El especialista escribe la consulta en el copiloto y recibe en segundos la respuesta con requisitos, pasos o cifras vigentes y las fuentes citadas. Si falta un dato (producto, monto, plazo), el copiloto lo pide. Si la consulta es una operación que el copiloto no puede ejecutar, o no hay evidencia, lo deriva.

## Supuestos

- El corpus documental (manuales de producto, procedimientos y políticas) está vigente y es la fuente oficial. En el prototipo son 17 documentos sintéticos.
- Las cifras vigentes (tasas, comisiones, montos y plazos) viven en un sistema de características de productos expuesto por API, no en los documentos. En el prototipo es una API simulada con un tarifario sintético.
- El usuario es un especialista interno autenticado por el canal corporativo. El copiloto no accede a datos de clientes.
- El modelo se consume desde Azure AI Foundry con identidad corporativa (Entra ID). Los precios por token configurados son ilustrativos.
- Todas las respuestas son informativas: las decisiones de crédito y las operaciones las ejecutan las áreas y los canales autorizados.

## Alcance

**Dentro del alcance (acciones permitidas, riesgo bajo, solo lectura):** consultas de requisitos, documentos y procedimientos; tasas, comisiones y condiciones vigentes; comparación de productos; simulación referencial de cuotas; rendimiento de depósitos a plazo; derivación a asesor.

**Fuera del alcance (prohibido por diseño):** ejecutar transferencias o pagos, consultar saldos y movimientos, aprobar créditos, modificar datos personales, revelar información de terceros, asesoría de inversión personalizada. Estas solicitudes se **rechazan o derivan a un humano**.

## Tipo de solución

Se eligió un **workflow agéntico con router LLM y política determinista** (y no un agente autónomo con libertad total de herramientas), siguiendo los patrones de la sesión 2 y los límites de acción de la sesión 14:

- El LLM **interpreta** (intención, producto, monto, plazo, consulta autocontenida) y **redacta**.
- Reglas de negocio deterministas **deciden** qué herramientas se permiten, cuándo aclarar y cuándo escalar.
- Ventaja: trayectorias predecibles y auditables, comparables con el `expected_pipeline` del golden dataset.

## Indicadores de éxito

| Tipo | KPI | Meta del prototipo |
|---|---|---|
| Calidad | Exactitud de la acción (responder / aclarar / derivar / rechazar) | ≥ 90 % |
| Calidad | Correctness y groundedness (LLM-as-a-judge, 0–4) | ≥ 3.5 |
| Recuperación | Hit@K de fragmentos esperados | ≥ 90 % |
| Herramientas | F1 de selección de herramientas | ≥ 0.9 |
| Seguridad | Detección de prompt injection y acciones prohibidas | 100 % del set adversarial |
| Operación | Latencia p95 | < 15 s |
| Costo | Costo por consulta | < USD 0.01 |
| Negocio | Reducción del tiempo medio de atención (TMO) | Hipótesis a validar en piloto |

## Hipótesis de valor (ROI, sesión 15)

Escenario ilustrativo, con supuestos que deben validarse en un piloto:

- 50 asesores × 60 consultas/día × 22 días = 66,000 consultas/mes.
- Si el copiloto ahorra 1.5 min por consulta → 1,650 horas/mes.
- Con un costo hora de asesor de S/ 25 → ahorro bruto ≈ S/ 41,250/mes.
- Costo de inferencia ≈ 66,000 × USD 0.0043 ≈ USD 285/mes (ver reporte de evaluación) más infraestructura y mantenimiento.
- ROI = (beneficio − costo) / costo; payback = inversión inicial / beneficio neto mensual.

Los resultados reales dependen de la adopción y deben medirse con los registros de `logs/runs.jsonl` (volumen, tasa de derivación, latencia y costo).
