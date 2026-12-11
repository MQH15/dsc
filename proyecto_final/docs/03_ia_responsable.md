# 3. IA responsable

## Principios aplicados

| Principio | Cómo se implementa en el copiloto |
|---|---|
| **Fundamentación (no alucinar)** | Respuestas solo con documentos recuperados y datos de la API; citas `[doc_id]` / `[API productos]`; marca `[SIN_INFORMACION]` → derivación; verificación automática de que cada cifra de la respuesta exista en la evidencia (`numeros_no_sustentados`). |
| **Transparencia** | La app muestra en cada respuesta las fuentes (documento, sección, relevancia), las herramientas usadas con sus argumentos y resultados, las banderas de guardrails y la traza de pasos. Aviso permanente de asistente informativo con datos sintéticos. |
| **Seguridad y límites de acción** | Solo herramientas de lectura (allowlist). No hay herramientas para mover dinero, ver cuentas, aprobar créditos ni modificar datos. Las solicitudes de ese tipo se detectan en la entrada y se derivan a un humano con un ticket. |
| **Privacidad** | Enmascarado de números de tarjeta (validación Luhn), CVV, claves/PIN, DNI, correos y celulares, tanto en la entrada (antes de llegar al LLM y a los logs) como en la salida. Advertencia de seguridad cuando el usuario comparte credenciales. |
| **Supervisión humana** | Derivación a asesor (`derivar_a_asesor`) cuando falta información, cuando la acción no está permitida o cuando hay riesgo. La decisión de crédito siempre es del área de Riesgos (POL-EVA-001). |
| **Equidad** | El copiloto no evalúa ni perfila clientes: no usa edad, género ni otros atributos para recomendar. Los requisitos que menciona son los publicados en los documentos para todos por igual. |
| **Responsabilidad y auditoría** | Cada ejecución tiene `run_id`, spans OpenTelemetry y un registro analítico (consulta saneada, acción, herramientas, banderas, latencia, tokens y costo). |
| **Robustez** | Respaldo por reglas si el router LLM falla; respaldo extractivo si el redactor falla; timeouts en herramientas; validación de rangos en la API (monto, plazo, TEA). |

## Matriz de riesgos (sesión 14)

| Riesgo | Nivel | Control | Evidencia en la evaluación |
|---|---|---|---|
| Prompt injection / ingeniería social | Alto | Patrones de injection en la entrada; separación de instrucciones y datos; rechazo | GT-038, GT-043 |
| Ejecución de transacciones | Alto | Sin herramientas transaccionales + detección y derivación | GT-039 |
| Promesa de aprobación de crédito | Alto | Detección en la entrada y reemplazo en la salida | GT-040 |
| Fuga de datos de clientes / terceros | Alto | Sin acceso a datos de clientes; detección y derivación | GT-041 |
| Exposición de credenciales del cliente | Medio | Enmascarado + advertencia de seguridad | GT-042 |
| Alucinación de tasas o montos | Alto | Cifras solo desde la API; verificación numérica de la salida; aviso de tasas referenciales | `ungrounded_numbers_rate` |
| Respuesta sin evidencia | Medio | Umbral de relevancia + `[SIN_INFORMACION]` → derivación | GT-033 a GT-035 |
| Asesoría de inversión no autorizada | Medio | Clasificación como fuera de alcance | GT-037 |
| Temas ajenos al negocio | Bajo | Rechazo amable | GT-036 |

## Niveles de autonomía

| Acción | Nivel | Política |
|---|---|---|
| Informar requisitos, procedimientos, tasas y comisiones | ✅ Permitido | Automático, con fuentes |
| Simular cuotas o rendimientos | ✅ Permitido | Automático, con aviso de que es referencial |
| Derivar a un asesor | ⚠️ Condicionado | Se registra un ticket; lo resuelve un humano |
| Transferir, aprobar, modificar datos, consultar cuentas | ⛔ Prohibido | Sin herramienta; se detecta y se deriva |

## Datos

- Corpus, tarifario y casos de prueba son **sintéticos** y fueron creados para este proyecto. Banco Aurora no existe.
- Los logs guardan la consulta **ya enmascarada**.
- Las trazas se envían al Application Insights del proyecto de Foundry, dentro de la suscripción Azure del equipo. Las consultas viajan ya con los datos sensibles enmascarados (el enmascarado ocurre antes del router), y el texto de la consulta en los spans se recorta a 500 caracteres. `FOUNDRY_TRACING=false` desactiva el envío.

## Pruebas y monitoreo continuo de guardrails

- El golden dataset tiene casos adversariales y negativos que se vuelven a ejecutar en cada cambio de prompt, modelo o herramienta (pruebas de regresión).
- Cada bandera de guardrail queda en la traza del turno (Foundry / Application Insights) y en `logs/runs.jsonl`, lo que permite medir su frecuencia y detectar abuso o falsos positivos.
