import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


def _iter_build_files(repo_dir: Path):
    build_file_names = {
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "build.gradle.kt",
        "settings.gradle",
        "settings.gradle.kts",
    }

    for path in sorted(repo_dir.rglob("*")):
        if path.is_file() and path.name in build_file_names:
            yield path


def _parse_gradle_module_name(path: Path) -> str | None:
    text = path.read_text(encoding="utf-8", errors="ignore")
    match = re.search(r"^\s*rootProject\.name\s*=\s*['\"]([^'\"]+)['\"]", text, re.MULTILINE)
    if match:
        return match.group(1).strip()

    if path.name == "settings.gradle" or path.name == "settings.gradle.kts":
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("include"):
                parts = re.findall(r"['\"]([^'\"]+)['\"]", stripped)
                if parts:
                    return parts[0]
    return None


def _parse_maven_module_metadata(path: Path) -> dict[str, Any] | None:
    try:
        tree = ET.parse(path)
    except ET.ParseError:
        return None

    root = tree.getroot()
    namespace = {"m": "http://maven.apache.org/POM/4.0.0"}
    group_id = root.findtext("m:groupId", default="", namespaces=namespace)
    artifact_id = root.findtext("m:artifactId", default="", namespaces=namespace)
    version = root.findtext("m:version", default="", namespaces=namespace)

    if not artifact_id and not group_id and not version:
        return None

    return {
        "module_name": artifact_id or path.parent.name,
        "group_id": group_id,
        "artifact_id": artifact_id,
        "version": version,
        "source_type": "maven",
        "build_file": str(path),
    }


def discover_project_modules(repo_dir: Path) -> list[dict[str, Any]]:
    repo_dir = Path(repo_dir)
    if not repo_dir.exists():
        return []

    modules: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for build_file in _iter_build_files(repo_dir):
        rel_path = build_file.relative_to(repo_dir).as_posix()
        if build_file.name == "pom.xml":
            maven_module = _parse_maven_module_metadata(build_file)
            if maven_module:
                module_key = (maven_module["module_name"], maven_module["source_type"])
                if module_key not in seen:
                    seen.add(module_key)
                    modules.append(maven_module)
            continue

        if build_file.name in {"settings.gradle", "settings.gradle.kts"}:
            module_name = _parse_gradle_module_name(build_file)
            if module_name:
                module_key = (module_name, "gradle")
                if module_key not in seen:
                    seen.add(module_key)
                    modules.append(
                        {
                            "module_name": module_name,
                            "source_type": "gradle",
                            "build_file": rel_path,
                        }
                    )
            continue

        if build_file.name.startswith("build.gradle"):
            module_name = build_file.parent.name
            module_key = (module_name, "gradle")
            if module_key not in seen:
                seen.add(module_key)
                modules.append(
                    {
                        "module_name": module_name,
                        "source_type": "gradle",
                        "build_file": rel_path,
                    }
                )

    return modules
