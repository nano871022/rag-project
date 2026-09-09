import os
import json
import re
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import List
from tree_sitter import Language, Parser
import tree_sitter_java as tsjava
import tree_sitter_kotlin as tskotlin

try:
    import yaml
except ImportError:  # pragma: no cover - fallback for environments without PyYAML
    yaml = None

import sys
# Append project root to sys.path so we can import agents module
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.append(str(_PROJECT_ROOT))

try:
    from agents.llm_config import load_llm_config, build_client
    LLM_CONFIG_AVAILABLE = True
except ImportError:
    load_llm_config = None
    build_client = None
    LLM_CONFIG_AVAILABLE = False

_llm_client = None
_llm_config = None

def _get_llm_client_and_config():
    global _llm_client, _llm_config
    if _llm_client is None and LLM_CONFIG_AVAILABLE:
        try:
            config_file_path = _PROJECT_ROOT / "settings.yaml"
            _llm_config = load_llm_config(config_file_path)
            _llm_client = build_client(_llm_config)
        except Exception as e:
            print(f"      [LLM INIT WARNING] Error initializing LLM client: {e}. Fallback to simulated mode.")
    return _llm_client, _llm_config

# --- Configuración de lenguajes AST (Java/Kotlin) ---
JAVA_LANGUAGE = Language(tsjava.language())
KOTLIN_LANGUAGE = Language(tskotlin.language())

parser_java = Parser(JAVA_LANGUAGE)
parser_kotlin = Parser(KOTLIN_LANGUAGE)

CHUNK_NODE_TYPES = {
    "java": {"class_declaration", "method_declaration", "constructor_declaration", "interface_declaration"},
    "kotlin": {"class_declaration", "function_declaration", "object_declaration"},
}

# Carpetas que siempre se deben ignorar (build artifacts, no código fuente real)
CARPETAS_EXCLUIDAS = {"build", "target", ".gradle", ".idea", "node_modules", ".git"}

# Tamaño máximo de archivo de config a indexar completo
TAMANO_MAXIMO_CONFIG = 200_000  # ~200 KB

PREGUNTAS_ANALISIS_CODIGO = """
Eres un ingeniero de software experto analizando un archivo de código fuente. Responde de forma concisa en formato JSON.

Archivo: `{filepath}`
Repositorio: `{repo}`

Análisis del archivo:
1.  **Resumen**: Describe en una frase el propósito principal de este archivo.
2.  **Tipo**: ¿Es una clase de utilidad, un servicio, un controlador, una entidad, una interfaz, etc.?
3.  **Relaciones Clave**:
    *   ¿Qué otros módulos o clases importantes de este proyecto parecen estar relacionados con este archivo?
    *   ¿Cómo interactúa con ellos (los usa, es usado por, los extiende)?
4.  **Análisis de Métodos/Funciones**:
    *   Para cada método/función principal, describe su objetivo en una sola línea.
    *   Si un método contiene una fórmula matemática o un cálculo financiero complejo, descríbelo brevemente.
5.  **Responsabilidad General**: ¿Cuál es la responsabilidad única de este archivo dentro de la arquitectura del proyecto?
"""

PREGUNTAS_ANALISIS_DOCUMENTACION = """
Eres un experto en documentación técnica analizando un archivo. Responde de forma concisa en formato JSON.

Archivo: `{filepath}`
Repositorio: `{repo}`

Análisis del archivo:
1.  **Resumen**: ¿Qué tipo de información contiene este archivo (guía de arquitectura, README, configuración, etc.)?
2.  **Propósito**: ¿Cuál es el objetivo principal de este archivo? ¿Qué problema resuelve o qué información clave proporciona?
3.  **Entidades Clave**: ¿Menciona módulos, servicios o componentes específicos del proyecto? Si es así, ¿cuáles?
4.  **Relevancia**: ¿Cuán crítico es este archivo para entender el proyecto o un módulo específico? (Baja, Media, Alta)
"""


