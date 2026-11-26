from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.config import LLM_PROVIDER


@dataclass
class Passage:
    ref: int      # the [n] used to cite this passage in the answer
    text: str


class LLMClient(ABC):
    @abstractmethod
    def answer(self, question: str, passages: list[Passage]) -> str:
        """Return an answer written from the passages, citing them as [n]."""


class MockLLMClient(LLMClient):
    # no model call: quotes the best passage, so the pipeline runs and tests offline
    def answer(self, question, passages):
        best = passages[0]
        snippet = " ".join(best.text.split())
        if len(snippet) > 300:
            snippet = snippet[:300].rsplit(" ", 1)[0] + "..."
        return f"According to the documents: {snippet} [{best.ref}]"


def get_llm_client() -> LLMClient:
    if LLM_PROVIDER == "mock":
        return MockLLMClient()
    raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER}")