import openai
import httpx

from typing import Iterator

from .interfaces import LLMClient, Messages

#TODO: переписать на асинхрон всё
class OpenAIChatModel(LLMClient):

    def __init__(
        self,
        model_name: str,
        base_url: str,
        api_key: str,
        verify_ssl: bool = True,
        max_tokens: int = 1024,
        temperature: float | None = None,
        top_p: float | None = None,
        use_reasoning: bool = False,
    ) -> None:
        if not api_key:
            raise ValueError("OpenAI API key is not configured.")

        http_client = httpx.Client(verify=verify_ssl)
        self.client = openai.OpenAI(api_key=api_key, base_url=base_url, http_client=http_client)
        self.model_name = model_name
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.top_p = top_p
        self.use_reasoning = use_reasoning

    def _build_payload(self, messages: Messages, *, stream: bool = False) -> dict:
        payload = {
            "model": self.model_name,
            "messages": messages,
            "n": 1,
            "max_tokens": self.max_tokens,
            "timeout": 10000,
            "seed": 0,
            "stream": stream,
        }
        if self.temperature is not None:
            payload["temperature"] = self.temperature
        if self.top_p is not None:
            payload["top_p"] = self.top_p
        if self.use_reasoning:
            payload["extra_body"] = {"chat_template_kwargs": {"enable_thinking": True}}
        return payload

    def generate(self, messages: Messages) -> str:
        payload = self._build_payload(messages, stream=False)
        completion = self.client.chat.completions.create(**payload)
        return completion.choices[0].message.content

    def stream_generate(self, messages: Messages) -> Iterator[str]:
        payload = self._build_payload(messages, stream=True)
        completion = self.client.chat.completions.create(**payload)
        for chunk in completion:
            text = self._extract_text_from_chunk(chunk)
            if text:
                yield text

    @staticmethod
    def _extract_text_from_chunk(chunk) -> str:
        """
        Normalize streaming chunks coming from the OpenAI client. The SDK
        streams structured deltas where .delta.content might be a plain string,
        a list of objects with .text attributes, or None.
        """
        try:
            choice = chunk.choices[0]
        except (AttributeError, IndexError):
            return ""

        delta = getattr(choice, "delta", None)
        if not delta:
            return ""

        content = getattr(delta, "content", None)
        if not content:
            return ""

        if isinstance(content, str):
            return content

        parts: list[str] = []
        for item in content:
            text = getattr(item, "text", None)
            if text:
                parts.append(text)
            elif isinstance(item, dict):
                maybe_text = item.get("text")
                if maybe_text:
                    parts.append(maybe_text)
        return "".join(parts)
