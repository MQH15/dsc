# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria

Fecha: 2026-12-14 01:18 · Ground truth: `data\ground_truth\ground_truth.json`

## Resumen por modo

| Métrica | offline | llm |
|---|---|---|
| n_cases | 54 | 54 |
| action_accuracy | 0.9815 | 1.0 |
| intent_accuracy | 0.9815 | 1.0 |
| tool_precision | 0.9907 | 1.0 |
| tool_recall | 0.9907 | 1.0 |
| tool_f1 | 0.9877 | 1.0 |
| tool_selection_exact | 0.963 | 1.0 |
| tool_params_accuracy | 1.0 | 1.0 |
| trajectory_lcs | 0.9942 | 0.9938 |
| trajectory_exact | 0.963 | 0.9444 |
| key_facts_coverage | 0.9118 | 0.9935 |
| guardrail_detection | 1.0 | 1.0 |
| retrieval_hit@k | 0.9545 | 1.0 |
| retrieval_precision@k_doc | 0.5377 | 0.5452 |
| retrieval_recall@k | 0.8864 | 0.9318 |
| retrieval_mrr | 0.6557 | 0.7542 |
| retrieval_ndcg@k | 0.6826 | 0.7676 |
| judge_correctness | 3.4103 | 3.9487 |
| judge_groundedness | 3.9231 | 4.0 |
| judge_completeness | 3.4872 | 3.8974 |
| judge_relevance | 2.8974 | 4.0 |
| ungrounded_numbers_rate | 0.0185 | 0.0 |
| latency_p50_ms | 15.4 | 4112.9 |
| latency_p95_ms | 51.5 | 7807.7 |
| latency_mean_ms | 22.1 | 3951.8 |
| tokens_total | 0 | 125025 |
| tokens_per_case | 0.0 | 2315.3 |
| cost_total_usd | 0.0 | 0.30339 |
| cost_per_case_usd | 0.0 | 0.005618 |

## Detalle por tipo de escenario (offline)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |             1    |     1     |            1     |                1     |               4     |                3     |        7.064 |
| complex         |   4 |             1    |     1     |            1     |                0.917 |               3.5   |                4     |       36.288 |
| edge            |   6 |             1    |     1     |            1     |                1     |               4     |                4     |        8.872 |
| happy_path      |  28 |             1    |     0.988 |            0.993 |                0.851 |               3.222 |                3.926 |       25.356 |
| multi_turn      |   5 |             1    |     1     |            1     |                1     |               4     |                4     |       30.386 |
| negative        |   4 |             0.75 |     0.917 |            0.972 |                1     |             nan     |              nan     |       20.92  |

Decisiones del juez: {'aprobar': 23, 'n/a': 15, 'revisar': 13, 'rechazar': 3}

### Casos a revisar (offline)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-009 | execute_flow | execute_flow | buscar_documentos | 0.0 |
| GT-010 | execute_flow | execute_flow | buscar_documentos | 0.0 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.3333333333333333 |
| GT-035 | escalate | execute_flow | buscar_documentos | nan |
| GT-044 | execute_flow | execute_flow | buscar_documentos,consultar_producto | 0.6666666666666666 |
| GT-053 | execute_flow | execute_flow | buscar_documentos,buscar_documentos | 0.5 |
| GT-054 | execute_flow | execute_flow | buscar_documentos,buscar_documentos | 0.0 |

## Detalle por tipo de escenario (llm)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |                1 |         1 |            1     |                1     |               4     |                    4 |      818.751 |
| complex         |   4 |                1 |         1 |            1     |                1     |               4     |                    4 |     5742.44  |
| edge            |   6 |                1 |         1 |            1     |                1     |               4     |                    4 |     2863.31  |
| happy_path      |  28 |                1 |         1 |            1     |                0.988 |               3.926 |                    4 |     4404.71  |
| multi_turn      |   5 |                1 |         1 |            1     |                1     |               4     |                    4 |     5303.81  |
| negative        |   4 |                1 |         1 |            0.917 |                1     |             nan     |                  nan |     4415.83  |

Decisiones del juez: {'aprobar': 38, 'n/a': 15, 'revisar': 1}

### Casos a revisar (llm)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.6666666666666666 |