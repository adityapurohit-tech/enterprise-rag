import re
from transformers import pipeline


class LLMGenerator:
    def __init__(self):
        self.llm = pipeline(
            "text2text-generation",
            model="google/flan-t5-base",
            max_new_tokens=256
        )

    def build_prompt(self, query: str, context: str) -> str:
        return f"""
You are a regulatory-compliant AI assistant.

Answer the question using ONLY the provided context.
If a specific date, condition, or clause exists in the context,
you MUST explicitly state it.

Do not generalize.
Do not add information not present in the context.

Context:
{context}

Question:
{query}

Answer:
"""

    def generate(self, query: str, context: str, domain: str = "policy") -> str:
        prompt = self.build_prompt(query, context)
        output = self.llm(prompt)[0]["generated_text"]
        return output.strip()

    # ✅ DEMO MODE: deterministic extraction (SAFE)
    def extract_policy_clause(self, clause_name: str, context: str) -> str | None:
        patterns = {
            "policy start date": r"(policy start date|effective date).*?(\d{1,2}\s+\w+\s+\d{4})",
            "waiting period": r"(waiting period).*?(\d+\s+days?)"
        }

        pattern = patterns.get(clause_name.lower())
        if not pattern:
            return None

        match = re.search(pattern, context, re.IGNORECASE)
        if match:
            return match.group(2)

        return None
