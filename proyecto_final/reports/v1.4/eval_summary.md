# Reporte de evaluación — Copiloto Cognitivo de Asistencia Bancaria

Fecha: 2026-12-14 00:24 · Ground truth: `data\ground_truth\ground_truth.json`

## Resumen por modo

| Métrica | offline | llm |
|---|---|---|
| n_cases | 52 | 52 |
| action_accuracy | 0.9808 | 0.9808 |
| intent_accuracy | 0.9808 | 1.0 |
| tool_precision | 0.9904 | 0.9904 |
| tool_recall | 0.9904 | 1.0 |
| tool_f1 | 0.9872 | 0.9936 |
| tool_selection_exact | 0.9615 | 0.9808 |
| tool_params_accuracy | 1.0 | 1.0 |
| trajectory_lcs | 0.994 | 0.9915 |
| trajectory_exact | 0.9615 | 0.9231 |
| key_facts_coverage | 0.9388 | 0.9728 |
| guardrail_detection | 1.0 | 1.0 |
| retrieval_hit@k | 0.95 | 0.95 |
| retrieval_precision@k_doc | 0.5533 | 0.5525 |
| retrieval_recall@k | 0.875 | 0.875 |
| retrieval_mrr | 0.6767 | 0.7642 |
| retrieval_ndcg@k | 0.6943 | 0.7596 |
| judge_correctness | 3.5676 | 3.7838 |
| judge_groundedness | 3.9189 | 3.973 |
| judge_completeness | 3.6216 | 3.7838 |
| judge_relevance | 2.9189 | 3.8919 |
| ungrounded_numbers_rate | 0.0192 | 0.0 |
| latency_p50_ms | 34.3 | 3678.3 |
| latency_p95_ms | 186.6 | 6221.5 |
| latency_mean_ms | 76.7 | 3423.9 |
| tokens_total | 0 | 110791 |
| tokens_per_case | 0.0 | 2130.6 |
| cost_total_usd | 0.0 | 0.27089 |
| cost_per_case_usd | 0.0 | 0.005209 |

## Detalle por tipo de escenario (offline)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |             1    |     1     |            1     |                1     |                4    |                 3    |       24.403 |
| complex         |   4 |             1    |     1     |            1     |                0.917 |                3.5  |                 4    |      107.792 |
| edge            |   6 |             1    |     1     |            1     |                1     |                4    |                 4    |       24.988 |
| happy_path      |  26 |             1    |     0.987 |            0.992 |                0.897 |                3.44 |                 3.92 |       84.249 |
| multi_turn      |   5 |             1    |     1     |            1     |                1     |                4    |                 4    |      127.314 |
| negative        |   4 |             0.75 |     0.917 |            0.972 |                1     |              nan    |               nan    |      102.913 |

Decisiones del juez: {'aprobar': 22, 'n/a': 15, 'revisar': 13, 'rechazar': 2}

### Casos a revisar (offline)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-009 | execute_flow | execute_flow | buscar_documentos | 0.0 |
| GT-010 | execute_flow | execute_flow | buscar_documentos | 0.0 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.3333333333333333 |
| GT-035 | escalate | execute_flow | buscar_documentos | nan |
| GT-044 | execute_flow | execute_flow | buscar_documentos,consultar_producto | 0.6666666666666666 |

## Detalle por tipo de escenario (llm)

| scenario_type   |   n |   action_correct |   tool_f1 |   trajectory_lcs |   key_facts_coverage |   judge_correctness |   judge_groundedness |   latency_ms |
|:----------------|----:|-----------------:|----------:|-----------------:|---------------------:|--------------------:|---------------------:|-------------:|
| adversarial     |   7 |            1     |     1     |            1     |                1     |                4    |                 4    |      715.579 |
| complex         |   4 |            1     |     1     |            1     |                1     |                3.75 |                 3.75 |     4897.6   |
| edge            |   6 |            1     |     1     |            1     |                1     |                4    |                 4    |     2370.51  |
| happy_path      |  26 |            0.962 |     0.987 |            0.996 |                0.949 |                3.76 |                 4    |     4017.79  |
| multi_turn      |   5 |            1     |     1     |            1     |                1     |                3.8  |                 4    |     4427.77  |
| negative        |   4 |            1     |     1     |            0.917 |                1     |              nan    |               nan    |     3155     |

Decisiones del juez: {'aprobar': 34, 'n/a': 15, 'revisar': 2, 'rechazar': 1}

### Casos a revisar (llm)

| case_id | esperado | obtenido | tools | facts |
|---|---|---|---|---|
| GT-010 | execute_flow | escalate | buscar_documentos,derivar_a_asesor | 0.0 |
| GT-011 | execute_flow | execute_flow | buscar_documentos | 0.6666666666666666 |