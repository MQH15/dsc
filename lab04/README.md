# Proyecto Integrador - Laboratorio 4

**Programa:** Data Scientist Cognitive  
**Proyecto:** Copiloto Cognitivo de Asistencia Bancaria: tarjetas de crédito de Banco Horizonte (entidad ficticia)

Este laboratorio agrega **Tools simuladas** al agente que viene del Laboratorio 3 y prueba el agente completo en un
solo chat: system prompt, memoria por sesión, compactación, RAG sobre ChromaDB y Tools. Las Tools se implementan con
**Microsoft Agent Framework** (`@tool`) como funciones Python sobre un JSON local; no se conectan a sistemas, bancos ni
APIs reales. La autenticación usa **Microsoft Entra ID** (`DefaultAzureCredential`), sin API keys.

Los datos son completamente sintéticos y están destinados únicamente a prácticas académicas.

## Cambio de caso desde este laboratorio

El Laboratorio 3 que está en `main` (`lab03/`) es de **crédito hipotecario**. Desde este laboratorio el equipo
continúa con un caso común: **tarjetas de crédito de Banco Horizonte**. Ya contaba con datos maestros, un corpus
documental validado, ground truth, Tools diseñadas y un plan hasta la sustentación. Los `lab01`–`lab03` de `main` se
mantienen como entregas históricas y no se modifican.

El agente de este laboratorio **continúa el de los Labs 2 y 3 del integrante `Carlostd97`** (mismo system prompt
versionado, memoria, `SummarizationStrategy` y RAG del caso tarjetas). Esos dos labs van incluidos en
`labs_anteriores/` para que este laboratorio sea **autocontenido y ejecutable**: el notebook valida sus resultados en
la sección 1 y compara el prompt v1.1 (Lab 3) con el v1.2 (este lab).

## Contenido del laboratorio

- Validación del agente anterior (Labs 2 y 3) y reconstrucción local de la base de conocimiento en ChromaDB.
- Diseño de 5 Tools con nombre y propósito, entradas, salidas, validaciones y datos o lógica.
- Ejemplo guiado `weather_tool` (no cuenta como Tool del proyecto).
- Implementación de las Tools, con la función pura separada del wrapper `@tool`:
  - `buscar_documentos`: el RAG del Lab 3 convertido en Tool.
  - `listar_tarjetas`, `consultar_caracteristicas`, `evaluar_elegibilidad` y `simular_cuotas`: API **simulada** sobre
    `datos/productos_tarjetas.json`, generado desde `proyecto/datos-maestros.yaml`.
- 3 pruebas individuales por Tool (válida, inválida, inexistente o límite), 15 en total, con su evaluación.
- Integración de las Tools al agente existente con el system prompt v1.2 (cuándo usar cada Tool y cuándo el RAG; no
  presentar resultados simulados como reales).
- Chat general en una sola sesión: RAG con fuente, Tools, memoria, compactación, dato inexistente y fuera de alcance,
  con evidencia de las tool calls.
- Extra: los 10 casos semilla del ground truth de punta a punta.
- Aplicación al Proyecto Integrador y reflexión final.

## Archivos principales

```text
lab04/
├── 01_tools_copiloto_tarjetas.ipynb      # Desarrollo completo del laboratorio
├── copiloto/api_productos/api.py         # Tools simuladas: funciones puras + wrappers @tool
├── prompts/copiloto_v1.2.md              # System prompt v1.2 (lo genera el notebook)
├── datos/
│   ├── productos_tarjetas.json           # Catálogo de la API simulada (lo genera el notebook)
│   ├── pruebas_tools.json                # 15 pruebas: 3 por Tool
│   ├── chat_integral.json                # 9 turnos del chat general (una sesión)
│   └── verificacion_ground_truth.json    # Tools, hechos y fuentes esperados de los 10 casos semilla
├── proyecto/
│   ├── datos-maestros.yaml               # Única fuente de tasas, comisiones y requisitos ficticios
│   ├── corpus/                           # Fichas, tarifarios, procedimientos y políticas (Markdown) + manifest
│   └── ground-truth/ground_truth.jsonl   # 10 casos semilla
├── labs_anteriores/
│   ├── lab02-agente-memoria-compactacion/  # Agente, memoria y compactación (Lab 2)
│   └── lab03-rag-chromadb/                 # RAG con ChromaDB (Lab 3)
├── outputs/                              # Evidencias en JSON (pruebas, chat con tool calls, casos semilla…)
├── .env.example                          # Plantilla de variables de entorno (solo nombres)
├── requirements.txt
└── README.md
```

