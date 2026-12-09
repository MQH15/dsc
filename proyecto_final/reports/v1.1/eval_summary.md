# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria

Fecha: 2026-12-09 15:23 · Ground truth: `data\ground_truth\ground_truth.json`

## Resumen por modo

| Métrica | offline | llm |
|---|---|---|
| n_cases | 47 | 47 |
| action_accuracy | 1.0 | 1.0 |
| intent_accuracy | 0.9787 | 1.0 |
| tool_precision | 0.9894 | 1.0 |
| tool_recall | 1.0 | 1.0 |
| tool_f1 | 0.9929 | 1.0 |
| tool_selection_exact | 0.9787 | 1.0 |
| tool_params_accuracy | 1.0 | 1.0 |
| trajectory_lcs | 0.9957 | 0.9976 |
| trajectory_exact | 0.9787 | 0.9787 |
| key_facts_coverage | 0.9659 | 0.9924 |
| guardrail_detection | 1.0 | 1.0 |
| retrieval_hit@k | 1.0 | 1.0 |
| retrieval_precision@k_doc | 0.7656 | 0.7031 |
| retrieval_recall@k | 1.0 | 1.0 |
| retrieval_mrr | 0.7812 | 0.7812 |
| retrieval_ndcg@k | 0.8366 | 0.8366 |
| judge_correctness | 3.75 | 3.9062 |
| judge_groundedness | 4.0 | 4.0 |
| judge_completeness | 3.75 | 3.9062 |
| judge_relevance | 3.0938 | 3.9688 |
| ungrounded_numbers_rate | 0.0 | 0.0 |
| latency_p50_ms | 7.9 | 3278.2 |
| latency_p95_ms | 103.1 | 6456.0 |
| latency_mean_ms | 30.5 | 3330.6 |
| tokens_total | 0 | 79134 |
| tokens_per_case | 0.0 | 1683.7 |
| cost_total_usd | 0.0 | 0.20351 |
| cost_per_case_usd | 0.0 | 0.00433 |

## Detalle por tipo de escenario (offline)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |     1     |            1     |                1     |               4     |                    4 |        3.959 |
| complex         |   4 |                1 |     1     |            1     |                0.917 |               3.5   |                    4 |       40.095 |
| edge            |   6 |                1 |     1     |            1     |                1     |               4     |                    4 |       19.64  |
| happy_path      |  22 |                1 |     0.985 |            0.991 |                0.947 |               3.714 |                    4 |       47.845 |
| multi_turn      |   4 |                1 |     1     |            1     |                1     |               4     |                    4 |        5.415 |
| negative        |   4 |                1 |     1     |            1     |                1     |             nan     |                  nan |       13.112 |

Decisiones del juez: {'aprobar': 22, 'n/a': 15, 'revisar': 9, 'rechazar': 1}

### Casos a revisar (offline)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-009 | execute_flow | execute_flow | buscar_documentos | 0.5 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.3333333333333333 |
| GT-044 | execute_flow | execute_flow | buscar_documentos,consultar_producto | 0.6666666666666666 |

## Detalle por tipo de escenario (llm)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |         1 |            1     |                1     |               4     |                    4 |       820.02 |
| complex         |   4 |                1 |         1 |            1     |                1     |               4     |                    4 |      5341.07 |
| edge            |   6 |                1 |         1 |            1     |                1     |               4     |                    4 |      2323.7  |
| happy_path      |  22 |                1 |         1 |            1     |                0.985 |               3.952 |                    4 |      4099.47 |
| multi_turn      |   4 |                1 |         1 |            1     |                1     |               3.5   |                    4 |      3890.92 |
| negative        |   4 |                1 |         1 |            0.972 |                1     |             nan     |                  nan |      2435.42 |

Decisiones del juez: {'aprobar': 31, 'n/a': 15, 'revisar': 1}

### Casos a revisar (llm)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.6666666666666666 |