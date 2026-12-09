# Proyecto Integrador - Laboratorio 6

**Programa:** Data Scientist Cognitive  
**Proyecto:** Copiloto Cognitivo de Asistencia Bancaria: tarjetas de crédito de Banco Horizonte (entidad ficticia)  
**Tema:** Monitoreo y trazabilidad del agente con OpenTelemetry y Application Insights

Este laboratorio agrega **spans de OpenTelemetry** al **mismo agente** de los Labs 4 y 5 y envía sus trazas al
Application Insights compartido del curso (`insightscourse`). Se registran entradas, salidas, latencias, tokens y
errores del **agente**, de las **5 Tools** y del **RAG**. No se crea otro agente, no se rehace el RAG y no se despliegan
recursos. Autenticación con **Microsoft Entra ID** (`az login` + `DefaultAzureCredential`), sin API keys.

Los datos son completamente sintéticos y están destinados únicamente a prácticas académicas.

## Qué se instrumentó (dentro de las funciones que ya existían)

| Span | Dónde | Qué registra |
|---|---|---|
| `agent.execution` | `ejecutar_agente()` en el notebook | agente, equipo, modelo, versión de prompt, pregunta, respuesta, Tools ejecutadas, duración, estado, tokens de entrada/salida/total, excepciones |
| `tool.<nombre>` | `copiloto/api_productos/api.py::_ejecutar` (4 Tools) y `copiloto/rag/tool_rag.py::buscar_documentos` | nombre, parámetros (`tool.input.*`), salida recortada, tamaño, estado del contrato, cantidad de resultados, duración, estado, excepciones |
| `rag.retrieval` | `copiloto/rag/tool_rag.py::recuperar_fragmentos` | consulta, ChromaDB, colección, modelo de embeddings, filtros, `top_k`, IDs, fuentes, contenido recortado, distancias, similitudes (promedio y máxima), cantidad, duración, estado |
| `agent.compaction` (extra) | `copiloto/agente/copiloto.py::EstrategiaObservable.__call__` | mensajes antes/enviados, si se resumió el historial, duración |
| `agent.conversation` (prueba 4) | notebook | agrupa los 9 turnos de una misma sesión en una sola traza |

Además se activan los spans automáticos de Microsoft Agent Framework (`invoke_agent`, `chat gpt-5.6-luna`,
`execute_tool`). `copiloto/telemetria.py` solo tiene el tracer y los atributos comunes (`gen_ai.agent.name`,
`course.team`); la configuración de clase (`use_microsoft_opentelemetry`) se ejecuta una sola vez en el notebook.

## Contenido del notebook `01_monitoreo_copiloto_app_insights.ipynb`

1. Validación del laboratorio anterior (prompt, memoria, compactación, RAG, Tools y evaluación del Lab 5) y repetición
   de las 15 pruebas de Tools con la instrumentación activa.
2. Configuración de monitoreo de clase y `registrar_tokens`.
3. Ejemplo de clima: solo lectura.
4. Instrumentación del Copiloto y función `ejecutar_agente()`.
5. Las 4 pruebas obligatorias (Agente, RAG, Tool y Flujo integrado) con pregunta, respuesta, spans y Trace ID.
6. Verificación en Application Insights con KQL (los spans ya ingeridos y sus `customDimensions`).
7. Análisis de latencia, documentación de las pruebas, respuesta a la pregunta del lab y capturas.

## Archivos principales

```text
lab06/
├── 01_monitoreo_copiloto_app_insights.ipynb   # Desarrollo completo del laboratorio (ejecutado)
├── copiloto/
│   ├── telemetria.py                          # Tracer y atributos comunes (Lab 6)
│   ├── agente/copiloto.py                     # Agente del Lab 4/5 + span agent.compaction
│   ├── rag/tool_rag.py                        # buscar_documentos + spans tool.buscar_documentos y rag.retrieval
│   ├── rag/indice.py                          # Base de conocimiento ChromaDB (sin cambios)
│   └── api_productos/api.py                   # 4 Tools simuladas + span tool.<nombre>
├── proyecto/                                  # Datos maestros, corpus y ground truth (sin cambios)
├── labs_anteriores/
│   ├── lab04-tools-simuladas/                 # Prompt v1.2, catálogo, pruebas y chat integral
│   └── lab05-llm-judge/                       # Notebook y outputs del Lab 5 (validación)
├── outputs/
│   ├── validacion_lab5.json                   # Checkpoint 1
│   ├── pruebas_lab6.json                      # Las 4 pruebas: pregunta, respuesta, Trace ID, tools, tokens, latencias
│   ├── spans_lab6.json                        # Copia local de todos los spans de las 4 trazas
│   └── app_insights_spans_lab6.csv            # Lo que devolvió Application Insights (KQL) para esas trazas
├── capturas/                                  # Capturas del portal de Application Insights
├── .env.example                               # Plantilla (solo nombres de variables)
├── requirements.txt
└── README.md
```

La base de ChromaDB (`chroma_proyecto/`), el `.env` y el entorno virtual no se entregan.

## Cómo ejecutarlo

1. Desde `lab06/`, con Python 3.11: `pip install -r requirements.txt`.
2. `az login` con la cuenta del curso.
3. Copiar `.env.example` a `.env` y completar los valores (endpoint y deployments de Foundry y las 3 variables
   `INSIGHTS_*` del recurso compartido).
4. Abrir el notebook y ejecutar *Restart & Run All* desde `lab06/`, o:
   ```bash
   jupyter nbconvert --to notebook --execute --inplace 01_monitoreo_copiloto_app_insights.ipynb --ExecutePreprocessor.timeout=1800
   ```
   La configuración de OpenTelemetry se hace una vez por kernel: si se ejecutó antes, reiniciar el kernel.
5. En Azure Portal: `insightscourse` → **Investigar** → **Agents** → *Filter by agent* = `CopilotoTarjetasHorizonte`.

## Reglas cumplidas

- Sin API keys ni secretos en el notebook; el `.env` no se entrega.
- Solo información sintética en la telemetría; los chunks y salidas se recortan (600 y 1200 caracteres).
- No se modifica el recurso compartido ni sus permisos: la consulta KQL es de solo lectura.
- El agente, el RAG y las Tools conservan su lógica y contrato: las 15 pruebas de Tools del Lab 4/5 vuelven a pasar.
