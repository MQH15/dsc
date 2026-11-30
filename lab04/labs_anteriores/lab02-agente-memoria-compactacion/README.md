# Lab 2 — Agente del Copiloto: instrucciones, memoria y compactación

Primera versión del agente del Proyecto Integrador (*Copiloto Cognitivo de Asistencia Bancaria*, tarjetas de crédito
de Banco Horizonte, entidad ficticia) con **Microsoft Agent Framework**: system prompt de 5 componentes, pruebas de
alcance, memoria de corto plazo por sesión y compactación del historial con `SummarizationStrategy`. Incluye además el
clasificador de intención de la fase F2 del plan. Autenticación con **Microsoft Entra ID**, sin API keys.

- Lineamientos: `course/labs/lab02/lab-spec.md` · Requerimientos verificables: [`CHECKLIST.md`](CHECKLIST.md)
- Código de referencia (docente): bloque de la sección 4 del lab-spec y
  `course/sessions/s03-prompt-context/notebooks/` (`prompting.ipynb`, `memoria.ipynb`, `compaction.ipynb`),
  `course/sessions/s02-patrones/notebooks/nb_agentFramework (1).ipynb`.

## Cómo ejecutarlo
1. Python 3.11+ y dependencias: `pip install -r requirements.txt` (raíz del repo; incluye `agent-framework-*` con las versiones del docente).
2. Autenticarse (no se usan keys):
   ```bash
   az login
   az account show
   ```
3. En el `.env` de la raíz (a partir de `.env.example`), **solo configuración**:
   `FOUNDRY_MODEL_ENDPOINT` y `FOUNDRY_MODEL_DEPLOYMENT`.
4. Abrir los notebooks con el kernel **Python (dsc .venv)** (`dsc-venv`) y ejecutar *Restart & Run All* desde esta
   carpeta (las rutas `datos/`, `outputs/` y `prompts/` son relativas al notebook). Desde la terminal:
   ```bash
   jupyter nbconvert --to notebook --execute --inplace 01_agente_copiloto_tarjetas.ipynb --ExecutePreprocessor.kernel_name=dsc-venv
   jupyter nbconvert --to notebook --execute --inplace 02_clasificador_intencion.ipynb --ExecutePreprocessor.kernel_name=dsc-venv
   ```
5. Para conversar con el agente en vivo (bucle `input()` del docente), poner `MODO_INTERACTIVO = True` en la celda
   Parámetros del notebook 01.

## Mapa de archivos
| Archivo | Contenido |
|---|---|
| `01_agente_copiloto_tarjetas.ipynb` | **Notebook principal.** Validación del Lab 1, system prompt + Pregunta 1, pruebas de alcance (Checkpoint 2), memoria por sesión + Pregunta 2, compactación (Truncation vs. Summarization) y configuración final + Pregunta 3 |
| `02_clasificador_intencion.ipynb` | Avance F2: clasificador de intención con Pydantic sobre los 10 casos semilla (meta ≥ 8/10) y regla de ruteo |
| `prompts/copiloto_v1.md` | System prompt v1 renderizado (lo genera el notebook 01 desde los datos maestros) |
| `datos/consultas_alcance.json` | 11 consultas: especialidad, otra especialidad, fuera de alcance y aclaración |
| `datos/conversacion_memoria.json` | 4 turnos que dependen del perfil dado en el turno 1 |
| `datos/conversacion_compactacion.json` | 7 turnos: dato importante, consultas de relleno y pregunta final por el dato |
| `datos/intencion_esperada.json` | Etiqueta de intención esperada para GT-001…GT-010 (borrador a revisar por el equipo) |
| `outputs/` | Evidencias JSON: validación del Lab 1, alcance, memoria, compactación, configuración final y clasificador |

## Decisiones principales
- **Memoria:** una sesión por cliente atendido; se conservan **10 interacciones** literales (Pregunta 2).
- **Compactación:** `SummarizationStrategy(target_count=20, threshold=4)` con un prompt de resumen del dominio.
  `TruncationStrategy` pierde el perfil del cliente dado al inicio y el resumen lo conserva (Pregunta 3).
- **Contexto:** mientras no haya RAG (Lab 3), el prompt recibe un contexto de referencia generado por código desde
  `proyecto/datos-maestros.yaml`. No hay cifras escritas a mano.

## Origen de la data
Las consultas y conversaciones son inventadas para el caso de uso; no provienen de conversaciones reales. Las cifras
que aparecen en el prompt y en las verificaciones salen de `proyecto/datos-maestros.yaml` (v1.1). Las preguntas del
clasificador son las del ground truth sintético `proyecto/ground-truth/ground_truth.jsonl`.
