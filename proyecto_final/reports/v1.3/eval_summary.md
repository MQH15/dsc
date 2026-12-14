# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria

Fecha: 2026-12-12 15:49 · Ground truth: `data\ground_truth\ground_truth.json`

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
| retrieval_precision@k_doc | 0.7656 | 0.6875 |
| retrieval_recall@k | 1.0 | 1.0 |
| retrieval_mrr | 0.7812 | 0.8073 |
| retrieval_ndcg@k | 0.8366 | 0.8558 |
| judge_correctness | 3.75 | 3.9688 |
| judge_groundedness | 3.9688 | 4.0 |
| judge_completeness | 3.7812 | 3.9062 |
| judge_relevance | 3.0625 | 3.9688 |
| ungrounded_numbers_rate | 0.0 | 0.0 |
| latency_p50_ms | 34.5 | 3449.9 |
| latency_p95_ms | 193.0 | 5043.6 |
| latency_mean_ms | 73.8 | 3080.5 |
| tokens_total | 0 | 81119 |
| tokens_per_case | 0.0 | 1725.9 |
| cost_total_usd | 0.0 | 0.20891 |
| cost_per_case_usd | 0.0 | 0.004445 |

## Detalle por tipo de escenario (offline)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |     1     |            1     |                1     |               4     |                4     |       26.461 |
| complex         |   4 |                1 |     1     |            1     |                0.917 |               3.25  |                4     |      126.875 |
| edge            |   6 |                1 |     1     |            1     |                1     |               4     |                4     |       76.473 |
| happy_path      |  22 |                1 |     0.985 |            0.991 |                0.947 |               3.762 |                3.952 |       82.859 |
| multi_turn      |   4 |                1 |     1     |            1     |                1     |               4     |                4     |       31.98  |
| negative        |   4 |                1 |     1     |            1     |                1     |             nan     |              nan     |       91.94  |

Decisiones del juez: {'aprobar': 21, 'n/a': 15, 'revisar': 11}

### Casos a revisar (offline)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-009 | execute_flow | execute_flow | buscar_documentos | 0.5 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.3333333333333333 |
| GT-044 | execute_flow | execute_flow | buscar_documentos,consultar_producto | 0.6666666666666666 |

## Detalle por tipo de escenario (llm)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |         1 |            1     |                1     |               4     |                    4 |      777.584 |
| complex         |   4 |                1 |         1 |            1     |                1     |               4     |                    4 |     5269.94  |
| edge            |   6 |                1 |         1 |            1     |                1     |               4     |                    4 |     2256.03  |
| happy_path      |  22 |                1 |         1 |            1     |                0.985 |               3.952 |                    4 |     3727.61  |
| multi_turn      |   4 |                1 |         1 |            1     |                1     |               4     |                    4 |     3592.45  |
| negative        |   4 |                1 |         1 |            0.972 |                1     |             nan     |                  nan |     2086.62  |

Decisiones del juez: {'aprobar': 31, 'n/a': 15, 'revisar': 1}

### Casos a revisar (llm)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.6666666666666666 |