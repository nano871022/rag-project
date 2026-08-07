import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))

from dependency_discovery import discover_project_modules


def test_discover_project_modules_from_gradle_and_maven_files(tmp_path):
    repo_dir = tmp_path / "sample_repo"
    (repo_dir / "app").mkdir(parents=True)
    (repo_dir / "credit").mkdir(parents=True)

    (repo_dir / "settings.gradle").write_text("include 'app', 'credit'\n", encoding="utf-8")
    (repo_dir / "app" / "build.gradle").write_text(
        "dependencies { implementation 'com.squareup.retrofit2:retrofit:2.9.0' }\n",
        encoding="utf-8",
    )
    (repo_dir / "credit" / "build.gradle.kts").write_text(
        "dependencies { implementation(\"org.jetbrains.kotlin:kotlin-stdlib:1.9.0\") }\n",
        encoding="utf-8",
    )
    (repo_dir / "pom.xml").write_text(
        """<project xmlns=\"http://maven.apache.org/POM/4.0.0\">
          <groupId>com.example</groupId>
          <artifactId>demo-app</artifactId>
          <version>1.0.0</version>
          <dependencies>
            <dependency><groupId>org.junit</groupId><artifactId>junit</artifactId><version>4.13.2</version></dependency>
          </dependencies>
        </project>""",
        encoding="utf-8",
    )

    modules = discover_project_modules(repo_dir)
    module_names = {module["module_name"] for module in modules}

    assert "app" in module_names
    assert "credit" in module_names
    assert any(module["source_type"] == "maven" for module in modules)
    assert any(module["module_name"] == "demo-app" for module in modules)
