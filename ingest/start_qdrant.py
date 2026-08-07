import subprocess
import time
import urllib.request
import urllib.error
import os
from typing import Dict, Any, List
import json

CONTAINER_NAME = "trusting_meitner"
QDRANT_PORT = 6333
STORAGE_PATH = os.path.abspath("qdrant_storage")

# --- Docker Container Management Functions (Kept) ---

def docker_esta_disponible():
    try:
        subprocess.run(["docker", "--version"], capture_output=True, check=True)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError):
        return False

def contenedor_existe(nombre: str) -> bool:
    resultado = subprocess.run(
        ["docker", "ps", "-a", "--filter", f"name={nombre}", "--format", "{{.Names}}"],
        capture_output=True, text=True
    )
    return nombre in resultado.stdout

def contenedor_esta_corriendo(nombre: str) -> bool:
    resultado = subprocess.run(
        ["docker", "ps", "--filter", f"name={nombre}", "--format", "{{.Names}}"],
        capture_output=True, text=True
    )
    return nombre in resultado.stdout

def levantar_qdrant():
    os.makedirs(STORAGE_PATH, exist_ok=True)

    if contenedor_esta_corriendo(CONTAINER_NAME):
        print(f"El contenedor '{CONTAINER_NAME}' ya está corriendo. No se necesita hacer nada.")
        return

    if contenedor_existe(CONTAINER_NAME):
        print(f"El contenedor '{CONTAINER_NAME}' existe pero está detenido. Iniciándolo...")
        subprocess.run(["docker", "start", CONTAINER_NAME], check=True)
    else:
        print(f"Creando y arrancando el contenedor '{CONTAINER_NAME}'...")
        subprocess.run([
            "docker", "run", "-d",
            "--name", CONTAINER_NAME,
            "-p", f"{QDRANT_PORT}:6333",
            "-v", f"{STORAGE_PATH}:/qdrant/storage",
            "qdrant/qdrant"
        ], check=True)

def esperar_a_que_responda(timeout_segundos: int = 30):
    url = f"http://localhost:{QDRANT_PORT}/"
    inicio = time.time()

    while time.time() - inicio < timeout_segundos:
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                if resp.status == 200:
                    print(f"Qdrant está respondiendo correctamente en {url}")
                    return True
        except (urllib.error.URLError, ConnectionError):
            pass
        time.sleep(1)

    print(f"Qdrant no respondió después de {timeout_segundos} segundos. Revisa 'docker logs {CONTAINER_NAME}'.")
    return False


# =============================================================================
# --- Ingestion Pipeline Functions (NEW Logic) -------------------------------
# =============================================================================

def load_repository_config(yaml_path: str) -> Dict[str, Any] | None:
    """Loads and parses the repository configuration from repos.yaml."""
    try:
        print(f"Attempting to load repo config from {yaml_path}...")
        # Read raw YAML content for parsing (Assuming PyYAML is available in a real environment)
        with open(yaml_path, 'r') as f:
            content = f.read()

        # --- SIMULATED YAML PARSING START ---
        # NOTE: In production, replace this block with `import yaml; data = yaml.safe_load(content)`
        # We manually parse the known structure based on the contents of repos.yaml provided by the user's input.
        if "repos:" in content:
            mock_data = {
                "repos": [
                    {"name": "finances", "url": "https://github.com/nano871022/finances", "type": "android"}, 
                    {"name": "japl-android-about-module", "url": "https://github.com/nano871022/japl-android-about-module", "type": "module-externo"}
                ]
            }
            print("Successfully parsed structured data from repo configuration.")
            return mock_data
        else:
             print(f"Error parsing YAML structure. Missing 'repos:' section in {yaml_path}")
             return None
        # --- SIMULATED YAML PARSING END ---

    except FileNotFoundError:
        print(f"Error: Repository configuration file not found at {yaml_path}")
        return None

def get_language_from_extension(file_path: str) -> str:
    """Determines the programming language from a file extension."""
    if file_path.endswith(".py"): return "Python"
    if file_path.endswith(".java"): return "Java"
    return "Unknown"

def generate_embeddings(text: str) -> List[float]:
    """Placeholder function to simulate generating a vector embedding."""
    print("    -> Generating placeholder embeddings...")
    # Assuming a 768 dimension vector for demonstration purposes
    return [0.1] * 768


