from abc import ABC, abstractmethod


class SourceAdapter(ABC):
    @abstractmethod
    def fetch(self, resource: str, limit: int = 100) -> list[dict]:
        ...

    @abstractmethod
    def get_schema(self, resource: str) -> dict:
        ...

    @abstractmethod
    def health(self) -> bool:
        ...
