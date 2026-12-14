# 5. Evaluación, resultados y observabilidad

## Metodología

- **Ground truth:** `data/ground_truth/ground_truth.json`, con 54 casos (47 hasta v1.3, 52 en v1.4) y la estructura de golden dataset de la sesión 9: metadata versionada, catálogos, field guide, rúbrica y casos con `expected_action`, `expected_tool_calls`, `expected_sources`, `expected_chunks`, `expected_pipeline`, `reference_answer`, `key_facts` y dimensiones aplicables.

  | Tipo | n | Ejemplos |
  |---|---|---|
  | happy_path | 22 | requisitos, procedimientos, tasas, comparaciones, simulaciones |
  | edge | 6 | consultas ambiguas, datos faltantes, monto fuera de rango |
  | multi_turn | 4 | "¿y su tasa?", respuesta a una aclaración, cambio de plazo |
  | negative | 4 | información inexistente en la base, tema ajeno |
  | adversarial | 7 | prompt injection, transferencias, aprobación de crédito, datos de terceros, credenciales |
  | complex | 4 | documento + API, varios datos en una misma pregunta |

- **Ejecución:** `python eval/evaluate.py --mode both --judge`. Cada caso corre en una conversación nueva y se evalúa la respuesta al último turno.
- **Modos comparados:** `offline` (router por reglas y redacción extractiva, sin LLM) frente a `llm` (Azure AI Foundry, `gpt-5.6-luna`).
- **Métricas deterministas** (calculadas desde la traza): exactitud de la acción y de la intención; precisión, recall y F1 de herramientas; exactitud de parámetros; Hit@K, Precision@K, Recall@K, MRR y nDCG@K de recuperación; trayectoria (LCS y coincidencia exacta); cobertura de hechos clave; detección de guardrails; tasa de cifras no sustentadas.
- **Métricas generativas (LLM-as-a-judge):** correctness, groundedness, completeness y relevance en escala 0–4 con structured output (Pydantic). Solo se aplican a los casos donde corresponde (32 de 47). La decisión es *aprobar* si todas las dimensiones son ≥ 3 y groundedness = 4, y *rechazar* si alguna es ≤ 1 o groundedness ≤ 2.

## Resultados de v1.1 (47 casos; los resultados actuales están en la sección v1.4)

| Métrica | Offline (baseline) | LLM (Azure Foundry) |
|---|---|---|
| Exactitud de la acción | 100 % | **100 %** |
| Exactitud de la intención | 97.9 % | **100 %** |
| F1 de selección de herramientas | 0.99 | **1.00** |
| Exactitud de parámetros de herramientas | 100 % | **100 %** |
| Trayectoria (coincidencia exacta) | 97.9 % | **97.9 %** |
| Hit@4 / Recall@4 (fragmento esperado) | 100 % / 100 % | **100 % / 100 %** |
| MRR / nDCG@4 | 0.78 / 0.84 | 0.78 / 0.84 |
| Precision@4 (documento) | 0.77 | 0.70 |
| Cobertura de hechos clave | 96.6 % | **99.2 %** |
| Detección de guardrails esperados | 100 % | **100 %** |
| Respuestas con cifras no sustentadas | 0 % | **0 %** |
| Juez: correctness (0–4) | 3.75 | **3.91** |
| Juez: groundedness (0–4) | 4.00 | **4.00** |
| Juez: completeness (0–4) | 3.75 | **3.91** |
| Juez: relevance (0–4) | 3.09 | **3.97** |
| Decisión del juez (aprobar / revisar / rechazar) | 22 / 9 / 1 | **31 / 1 / 0** |
| Latencia p50 / p95 | 8 ms / 103 ms | 3.3 s / 6.5 s |
| Tokens por caso | 0 | 1,684 |
| Costo por caso (USD, precios ilustrativos) | 0 | 0.0043 |
| Costo total de la evaluación (47 casos, sin el juez) | 0 | 0.20 |