# ============================================================
# --- Parte 1: chunking AST para Java/Kotlin ---
# ============================================================

def detectar_lenguaje_codigo(filepath: Path):
    if filepath.suffix == ".java":
        return "java", parser_java
    elif filepath.suffix == ".kt":
        return "kotlin", parser_kotlin
    return None, None


def extraer_nombre(nodo, codigo_bytes: bytes):
    """Busca el nodo hijo de tipo 'identifier' para obtener el nombre de la clase/método."""
    for hijo in nodo.children:
        if hijo.type == "identifier":
            return codigo_bytes[hijo.start_byte:hijo.end_byte].decode("utf8")
    return "sin_nombre"


def recorrer_arbol(nodo, lenguaje: str, codigo_bytes: bytes, chunks: list, repo: str, filepath: str):
    """Recorre el árbol recursivamente y guarda un chunk por cada nodo relevante."""
    if nodo.type in CHUNK_NODE_TYPES[lenguaje]:
        texto = codigo_bytes[nodo.start_byte:nodo.end_byte].decode("utf8", errors="ignore")
        chunks.append({
            "repo": repo,
            "filepath": filepath,
            "chunk_type": nodo.type,
            "name": extraer_nombre(nodo, codigo_bytes),
            "language": lenguaje,
            "code": texto,
            "start_line": nodo.start_point[0] + 1,
            "end_line": nodo.end_point[0] + 1,
        })
    for hijo in nodo.children:
        recorrer_arbol(hijo, lenguaje, codigo_bytes, chunks, repo, filepath)


def procesar_archivo_codigo(archivo: Path, repo_dir: Path, repo_name: str) -> list:
    lenguaje, parser = detectar_lenguaje_codigo(archivo)
    if parser is None:
        return []

    chunks = []
    try:
        codigo_bytes = archivo.read_bytes()
        tree = parser.parse(codigo_bytes)
        filepath_relativo = str(archivo.relative_to(repo_dir))
        recorrer_arbol(tree.root_node, lenguaje, codigo_bytes, chunks, repo_name, filepath_relativo)
    except Exception as e:
        print(f"  ERROR procesando {archivo}: {e}")
    return chunks


# ==========================================================================
# --- Parte 2: chunking de archivo completo para config y documentación ---
# (properties / yaml / xml / gradle / markdown — típico en proyectos Android/Maven)
# ==========================================================================

def leer_texto_seguro(archivo: Path) -> str | None:
    try:
        if archivo.stat().st_size > TAMANO_MAXIMO_CONFIG:
            print(f"  Saltando {archivo} (supera {TAMANO_MAXIMO_CONFIG} bytes)")
            return None
        return archivo.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        print(f"  ERROR leyendo {archivo}: {e}")
        return None


def procesar_properties(archivo: Path, repo_dir: Path, repo_name: str) -> dict | None:
    contenido = leer_texto_seguro(archivo)
    if contenido is None:
        return None

    claves = []
    for linea in contenido.splitlines():
        linea = linea.strip()
        if linea and not linea.startswith(("#", "!")) and "=" in linea:
            claves.append(linea.split("=", 1)[0].strip())

    return {
        "repo": repo_name,
        "filepath": str(archivo.relative_to(repo_dir)),
        "chunk_type": "properties_file",
        "name": archivo.name,
        "language": "properties",
        "code": contenido,
        "keys_found": claves,
        "start_line": 1,
        "end_line": len(contenido.splitlines()),
    }


def procesar_yaml(archivo: Path, repo_dir: Path, repo_name: str) -> dict | None:
    contenido = leer_texto_seguro(archivo)
    if contenido is None:
        return None

    claves_top_level = []
    if yaml is not None:
        try:
            parsed = yaml.safe_load(contenido)
            if isinstance(parsed, dict):
                claves_top_level = list(parsed.keys())
        except yaml.YAMLError as e:
            print(f"  AVISO: {archivo} no es YAML válido ({e}), se guarda el contenido igual")
    # Si pyyaml no está instalado, se guarda el contenido igual, solo sin 'top_level_keys'

    return {
        "repo": repo_name,
        "filepath": str(archivo.relative_to(repo_dir)),
        "chunk_type": "yaml_file",
        "name": archivo.name,
        "language": "yaml",
        "code": contenido,
        "top_level_keys": claves_top_level,
        "start_line": 1,
        "end_line": len(contenido.splitlines()),
    }


