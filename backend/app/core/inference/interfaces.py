from abc import ABC, abstractmethod
from typing import Iterator, List, TypedDict

class Message(TypedDict):
    role: str
    content: str


Messages = List[Message]

class LLMClient(ABC):

    @abstractmethod
    def generate(self, messages: Messages) -> str:
        raise NotImplementedError

    def stream_generate(self, messages: Messages) -> Iterator[str]:
        """
        Streaming generation is optional. Implementations that do not support it
        may rely on the default behavior that raises a NotImplementedError.
        """
        raise NotImplementedError("Streaming generation is not implemented for this client.")