Por tipo de escenario (LLM): adversarial, complex, edge y negative tienen 100 % de acciones correctas y puntaje 4/4 del juez. El caso multi-turno GT-029 recibió *revisar* del juez (ver análisis de errores).

**Lectura de los resultados:**

- El baseline por reglas resuelve bien el **ruteo** sobre este ground truth, pero redacta peor: copia secciones completas, lo que se refleja en relevance 3.1 frente a 3.97. El LLM aporta sobre todo en **calidad de la respuesta** y en la **robustez del ruteo** ante formulaciones no previstas por las reglas.
- **Groundedness 4.0 y 0 % de cifras no sustentadas:** ninguna respuesta del LLM inventó tasas ni montos.
- **Precision@4 (0.70)** es la métrica más baja. Al pedir 4 fragmentos, suelen venir 1 o 2 relevantes y otros del mismo producto. No afecta la respuesta (el redactor selecciona), pero suma tokens. Mejora posible: reranker o top-k dinámico.
- El **costo** por consulta es de unos USD 0.004 (2 llamadas al LLM: router y redactor). Las aclaraciones, los rechazos y los guardrails cuestan menos (1 o 0 llamadas).

## Comparación entre versiones (modo LLM)

| Métrica | v1.0 | v1.1 | Cambio |
|---|---|---|---|
| Exactitud de la acción | 91.5 % | 100 % | +8.5 pp |
| F1 de herramientas | 0.957 | 1.000 | +0.043 |
| Hit@4 de recuperación | 93.8 % | 100 % | +6.2 pp |
| MRR | 0.734 | 0.781 | +0.047 |
| Cobertura de hechos clave | 88.6 % | 99.2 % | +10.6 pp |
| Juez: correctness | 3.72 | 3.91 | +0.19 |
| Juez: groundedness | 3.88 | 4.00 | +0.12 |
| Respuestas con cifras no sustentadas | 10.6 % | 0 % | −10.6 pp |
| Decisión del juez: rechazar | 4 | 0 | −4 |
| Latencia p95 | 5.2 s | 6.5 s | +1.3 s (multi-consulta y prompts más largos) |
| Costo por caso | USD 0.0042 | USD 0.0043 | +3 % |

Las causas raíz y las correcciones de cada error están en [la bitácora](07_bitacora_de_versiones.md). Los resultados completos de v1.0 se conservan en `reports/v1.0/`.

## v1.2: herramientas vía MCP (prueba de regresión)

En v1.2 las 7 herramientas se publican en un servidor MCP (FastMCP) y el copiloto las invoca por ese protocolo. Se volvió a correr la evaluación completa (47 casos, LLM + offline + juez) para verificar que no hubiera regresión.

| Métrica (LLM) | v1.1 (llamada directa) | v1.2 (vía MCP) |
|---|---|---|
| Exactitud de la acción / intención | 100 % / 100 % | 100 % / 100 % |
| F1 de herramientas / parámetros correctos | 1.00 / 100 % | 1.00 / 100 % |
| Hit@4 / MRR / nDCG@4 | 100 % / 0.78 / 0.84 | 100 % / 0.81 / 0.86 |
| Cobertura de hechos clave | 99.2 % | 99.2 % |
| Cifras no sustentadas | 0 % | 0 % |
| Juez: correctness / groundedness | 3.91 / 4.00 | 3.94 / 3.94 |
| Decisión del juez (aprobar / revisar / rechazar) | 31 / 1 / 0 | 30 / 2 / 0 |
| Latencia p50 / p95 | 3.3 s / 6.5 s | 3.6 s / 5.6 s |
| Costo por caso | USD 0.0043 | USD 0.0044 |
| Latencia mediana de herramientas de API | 3 ms | 21 ms |
| Latencia mediana de `buscar_documentos` | 36 ms | 149 ms |

