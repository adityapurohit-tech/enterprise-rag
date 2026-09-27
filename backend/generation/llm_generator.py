"""
Answer generation behind one interface with two backends:

- local  (default): google/flan-t5-base via transformers. Runs offline on CPU,
                    no data leaves the machine.
- claude (optional): Anthropic API, enabled with LLM_BACKEND=claude and an
                    ANTHROPIC_API_KEY. Better fluency; same safety pipeline.

Either way the generator is untrusted: its output only reaches the user
after passing the grounding check.
"""
from backend.config.settings import LLM_BACKEND, LOCAL_MODEL, CLAUDE_MODEL

ABSTAIN_TOKEN = "INSUFFICIENT_CONTEXT"

SYSTEM_RULES = f"""You are a compliance-grade assistant for regulated (healthcare, insurance, legal) documents.
Rules:
- Answer ONLY from the numbered sources provided. Never use outside knowledge.
- Copy dates, numbers, amounts and durations exactly as written in the sources.
- Cite the source number for every sentence, like [S1].
- If the sources do not contain the answer, reply exactly: {ABSTAIN_TOKEN}
- Never give individual medical advice (diagnosis, dosing, treatment decisions)."""


def format_sources(docs: list[dict]) -> str:
    return "\n\n".join(
        f'[S{i}] ({d["metadata"]["source"]}, page {d["metadata"]["page"]})\n{d["content"]}'
        for i, d in enumerate(docs, start=1)
    )


class LLMGenerator:
    def __init__(self, backend: str = LLM_BACKEND):
        self.backend = backend
        if backend == "claude":
            import anthropic  # optional dependency, only needed for this backend
            self.client = anthropic.Anthropic()
            self.model_name = CLAUDE_MODEL
        else:
            from transformers import pipeline
            self.llm = pipeline("text2text-generation", model=LOCAL_MODEL, max_new_tokens=160)
            self.model_name = LOCAL_MODEL

    def generate(self, query: str, docs: list[dict]) -> str:
        sources = format_sources(docs)
        if self.backend == "claude":
            return self._generate_claude(query, sources)
        return self._generate_local(query, sources)

    def _generate_local(self, query: str, sources: str) -> str:
        # flan-t5 is small; a short, direct instruction works better than long rules.
        prompt = (
            "Answer the question using only the sources. Copy exact dates and numbers. "
            f"If the answer is not in the sources, say {ABSTAIN_TOKEN}.\n\n"
            f"Sources:\n{sources}\n\nQuestion: {query}\nAnswer:"
        )
        return self.llm(prompt)[0]["generated_text"].strip()

    def _generate_claude(self, query: str, sources: str) -> str:
        response = self.client.beta.messages.create(
            model=self.model_name,
            max_tokens=1024,  # answers are a few cited sentences
            system=SYSTEM_RULES,
            messages=[{"role": "user", "content": f"Sources:\n{sources}\n\nQuestion: {query}"}],
            # Server-side fallback if the primary model declines the request.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        if response.stop_reason == "refusal":
            return ABSTAIN_TOKEN
        return "".join(b.text for b in response.content if b.type == "text").strip()

    @staticmethod
    def is_abstention(answer: str) -> bool:
        a = answer.strip().lower()
        return (not a) or ABSTAIN_TOKEN.lower() in a or a in {"unanswerable", "none", "n/a"}
