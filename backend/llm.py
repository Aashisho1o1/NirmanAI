"""Provider-neutral JSON completion. Engine code receives an LLMFn and never imports a provider."""
from typing import Callable, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

# (system_prompt, user_prompt, output_model) -> validated instance, or None on any failure.
LLMFn = Callable[[str, str, type[T]], T | None]


def get_llm() -> LLMFn | None:
    """Return a client for whichever of ANTHROPIC/OPENAI/GEMINI_API_KEY is set, else None."""
    raise NotImplementedError  # unit 3, workstream B
