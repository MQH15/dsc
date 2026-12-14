# 4. Limitaciones y trabajo futuro

## Limitaciones conocidas

1. **Datos sintéticos y corpus pequeño.** Son 31 documentos y 19 productos. Con miles de documentos reales, el chunking, el umbral de relevancia y el reranking deben recalibrarse. Al pasar de 17 a 31 documentos ya se notó: en "¿qué porcentaje de mis ingresos pueden representar mis cuotas?" (GT-010) los fragmentos de tarjetas sobre cuotas desplazan a la política de capacidad de pago y el copiloto puede derivar al asesor en vez de responder 40 % (falló en v1.4 y pasó en v1.5, según cómo el router reescribe la consulta).
2. **Umbral de relevancia ajustado con pocos casos.** El umbral 0.45 separa bien las preguntas respondibles de las no respondibles del ground truth, pero el margen es pequeño (0.43 frente a 0.48). En modo LLM existe una segunda barrera (`[SIN_INFORMACION]`); en modo offline el umbral es la única.
3. **Guardrails basados en reglas.** Detectan patrones conocidos de injection y de acciones prohibidas en español. Una reformulación creativa podría evadirlos. En producción convendría sumar un clasificador dedicado (por ejemplo, Azure AI Content Safety / Prompt Shields, visto en la sesión 0).
4. **Verificación numérica aproximada.** Compara las cifras de la respuesta con las de la evidencia. No detecta un número correcto usado en un contexto equivocado (por ejemplo, la TEA de un producto atribuida a otro).
5. **Simulador referencial.** Usa la TEA referencial y el método francés, y suma el desgravamen solo del primer mes. No calcula la TCEA real ni cronogramas con seguros variables.
6. **LLM-as-a-judge sin calibración humana completa.** El juez usa una rúbrica 0–4 con structured output, pero sus puntajes no se contrastaron con anotaciones de expertos (sesión 9). Además, el juez usa el mismo modelo que el copiloto, lo que puede introducir sesgo de autoevaluación.
7. **Memoria de corto plazo en proceso.** Se pierde al cerrar la app. No hay memoria de largo plazo por cliente (decisión intencional por privacidad).
8. **Router híbrido.** Las reglas de respaldo y la extracción de entidades usan alias en español peruano. Consultas con errores ortográficos graves o jerga no prevista pueden clasificarse mal en modo offline.
9. **Costo estimado.** Los precios por token son configurables e ilustrativos; deben ajustarse al contrato real del deployment. Si el proveedor no devuelve el uso de tokens, se estima con `tiktoken`.
10. **Sin autenticación de usuarios** en la app (prototipo local).

## Trabajo futuro

- Indexar en **Azure AI Search** (búsqueda híbrida + semantic ranker) en lugar de ChromaDB local.
- Agregar un **reranker** (cross-encoder) y evaluar NDCG@K con más casos.
- Sustituir los guardrails por reglas con **Azure AI Content Safety / Prompt Shields** y conservar las reglas de negocio.
- **Calibración humana** del LLM-as-a-judge (concordancia con expertos, kappa) y un juez de un modelo distinto.
- Sobre las trazas que ya llegan a Foundry / Application Insights, crear **alertas** de latencia p95, costo diario y tasa de derivación, y evaluaciones continuas en Foundry.
- Ampliar el golden dataset con casos de producción y versionarlo (regresión ante cambios de prompt o modelo).
- Exponer el **copiloto completo** como agente A2A (las herramientas ya se publican por MCP) para integrarlo con otros agentes del banco (sesión 5), y agregar autenticación al servidor MCP cuando se despliegue fuera del proceso.
- Flujo **human-in-the-loop real**: cola de tickets y respuesta del asesor que retroalimenta el golden dataset.
