# Corpus sintético v2: tarjetas de crédito (Banco Horizonte)

Corpus 100% ficticio de 16 documentos sobre las 11 tarjetas de crédito de "Banco Horizonte"
(7 Visa y 4 American Express), pensado para el RAG del copiloto bancario. No reemplaza al corpus
de `lab05/proyecto/corpus/`: los doc_id y product_id son distintos, así que pueden convivir.

## Contenido

| Archivo | Qué es |
|---|---|
| `datos-maestros-v2.yaml` | Fuente única de verdad: tasas, comisiones, requisitos y reglas de las 11 tarjetas |
| `generar_corpus.py` | Genera `md/` y `manifest.json` desde el YAML (todas las cifras y ejemplos se calculan) |
| `md/HZ-TC-01 … HZ-TC-16` | Los 16 documentos en Markdown |
| `manifest.json` | Metadatos por documento (mismo formato que el corpus original, más el campo `numero`) |

## Documentos

01 Ficha técnica · 02 Tarifario · 03 Contrato · 04 Manual de solicitudes · 05 Procedimientos operativos ·
06 Facturación y pagos · 07 Beneficios · 08 Seguridad y fraude · 09 Reclamos · 10 Políticas y reglas de negocio ·
11 Canales de atención · 12 Financiamiento · 13 Mora y cobranzas · 14 Casos excepcionales · 15 FAQ · 16 Glosario

## Regenerar

```bash
pip install pyyaml
python generar_corpus.py
```

Si cambias un valor, cámbialo solo en el YAML y vuelve a generar: así fichas, tarifario, FAQ y ejemplos siguen cuadrando.

## Aviso

Banco Horizonte es ficticio. Visa, American Express y LATAM Pass se usan solo como nombres de producto
del ejercicio; las condiciones descritas son inventadas y no reflejan los programas reales.