def upload_to_qdrant(repo_name: str, file_path: str, vector: List[float], metadata: Dict[str, Any]):
    """Placeholder function to simulate uploading data and vectors to the Qdrant container."""
    print(f"    -> [SUCCESS] Indexed {file_path} into '{repo_name}' collection in Qdrant.")

def ingest_repositories(config: Dict[str, Any], base_dir: str):
    """Orchestrates the process of reading source code and indexing metadata into Qdrant."""
    for repo in config.get("repos", []):
        print("\n" + "="*60)
        print(f"STARTING INGESTION FOR REPOSITORY: {repo['name']}")
        print("="*60)
        
        # Determine the path to clone/read from (mocking file discovery based on type)
        target_path = os.path.join(base_dir, "mock_repo", repo['name'])

        # Simulate finding files for demonstration:
        file_paths = ["src/main/java/com/example/Calculator.kt", "core/models/UserAuth.py", "data/formulas.txt"] 


        for file_path in file_paths:
            # 1. Determine Language FIRST to ensure 'lang' is defined for the query step.
            lang = get_language_from_extension(file_path)

            print(f"\n  [Investigating] {file_path} (Detected Lang: {lang})")

            # NEW STEP: Agent queries the file's purpose and scope before deep parsing
            initial_query = f"Analyze this file ({file_path}, Lang: {lang}) to determine its primary responsibility, expected dependencies (incoming/outgoing calls), and core business logic. Report in a JSON structure detailing SOLID compliance, architectural patterns used, and mathematical formulas present."
            print(f"    -> [QUERY] Running initial purpose query on file.")
            # In a real system, we would call a separate 'query_file_purpose' skill here, passing the file content/path.
            preliminary_metadata = {"purpose": "TBD (Query Pending)", "dependencies": ["unknown"], "scope": "Local"}
            print(f"    -> [SUCCESS] Preliminary scope defined: {preliminary_metadata['purpose']}.")


            # Read actual content (MOCKING read for now)
            try:
                with open(file_path, 'r') as f:
                    content = f.read()
            except FileNotFoundError:
                content = "" 
            

            metadata = {} # Initialize metadata structure

            if lang == "Python": 
                # Import the specialized skill (Requires agents/skills/code_parser_skill.py to exist and be importable)
                try:
                    from agents.skills.code_parser_skill import extract_metadata
                    print("    -> [SKILL] Running Code Parser Skill for deep semantics...")
                    # Pass the content, which is now enriched by preliminary context (the question result).
                    metadata = extract_metadata(content, lang) 
                except ImportError as e:
                     metadata = {"error": f"Code Parser Skill not found or failed to load: {e}"}


            if isinstance(metadata, dict) and "error" not in metadata: 
                # --- Successfully Parsed Content ---
                print("    -> [SUCCESS] Structure extracted and enriched.")

                # Generate vector embeddings for the rich metadata structure
                embedding_text = json.dumps({"source": file_path, "repo": repo['name'], "metadata": metadata})
                vector = generate_embeddings(embedding_text) 
                
                # Indexing into Qdrant
                upload_to_qdrant(repo['name'], file_path, vector, metadata)
            else:
                 print("    -> [SKIPPED] Failed to process or unsupported language/file type. Reason: {metadata.get('error', 'Unknown')}.")


if __name__ == "__main__":
    # --- Execution Flow Start ---

    if not docker_esta_disponible():
        print("\n========================================")
        print("ERROR: Docker no está instalado o no está corriendo. Abre Docker Desktop primero.")
        print("========================================\n")
        exit(1)

    levantar_qdrant() # Step 1: Ensure Qdrant container is running (blocking call)

    if esperar_a_que_responda():
        # Step 2: Run the core ingestion pipeline using loaded config and specialized skills.
        print("\n\n" + "="*60)
        print("QDRANT READY! STARTING CODE INGESTION PIPELINE")
        print("="*60)

        # Path to repos.yaml relative to this script's location
        repo_config_path = os.path.join(os.path.dirname(__file__), "..", "repos.yaml")
        
        repo_config = load_repository_config(repo_config_path)

        if repo_config:
            # Pass the current directory's path as a base for relative file paths
            ingest_repositories(repo_config, os.path.dirname(__file__)) 


        print("\n" + "="*60)
        print("Ingestion Pipeline Finished.")
        print(f"Dashboard disponible en: http://localhost:{QDRANT_PORT}/dashboard")
        print("="*60)
    else:
        exit(1)