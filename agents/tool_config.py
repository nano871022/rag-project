AVAILABLE_TOOLS = {
    "list_repos": None,
    "search_code": None,
    "search_dags": None,
    "get_module_dependencies": None,
    "get_file": None,
}

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "list_repos",
            "description": "Returns a list of indexed repositories with their name and type (dag_pipeline, api, orchestrator).",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_code",
            "description": "Searches relevant Java/Kotlin code using hybrid search (vector + BM25) and Reranker.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Natural language query or search term."},
                    "project_type": {"type": "string", "description": "Optional: 'dag_pipeline', 'api', or 'orchestrator'."},
                    "language": {"type": "string", "description": "Optional: 'java' or 'kotlin'."},
                    "repo": {"type": "string", "description": "Optional: Exact repository name."},
                    "top_k": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_dags",
            "description": "Searches specifically in Airflow pipelines or DAGs.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Query regarding DAGs or tasks."},
                    "top_k": {"type": "integer", "default": 5},
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_module_dependencies",
            "description": "Reads the pom.xml of a project to list its dependencies.",
            "parameters": {
                "type": "object",
                "properties": {"repo": {"type": "string", "description": "Repository name."}},
                "required": ["repo"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_file",
            "description": "Reads the full content of a file in a specific repository.",
            "parameters": {
                "type": "object",
                "properties": {
                    "repo": {"type": "string", "description": "Repository name."},
                    "filepath": {"type": "string", "description": "Relative file path."},
                },
                "required": ["repo", "filepath"],
            },
        },
    },
]


def register_available_tools(tool_functions: dict[str, object]) -> None:
    AVAILABLE_TOOLS.update(tool_functions)
