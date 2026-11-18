"""Common retriever interface."""
from typing import Protocol


class Retriever(Protocol):
    name: str

    def search(self, query: str, k: int = 10) -> list[tuple[str, float]]:
        """Top-k (pid, score), best first."""

    def score(self, query: str, pids: list[str]) -> dict[str, float]:
        """Score arbitrary candidate passages (used by the hybrid ranker)."""
