# Lab 3 — RAG del Copiloto: chunking, embeddings, ChromaDB y diseño de Tools

Incorpora conocimiento al agente del Lab 2 (*Copiloto Cognitivo de Asistencia Bancaria*, tarjetas de crédito de Banco
Horizonte, entidad ficticia). Corpus sintético → chunking por sección con encabezado contextual → embeddings
`text-embedding-3-small` con `OpenAIEmbeddingClient` de **Microsoft Agent Framework** → **ChromaDB local** → contexto
recuperado → respuesta del **mismo agente** del Lab 2 (`gpt-5.6-luna`, memoria por sesión y `SummarizationStrategy`).
Incluye 6 pruebas del RAG, Precision@K / Recall@K sobre el ground truth y el **diseño** (sin código) de las Tools y de
Agent as a Tool. Autenticación con **Microsoft Entra ID**, sin API keys.

- Lineamientos: `course/labs/lab03/lab-spec.md` · Requerimientos verificables: [`CHECKLIST.md`](CHECKLIST.md)
- Código de referencia (docente): bloques de las secciones 4–6 del lab-spec;
  `course/sessions/s04-rag/notebooks/` (`chunking.ipynb`, `embeddings.ipynb`, `rag.ipynb`);
  `course/sessions/s05-tools-mcp/notebooks/` (`tools.ipynb`, `agent-tool.ipynb`); el agente de
  `labs/lab02-agente-memoria-compactacion/01_agente_copiloto_tarjetas.ipynb`.

## Cómo ejecutarlo
1. Python 3.11+ y dependencias: `pip install -r requirements.txt` desde la raíz del repo (incluye `chromadb==1.5.9` y
   `agent-framework-*`).
2. Autenticarse (no se usan keys):
   ```bash
   az login
   az account show
   ```
3. En el `.env` de la raíz, **solo configuración**: `FOUNDRY_MODEL_ENDPOINT`, `FOUNDRY_MODEL_DEPLOYMENT` y
   `FOUNDRY_EMBEDDING_DEPLOYMENT=text-embedding-3-small`. El endpoint es el mismo del Lab 2. Si falta la variable de
   embeddings, el notebook usa `text-embedding-3-small` y muestra un aviso.
4. Abrir el notebook con el kernel **Python (dsc .venv)** (`dsc-venv`) y ejecutar *Restart & Run All* desde esta
   carpeta (las rutas son relativas al notebook). Desde la terminal:
   ```bash
   jupyter nbconvert --to notebook --execute --inplace 01_rag_copiloto_tarjetas.ipynb --ExecutePreprocessor.kernel_name=dsc-venv
   ```
   Tarda unos minutos: hace ~20 llamadas al LLM y ~40 a embeddings.
5. Todo lo configurable (rutas, colección, `top_k`, documentos, valores de compactación) está en la celda **Parámetros**.

## Mapa de archivos
| Archivo | Contenido |
|---|---|
| `01_rag_copiloto_tarjetas.ipynb` | **Notebook del lab.** §1 validación del Lab 2 · §3 documentos, chunking (+ comparación con *fixed-size*) y metadatos · §4 embeddings · §5 ChromaDB con y sin filtro · §6 agente con prompt v1.1, memoria y compactación · §7 pruebas · Extra Precision@K/Recall@K · §8 diseño de Tools y Agent as a Tool · §9 resultado esperado y reflexión |
| `prompts/copiloto_v1.1.md` | System prompt v1.1 (v1 del Lab 2 + regla de RAG), generado por el notebook |
| `datos/documentos_rag.json` | 12 documentos con `id`, `titulo`, `contenido`, `categoria`, `tipo_documento`, `fuente` y vigencia (lo genera el notebook desde `proyecto/corpus/`) |
| `datos/pruebas_rag.json` | 6 pruebas: las 5 del spec + vigencia (GT-009), con fuentes esperadas y hechos clave |
| `datos/conversacion_rag_memoria.json` | 4 turnos que dependen del perfil dado en el turno 1 (memoria + RAG) |
| `outputs/` | Evidencias JSON: validación del Lab 2, chunks, comparación de chunking, embeddings, colección, recuperación con y sin filtro, agente con memoria y compactación, pruebas, Recall/Precision |
| `chroma_proyecto/` | Base local de ChromaDB (se regenera al ejecutar; **no se versiona**) |

## Decisiones principales
- **Chunking por estructura** (una sección `##` = un chunk) con encabezado contextual tomado de los metadatos
  (título, `doc_id`, versión, vigencia). No usa LLM y no inventa contenido.
- **Metadatos simples.** Filtros: `categoria` y `vigente`. Contexto: `fuente`, `titulo`, `seccion`, `version`.
  Evaluación: `doc_id#seccion_id`.
- **Política de recuperación del agente: 3 fragmentos vigentes + 1 no vigente**, para que el tarifario 2025.2 no
  desplace al vigente y se pueda seguir advirtiendo la diferencia (GT-009).
- **Prompt v1.1:** sin los datos maestros embebidos del v1; los datos llegan solo como contexto recuperado.
- **Resultado:** 6/6 pruebas correctas en la ejecución guardada. Recall@3 = 0.583 frente a la meta de F3 de 0.8
  (**no cumplida**; ver la sección Extra del notebook y `proyecto/bitacora.md`).

## Origen de la data
Los documentos son el corpus ficticio de `proyecto/corpus/md/`, generado desde `proyecto/datos-maestros.yaml` por
`scripts/generar_corpus.py`: son los mismos textos de los PDF del Lab 1. Las preguntas y conversaciones son inventadas
para el caso de uso. No hay datos reales de clientes, productos ni transacciones.
