import json
from pathlib import Path


class MemoryAgent:
    def __init__(self, llm_client, memory_file=None):
        self.llm = llm_client
        self.memory_file = Path(memory_file) if memory_file else Path(__file__).resolve().parent.parent / "memory.json"
        # Initialize self.full_history to store the sequence of conversation messages (List[Dict])
        self.full_history = []
        self.memory_data = self._load_memory()

    def _load_memory(self):
        try:
            with self.memory_file.open("r", encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            return {"architecture_decisions": [], "tech_stack": "Android Kotlin + Local First"}

    def get_context_summary(self):
        return f"Previous decisions about project: {json.dumps(self.memory_data)}"

    def get_history(self):
        """Returns the full list of messages stored during the session."""
        # Assuming history is now accumulated and stored in self.full_history
        return self.full_history

    def update_memory(self, user_query, solution):
        if not self.llm:
            return

        prompt = f"""
        Analyze whether this solution contains an architectural rule or a new convention for the project.
        If it does, return it in a short phrase. Otherwise, return 'NONE'.
        Solution: {solution}
        """

        try:
            rule = self.llm.generate(prompt)
        except AttributeError:
            rule = self.llm.llm_generate(prompt)

        if rule and "NONE" not in rule.upper():
            self.memory_data["architecture_decisions"].append(rule.strip())
            self.memory_file.parent.mkdir(parents=True, exist_ok=True)
            with self.memory_file.open("w", encoding="utf-8") as f:
                json.dump(self.memory_data, f, indent=2)