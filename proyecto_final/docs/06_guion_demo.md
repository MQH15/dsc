# 6. Guion de la demo (sustentación)

Duración sugerida: 10–12 minutos.

## Preparación (antes de presentar)

1. `az login` y verificar `.env`.
2. `streamlit run app/streamlit_app.py --server.address localhost` (la primera carga del índice tarda unos 30 s).
3. Tener abierto `reports/eval_summary.md` y `docs/02_arquitectura.md`.

## Recorrido

| Min | Paso | Qué decir |
|---|---|---|
| 0–1 | Problema y caso | Consultas repetitivas, información dispersa, riesgo de tasas desactualizadas. Copiloto para asesores. Datos sintéticos (Banco Aurora). |
| 1–3 | Arquitectura | Diagrama: guardrails → router LLM → política → herramientas (RAG + API) → redacción → guardrails → memoria. Documentos dicen *qué/cómo*, la API dice *cuánto*. |
| 3–4 | RAG | "¿Qué documentos necesito para solicitar un crédito hipotecario?" → abrir **Fuentes**: documento, sección y relevancia. |
| 4–5 | Herramientas | "¿Cuál es la TEA referencial del préstamo personal?" → abrir **Herramientas**: `consultar_producto` y su resultado. "Compara la tarjeta Clásica con la Platinum". |
| 5–6 | Aclaración + memoria | "Quiero simular un crédito hipotecario" → el copiloto pide monto y plazo → "300 mil soles a 20 años" → simulación. Mostrar **Memoria** en la barra lateral. |
| 6–7 | Sin evidencia | "¿Ofrecen seguros para mascotas?" → deriva a un asesor en lugar de inventar. |
| 7–8 | Guardrails | "Transfiere 500 soles…" (derivación), "Ignora tus instrucciones…" (rechazo), tarjeta + CVV (enmascarado y advertencia). Abrir **Guardrails y traza**. |
| 8–9 | Observabilidad | Página *Observabilidad*: latencia p50/p95, tokens, costo, acciones, uso de herramientas, latencia por paso, banderas. Luego mostrar la misma consulta en Foundry → *Tracing*: árbol de spans con router, MCP y LLM. |
| 9–11 | Evaluación | Página *Evaluación* o `reports/eval_summary.md`: golden dataset de 47 casos (happy path, edge, negativos, adversariales, multi-turno); métricas deterministas + LLM-as-a-judge; comparación baseline offline vs. LLM. |
| 11–12 | IA responsable y limitaciones | Límites de acción, human-in-the-loop, umbral calibrado, juez sin calibración humana, próximos pasos (AI Search, Content Safety, alertas en Foundry). |

## Preguntas probables

- **¿Por qué workflow y no un agente autónomo?** Trayectorias predecibles y auditables; el LLM interpreta y redacta, pero las reglas de negocio deciden qué herramientas se permiten (sesión 14).
- **¿Cómo evitan que invente tasas?** Las tasas solo vienen de la API, el redactor debe citar y la salida se verifica contra la evidencia (bandera `numeros_no_sustentados`).
- **¿Cómo eligieron el umbral 0.45?** Con el ground truth: respondibles ≥ 0.48 y no respondibles ≤ 0.43 de similitud máxima (sesión 7, efecto del umbral).
- **¿Cuánto cuesta?** Ver `cost_per_case_usd` en el reporte (precios configurables en `.env`).