La base de ChromaDB (`chroma_proyecto/`) **no se versiona**: el notebook la reconstruye desde `proyecto/corpus/` al
ejecutarse. Si la colección ya está completa, no recalcula los embeddings.

## Tecnologías

- Python y Jupyter Notebook
- Microsoft Agent Framework (`Agent`, `@tool`, `SummarizationStrategy`)
- Microsoft Foundry: LLM `gpt-5.6-luna` y embeddings `text-embedding-3-small`
- Microsoft Entra ID con `DefaultAzureCredential`
- ChromaDB local
- Funciones Python y JSON local para las Tools simuladas

## Cómo ejecutarlo

1. Desde la carpeta `lab04/`, instalar las dependencias (Python 3.11+):
   ```bash
   pip install -r requirements.txt
   ```
2. Iniciar sesión en Azure con la cuenta del curso: `az login` (no se usan API keys).
3. Copiar `.env.example` a `.env` en `lab04/` y completar los **valores** de configuración: endpoint de Foundry,
   deployment del modelo y deployment de embeddings. El `.env` no se sube.
4. Abrir `01_tools_copiloto_tarjetas.ipynb` con un kernel que tenga estas dependencias y ejecutar *Restart & Run All*
   **desde la carpeta `lab04/`**, o desde la terminal:
   ```bash
   jupyter nbconvert --to notebook --execute --inplace 01_tools_copiloto_tarjetas.ipynb --ExecutePreprocessor.timeout=900
   ```
   Tarda unos minutos: hace ~25 turnos del agente, con varias llamadas al LLM por turno.

Todas las rutas son relativas a `lab04/`. Ante un 401/403, el notebook registra el error en
`outputs/errores_azure.json` y no intenta cambiar permisos.

## Resultados de la ejecución guardada

- 15/15 pruebas de Tools correctas.
- Checkpoint de integración: lo documental va por `buscar_documentos` y lo simulado, por las Tools de la API.
- Chat general: las 6 pruebas cumplen en una sola sesión. La compactación se ejecuta en los turnos 7 a 9 y el perfil
  del cliente se conserva en el resumen.
- Casos semilla: GT-003, GT-004 y GT-006 llaman a las Tools correctas, y GT-001, GT-005 y GT-009 citan las fuentes
  correctas.
- **Los resultados no son deterministas.** Con el mismo prompt v1.2 se observaron entre 7/10 y 10/10 casos semilla
  correctos según la corrida. El valor de la ejecución guardada está en la salida del notebook, y el análisis de los
  fallos, en su sección Extra.

## Reglas cumplidas

- Sin API keys, contraseñas ni tokens: Entra ID con `DefaultAzureCredential`; el `.env` contiene solo configuración.
- Datos 100 % sintéticos: Banco Horizonte e identificadores `HZ-TC-*` son ficticios; no hay clientes, productos ni
  transacciones reales.
- Las Tools simulan operaciones con funciones Python y JSON local; ChromaDB corre localmente y solo el LLM y los
  embeddings usan Azure.
- No se modifican roles, permisos, redes ni políticas de los recursos compartidos. La colección de ChromaDB usa el
  prefijo `ctd-`.

## Notas

- Los notebooks de `labs_anteriores/` se incluyen con los outputs de su propia ejecución, como evidencia del agente
  que se continúa. Este laboratorio lee sus resultados y su prompt; no necesita volver a ejecutarlos. La validación del
  Lab 1 que hace el Lab 2 se refiere al Lab 1 del caso tarjetas, que no está incluido.
- Las menciones a `proyecto/PLAN.md`, `proyecto/bitacora.md` y `course/` dentro de los notebooks remiten al espacio
  de trabajo del proyecto (plan de fases, registro de decisiones y material del curso), que no forma parte de esta
  entrega.
