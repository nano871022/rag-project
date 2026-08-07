# Plan de mejoras para el proyecto Finance

Este documento separa las tareas que un agente autónomo como Jules puede ejecutar de forma independiente y las tareas que deben ser revisadas o aprobadas por un humano.

## 1. Tareas que puede realizar de forma autónoma un agente Jules

### 1.1 Inventario y limpieza de TODOs pendientes
- Objetivo: identificar todos los puntos con TODO, FIXME o Not yet implemented en el proyecto.
- Dónde revisar:
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/dao/implement](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/dao/implement)
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/implement](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/implement)
  - [projects/RAG-finances/repos/finances/CreditCardModule](projects/RAG-finances/repos/finances/CreditCardModule)
- Cómo debe hacerlo:
  1. Buscar patrones TODO, FIXME y Not yet implemented.
  2. Clasificarlos en: triviales, de baja riesgo, de media complejidad y bloqueantes.
  3. Implementar los que sean de baja complejidad y no alteren reglas de negocio.
  4. Dejar comentarios claros donde haya lógica aún pendiente.
- Qué debe realizar:
  - Corregir o reemplazar los TODO que sean implementables con lógica sencilla.
  - Mantener el código compilando.
  - Reportar los casos que requieran decisión de negocio.

### 1.2 Unificar utilidades numéricas repetidas
- Objetivo: reducir duplicación y errores de parsing de valores monetarios.
- Dónde revisar:
  - [projects/RAG-finances/repos/finances/japl-android-finances-core/src/main/java/co/japl/finances/core/utils/NumbersUtil.kt](projects/RAG-finances/repos/finances/japl-android-finances-core/src/main/java/co/japl/finances/core/utils/NumbersUtil.kt)
  - [projects/RAG-finances/repos/finances/ui/src/main/java/co/com/japl/ui/utils](projects/RAG-finances/repos/finances/ui/src/main/java/co/com/japl/ui/utils)
- Cómo debe hacerlo:
  1. Identificar funciones repetidas para convertir y formatear números.
  2. Crear una utilidad compartida centralizada.
  3. Reemplazar usos duplicados por la nueva utilidad.
- Qué debe realizar:
  - Centralizar lógica de parsing.
  - Mantener compatibilidad con los formatos usados hoy.
  - Verificar que la UI siga funcionando con los mismos datos.

### 1.3 Refactorizar el adaptador de integración financiera
- Objetivo: mejorar claridad y separación de responsabilidades.
- Dónde revisar:
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/core/FinancesModuleIntegrationAdapter.kt](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/core/FinancesModuleIntegrationAdapter.kt)
- Cómo debe hacerlo:
  1. Extraer métodos pequeños para cada cálculo financiero.
  2. Separar la obtención de datos de la construcción del resultado final.
  3. Reducir lógica inline y duplicaciones.
- Qué debe realizar:
  - Mejorar legibilidad.
  - Mantener la misma salida de negocio.
  - Añadir comentarios donde haga falta.

### 1.4 Añadir pruebas unitarias para la lógica financiera
- Objetivo: cubrir reglas de cálculo y evitar regresiones.
- Dónde revisar:
  - [projects/RAG-finances/repos/finances/japl-android-finances-core/src/main/java/co/japl/finances/core/usercases](projects/RAG-finances/repos/finances/japl-android-finances-core/src/main/java/co/japl/finances/core/usercases)
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/dao/implement](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/dao/implement)
- Cómo debe hacerlo:
  1. Buscar funciones críticas de negocio.
  2. Crear tests unitarios para casos normales y bordes.
  3. Priorizar funciones de cálculo y persistencia básica.
- Qué debe realizar:
  - Crear tests para cálculos de crédito, pagos y fechas.
  - Ejecutar pruebas y corregir fallos.
  - Reportar cualquier caso ambiguo.

### 1.5 Mejorar manejo de errores y logging básico
- Objetivo: facilitar diagnóstico y reducir fallos silenciosos.
- Dónde revisar:
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/dao/implement](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/dao/implement)
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/core](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services/core)
- Cómo debe hacerlo:
  1. Añadir logs en puntos críticos de acceso a base de datos y operaciones financieras.
  2. Manejar errores con mensajes claros y sin romper el flujo general.
