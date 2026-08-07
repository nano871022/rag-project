import subprocess
import time
import urllib.request
import urllib.error
import os

CONTAINER_NAME = "trusting_meitner"
QDRANT_PORT = 6333
STORAGE_PATH = os.path.abspath("qdrant_storage")

# --- Docker Container Management Functions ---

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


if __name__ == "__main__":
    if not docker_esta_disponible():
        print("\n========================================")
        print("ERROR: Docker no está instalado o no está corriendo. Abre Docker Desktop primero.")
        print("========================================\n")
        exit(1)

    levantar_qdrant()

    if esperar_a_que_responda():
        print("\n" + "="*60)
        print("QDRANT READY! El contenedor de Qdrant está corriendo y respondiendo.")
        print(f"Dashboard disponible en: http://localhost:{QDRANT_PORT}/dashboard")
        print("="*60)
    else:
        exit(1)
