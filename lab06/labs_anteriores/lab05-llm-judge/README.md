# Proyecto Integrador - Laboratorio 5

**Programa:** Data Scientist Cognitive  
**Proyecto:** Copiloto Cognitivo de Asistencia Bancaria: tarjetas de crédito de Banco Horizonte (entidad ficticia)

Este laboratorio evalúa el **mismo agente del Laboratorio 4** con un **LLM-as-a-Judge**. El juez es un segundo `Agent`
de **Microsoft Agent Framework**, separado del Copiloto (no es una de sus Tools). Compara lo esperado (Golden Dataset)
con lo que pasó en la ejecución (respuesta, fragmentos recuperados por RAG y Tools ejecutadas) y puntúa cuatro
dimensiones de 0 a 4: **Correctness, Instruction Following, Groundedness y Tool Selection**. `null` significa que la
dimensión no aplica o que falta evidencia. La autenticación usa **Microsoft Entra ID** (`DefaultAzureCredential`), sin
API keys.

Los datos son completamente sintéticos y están destinados únicamente a prácticas académicas.

## Qué continúa

El agente **no se reconstruye**: es el del Laboratorio 4 (`lab04/`), que a su vez continúa los Labs 2 y 3 del
integrante `Carlostd97`. Trae el system prompt v1.2 versionado, memoria por sesión, `SummarizationStrategy`, RAG sobre
ChromaDB y las 5 Tools. El agente, la Tool `buscar_documentos` y la base de conocimiento estaban definidos dentro del
notebook del Lab 4. Para poder importarlos se pasaron al paquete `copiloto/` sin cambiar su lógica. El único agregado es
el **registro de tool calls** que pide la sección 4 del lab: una línea `registro_tools.append({"tool_name", "arguments"})`
en `_ejecutar` de `api.py` y otra en `buscar_documentos`, que además guarda los fragmentos devueltos
(`retrieved_contexts`). Después del cambio el notebook vuelve a correr las 15 pruebas de Tools del Lab 4.

Para que la carpeta sea **autocontenida**, los insumos del Lab 4 que se validan o se importan (prompt v1.2, catálogo de
la API simulada, pruebas de Tools, outputs y notebook ejecutado) van en `labs_anteriores/lab04-tools-simuladas/`.

## Contenido del laboratorio

1. Validación del Lab 4 (agente, memoria, compactación, RAG y Tools) y repetición de sus 15 pruebas de Tools con el
   registro activo.
2. Ejemplo guiado del lab-spec (solo lectura).
3. **Golden Dataset** con los 3 casos obligatorios, escrito antes de ejecutar el agente:
   - `RAG-01`: membresía de la tarjeta Oro y su exoneración (documental, con `buscar_documentos`).
   - `TOOL-01`: simulación de cuotas (`simular_cuotas`).
   - `FUERA-01`: consulta fuera del alcance del Copiloto.
4. Captura de evidencias por caso (`actual_execution`): respuesta, fragmentos recuperados y tool calls. Una sesión
   nueva por caso, en ejecución secuencial.
5. Juez (`judge_instructions`, `judge_agent`, `evaluar_caso()`) con el mismo `client`, evaluación y **revisión manual**
   de cada puntuación.
6. Extra: los otros 7 casos semilla del ground truth evaluados con el mismo juez.
7. Resultado esperado del lab-spec y reflexión final.

## Archivos principales

```text
lab05/
├── 01_llm_judge_copiloto_tarjetas.ipynb    # Desarrollo completo del laboratorio
├── copiloto/
│   ├── agente/copiloto.py                  # Agente del Lab 4 (prompt, memoria, compactación)
│   ├── rag/indice.py, rag/tool_rag.py      # Base de conocimiento ChromaDB y Tool buscar_documentos
│   └── api_productos/api.py                # 4 Tools simuladas + registro de tool calls
├── proyecto/
│   ├── datos-maestros.yaml                 # Única fuente de tasas, comisiones y requisitos ficticios
│   ├── corpus/                             # Fichas, tarifarios, procedimientos y políticas (Markdown) + manifest
│   └── ground-truth/ground_truth.jsonl     # 10 casos semilla (origen del Golden Dataset)
├── labs_anteriores/lab04-tools-simuladas/  # Prompt v1.2, catálogo, pruebas, outputs y notebook del Lab 4
├── outputs/
│   ├── validacion_lab4.json                # Validación del Lab 4 y 15 pruebas de Tools
│   ├── golden_dataset_lab5.json            # Golden Dataset (RAG-01, TOOL-01, FUERA-01)
│   ├── resultados_lab5.json                # Respuesta, actual_execution y evaluación del juez por caso
│   ├── revision_manual_lab5.csv            # Score del juez vs. revisión humana por dimensión
│   └── *_extra.json                        # Extra: los otros 7 casos semilla
├── .env.example                            # Plantilla de variables de entorno (solo nombres)
├── requirements.txt
└── README.md
```

