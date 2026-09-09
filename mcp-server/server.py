import os
import json
import subprocess
import sys
import yaml
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve().parent
if str(CURRENT_DIR) not in sys.path:
    sys.path.insert(0, str(CURRENT_DIR))

from dependency_discovery import discover_project_modules

from fastmcp import FastMCP
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer, CrossEncoder
from qdrant_client.models import Filter, FieldCondition, MatchValue
from rank_bm25 import BM25Okapi

BASE_DIR = Path(__file__).resolve().parent.parent # Sube a rag_agent_service/
# --- Configuración ---
REPOS_YAML_PATH = BASE_DIR / "config/repos.yaml"
DEFAULT_REPOS_LOCATION = "~/repos"
CHUNKS_JSONL_PATH = BASE_DIR / "data/repo-piloto_chunks.jsonl"
QDRANT_HOST = os.getenv("QDRANT_HOST", "localhost")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
COLLECTION_NAME = "code_java_kotlin"
EMBEDDING_MODEL_NAME = "flax-sentence-embeddings/st-codesearch-distilroberta-base"
RERANKER_MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L-6-v2"
PESO_VECTORIAL = 0.6  # 60% vectorial, 40% BM25 al combinar scores

mcp = FastMCP("Codigo RAG - 20 repos")

# --- Recursos cargados UNA VEZ al iniciar el servidor ---
_modelo_embeddings = SentenceTransformer(EMBEDDING_MODEL_NAME)
_qdrant = QdrantClient(host=QDRANT_HOST, port=QDRANT_PORT)
_reranker = CrossEncoder(RERANKER_MODEL_NAME)


def _cargar_indice_bm25(jsonl_path: Path):
    """Carga todos los chunks en memoria y construye el índice BM25 para búsqueda hibrida."""
    if not os.path.exists(jsonl_path):
        print(f"AVISO: {jsonl_path} no existe. La búsqueda híbrida quedará deshabilitada.")
        return None, []

    chunks = []
    with open(jsonl_path, encoding="utf-8") as f:
        for linea in f:
            chunks.append(json.loads(linea))

    corpus_tokenizado = [c["code"].lower().split() for c in chunks]
    bm25 = BM25Okapi(corpus_tokenizado)
    print(f"Índice BM25 cargado con {len(chunks)} chunks.")
    return bm25, chunks


_bm25, _chunks_bm25 = _cargar_indice_bm25(CHUNKS_JSONL_PATH)


def _expand_path(path_value) -> Path | None:
    """Expande rutas que usan '~' y devuelve un Path absoluto o relativo."""
    if not path_value:
        return None
    return Path(str(path_value)).expanduser()


def _cargar_repos_config() -> dict:
    """Lee repos.yaml y devuelve el contenido completo del archivo de configuración."""
    if not os.path.exists(REPOS_YAML_PATH):
        return {}
    with open(REPOS_YAML_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data or {}


def _cargar_repos_yaml() -> list[dict]:
    """Lee repos.yaml y devuelve la lista de repos con su tipo."""
    return _cargar_repos_config().get("repos", [])


def _resolver_repos_base_dir(repo_data: dict | None = None) -> Path:
    """Resuelve la carpeta base para repos usando el location del YAML, el env o un valor por defecto."""
    config = _cargar_repos_config()
    location_value = None

    if os.getenv("REPOS_LOCATION"):
        location_value = os.getenv("REPOS_LOCATION")
    elif repo_data and repo_data.get("location"):
        location_value = repo_data.get("location")
    elif config.get("location"):
        location_value = config.get("location")
    else:
        location_value = DEFAULT_REPOS_LOCATION

    expanded_path = _expand_path(location_value)
    return expanded_path if expanded_path is not None else Path.home() / "repos"


def _buscar_repo_info(repo: str) -> dict | None:
    """Busca la configuración de un repo por nombre dentro de repos.yaml."""
    for repo_data in _cargar_repos_yaml():
        if repo_data.get("name") == repo:
            return repo_data
    return None


def _ensure_repo_exists(repo: str, repo_data: dict | None = None) -> Path:
    """Devuelve la ruta local del repo y lo clona si aún no existe."""
    repo_dir = _resolver_repos_base_dir(repo_data) / repo
    if repo_dir.exists():
        return repo_dir

    repo_data = repo_data or _buscar_repo_info(repo)
    repo_url = repo_data.get("url") if repo_data else None

    if not repo_url:
        raise FileNotFoundError(
            f"El repo '{repo}' no existe en {_resolver_repos_base_dir(repo_data)} y no tiene URL para clonarlo."
        )

    repo_dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"Clonando '{repo}' en {repo_dir} desde {repo_url}")
    completed = subprocess.run(["git", "clone", repo_url, str(repo_dir)], capture_output=True, text=True)
    if completed.returncode != 0:
        error_text = completed.stderr.strip() or completed.stdout.strip()
        raise RuntimeError(f"No se pudo clonar '{repo}': {error_text}")

    return repo_dir


