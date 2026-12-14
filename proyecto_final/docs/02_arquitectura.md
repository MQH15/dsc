# 2. Arquitectura de la solución

## Diagrama de componentes

```mermaid
flowchart LR
    U["👤 Asesor / cliente"] --> APP["💬 Frontend web<br/>chat estilo mensajería<br/>(FastAPI + HTML)"]
    APP --> ORQ

    subgraph ORQ["🧭 Orquestador (copilot.py)"]
        direction TB
        GI["🛡️ Guardrails de entrada<br/>injection · PII · acciones prohibidas"] --> RT["🔀 Router de intención<br/>LLM structured output + reglas"]
        RT --> POL["📏 Política determinista<br/>aclarar · plan de herramientas · escalar"]
        POL --> EX["⚙️ Ejecución de herramientas<br/>allowlist · timeout · cliente MCP"]
        EX --> CMP["✍️ Redacción<br/>LLM fundamentado / extractivo"]
        CMP --> GO["🛡️ Guardrails de salida<br/>PII · números no sustentados · avisos"]
        GO --> MEM["🧠 Memoria<br/>ventana + compactación + slots"]
    end

    MEM -.contexto.-> RT
    EX -->|"MCP: tools/list · tools/call"| MCP["🧩 Servidor MCP (FastMCP)<br/>7 herramientas · JSON Schema<br/>en memoria o Streamable HTTP"]
    MCP --> RAG["📚 RAG híbrido<br/>ChromaDB + embeddings multilingües<br/>+ BM25 + RRF"]
    RAG --> KB[("31 documentos sintéticos<br/>productos · procedimientos · políticas")]
    MCP --> API["🔌 API simulada de productos<br/>FastAPI: características · comparar<br/>simulador de cuotas · plazo fijo"]
    API --> TAR[("Tarifario sintético<br/>productos.json")]
    MCP --> HIL["🧑‍💼 Derivación a asesor<br/>(human-in-the-loop, simulado)"]
    RT & CMP --> LLM["☁️ Azure AI Foundry<br/>Microsoft Agent Framework<br/>(Entra ID)"]

    ORQ --> OBS["📈 Observabilidad<br/>OpenTelemetry spans<br/>latencia · tokens · costo"]
    OBS --> LOGS[("logs/runs.jsonl<br/>logs/otel_spans.jsonl")]
    OBS --> FT["☁️ Foundry Tracing<br/>Application Insights del proyecto"]
    EVAL["🧪 eval/evaluate.py<br/>métricas + LLM-as-a-judge"] --> ORQ
    GT[("Golden dataset<br/>54 casos")] --> EVAL
```

Si el visor no muestra Mermaid (por ejemplo, el editor sin la extensión), esta es la vista simplificada:

```
Usuario → Frontend web (FastAPI) → [Guardrails entrada] → [Router LLM/reglas] → [Política: aclarar | plan]
        → [Tools: RAG híbrido | API productos | simulador | derivar] → [Redacción LLM]
        → [Guardrails salida] → [Memoria] → respuesta + fuentes + herramientas + métricas
Todo el flujo genera spans OpenTelemetry y un registro por ejecución (latencia, tokens, costo).
```

## Flujo de una consulta (secuencia)

```mermaid
sequenceDiagram
    participant U as Usuario
    participant O as Orquestador
    participant G as Guardrails
    participant R as Router (LLM)
    participant T as Herramientas
    participant L as LLM redactor
    U->>O: "¿Y cuál es su tasa referencial?"
    O->>G: check_input (injection, PII, acciones)
    G-->>O: permitido
    O->>R: consulta + historial + slots de memoria
    R-->>O: intent=consulta_producto, product=credito_hipotecario
    O->>O: política → plan [consultar_producto]
    O->>T: GET /productos/credito_hipotecario
    T-->>O: TEA referencial 9.50 %, rango 8.50–12.90 %
    O->>L: datos + documentos + reglas de fundamentación
    L-->>O: respuesta con citas [API productos]
    O->>G: check_output (números vs. evidencia, avisos)
    O-->>U: respuesta + fuentes + herramientas + métricas
```

## Pipeline estandarizado

Cada turno registra los mismos pasos que el catálogo del golden dataset (sesión 9), lo que permite evaluar la **trayectoria** contra el `expected_pipeline`:

`receive_query → input_guardrails → resolve_intent → select_response_mode → [retrieve_knowledge] → [call_tool] → [validate_tool_result] → compose_response → output_guardrails → update_memory`

## Componentes