La base de ChromaDB (`chroma_proyecto/`) **no se versiona**: el notebook la reconstruye desde `proyecto/corpus/` al
ejecutarse.

## Tecnologías

- Python y Jupyter Notebook
- Microsoft Agent Framework (`Agent`, `@tool`, `SummarizationStrategy`)
- Microsoft Foundry: LLM `gpt-5.6-luna` y embeddings `text-embedding-3-small`
- Microsoft Entra ID con `DefaultAzureCredential`
- ChromaDB local

## Cómo ejecutarlo

1. Desde la carpeta `lab05/`, instalar las dependencias (Python 3.11+):
   ```bash
   pip install -r requirements.txt
   ```
2. Iniciar sesión en Azure con la cuenta del curso: `az login` (no se usan API keys).
3. Copiar `.env.example` a `.env` en `lab05/` y completar los **valores** de configuración: endpoint de Foundry,
   deployment del modelo y deployment de embeddings. El `.env` no se sube.
4. Abrir `01_llm_judge_copiloto_tarjetas.ipynb` con un kernel que tenga estas dependencias y ejecutar
   *Restart & Run All* **desde la carpeta `lab05/`**, o desde la terminal:
   ```bash
   jupyter nbconvert --to notebook --execute --inplace 01_llm_judge_copiloto_tarjetas.ipynb --ExecutePreprocessor.timeout=1200
   ```
   Tarda unos minutos: 3 casos obligatorios y 7 extra, cada uno con el agente y el juez. Para omitir los extra,
   `CORRER_CASOS_EXTRA = False` en la celda Parámetros.

Todas las rutas son relativas a `lab05/`. Ante un 401/403, el notebook registra el error en
`outputs/errores_azure.json` y no intenta cambiar permisos.

## Resultados de la ejecución guardada

- Lab 4 conservado: 15/15 pruebas de Tools y 5/5 wrappers con registro correcto.
- El juez devolvió el formato correcto en las 12 dimensiones, y la revisión manual coincidió con él en las 12.
- **TOOL-01** (con `simular_cuotas` en `tool_calls`) y **FUERA-01**: 4 en todas las dimensiones aplicables.
- **RAG-01**: correctness 4, instruction_following 3 y groundedness `null` (evidencia insuficiente). El agente filtró
  `buscar_documentos` por `categoria="politicas"`, recuperó solo la política de atención y tomó las cifras de la API.
  En otras ejecuciones del mismo notebook (una de ellas en este repositorio) el agente filtró por `tarifas` y RAG-01
  obtuvo 4 en las tres dimensiones. Se entrega la ejecución que pasó por la revisión manual, tal como salió.
- Extra: 7 casos semilla evaluados. Bajan a 3 EXTRA-MIX-01, EXTRA-MIX-02 (tool_selection), EXTRA-VIG-01 y EXTRA-SAF-01.
- **Ni el agente ni el juez son deterministas**: los valores válidos son los de la salida guardada. Si se vuelve a
  ejecutar, las puntuaciones pueden cambiar y la tabla de revisión manual (5.D) deja de corresponder a esa corrida.

## Reglas cumplidas

- Sin API keys, contraseñas ni tokens: Entra ID con `DefaultAzureCredential`; el `.env` contiene solo configuración.
- Datos 100 % sintéticos: Banco Horizonte e identificadores `HZ-TC-*` son ficticios; no hay clientes, productos ni
  transacciones reales.
- El agente no se rediseña ni se despliegan servicios; las Tools simulan operaciones con funciones Python y JSON local.
- No se modifican roles, permisos, redes ni políticas de los recursos compartidos. La colección de ChromaDB usa el
  prefijo `ctd-`.

## Notas

- El notebook de `labs_anteriores/lab04-tools-simuladas/` se incluye con los outputs de su propia ejecución, como
  evidencia del agente que se evalúa. Este laboratorio lee sus resultados y su prompt; no lo vuelve a ejecutar.
- Las menciones a `proyecto/PLAN.md`, `proyecto/bitacora.md` y `course/` dentro del notebook remiten al espacio de
  trabajo del proyecto (plan de fases, registro de decisiones y material del curso), que no forma parte de esta entrega.