def _construir_filtro(project_type: str = None, language: str = None, repo: str = None) -> Filter | None:
    """Construye un filtro de Qdrant a partir de los parámetros opcionales."""
    condiciones = []
    if project_type:
        condiciones.append(FieldCondition(key="project_type", match=MatchValue(value=project_type)))
    if language:
        condiciones.append(FieldCondition(key="language", match=MatchValue(value=language)))
    if repo:
        condiciones.append(FieldCondition(key="repo", match=MatchValue(value=repo)))

    if not condiciones:
        return None
    return Filter(must=condiciones)


def _busqueda_vectorial(query: str, filtro, top_k: int):
    """Paso 1: recuperación rápida por embeddings, trayendo mas candidatos de los necesarios."""
    vector = _modelo_embeddings.encode(query).tolist()
    respuesta = _qdrant.query_points(
        collection_name=COLLECTION_NAME,
        query=vector,
        query_filter=filtro,
        limit=top_k,
    )
    return respuesta.points


def _combinar_con_bm25(query: str, candidatos_vectoriales, repo_filter: str = None):
    """Paso 2: combina el score vectorial con BM25 (ayuda a encontrar nombres exactos de metodos/clases)."""
    if _bm25 is None:
        return candidatos_vectoriales

    scores_bm25_todos = _bm25.get_scores(query.lower().split())
    max_bm25 = max(scores_bm25_todos) or 1

    indice_por_clave = {
        c["filepath"] + c["name"]: i for i, c in enumerate(_chunks_bm25)
        if repo_filter is None or c["repo"] == repo_filter
    }

    combinados = []
    for punto in candidatos_vectoriales:
        clave = punto.payload["filepath"] + punto.payload["name"]
        idx = indice_por_clave.get(clave)
        score_bm25_norm = (scores_bm25_todos[idx] / max_bm25) if idx is not None else 0
        score_final = (PESO_VECTORIAL * punto.score) + ((1 - PESO_VECTORIAL) * score_bm25_norm)
        combinados.append((score_final, punto))

    combinados.sort(key=lambda x: x[0], reverse=True)
    return [p for _, p in combinados]


def _rerank(query: str, candidatos, top_k_final: int):
    """Paso 3: el cross-encoder reordena los candidatos combinados y se queda con el top final."""
    if not candidatos:
        return []

    pares = [(query, c.payload["code"]) for c in candidatos]
    scores = _reranker.predict(pares)

    ordenados = [c for _, c in sorted(zip(scores, candidatos), key=lambda x: x[0], reverse=True)]
    return ordenados[:top_k_final]


@mcp.tool()
def list_repos() -> list[dict]:
    """
    Devuelve la lista de los repos indexados con su nombre y tipo de proyecto
    (dag_pipeline, api, orchestrator). Usa esta tool cuando necesites saber
    qué proyectos existen antes de buscar en alguno específico.
    """
    repos = _cargar_repos_yaml()
    if not repos:
        return [{"error": f"No se encontró {REPOS_YAML_PATH}. Verifica la ruta del archivo."}]
    base_location = _resolver_repos_base_dir()
    return [
        {"name": r["name"], "type": r.get("type", "desconocido"), "location": str(base_location)}
        for r in repos
    ]