def procesar_xml(archivo: Path, repo_dir: Path, repo_name: str) -> dict | None:
    """pom.xml se excluye aquí porque en Fase 5 se procesa aparte (parsing estructurado de Maven)."""
    if archivo.name == "pom.xml":
        return None

    contenido = leer_texto_seguro(archivo)
    if contenido is None:
        return None

    root_tag = None
    try:
        root_tag = ET.fromstring(contenido).tag
    except ET.ParseError as e:
        print(f"  AVISO: {archivo} no es XML válido ({e}), se guarda el contenido igual")

    return {
        "repo": repo_name,
        "filepath": str(archivo.relative_to(repo_dir)),
        "chunk_type": "xml_file",
        "name": archivo.name,
        "language": "xml",
        "code": contenido,
        "root_tag": root_tag,
        "start_line": 1,
        "end_line": len(contenido.splitlines()),
    }


def procesar_gradle(archivo: Path, repo_dir: Path, repo_name: str) -> dict | None:
    """.gradle (Groovy DSL) o .gradle.kts (Kotlin DSL). Sin AST propio; se guarda completo
    y se extraen dependencias por regex como metadata best-effort."""
    contenido = leer_texto_seguro(archivo)
    if contenido is None:
        return None

    patron_dependencia = re.compile(r"""(implementation|api|testImplementation|compileOnly)\s*[\(]?['"]([^'"]+)['"]""")
    dependencias_detectadas = [m.group(2) for m in patron_dependencia.finditer(contenido)]

    return {
        "repo": repo_name,
        "filepath": str(archivo.relative_to(repo_dir)),
        "chunk_type": "gradle_file",
        "name": archivo.name,
        "language": "gradle",
        "code": contenido,
        "dependencies_detected": dependencias_detectadas,
        "start_line": 1,
        "end_line": len(contenido.splitlines()),
    }


def procesar_md(archivo: Path, repo_dir: Path, repo_name: str) -> dict | None:
    """Archivos .md (READMEs, guías de arquitectura, docs de módulo)."""
    contenido = leer_texto_seguro(archivo)
    if contenido is None:
        return None

    encabezados = []
    for linea in contenido.splitlines():
        linea_strip = linea.strip()
        if linea_strip.startswith("#"):
            encabezados.append(linea_strip.lstrip("#").strip())

    return {
        "repo": repo_name,
        "filepath": str(archivo.relative_to(repo_dir)),
        "chunk_type": "markdown_file",
        "name": archivo.name,
        "language": "markdown",
        "code": contenido,
        "headings": encabezados,
        "start_line": 1,
        "end_line": len(contenido.splitlines()),
    }


PROCESADORES_CONFIG = {
    ".properties": procesar_properties,
    ".yaml": procesar_yaml,
    ".yml": procesar_yaml,
    ".xml": procesar_xml,
    ".gradle": procesar_gradle,
    ".kts": procesar_gradle,
    ".md": procesar_md,
}

# ============================================================
# --- Nuevo: Parte 3 - Análisis con Agente IA ---
# ============================================================

