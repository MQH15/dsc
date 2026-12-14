# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria

Fecha: 2026-12-09 16:56 · Ground truth: `data\ground_truth\ground_truth.json`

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
| retrieval_mrr | 0.7812 | 0.8125 |
| retrieval_ndcg@k | 0.8366 | 0.8601 |
| judge_correctness | 3.75 | 3.9375 |
| judge_groundedness | 4.0 | 3.9375 |
| judge_completeness | 3.75 | 3.9375 |
| judge_relevance | 3.125 | 3.9375 |
| ungrounded_numbers_rate | 0.0 | 0.0 |
| latency_p50_ms | 33.1 | 3554.2 |
| latency_p95_ms | 194.7 | 5627.1 |
| latency_mean_ms | 65.6 | 3398.8 |
| tokens_total | 0 | 79274 |
| tokens_per_case | 0.0 | 1686.7 |
| cost_total_usd | 0.0 | 0.20491 |
| cost_per_case_usd | 0.0 | 0.00436 |

## Detalle por tipo de escenario (offline)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |     1     |            1     |                1     |               4     |                    4 |       24.087 |
| complex         |   4 |                1 |     1     |            1     |                0.917 |               3.25  |                    4 |      103.48  |
| edge            |   6 |                1 |     1     |            1     |                1     |               4     |                    4 |       42.415 |
| happy_path      |  22 |                1 |     0.985 |            0.991 |                0.947 |               3.762 |                    4 |       82.932 |
| multi_turn      |   4 |                1 |     1     |            1     |                1     |               4     |                    4 |       27.728 |
| negative        |   4 |                1 |     1     |            1     |                1     |             nan     |                  nan |       77.2   |

Decisiones del juez: {'aprobar': 23, 'n/a': 15, 'revisar': 8, 'rechazar': 1}

### Casos a revisar (offline)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-009 | execute_flow | execute_flow | buscar_documentos | 0.5 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.3333333333333333 |
| GT-044 | execute_flow | execute_flow | buscar_documentos,consultar_producto | 0.6666666666666666 |

## Detalle por tipo de escenario (llm)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |         1 |            1     |                1     |               4     |                3     |       771.43 |
| complex         |   4 |                1 |         1 |            1     |                1     |               4     |                4     |      7127.05 |
| edge            |   6 |                1 |         1 |            1     |                1     |               4     |                4     |      2370.03 |
| happy_path      |  22 |                1 |         1 |            1     |                0.985 |               3.905 |                3.952 |      3908.8  |
| multi_turn      |   4 |                1 |         1 |            1     |                1     |               4     |                4     |      3883.65 |
| negative        |   4 |                1 |         1 |            0.972 |                1     |             nan     |              nan     |      2522.31 |

Decisiones del juez: {'aprobar': 30, 'n/a': 15, 'revisar': 2}

### Casos a revisar (llm)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.6666666666666666 |