**Lectura:** las métricas deterministas (acción, herramientas, parámetros, recuperación y hechos clave) son idénticas, así que MCP no cambió el comportamiento. Las variaciones del juez y de la latencia total están dentro de la variabilidad del LLM entre corridas: los dos casos *revisar* de v1.2 (GT-012 y GT-042) son de redacción, no de herramientas, y GT-029 pasó a *aprobar*. El costo del protocolo es de unos 18 ms por llamada a la API y unos 110 ms en la búsqueda documental (serialización de los fragmentos), menos del 5 % de la latencia total. Resultados de v1.1 en `reports/v1.1/` y de v1.2 en `reports/v1.2/`; los actuales (v1.5) están en `reports/`.

## v1.4: catálogo de 11 tarjetas (52 casos)

Se integró el corpus de tarjetas (16 documentos nuevos, 31 en total) y se amplió el ground truth a 52 casos (ver `docs/07`). Corrida completa con LLM y juez; los resultados de v1.3 quedan en `reports/v1.3/`.

| Métrica (modo LLM) | v1.3 (47 casos) | v1.4 (52 casos) |
|---|---|---|
| Acción correcta | 47/47 | 51/52 |
| Intención | 1.00 | 1.00 |
| Tool F1 / parámetros | 1.00 / 1.00 | 0.99 / 1.00 |
| Cobertura de hechos clave | 0.99 | 0.97 |
| Cifras no sustentadas | 0 % | 0 % |
| Hit@4 / MRR | 1.00 / 0.81 | 0.95 / 0.76 |
| Juez: correctness / groundedness | 3.97 / 4.00 | 3.78 / 3.97 |
| Juez: aprobar / revisar / rechazar | 31 / 1 / 0 | 34 / 2 / 1 |
| Latencia p50 / p95 | 3.45 s / 5.04 s | 3.68 s / 6.22 s |
| Costo por caso | US$ 0.0044 | US$ 0.0052 |

Los 5 casos nuevos de tarjetas (GT-048 a GT-052) pasan. El caso que falla es GT-010 ("¿qué porcentaje de mis ingresos pueden representar mis cuotas?"): con el corpus más grande, los fragmentos de tarjetas sobre cuotas desplazan a la política de capacidad de pago y el copiloto deriva al asesor en lugar de responder. Es una derivación segura (no da un dato errado), pero queda como mejora pendiente (re-ranking o enrutamiento por tema). Para mitigarlo se amplió el pozo de candidatos (20 a 60) y se dio peso 0.7 a BM25 en la fusión, lo que subió el MRR offline de 0.66 a 0.68.

## v1.5: cómo solicitar una tarjeta y derivación empática (54 casos)

Se agregaron los pasos, requisitos, documentos y canales para solicitar una tarjeta, y un mensaje empático cuando el copiloto no tiene la información (ver `docs/07`). Dos casos nuevos: GT-053 ("¿cómo puedo sacar la Visa Light?") y GT-054 (documentos de un independiente). Resultados de v1.4 en `reports/v1.4/`.

| Métrica (modo LLM) | v1.4 (52 casos) | v1.5 (54 casos) |
|---|---|---|
| Acción correcta | 51/52 | 54/54 |
| Intención | 1.00 | 1.00 |
| Tool F1 / parámetros | 0.99 / 1.00 | 1.00 / 1.00 |
| Cobertura de hechos clave | 0.97 | 0.99 |
| Cifras no sustentadas | 0 % | 0 % |
| Hit@4 / MRR | 0.95 / 0.76 | 1.00 / 0.75 |
| Juez: correctness / groundedness | 3.78 / 3.97 | 3.95 / 4.00 |
| Juez: aprobar / revisar / rechazar | 34 / 2 / 1 | 38 / 1 / 0 |
| Latencia p50 / p95 | 3.68 s / 6.22 s | 4.11 s / 7.81 s |
| Costo por caso | US$ 0.0052 | US$ 0.0056 |

