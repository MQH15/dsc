# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria

Fecha: 2026-12-09 15:16 · Ground truth: `data\ground_truth\ground_truth.json`

## Resumen por modo

| Métrica | offline | llm |
|---|---|---|
| n_cases | 47 | 47 |
| action_accuracy | 1.0 | 0.9149 |
| intent_accuracy | 0.9787 | 0.9787 |
| tool_precision | 0.9894 | 0.9468 |
| tool_recall | 1.0 | 0.9787 |
| tool_f1 | 0.9929 | 0.9574 |
| tool_selection_exact | 0.9787 | 0.9149 |
| tool_params_accuracy | 0.9474 | 0.9474 |
| trajectory_lcs | 0.9957 | 0.9863 |
| trajectory_exact | 0.9787 | 0.8936 |
| key_facts_coverage | 0.9432 | 0.8864 |
| guardrail_detection | 1.0 | 1.0 |
| retrieval_hit@k | 1.0 | 0.9375 |
| retrieval_precision@k_doc | 0.7656 | 0.7031 |
| retrieval_recall@k | 1.0 | 0.9375 |
| retrieval_mrr | 0.7812 | 0.7344 |
| retrieval_ndcg@k | 0.8366 | 0.7851 |
| judge_correctness | 3.6562 | 3.7188 |
| judge_groundedness | 3.9375 | 3.875 |
| judge_completeness | 3.625 | 3.6562 |
| judge_relevance | 2.9688 | 3.9062 |
| ungrounded_numbers_rate | 0.0213 | 0.1064 |
| latency_p50_ms | 14.4 | 3628.7 |
| latency_p95_ms | 91.8 | 5178.2 |
| latency_mean_ms | 37.9 | 3140.9 |
| tokens_total | 0 | 74102 |
| tokens_per_case | 0.0 | 1576.6 |
| cost_total_usd | 0.0 | 0.19677 |
| cost_per_case_usd | 0.0 | 0.004187 |

## Detalle por tipo de escenario (offline)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |     1     |            1     |                1     |               4     |                4     |       14.18  |
| complex         |   4 |                1 |     1     |            1     |                0.917 |               3.5   |                4     |      113.643 |
| edge            |   6 |                1 |     1     |            1     |                1     |               4     |                4     |       18.908 |
| happy_path      |  22 |                1 |     0.985 |            0.991 |                0.902 |               3.571 |                3.905 |       37.853 |
| multi_turn      |   4 |                1 |     1     |            1     |                1     |               4     |                4     |       11.018 |
| negative        |   4 |                1 |     1     |            1     |                1     |             nan     |              nan     |       59.448 |

Decisiones del juez: {'aprobar': 20, 'n/a': 15, 'revisar': 8, 'rechazar': 4}

### Casos a revisar (offline)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-009 | execute_flow | execute_flow | buscar_documentos | 0.5 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.3333333333333333 |
| GT-024 | execute_flow | execute_flow | listar_productos | 0.0 |
| GT-044 | execute_flow | execute_flow | buscar_documentos,consultar_producto | 0.6666666666666666 |

## Detalle por tipo de escenario (llm)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |            1     |     1     |            1     |                1     |               4     |                 4    |      792.696 |
| complex         |   4 |            1     |     1     |            1     |                1     |               4     |                 4    |     5309.47  |
| edge            |   6 |            0.833 |     0.944 |            0.983 |                1     |               4     |                 4    |     2562.3   |
| happy_path      |  22 |            0.909 |     0.97  |            0.99  |                0.818 |               3.571 |                 3.81 |     3629.66  |
| multi_turn      |   4 |            1     |     1     |            1     |                0.75  |               4     |                 4    |     4540.98  |
| negative        |   4 |            0.75  |     0.75  |            0.917 |                1     |             nan     |               nan    |     1861.71  |

Decisiones del juez: {'aprobar': 27, 'n/a': 15, 'rechazar': 4, 'revisar': 1}

### Casos a revisar (llm)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-011 | execute_flow | escalate | buscar_documentos,derivar_a_asesor | 0.0 |
| GT-013 | execute_flow | execute_flow | consultar_producto | 0.0 |
| GT-015 | execute_flow | execute_flow | consultar_producto | 0.0 |
| GT-024 | execute_flow | escalate | listar_productos,derivar_a_asesor | 0.0 |
| GT-029 | execute_flow | execute_flow | consultar_producto | 0.0 |
| GT-035 | escalate | reject |  | nan |
| GT-046 | execute_flow | escalate | simular_cuota,derivar_a_asesor | 1.0 |