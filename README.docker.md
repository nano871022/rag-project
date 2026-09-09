# Guía de Uso con Docker (Ingesta y Agente)

Este proyecto incluye soporte completo para ejecutarse utilizando **Docker** y **Docker Compose**. Esto permite levantar Qdrant, ejecutar el proceso de ingesta (descarga e indexación de repositorios) y conectarse al Agente interactivo a través de la consola de manera aislada y reproducible.

---

## Estructura de Docker

Se han añadido los siguientes archivos al proyecto:
1. **[`Dockerfile.ingest`](file:///c:/Users/Alejo/workspace/projects/RAG-finances/Dockerfile.ingest)**: Configura el entorno de Python 3.12, instala `git` y `uv`, descarga de manera anticipada el modelo de embeddings para cachearlo en la imagen, y ejecuta la tubería de ingesta (`parse_repo.py` + `embed_and_store.py`).
2. **[`Dockerfile.agent`](file:///c:/Users/Alejo/workspace/projects/RAG-finances/Dockerfile.agent)**: Configura el entorno para el agente interactivo, descarga los modelos de embeddings y reranking para cachearlos, y expone el bucle principal del chat (`agents/main_loop.py`).
3. **[`docker-compose.yml`](file:///c:/Users/Alejo/workspace/projects/RAG-finances/docker-compose.yml)**: Define y conecta los servicios `qdrant`, `ingest` y `agent`, configurando volúmenes compartidos y la red.

---

## Requisitos Previos

1. Tener instalado **Docker** y **Docker Compose** (por ejemplo, Docker Desktop en Windows).
2. Tener corriendo un LLM local (ej. **LM Studio**) configurado para aceptar conexiones de red (puerto `1234` de manera predeterminada).

> [!IMPORTANT]
> **Conexión al LLM (LM Studio) desde Docker**:
> Los contenedores corren en su propia red. Para que puedan comunicarse con LM Studio en tu máquina local (host), la URL está preconfigurada en el `docker-compose.yml` como `http://host.docker.internal:1234/v1`.
> *Asegúrate de que en LM Studio el servidor local esté encendido.*

---

## Configuración de Repositorios

Los repositorios que deseas indexar se configuran en el archivo [`config/repos.yaml`](file:///c:/Users/Alejo/workspace/projects/RAG-finances/config/repos.yaml).

La carpeta local `./repos` dentro del proyecto se monta automáticamente en el directorio `/repos` de los contenedores:
- Si configuras repositorios con un atributo `url` (ej. `url: https://github.com/usuario/mi-repo`), el contenedor **los clonará automáticamente** dentro de la carpeta local `./repos/` si no existen.
- Si prefieres usar repositorios locales de tu máquina, simplemente colócalos/clónalos dentro del directorio `./repos/` de tu máquina y agrégalos a [`config/repos.yaml`](file:///c:/Users/Alejo/workspace/projects/RAG-finances/config/repos.yaml) sin URL o con el nombre coincidente.

---

## Instrucciones de Ejecución

### 1. Construir las imágenes
Construye las imágenes personalizadas de ingesta y agente:
```bash
docker compose build
```

### 2. Iniciar la Base de Datos Qdrant
Inicia la base de datos de vectores en segundo plano:
```bash
docker compose up -d qdrant
```
*Puedes acceder al Dashboard de Qdrant en tu navegador web en: http://localhost:6333/dashboard*

### 3. Ejecutar la Ingesta (Indexación)
Para descargar los repositorios declarados, parsear su código fuente y cargarlos vectorizados en Qdrant, ejecuta:
```bash
docker compose run --rm ingest
```
Este contenedor se detendrá automáticamente cuando complete el proceso de indexación. Verás los logs de clonado, análisis de AST con Tree-sitter, embeddings y la carga a Qdrant.

### 4. Conectarse al Agente Interactivo (Consola)
Para iniciar la sesión de chat interactiva con el agente (quien tiene acceso al servidor de herramientas MCP para buscar código en Qdrant y leer los repositorios), ejecuta:
```bash
docker compose run --rm agent
```
Esto abrirá una interfaz de consola interactiva en tu terminal donde podrás hacer preguntas sobre el código indexado y recibir respuestas enriquecidas basadas en los repositorios.

Para salir del chat, simplemente escribe `exit`, `quit` o `salir`.

---

## Solución de Problemas (Troubleshooting)

* **Error de conexión con LM Studio (`ConnectionRefusedError` o similar)**:
  Asegúrate de que el servidor local de LM Studio esté encendido. Si estás en Windows/macOS, `host.docker.internal` debería funcionar de forma nativa. Si estás en Linux y `host.docker.internal` no se resuelve, comprueba que la IP de tu host esté configurada correctamente en la variable `LMSTUDIO_BASE_URL` del archivo `docker-compose.yml`.
* **Los cambios de memoria del agente no se guardan**:
  El archivo `memory.json` está montado como un volumen directo en el contenedor para que tu historial y memoria a largo plazo persistan entre reinicios del contenedor del agente.