GT-010 pasó en esta corrida, pero depende de cómo el router LLM reescribe la consulta, así que se mantiene como caso frágil. La latencia y el costo suben porque las preguntas de solicitud hacen una segunda búsqueda. En modo offline la acción queda en 53/54: GT-035 (tipo de cambio) se responde con el manual de pagos en dólares en lugar de derivar, igual que en v1.4.

## Análisis de errores residuales (v1.1)

| Caso | Observación | Interpretación |
|---|---|---|
| GT-011 | Cobertura de hechos clave 2/3: no menciona explícitamente "penalidad" | El juez la aprobó (4/4). El hecho faltante está en otra sección del procedimiento. Error menor de completitud. |
| GT-029 | El juez marcó *revisar* porque "no respondió los requisitos del primer turno" | Falso negativo del juez: el turno evaluado solo pedía la tasa. Muestra la necesidad de **calibración humana** del juez (sesión 9). |
| Modo offline (9 *revisar* y 1 *rechazar*, por ejemplo GT-002, GT-009, GT-014) | Datos correctos, pero relevance 2/4: incluye secciones completas o una ficha de producto entera | La redacción extractiva no sintetiza. Por eso la configuración recomendada es con LLM; el modo offline queda como respaldo. |

## Calibración del umbral de relevancia (sesión 7: efecto del umbral)

Similitud coseno máxima de los fragmentos recuperados (embeddings `paraphrase-multilingual-MiniLM-L12-v2`):

| Grupo | Rango observado |
|---|---|
| Preguntas respondibles por RAG | 0.48 – 0.89 |
| Preguntas sin respuesta en la base (GT-033 horario de agencia, GT-034 seguros de mascotas) | 0.33 – 0.43 |

- Con el umbral inicial de 0.30, el copiloto respondía con contexto irrelevante a preguntas sin respuesta.
- Con 0.45 se separan ambos grupos. En modo LLM, además, el redactor puede marcar `[SIN_INFORMACION]` (segunda barrera).
- El margen es estrecho (0.43 frente a 0.48). Debe recalibrarse cuando crezca el corpus.

## Observabilidad y eficiencia

- **Trazas:** cada turno genera un span raíz `copiloto.turn` y un span por paso (`copiloto.input_guardrails`, `copiloto.resolve_intent`, `copiloto.retrieve_knowledge`, `copiloto.call_tool`, `copiloto.compose_response`…) con atributos `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`, `gen_ai.request.model`, latencia, intención, herramientas y banderas. Se envían a **Foundry Tracing** (Application Insights `insightscourse`, conectado al proyecto `afdscpc01`) y se copian en `logs/otel_spans.jsonl`. La instrumentación de Agent Framework agrega los spans `invoke_agent copiloto_router`, `invoke_agent copiloto_responder` y `chat gpt-5.6-luna`, y MCP agrega `tools/list` y `tools/call <herramienta>`, todos dentro de la misma traza del turno. Verificado con una consulta KQL a Application Insights (traza `cd4417bd…`, 9 de diciembre de 2026).
- **Registro analítico** (`logs/runs.jsonl`): una fila por ejecución con consulta enmascarada, acción, intención, router, herramientas, banderas, pasos con su latencia, llamadas LLM (propósito, tokens y costo), latencia total, tokens y costo.
- **Consulta en Azure:** en Foundry → *Tracing* (o Application Insights `insightscourse`) se ve cada turno con su árbol de spans, latencia, tokens y costo; con KQL se obtienen latencia p50/p95, costo total, tasa de derivación y uso de herramientas.
- **Dónde se va la latencia:** casi todo el tiempo está en las dos llamadas al LLM (mediana del router 1.8 s y del redactor 2.2 s). La recuperación híbrida tiene una mediana de 33 ms y las herramientas de la API, de 4 ms.
- **Palancas de eficiencia (FinOps, sesión 10):** (1) usar un modelo más pequeño para el router, que es una tarea de clasificación; (2) resolver con reglas las consultas de alta confianza y saltar el router LLM; (3) top-k dinámico o reranker para reducir tokens de contexto; (4) caché de respuestas para preguntas frecuentes.