| Componente | Archivo | Tecnología | Decisión de diseño |
|---|---|---|---|
| Corpus | `data/corpus/*.md` | Markdown con front matter | Metadatos (doc_id, tipo, producto, versión, vigencia) para filtrar y citar |
| Chunking | `src/copiloto/rag.py` | Por secciones `##` | Fragmentos con sentido completo; el título del documento y de la sección se anteponen al texto |
| Recuperación | `src/copiloto/rag.py` | ChromaDB + `paraphrase-multilingual-MiniLM-L12-v2` + BM25 + RRF | Lo denso capta sinónimos y lo léxico los términos exactos (TEA, CCI); boost por producto detectado (ids exactos); 60 candidatos por recuperador y BM25 con peso 0.7 en la fusión |
| API de productos | `src/copiloto/api_productos.py` | FastAPI | Las cifras vigentes viven en un sistema estructurado y no en los documentos: evita tasas desactualizadas |
| Herramientas | `src/copiloto/tools.py` | Cliente MCP (fastmcp) · httpx | Allowlist, timeout de 8 s y registro en la traza; invoca las herramientas por MCP |
| Servidor MCP | `src/copiloto/mcp_server.py` | FastMCP (como en la sesión 5) | Publica las 7 herramientas con su JSON Schema; cualquier agente compatible con MCP puede reutilizarlas |
| Router | `src/copiloto/router.py` | Agent Framework + structured output (Pydantic) | El LLM propone la intención y los slots; reglas deterministas validan y deciden; si el LLM falla, hay respaldo por reglas |
| Aclaraciones | `router.py` (política) | Reglas por intención | Slots obligatorios por intención (producto, monto, plazo); ambigüedad de familias de producto; las 11 tarjetas se reconocen por segmento, marca y LATAM Pass ("la Platinum" = Visa o Amex) y las preguntas generales de tarjetas se responden con el cuadro comparativo |
| Memoria | `src/copiloto/memory.py` | Ventana + compactación + slots | Resuelve seguimientos ("¿y su tasa?") y respuestas a aclaraciones |
| Guardrails | `src/copiloto/guardrails.py` | Regex + Luhn + verificación numérica | Controles donde nace el riesgo: entrada (injection, PII, acciones), salida (cifras no sustentadas, promesas) |
| Redacción | `src/copiloto/copilot.py` | LLM con reglas de fundamentación + citas | Marca `[SIN_INFORMACION]` → derivación; respaldo extractivo si el LLM falla |
| Observabilidad | `src/copiloto/observability.py` | OpenTelemetry + `microsoft-opentelemetry` (Azure Monitor) | Span por paso, tokens y costo por llamada; trazas en Foundry Tracing y copia local JSONL |
| Evaluación | `eval/evaluate.py` | Pandas + LLM-as-a-judge | Métricas deterministas (acción, herramientas, recuperación, trayectoria) y generativas (0–4) |
| Frontend | `app/web/server.py`, `app/web/static/index.html` | FastAPI + HTML/CSS/JS | `POST /api/chat` con memoria por sesión; chat estilo mensajería que muestra solo la respuesta y sus fuentes. El detalle (herramientas, guardrails, latencia, costo) va a Foundry Tracing |

## Modos de ejecución

| Modo | Router | Redacción | Uso |
|---|---|---|---|
| `azure_foundry` (por defecto) | LLM con structured output (+ reglas de respaldo) | LLM fundamentado con citas | Demo y producción del prototipo |
| `openai` | igual | igual | Alternativa con API key |
| `offline` | Reglas | Extractiva (plantillas) | Baseline determinista, pruebas sin costo y degradación controlada |

## Decisiones técnicas relevantes

1. **Documentos y cifras separados.** Los documentos dicen *qué* y *cómo*; la API dice *cuánto*. Así una actualización del tarifario no exige reindexar y el copiloto nunca cita una tasa vieja de un PDF.
2. **Umbral de relevancia calibrado** (similitud coseno 0.45) con el ground truth: las preguntas respondibles tuvieron una relevancia máxima ≥ 0.48 y las no respondibles ≤ 0.43 (ver `docs/05_evaluacion.md`). Por debajo del umbral, el copiloto deriva en lugar de inventar.
3. **Event loop persistente** (`aio.py`): el cliente asíncrono del LLM se reutiliza entre turnos (los endpoints del servidor web y la evaluación son síncronos).
4. **Mismo stack que el curso**: Microsoft Agent Framework (`OpenAIChatClient` + `DefaultAzureCredential`), Azure AI Foundry, ChromaDB, sentence-transformers y OpenTelemetry.
5. **Herramientas por MCP con política determinista.** El protocolo estandariza el descubrimiento y la invocación de herramientas, pero la decisión de *qué* herramienta llamar no se delega al LLM: la toma la política del router y la allowlist se aplica antes de la llamada MCP. El costo medido es de unas decenas de milisegundos por llamada, despreciable frente a los ~2 s del LLM.
