from abc import ABC, abstractmethod

from pyspark.sql import DataFrame


class SourceAdapter(ABC):
    @abstractmethod
    def fetch(self, resource: str, limit: int | None = None) -> DataFrame:
        ...

    @abstractmethod
    def get_schema(self, resource: str) -> dict:
        ...

    @abstractmethod
    def health(self) -> bool:
        ...