@mcp.tool()
def search_code(query: str, project_type: str = None, language: str = None, repo: str = None, top_k: int = 5) -> list[dict]:
    """
    Busca fragmentos de código relevantes usando búsqueda híbrida (vectorial + BM25)
    con reranking final por cross-encoder para máxima precisión.
    - query: la pregunta o descripción en lenguaje natural (ej. "donde se valida el usuario")
    - project_type: filtra por 'dag_pipeline', 'api' u 'orchestrator' (opcional)
    - language: filtra por 'java' o 'kotlin' (opcional)
    - repo: filtra por el nombre exacto de un repo (opcional)
    """
    filtro = _construir_filtro(project_type, language, repo)

    # Paso 1: trae MAS candidatos de los que necesitas (le da margen al reranking)
    candidatos_vectoriales = _busqueda_vectorial(query, filtro, top_k=15)

    # Paso 2: combina con BM25
    candidatos_combinados = _combinar_con_bm25(query, candidatos_vectoriales, repo_filter=repo)

    # Paso 3: reranking final, se queda solo con el top_k pedido
    candidatos_finales = _rerank(query, candidatos_combinados[:15], top_k_final=top_k)

    if not candidatos_finales:
        return [{"info": "No se encontraron resultados. Verifica que la colección tenga datos cargados."}]

    resultados = []
    for punto in candidatos_finales:
        payload = punto.payload
        resultados.append({
            "repo": payload["repo"],
            "filepath": payload["filepath"],
            "chunk_type": payload["chunk_type"],
            "name": payload["name"],
            "lines": f"{payload['start_line']}-{payload['end_line']}",
            "code": payload["code"],
        })
    return resultados


@mcp.tool()
def search_dags(query: str, top_k: int = 5) -> list[dict]:
    """
    Busca específicamente dentro de los proyectos de tipo DAG (pipelines).
    Usa esta tool cuando la pregunta sea sobre DAGs, tasks, operadores de Airflow,
    o pipelines de datos (ej. "que DAGs escriben a BigQuery").
    Hereda automáticamente búsqueda híbrida + reranking de search_code.
    """
    return search_code(query=query, project_type="dag_pipeline", top_k=top_k)


@mcp.tool()
def get_module_dependencies(repo: str) -> list[dict]:
    """
    Descubre los módulos y archivos de build presentes en un repo y devuelve la
    información relevante para inspeccionar dependencias, sin asumir un único formato.
    """
    try:
        repo_dir = _ensure_repo_exists(repo, _buscar_repo_info(repo))
    except (FileNotFoundError, RuntimeError) as exc:
        return [{"error": str(exc)}]

    modulos = discover_project_modules(repo_dir)

    if not modulos:
        return [{"info": f"No se encontraron módulos o archivos de build compatibles en {repo}"}]
    return modulos


@mcp.tool()
def get_file(repo: str, filepath: str) -> dict:
    """
    Devuelve el contenido completo de un archivo específico de un repo.
    Usa esta tool cuando necesites ver el archivo entero, no solo un fragmento.
    """
    try:
        repo_dir = _ensure_repo_exists(repo, _buscar_repo_info(repo))
    except (FileNotFoundError, RuntimeError) as exc:
        return {"error": str(exc)}

    ruta_completa = repo_dir / filepath

    if not ruta_completa.exists():
        return {"error": f"El archivo {filepath} no existe en el repo {repo}"}

    try:
        contenido = ruta_completa.read_text(encoding="utf-8", errors="ignore")
        return {"repo": repo, "filepath": filepath, "content": contenido}
    except Exception as e:
        return {"error": f"No se pudo leer el archivo: {e}"}


if __name__ == "__main__":
    mcp.run()