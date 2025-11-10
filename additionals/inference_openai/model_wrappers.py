import asyncio
import os
from typing import List, TypedDict

import httpx
import openai

from abc import ABC, abstractmethod
from typing import List

class Message(TypedDict):
    role: str
    content: str

Messages = List[Message]

def is_single(texts=None, messages=None):
    single = False
    if isinstance(messages, list):
        if isinstance(messages[0], dict):
            single = True
            messages = [messages]
    elif isinstance(texts, str):
        single = True
        texts = [texts]
    return single, messages, texts


class ModelBase(ABC):
    def __init__(
            self,
            model_name,
            temperature=None,
            top_p=None,
            frequency_penalty=None,
            system_prompt : str = None,
            max_gen_length=4096,
            **kwargs):
        self.model_name = model_name

        self.generation_params = self.get_generation_params(temperature, top_p, frequency_penalty)
        self.max_gen_length = max_gen_length
        self.system_prompt = system_prompt

    def get_generation_params(self, temperature, top_p, frequency_penalty):
        generation_params = {}
        if temperature:
            generation_params["temperature"] = temperature
        if top_p:
            generation_params["top_p"] = top_p
        if frequency_penalty:
            generation_params["frequency_penalty"] = frequency_penalty
        return generation_params

    def get_messages(self, texts : List[str] = None, messages : Messages = None, system_prompt : str = None):
        assert texts is not None or messages is not None, "Provide either messages or texts"
        if messages:
            # print("Messages are provided. Texts and system prompt will be ignored.")
            return messages
        messages = [self.create_prompt(text, system_prompt=system_prompt) for text in texts]
        return messages

    def create_prompt(self, text, system_prompt : str = None):
        system_prompt = system_prompt or self.system_prompt
        if system_prompt is not None:
            messages = [{"role": "system", "content": system_prompt}]
        else:
            messages = []
        messages.append({"role": "user", "content": text})
        return messages

    @abstractmethod
    def generate(self, texts, system_prompt : str = None):
        pass

    @abstractmethod
    def delete(self):
        pass


class OpenaiAPIModel(ModelBase):
    def __init__(
            self,
            model_name,
            base_url=None,
            temperature=None,
            top_p=None,
            frequency_penalty=None,
            system_prompt=None,
            max_gen_length=4096,
            key_name="OPENAI_API_KEY",
            verify_ssl=True,
            use_reasoning=None,
            **kwargs):

        super().__init__(
                  model_name=model_name,
                  temperature=temperature,
                  top_p=top_p,
                  frequency_penalty=frequency_penalty,
                  system_prompt=system_prompt,
                  max_gen_length=max_gen_length
            )
        self.base_url = base_url
        self.key_name = key_name
        self.verify_ssl = verify_ssl
        self.client = openai.OpenAI(api_key=os.getenv(self.key_name), base_url=self.base_url, http_client=httpx.Client(verify=self.verify_ssl))
        self.async_client = openai.AsyncOpenAI(api_key=os.getenv(self.key_name), base_url=self.base_url, http_client=httpx.AsyncClient(verify=self.verify_ssl))
        self.use_reasoning = use_reasoning


    def get_payload(self, messages: Messages):
        payload = {
            "model": self.model_name,
            "messages": messages,
            "n": 1,
            **self.generation_params,
            "max_tokens": self.max_gen_length,
            "timeout": 10000,
            "seed": 0
        }
        if self.use_reasoning is not None:
            payload["extra_body"] = {"chat_template_kwargs": {"enable_thinking": self.use_reasoning}}
        return payload

    def generate(self, texts: List[str] = None, messages: Messages = None, system_prompt: str = None):
        answers = []
        # wrap single inputs in a list for further processing
        single, messages, texts = is_single(messages=messages, texts=texts)
        messages = self.get_messages(texts=texts, messages=messages, system_prompt=system_prompt)
        for msg in messages:
                payload = self.get_payload(msg)
                completion = self.client.chat.completions.create(**payload)
                answer = completion.choices[0].message.content
                answers.append(answer)
        return answers[0] if single else answers

    async def generate_async(self, texts : List[str] = None, messages : Messages = None, system_prompt=None):
        messages = self.get_messages(texts=texts, messages=messages, system_prompt=system_prompt)
        tasks = []
        for msg in messages:
            task = asyncio.create_task(self.get_completions(msg))
            tasks.append(task)

        result = await asyncio.gather(*tasks)
        assert len(result) == len(messages)
        return result

    async def get_completions(self, messages):
        payload = self.get_payload(messages)
        completion = await self.async_client.chat.completions.create(**payload)
        return completion.choices[0].message.content

    def delete(self):
        del self.client
        del self.async_client

    def stringify_params(self):
        params = []
        for name, value in self.generation_params.items():
            params.append(f"{name[0]}{value}")
        return "_".join(params)
