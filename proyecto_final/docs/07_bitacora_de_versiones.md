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

### v1.3: consultas por una familia de productos sin especificar

- **Error reportado en pruebas de usuario:** "quiero sacar una tarjeta de credito" terminaba en derivación con ticket. Causas: (1) sin producto explícito se buscaba sin foco y volvían secciones irrelevantes (disposición de efectivo, reposición); (2) no se consultaba la API, así que faltaban ingreso mínimo, TEA y membresía; (3) el filtro por producto del buscador era solo un *boost* ×1.35 y la ficha de Platinum nunca entraba al top-k.
- **Corrección:** si la consulta nombra una familia corta (≤ 3 productos, p. ej. tarjetas) y no pide un dato puntual, el router arma un plan de opciones: una búsqueda estricta por producto (`solo_productos=True`, nuevo parámetro de `buscar_documentos`) más `consultar_producto` de cada uno. La respuesta presenta las opciones y pregunta cuál interesa; un seguimiento corto ("la platinum") detalla la elegida. Las preguntas por un dato puntual ("¿cuál es la TEA de la tarjeta?") siguen pidiendo aclaración, como exige el ground truth (GT-027/GT-032).
- **Regresión:** evaluación completa con LLM y juez, 47/47 en acción, intención, herramientas y parámetros; 0 % de cifras no sustentadas; Hit@4 100 %; juez 31 aprobar / 1 revisar / 0 rechazar. Una corrida intermedia falló 2 casos (GT-009, GT-010) por variación en la reescritura de la consulta del router LLM; al repetirlos pasaron, y la corrida final fue limpia. Resultados anteriores en `reports/v1.2/`.

### v1.4: catálogo de 11 tarjetas de crédito

- **Pedido:** integrar el corpus de tarjetas (16 documentos sobre 11 tarjetas) sin duplicar información.
- **Integración:** `data/fuentes/importar_corpus_tarjetas.py` adapta el corpus original (`data/fuentes/corpus_tarjetas_v2`) a Banco Aurora y al formato del índice: front matter, una sección por tarjeta en la ficha técnica, una por pregunta en el FAQ y el glosario agrupado por inicial. Quedan 16 documentos `TC-01` a `TC-16` (ficha, tarifario, contrato, solicitudes, operaciones, facturación, beneficios, seguridad, reclamos, políticas, canales, financiamiento, mora, excepciones, FAQ y glosario).
- **Duplicados eliminados:** se borraron `PROD-TC-001` (Clásica) y `PROD-TC-002` (Platinum) y sus entradas en la API, que contradecían el nuevo tarifario. `PROC-TAR-001` queda solo para tarjetas de débito y `PROC-REC-001` / `POL-SEC-001` remiten a los manuales de tarjetas de crédito. El límite de endeudamiento del corpus nuevo (50 %) se alineó con la política general `POL-EVA-001` (40 %).
- **API:** `productos.json` (tarifario 2026-12) trae las 11 tarjetas con tasas, comisiones, requisitos y beneficios.
- **Router:** reconoce las tarjetas por segmento, marca y LATAM Pass ("Visa Oro" es una sola; "la Platinum" puede ser Visa o Amex y se responden ambas). Las preguntas generales ("quiero sacar una tarjeta", "¿qué tarjetas no cobran membresía?") se responden con el cuadro comparativo y el FAQ, sin derivar. Un dato puntual sin tarjeta ("¿cuál es la TEA de la tarjeta?") sigue pidiendo aclaración.
- **Recuperación:** las secciones de un documento que nombran una tarjeta se etiquetan con esa tarjeta; los ids de producto se comparan exactos (`visa_clasica` ≠ `visa_clasica_latam`); el pozo de candidatos por recuperador sube de 20 a 60 porque el corpus casi se duplicó (con 20, el procedimiento de prepagos quedaba fuera ante los manuales nuevos).
- **Ground truth:** 52 casos. Se actualizaron los 6 casos de tarjetas (GT-014, 016, 018, 024, 027, 032), se añadieron 5 (GT-048 a GT-052) y GT-033 pasó a preguntar por la dirección de una agencia, porque el manual de canales ya trae el horario general.
- **Regresión:** 51/52 en acción con LLM y juez (34 aprobar / 2 revisar / 1 rechazar), 0 % de cifras no sustentadas, Hit@4 95 %. Falla GT-010 (deriva en vez de citar la política de capacidad de pago). En la corrida intermedia también salían "Puntos Horizonte" en la API (corregido) y el juez veía solo 1,500 caracteres de cada herramienta, insuficiente para comparar dos tarjetas (ampliado a 4,000). Detalle en `docs/05`.

### v1.5: cómo solicitar una tarjeta y respuesta empática

- **Error reportado en pruebas de usuario:** "¿cómo puedo sacar una tarjeta de crédito Visa Light?" terminaba en derivación: el manual de solicitudes solo listaba los canales en tres líneas, y el nombre de la tarjeta hacía que la búsqueda trajera su ficha y su FAQ, no el procedimiento (que es común a todas las tarjetas).
- **Documentación (sin duplicar):** en `TC-04-MAN-SOLICITUDES` se agregaron las secciones "Pasos para sacar o solicitar una tarjeta de crédito" (requisitos comunes, documentos por tipo de trabajador, canal, validación, respuesta y entrega), los pasos por App o banca web, por agencia y por oferta preaprobada, y el seguimiento de la solicitud. Los requisitos comunes y la tabla de documentos se movieron dentro de los pasos en lugar de repetirse; la tabla de requisitos por tarjeta y los horarios del manual de canales quedan donde estaban y se referencian. El cambio se hizo en la fuente (`data/fuentes/corpus_tarjetas_v2`) y se regeneró con el script de importación. El índice pasa a 239 fragmentos.
- **Router:** si la consulta pregunta cómo, dónde o con qué documentos sacar o solicitar una tarjeta, agrega una búsqueda fija de los pasos de solicitud (3 fragmentos) a la búsqueda propia de la tarjeta.
- **Respuesta empática:** cuando no hay información suficiente, el redactor reconoce lo que la persona necesita y dice en primera persona qué no puede confirmar, sin frases técnicas como "los documentos no indican". El cierre dice que la consulta se registró con un asesor (con el número de ticket) y ofrece la banca telefónica o una agencia. Nueva regla del redactor: si la respuesta depende de un dato del cliente (por ejemplo, si es independiente de cuarta o tercera categoría), responde con las alternativas y pregunta, sin derivar.
- **Ground truth:** 54 casos (GT-053 y GT-054).
- **Regresión:** 54/54 en acción con LLM y juez (38 aprobar / 1 revisar / 0 rechazar), 0 % de cifras no sustentadas, Hit@4 100 %. Detalle en `docs/05`.