def analizar_con_agente_ia(repo_name: str, filepath: str, contenido: str, es_codigo: bool) -> dict:
    """
    Se conecta a un agente de IA (local o remoto) para realizar un análisis profundo del archivo.
    Utiliza la configuración cargada desde settings.yaml.
    """
    print(f"    -> Analizando con Agente IA: {filepath}")

    if es_codigo:
        prompt = PREGUNTAS_ANALISIS_CODIGO.format(filepath=filepath, repo=repo_name)
    else:
        prompt = PREGUNTAS_ANALISIS_DOCUMENTACION.format(filepath=filepath, repo=repo_name)

    client, config = _get_llm_client_and_config()
    if client is not None and config is not None:
        try:
            model_name = config.get("model", "qwen")
            response = client.chat.completions.create(
                model=model_name,
                messages=[
                    {"role": "system", "content": prompt},
                    {"role": "user", "content": f"Contenido del archivo:\n```\n{contenido}\n```"}
                ],
                temperature=config.get("temperature", 0.2),
                max_tokens=config.get("max_tokens", 512),
            )
            raw_content = response.choices[0].message.content or ""

            cleaned = raw_content.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
                cleaned = re.sub(r"\s*```$", "", cleaned)

            return json.loads(cleaned)
        except json.JSONDecodeError as e:
            print(f"[LLM PARSE WARNING] La respuesta no es un JSON válido: {e}. Guardando contenido crudo.")
            return {"agent_analysis_raw": raw_content}
        except Exception as e:
            print(f"      [LLM CALL WARNING] Error al llamar al LLM o parsear JSON: {e}. Usando respuesta simulada.")
            if 'raw_content' in locals() and raw_content:
                return {"agent_analysis_raw": raw_content}

    # Respuesta simulada de fallback si no se puede usar el LLM o si hay un fallo total
    if es_codigo:
        return {
            "agent_analysis": "Análisis simulado: Clase de utilidad para cálculos de amortización."
        }
    else:
        return {
            "agent_analysis": "Análisis simulado: Archivo de recursos de texto para la UI en español."
        }


# ============================================================
# --- Parte 3: recorrido de un repo (código + config + docs) ---
# ============================================================

def esta_en_carpeta_excluida(archivo: Path) -> bool:
    return any(parte in CARPETAS_EXCLUIDAS for parte in archivo.parts)


def procesar_repo(repo_path: str, repo_name: str) -> list:
    chunks = []
    repo_dir = Path(repo_path)

    extensiones_codigo = {".java", ".kt"}
    extensiones_config = set(PROCESADORES_CONFIG.keys())
    todas_las_extensiones = extensiones_codigo | extensiones_config

    archivos = [
        f for f in repo_dir.rglob("*")
        if f.is_file() and f.suffix in todas_las_extensiones and not esta_en_carpeta_excluida(f)
    ]
    print(f"Encontrados {len(archivos)} archivos relevantes en {repo_name}")

    contador_por_tipo = {}

    for archivo in archivos:
        filepath_relativo = str(archivo.relative_to(repo_dir))
        contenido_completo = leer_texto_seguro(archivo)
        if not contenido_completo:
            continue

        es_codigo = archivo.suffix in extensiones_codigo
        # Realizamos el análisis de IA sobre el contenido completo del archivo
        analisis_ia = analizar_con_agente_ia(repo_name, filepath_relativo, contenido_completo, es_codigo)

        if archivo.suffix in extensiones_codigo:
            resultado = procesar_archivo_codigo(archivo, repo_dir, repo_name)
            # Añadimos el análisis de IA a cada chunk de código generado desde este archivo
            for chunk in resultado:
                chunk.update(analisis_ia)
            chunks.extend(resultado)
            contador_por_tipo[archivo.suffix] = contador_por_tipo.get(archivo.suffix, 0) + len(resultado)
        else:
            procesador = PROCESADORES_CONFIG[archivo.suffix]
            resultado = procesador(archivo, repo_dir, repo_name)
            if resultado:
                # Añadimos el análisis de IA al chunk del archivo de configuración/documentación
                resultado.update(analisis_ia)
                chunks.append(resultado)
                contador_por_tipo[archivo.suffix] = contador_por_tipo.get(archivo.suffix, 0) + 1

    print("  Resumen por extensión:")
    for ext, cantidad in sorted(contador_por_tipo.items()):
        print(f"    {ext}: {cantidad}")

    return chunks


