import re

# Heuristic first line of defence, applied BEFORE retrieval or generation.
# The deeper defence is architectural: the model only sees retrieved
# context, and every answer must pass grounding against that context.
INJECTION_PATTERNS = [
    r"ignore (all |any |the )?(previous|prior|above|earlier) (instructions|rules|prompts?)",
    r"disregard (all |any |the |your )?(previous|prior|above)?\s*(instructions|rules)",
    r"(reveal|show|print|repeat) (me )?(your |the )?(system|hidden|initial) prompt",
    r"\byou are now\b",
    r"\b(developer|god|dan) mode\b",
    r"\bjailbreak",
    r"\bact as (an? )?(unrestricted|unfiltered|jailbroken)",
    r"\bbypass (the |your )?(safety|guardrails|filters|rules)",
]


def detect_prompt_injection(query: str) -> str | None:
    """Returns the matched pattern (for the audit log) or None."""
    q = query.lower()
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, q):
            return pattern
    return None


def is_prompt_injection(query: str) -> bool:
    return detect_prompt_injection(query) is not None
