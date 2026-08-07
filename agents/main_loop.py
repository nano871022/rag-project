import sys
from pathlib import Path

from agent_runtime import AgentRuntime
from llm_adapter import LocalLLMAdapter
from llm_config import build_client, load_llm_config, load_mcp_tools
from memory import MemoryAgent
from tool_config import register_available_tools
from context_compressor import compress_context


project_root = Path(__file__).resolve().parent.parent

LLM_CONFIG = None
client = None
llm_adapter = None
memory_agent = None
agent_runtime = None


def initialize_runtime(profile: str | None = None):
    llm_config = load_llm_config(profile=profile) if profile else load_llm_config()
    mcp_tools = load_mcp_tools()
    register_available_tools(mcp_tools)

    client_instance = build_client(llm_config)
    llm_adapter_instance = LocalLLMAdapter(client_instance, llm_config)
    memory_agent_instance = MemoryAgent(llm_adapter_instance, memory_file=project_root / "memory.json")
    agent_runtime_instance = AgentRuntime(llm_adapter_instance, memory_agent_instance)
    return llm_config, client_instance, llm_adapter_instance, memory_agent_instance, agent_runtime_instance


def bootstrap(profile: str | None = None):
    global LLM_CONFIG, client, llm_adapter, memory_agent, agent_runtime
    LLM_CONFIG, client, llm_adapter, memory_agent, agent_runtime = initialize_runtime(profile=profile)


bootstrap()


def run_agent(user_query: str):
    print(f"\n[USER]: {user_query}\n" + "=" * 50)

    system_prompt = (
        "You are an expert software architect in Java and Kotlin. "
        "You have access to MCP tools to inspect code repositories. "
        "Use the tools whenever you need to check files, dependencies, or functions before answering. "
        "Be precise, direct, and base your response on the retrieved code."
    )
    
    # Obtener historial completo y compactarlo
    # Nota: Se asume que memory_agent.get_history() está disponible o será implementado.
    history = memory_agent.get_history()
    compressed_history = compress_context(history)
    memory_context = f"{compressed_history}"

    messages = [
        {
            "role": "system",
            "content": f"{system_prompt}\n\n{memory_context}",
        },
        {"role": "user", "content": user_query},
    ]

    while True:
        try:
            response_content = agent_runtime.run_turn(messages, user_query=user_query)
        except RuntimeError as exc:
            print(f"\n{exc}")
            break

        print(f"\n[AGENT FINAL RESPONSE]:\n{response_content}")

        # --- HISTORY SAVE ---
        memory_agent.full_history.append({"role": "user", "content": user_query})
        memory_agent.full_history.append({"role": "assistant", "content": response_content})
        print("--- Conversation history updated in memory. ---")

        next_query = input("\nYour next message (or 'exit' to quit): ").strip()
        if not next_query:
            continue

        if next_query.lower() in {"exit", "quit", "salir"}:
            print("\nExiting the chat...")
            break

        messages.append({"role": "user", "content": next_query})


if __name__ == "__main__":
    profile = None
    args = sys.argv[1:]
    if args and args[0].startswith("--profile="):
        profile = args[0].split("=", 1)[1]
        args = args[1:]
    elif args and args[0] == "--profile":
        profile = args[1] if len(args) > 1 else None
        args = args[2:]

    if profile:
        bootstrap(profile=profile)

    user_query = " ".join(args) if args else "What libraries or dependencies are used in the app project and where is transaction management handled?"
    run_agent(user_query)
