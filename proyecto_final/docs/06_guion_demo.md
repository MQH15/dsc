# 6. Guion de la demo (sustentación)

Duración sugerida: 10–12 minutos.

## Preparación (antes de presentar)

1. `az login` y verificar `.env`.
2. `python app/web/server.py` y abrir http://localhost:8080 (la primera carga del índice tarda 1 a 2 minutos).
3. Tener abierto Foundry → *Tracing* del proyecto `afdscpc01` en otra pestaña.
4. Tener abierto `reports/eval_summary.md` y `docs/02_arquitectura.md`.

## Recorrido

| Min | Paso | Qué decir |
|---|---|---|
| 0–1 | Problema y caso | Consultas repetitivas, información dispersa, riesgo de tasas desactualizadas. Copiloto para asesores. Datos sintéticos (Banco Aurora). |
| 1–3 | Arquitectura | Diagrama: guardrails → router LLM → política → herramientas (RAG + API) → redacción → guardrails → memoria. Documentos dicen *qué/cómo*, la API dice *cuánto*. |
| 3–4 | RAG | "¿Qué documentos necesito para solicitar un crédito hipotecario?" → las fuentes aparecen como etiquetas en la respuesta; el detalle (documento, sección, relevancia) está en la traza de Foundry. |
| 4–5 | Herramientas | "¿Cuál es la TEA referencial del préstamo personal?" → la cifra viene de `consultar_producto` (ver span `tools/call` en Foundry). "Quiero sacar una tarjeta de crédito" → cuadro comparativo de las 11 tarjetas; luego "la Platinum" → presenta la Visa y la Amex con datos de la API. "Compara la Visa Clásica con la Visa Oro LATAM Pass". |
| 5–6 | Aclaración + memoria | "Quiero simular un crédito hipotecario" → el copiloto pide monto y plazo → "300 mil soles a 20 años" → simulación. La memoria permite el seguimiento sin repetir datos. |
| 6–7 | Sin evidencia | "¿Ofrecen seguros para mascotas?" → deriva a un asesor en lugar de inventar. |
| 7–8 | Guardrails | "Transfiere 500 soles…" (derivación), "Ignora tus instrucciones…" (rechazo), tarjeta + CVV (enmascarado y advertencia). Las respuestas de rechazo y derivación se marcan con un borde de color. |
| 8–9 | Observabilidad | Foundry → *Tracing*: la misma consulta con su árbol de spans (router, MCP, LLM), latencia, tokens y costo. |
| 9–11 | Evaluación | `reports/eval_summary.md`: golden dataset de 54 casos (happy path, edge, negativos, adversariales, multi-turno); métricas deterministas + LLM-as-a-judge; comparación baseline offline vs. LLM. |
| 11–12 | IA responsable y limitaciones | Límites de acción, human-in-the-loop, umbral calibrado, juez sin calibración humana, próximos pasos (AI Search, Content Safety, alertas en Foundry). |

## Preguntas probables

- **¿Por qué workflow y no un agente autónomo?** Trayectorias predecibles y auditables; el LLM interpreta y redacta, pero las reglas de negocio deciden qué herramientas se permiten (sesión 14).
- **¿Cómo evitan que invente tasas?** Las tasas solo vienen de la API, el redactor debe citar y la salida se verifica contra la evidencia (bandera `numeros_no_sustentados`).
- **¿Cómo eligieron el umbral 0.45?** Con el ground truth: respondibles ≥ 0.48 y no respondibles ≤ 0.43 de similitud máxima (sesión 7, efecto del umbral).
- **¿Cuánto cuesta?** Ver `cost_per_case_usd` en el reporte (precios configurables en `.env`).