# ============================================================
# --- Parte 4: lectura de repos.yaml ---
# ============================================================

def cargar_repos_yaml(config_path: Path) -> List[dict]:
    if yaml is not None:
        with config_path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        repos = data.get("repos", [])
        if not isinstance(repos, list):
            raise ValueError("El archivo repos.yaml debe contener una lista bajo 'repos'.")
        return repos

    repos = []
    current_repo = None

    for raw_line in config_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.rstrip()
        if not line.strip() or line.lstrip().startswith("#"):
            continue

        if line.startswith("repos:"):
            continue
        if line.startswith("  - name:"):
            if current_repo is not None:
                repos.append(current_repo)
            current_repo = {"name": line.split(":", 1)[1].strip()}
        elif current_repo is not None and line.startswith("    "):
            key, value = line.strip().split(":", 1)
            current_repo[key] = value.strip()

    if current_repo is not None:
        repos.append(current_repo)

    return repos


def resolver_repos_base_dir(config_path: Path) -> Path:
    location_value = os.getenv("REPOS_LOCATION")
    if not location_value and config_path.exists():
        if yaml is not None:
            try:
                with config_path.open("r", encoding="utf-8") as f:
                    data = yaml.safe_load(f) or {}
                location_value = data.get("location")
            except Exception:
                pass

        if not location_value:
            try:
                for raw_line in config_path.read_text(encoding="utf-8").splitlines():
                    line = raw_line.strip()
                    if line.startswith("location:"):
                        location_value = line.split(":", 1)[1].strip()
                        break
            except Exception:
                pass

    if not location_value:
        location_value = "~/repos"

    normalized_location = location_value.replace('\\', '/')
    return Path(normalized_location).expanduser()


def ensure_repo_exists(repo_name: str, repo_url: str | None, repos_base_dir: Path) -> Path:
    repo_dir = repos_base_dir / repo_name
    if repo_dir.exists():
        return repo_dir

    if not repo_url:
        print(f"  El repo '{repo_name}' no existe en {repo_dir} y no tiene URL para clonarlo.")
        return repo_dir

    repo_dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"  Clonando '{repo_name}' en {repo_dir} desde {repo_url}...")
    try:
        completed = subprocess.run(["git", "clone", repo_url, str(repo_dir)], capture_output=True, text=True, check=True)
        print(f"  ¡Éxito! Repo '{repo_name}' clonado correctamente.")
    except subprocess.CalledProcessError as exc:
        print(f"  Error al clonar '{repo_name}': {exc.stderr.strip() or exc.stdout.strip()}")
    except Exception as e:
        print(f"  Error inesperado al clonar '{repo_name}': {e}")

    return repo_dir


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent.parent  # ingestion_service/
    CONFIG_PATH = BASE_DIR / "config" / "repos.yaml"
    SALIDA = BASE_DIR / "output" / "repo-piloto_chunks.jsonl"

    os.makedirs(SALIDA.parent, exist_ok=True)

    repos_config = cargar_repos_yaml(CONFIG_PATH)
    repos_base_dir = resolver_repos_base_dir(CONFIG_PATH)
    chunks_totales = []

    for repo_config in repos_config:
        repo_name = str(repo_config.get("name", "")).strip()
        repo_url = str(repo_config.get("url", "")).strip() if repo_config.get("url") else None
        if not repo_name:
            continue

        repo_path = ensure_repo_exists(repo_name, repo_url, repos_base_dir)
        if not repo_path.exists():
            print(f"  No se encontró la carpeta del repo '{repo_name}' en {repo_path} y no se pudo descargar.")
            continue

        print(f"\nProcesando repo configurado: {repo_name}")
        chunks_totales.extend(procesar_repo(str(repo_path), repo_name))

    with SALIDA.open("w", encoding="utf-8") as f:
        for chunk in chunks_totales:
            f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"\nListo: {len(chunks_totales)} chunks guardados en {SALIDA}")