- Qué debe realizar:
  - Mejorar trazabilidad.
  - Evitar excepciones no controladas.

### 1.6 Normalizar nombres y estructura de archivos
- Objetivo: hacer el código más consistente para futuros cambios.
- Dónde revisar:
  - [projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services](projects/RAG-finances/repos/finances/japl-android-finances-services/src/main/java/co/japl/android/finances/services)
  - [projects/RAG-finances/repos/finances/CreditCardModule/src/main/java/co/com/japl/module/creditcard](projects/RAG-finances/repos/finances/CreditCardModule/src/main/java/co/com/japl/module/creditcard)
- Cómo debe hacerlo:
  1. Revisar nombres inconsistentes en clases, métodos y paquetes.
  2. Corregir únicamente cambios de forma que no alteren el comportamiento.
- Qué debe realizar:
  - Mejorar legibilidad del proyecto.
  - Reducir confusión para nuevos desarrolladores.

## 2. Tareas que debe hacer un humano

### 2.1 Aprobar reglas de negocio críticas
- Qué debe hacer el humano:
  - Confirmar cómo deben calcularse intereses, cuotas, pagos recurrentes y deducciones.
  - Decidir qué comportamiento es correcto si un cálculo tiene datos incompletos.
- Por qué es necesario:
  - El agente puede implementar código, pero el negocio debe definir la intención correcta.

### 2.2 Revisar cambios en flujos sensibles
- Qué debe hacer el humano:
  - Validar flujos de crédito, tarjetas de crédito y pagos recurrentes.
  - Confirmar que no se rompieron experiencias de usuario críticas.
- Por qué es necesario:
  - Estos flujos impactan directamente finanzas y deben ser revisados por alguien con contexto de negocio.

### 2.3 Decidir arquitectura de módulos
- Qué debe hacer el humano:
  - Definir si se quiere seguir con la división actual o reorganizarla más agresivamente.
  - Acordar qué lógica debe quedar en core, en services y en UI.
- Por qué es necesario:
  - La arquitectura influye en todo el proyecto y debe ser un acuerdo explícito.

### 2.4 Revisar seguridad y secretos
- Qué debe hacer el humano:
  - Revisar manejo de credenciales, Google API y cualquier secreto en configuración.
  - Confirmar que no se exponen datos sensibles en el repositorio.
- Por qué es necesario:
  - Este tipo de proyecto maneja información financiera y credenciales externas.

### 2.5 Validar pantallas incompletas o no implementadas
- Qué debe hacer el humano:
  - Definir si las pantallas con TODO deben completarse o dejarse como feature futura.
  - Priorizar qué funcionalidades son más importantes para la app.
- Por qué es necesario:
  - El agente puede implementar, pero la prioridad debe venir del dueño del producto.

### 2.6 Revisar pull requests y aceptar cambios
- Qué debe hacer el humano:
  - Revisar cada cambio propuesto por el agente.
  - Aceptar, rechazar o pedir ajustes antes de mergear.
- Por qué es necesario:
  - Un agente puede ejecutar cambios, pero la revisión final sigue siendo responsabilidad humana.

## 3. Prioridad recomendada

### Prioridad alta
1. Limpiar TODOs de DAO y services.
2. Añadir pruebas unitarias para lógica financiera crítica.
3. Refactorizar el adaptador de integración financiera.

### Prioridad media
4. Unificar utilidades numéricas.
5. Mejorar logging y manejo de errores.
6. Normalizar estructura y nombres.

### Prioridad baja
7. Reorganizar módulos UI en profundidad.
8. Mejorar experiencias de pantallas no prioritarias.

## 4. Formato de ejecución recomendado para el agente

El agente debe trabajar en bloques pequeños:
1. Leer contexto del archivo afectado.
2. Implementar un cambio concreto.
3. Ejecutar pruebas o compilación.
4. Reportar los cambios con evidencia.
5. Pedir confirmación si el cambio toca reglas de negocio sensibles.
