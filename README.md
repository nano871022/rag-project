# RAG-Finances Project

## Project Overview

This project implements a Retrieval-Augmented Generation (RAG) system focused on financial information. The RAG architecture combines retrieval of relevant financial documents with generative models to provide accurate, context-aware financial insights.

## Project Structure

- `source/`: Contains the main source code and project components
- `venv/`: Virtual environment for Python dependencies

## Features

- Document retrieval system for financial data
- Generative model for financial analysis
- Context-aware responses to financial queries

## Getting Started

1. Clone the repository or download the project
2. Install dependencies using the virtual environment
3. Run the application

## Installation

```bash
# Activate virtual environment
source venv/Scripts/activate

# Install dependencies
pip install -r requirements.txt
```

## Usage

```bash
# Run the RAG system
python main.py
```

## Contributing

Feel free to contribute to this project by submitting issues, feature requests, or pull requests.

## License

This project is licensed under the MIT License.

## Contact

For questions or feedback, please contact the project maintainers.

# RAG de Código - [Nombre de la compañía]

## Qué es esto
Sistema de búsqueda semántica sobre los 20 repos de GitHub, Confluence y Jira,
accesible desde LM Studio vía un servidor MCP.

## Instalación (primera vez)
1. Clonar este repositorio
2. `python3 -m venv venv && source venv/bin/activate`
3. `pip install -r requirements.txt`
4. Levantar Qdrant: `python3 ingest/start_qdrant.py`
5. Configurar `repos.yaml` con los repos a indexar
6. Correr `python3 ingest/actualizar_todo.py` (primera carga completa)

## Agregar un repo nuevo
1. Agrega una entrada en `repos.yaml`
2. Corre `python3 ingest/actualizar_todo.py`

## Conectar a LM Studio
[pasos de la Fase 6, con capturas si es posible]

## Troubleshooting
- El modelo no usa las tools → revisa que el modelo cargado soporte tool-calling (ver Fase 1)
- Búsquedas devuelven resultados irrelevantes → revisa si la colección de Qdrant tiene el conteo esperado de puntos
- ...