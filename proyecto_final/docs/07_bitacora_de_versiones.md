# 7. Bitácora de decisiones, errores y versiones

Evidencia del proceso iterativo: qué se decidió, qué falló en la evaluación y qué se cambió en cada versión. Los resultados de cada versión se conservan en `reports/` (la v1.0 está en `reports/v1.0/`).

## Decisiones de diseño

| # | Decisión | Alternativas consideradas | Motivo |
|---|---|---|---|
| D1 | Workflow con router LLM + política determinista | Agente autónomo con *function calling* libre | Trayectorias auditables y comparables con el `expected_pipeline`; límites de acción explícitos (sesión 14) |
| D2 | Documentos para *qué/cómo* y API para *cuánto* | Tasas dentro de los documentos | Evita informar tasas desactualizadas; el tarifario cambia sin reindexar |
| D3 | Chunking por secciones `##` con título del documento y de la sección | Ventana fija de tokens | Los documentos están estructurados; cada sección es una unidad de respuesta citable |
| D4 | Recuperación híbrida (denso multilingüe + BM25 + RRF) con boost por producto | Solo denso | BM25 captura términos exactos (TEA, CCI, CTS); el denso, las paráfrasis |
| D5 | Umbral de relevancia 0.45 calibrado con el ground truth | Sin umbral / 0.30 | Con 0.30 las preguntas sin respuesta en la base recibían contexto irrelevante (relevancia 0.33–0.43) |
| D6 | Modo offline (reglas + extractivo) como baseline y respaldo | Solo LLM | Permite medir el aporte del LLM y degradar con control si el servicio falla |
| D7 | LLM-as-a-judge con rúbrica 0–4 y structured output, solo en dimensiones aplicables | Puntaje global | Evita promediar nulos y ocultar fallas (sesión 9) |
| D8 | Verificación numérica de la salida | Confiar en el prompt | Las cifras son el riesgo principal en banca |
| D9 | Event loop persistente para el cliente LLM | `asyncio.run` por turno | Error real observado: "Event loop is closed" en el segundo turno |
| D10 | (v1.2) Herramientas publicadas en un servidor MCP (FastMCP) y consumidas por el copiloto vía MCP; la política determinista sigue decidiendo qué herramienta llamar | Dejar que el LLM elija herramientas por MCP de forma autónoma (`MCPStreamableHTTPTool`) | Interoperabilidad estándar (sesión 5) sin perder control: la allowlist se aplica antes de la llamada y el ruteo sigue siendo auditable |
| D11 | (v1.2) Trazas en Foundry Tracing con `use_microsoft_opentelemetry` y copia local | Solo JSONL local | Alinear con la sesión 11 y tener la vista de trazas del portal para la sustentación |
| D12 | (v1.3) Frontend propio: API FastAPI (`POST /api/chat`) + chat web estilo mensajería que muestra solo la respuesta; se retira la app Streamlit | Mantener Streamlit con métricas y paneles debajo de cada respuesta | El usuario final no necesita ver métricas; la telemetría completa ya está en Foundry Tracing, así que la interfaz queda limpia y presentable |

## Errores encontrados y correcciones

### v0.x (desarrollo)

| Error | Causa | Corrección |
|---|---|---|
| La primera consulta siempre derivaba al asesor | La construcción del índice superaba el timeout de 8 s de la herramienta | Precarga del índice al crear el copiloto |
| El router LLM caía siempre al respaldo por reglas desde el segundo turno | Cliente asíncrono ligado a un event loop cerrado | `aio.py` con un loop persistente en un hilo |
| "¿Cuál es el plazo máximo para responder un reclamo?" pedía aclarar el producto | "plazo máximo" se interpretó como dato de tarifario | Los temas de procedimiento sin producto se envían a RAG |

### v1.0 → v1.1 (análisis de errores de la evaluación con LLM)

| Caso | Síntoma en v1.0 | Causa raíz | Corrección en v1.1 |
|---|---|---|---|
| GT-011 | Derivó al asesor una pregunta sobre prepagos que sí tenía respuesta | La consulta reescrita por el router y el boost de producto desplazaron el documento de procedimiento; relevancia máxima 0.42 < 0.45 | Recuperación **multi-consulta** (consulta reescrita + consulta original) |
| GT-024 | "¿Qué tarjetas de crédito ofrecen?" listó créditos | La categoría tomaba la última palabra coincidente ("crédito") | Se toma la primera categoría mencionada |
| GT-046 | Monto fuera de rango → derivación en lugar de explicar el límite | El redactor marcó `[SIN_INFORMACION]` ante el error de validación | Un error de validación de una herramienta se explica, no se deriva |
| GT-035 | "Tipo de cambio" se rechazó como fuera de alcance | El router LLM confundió "sin información" con "no bancario" | Instrucción explícita en el prompt del router |
| GT-019, GT-023, GT-045 | Aviso de "cifras no verificadas" | El LLM calculaba cifras derivadas (sumas, equivalencias) | Regla en el prompt: no calcular cifras nuevas |
| GT-028 | Aviso de cifras no verificadas en una aclaración | La aclaración no se incluía como evidencia | La aclaración se agrega a la evidencia |
| GT-013, GT-015, GT-029 | Cobertura de hechos clave 0 con respuesta correcta | El LLM escribió "24,9 %" (coma decimal) | Normalización de coma decimal en la evaluación + punto decimal en el prompt |
| GT-007, GT-009 | El juez bajó groundedness de respuestas fieles | El juez recibía fragmentos recortados a 400 caracteres | El juez recibe el fragmento completo |
| GT-029 | El juez penalizó no responder el turno anterior | Rúbrica ambigua en multi-turno | El juez evalúa solo la respuesta al último mensaje |

### v1.1 → v1.2 (herramientas vía MCP)

| Cambio | Motivo | Verificación |
|---|---|---|
| Nuevo `src/copiloto/mcp_server.py`: servidor FastMCP con las 7 herramientas y su JSON Schema | Alinear con la sesión 5 (MCP) e interoperabilidad: otros agentes pueden reutilizar las herramientas | `tools/list` devuelve las 7 herramientas, en memoria y por Streamable HTTP (puerto 8002) |
| `run_tool` invoca las herramientas con un cliente MCP (`TOOLS_TRANSPORT=mcp`, por defecto); la allowlist se aplica antes de la llamada | Mantener el control determinista y la auditabilidad | Una herramienta fuera de la allowlist se rechaza sin llegar al servidor |
| Los errores de validación de la API viajan como error MCP y se explican al usuario | Mismo comportamiento que v1.1 (GT-046) | GT-046 sigue correcto |
| El primer handshake MCP se hace al crear el copiloto | La primera llamada costaba ~2.6 s (carga del módulo) | Sin timeouts en la primera consulta |
| Trazas y app muestran el transporte (`vía MCP`) de cada herramienta | Transparencia | Visible en el expander de herramientas |

Resultado: evaluación completa sin regresión en las métricas deterministas; sobrecosto de ~18 ms por llamada a la API (ver `docs/05_evaluacion.md`).

### v1.2: tracing en Foundry

| Cambio | Motivo | Verificación |
|---|---|---|
| `observability.py` usa `use_microsoft_opentelemetry` con Azure Monitor, igual que la sesión 11; la connection string se obtiene con `az login` del recurso `insightscourse` | En el curso las trazas se centralizan en Foundry | Consulta KQL: la traza de una consulta contiene los 10 pasos del pipeline, `invoke_agent`, `chat gpt-5.6-luna`, `tools/call` y la llamada HTTP a la API |
| Instrumentación de Agent Framework con identidad `copiloto-bancario` y atributos `gen_ai.agent.*` en el span raíz | Que Foundry agrupe las trazas por agente | `insightscourse` está conectado al proyecto `afdscpc01` (conexión AppInsights) |
| Los logs locales (`otel_spans.jsonl`, `runs.jsonl`) se mantienen | Evidencia reproducible sin portal y base de la evaluación | Se siguen escribiendo en cada turno |
| Si falla la autenticación, se sigue solo con trazas locales | Que la demo no dependa del portal | Mensaje en consola y estado visible en la app |

Resultados comparados: ver `docs/05_evaluacion.md`.

### v1.3: frontend web y limpieza

- Nuevo frontend en `app/web/` (FastAPI + HTML/CSS/JS): sesiones con memoria, preguntas sugeridas, fuentes como etiquetas, rechazos y derivaciones marcados. Probado con simulación, seguimiento ("¿y si fuera a 36 meses?") y transferencia (derivada a asesor); las consultas siguen registrándose en Foundry y en `logs/`.
- Se eliminó `app/streamlit_app.py` y la dependencia `streamlit`, junto con código sin uso (`load_runs`, `TOOL_DESCRIPTIONS`, `_round_up` e imports sobrantes). La evaluación (`eval/evaluate.py`) no cambia.
