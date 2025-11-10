import logging
from dataclasses import dataclass, field
from typing import Callable, Dict, Iterable, Iterator, List, Optional

from ..inference.interfaces import LLMClient, Messages
from ...schemas.common import HintScores, SearchDocument, InventoryItemSchema
from ...services.inventory import InventoryService
from .hint import Hint
from .prompt_templates import INTENT_TEMPLATE, REFINEMENT_TEMPLATE, SEARCH_QUERY_TEMPLATE, ACTION_REFINEMENT_TEMPLATE
from .retriever import Retriever
from .utils import (
    aspects_info,
    stringify_list,
    parse_answer,
    format_context,
    parse_to_chatml,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RefinerInput:
    hint: Hint
    history: str
    last_message: str | None
    scores: HintScores
    comments: Dict[str, str] | None = None


@dataclass(frozen=True)
class RefinerOutput:
    hint: str
    search_query: str | None
    search_results: List[SearchDocument] | None
    intent: str | None
    inventory_items: List[InventoryItemSchema] | None = None


@dataclass(frozen=True)
class RefinementPlan:
    prompt: str
    tag: str
    intent: str | None
    search_query: str | None
    search_results: List[Dict[str, str]] = field(default_factory=list)
    inventory_items: List[InventoryItemSchema] | None = None


class SimpleHintRewriter:
    """Fallback rewriter that mirrors the previous implementation."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    def rewrite(
        self,
        hint: str,
        history_text: str,
        search_documents: Iterable[SearchDocument] | None,
    ) -> str:
        search_lines: List[str] = []
        documents = list(search_documents or [])
        if documents:
            for idx, doc in enumerate(documents[:3], start=1):
                search_lines.append(f"{idx}. {doc.title} — {doc.snippet} (URL: {doc.url})")
        search_context = "\n".join(search_lines) or "Нет дополнительных материалов."

        prompt = (
            "Ты фармацевтический ассистент. Перепиши подсказку для оператора так, чтобы она была релевантной, "
            "корректной и полной. Учитывай историю диалога и выдержки из поиска. "
            "Ответь кратко, но добавь ключевые противопоказания и рекомендации обратиться к врачу при сомнениях.\n\n"
            f"История диалога:\n{history_text}\n\n"
            f"Текущая подсказка:\n{hint}\n\n"
            f"Материалы поиска:\n{search_context}\n\n"
            "Новая подсказка:"
        )
        messages: Messages = [{"role": "user", "content": prompt}]
        return self.llm.generate(messages=messages)


def ask_llm_sync(
    hint: Hint,
    model: LLMClient,
    prompt_fn: Callable[[Hint, str], str],
    tag: str = "result",
) -> str:
    prompt = prompt_fn(hint, tag=tag)
    messages: Messages = [{"role": "user", "content": prompt}]
    response = model.generate(messages=messages)
    result = parse_answer(response, tag=tag)
    return result


class HintRefiner:
    FALLBACK_SYSTEM_HINT = (
        "Вопрос касается сервиса аптеки. Для ответа нужен дополнительный функционал."
    )

    def __init__(
        self,
        refiner_model: LLMClient,
        helper_model: LLMClient,
        retriever: Retriever | None = None,
        max_context_chunks: int = 3,
        inventory_service: InventoryService | None = None,
    ) -> None:
        self.refiner_model = refiner_model
        self.helper_model = helper_model
        self.retriever = retriever
        self.max_context_chunks = max_context_chunks
        self.inventory_service = inventory_service

    def get_required_refinements(self, hint):
        enhance = []
        keep = []
        for aspect, score in hint.scores.items():
            if score in [1, "COMPLETE"]:
                keep.append(aspects_info[aspect]["adj"])
            else:
                enhance.append(aspects_info[aspect]["adj"])
        reqs = f"make it {stringify_list(enhance)}"
        if keep:
            reqs += f", while keeping it {stringify_list(keep)}"
        return reqs

    def format_refinement_prompt(
        self,
        hint: Hint,
        prompt_template: str,
        search_results: List[Dict[str, str]],
        tag: str = "refined",
        inventory_context: str | None = None,
    ) -> str:
        requirements = self.get_required_refinements(hint)
        context = format_context(search_results)
        inventory_block = inventory_context.strip() if inventory_context else ""
        output = prompt_template.format(
                        history=hint.str_history,
                        hint_text=hint.text,
                        evaluations=hint.str_scores,
                        requirements=requirements,
                        flaws=hint.flaws_str,
                        context=context,
                        context_prefix="You can use this context:\n" if context else "",
                        inventory_block=f"{inventory_block}\n\n" if inventory_block else "",
                        tag=tag
                )
        return output


    def get_search_query(self, inp: Hint, sync: bool = True) -> str:
        tag = "query"
        def format_search_prompt(hint: Hint, tag):
            return SEARCH_QUERY_TEMPLATE.format(history=hint.str_history, tag=tag)
        return ask_llm_sync(inp, self.helper_model, format_search_prompt, tag=tag)

    def get_intent(self, inp: Hint, sync: bool = True) -> str:
        tag = "intent"
        def format_intents_prompt(hint: Hint, tag):
            return INTENT_TEMPLATE.format(history=hint.str_history, tag=tag)
        return ask_llm_sync(inp, self.helper_model, format_intents_prompt, tag="intent")

    def prepare_refinement_plan(
        self,
        payload: RefinerInput,
        *,
        add_context: bool = True,
        define_intent: bool = True,
        tag: str = "refined",
    ) -> RefinementPlan:
        return self._build_refinement_plan(payload, add_context=add_context, define_intent=define_intent, tag=tag)

    def refine(
        self,
        payload: RefinerInput,
        *,
        add_context: bool = True,
        define_intent: bool = True,
    ) -> RefinerOutput:
        plan = self._build_refinement_plan(payload, add_context=add_context, define_intent=define_intent, tag="refined")
        refined_hint_text = self._complete_refinement(plan)

        return RefinerOutput(
            hint=refined_hint_text,
            search_query=plan.search_query,
            search_results=self._to_search_documents(plan.search_results) if plan.search_results else None,
            intent=plan.intent,
            inventory_items=plan.inventory_items,
        )

    def stream_refinement(self, plan: RefinementPlan) -> Iterator[str]:
        extractor = TagContentExtractor(plan.tag)
        messages: Messages = [{"role": "user", "content": plan.prompt}]
        try:
            logger.info(f'messages: {messages}')
            for chunk in self.refiner_model.stream_generate(messages=messages):
                cleaned = extractor.feed(chunk)
                if cleaned:
                    yield cleaned
        except NotImplementedError:
            final_answer = self._complete_refinement(plan)
            if final_answer:
                yield final_answer
            return

        tail = extractor.finalize()
        if tail:
            yield tail

    def _build_hint(self, payload: RefinerInput) -> Hint:
        history_messages: Messages = []
        if payload.history.strip():
            history_messages = parse_to_chatml(payload.history)
        scores_mapping = self._scores_to_mapping(payload.scores)
        return Hint(
            hint_text=payload.hint,
            full_history=history_messages,
            further_dialog=None,
            last_message=payload.last_message,
            scores=scores_mapping,
        )

    def _build_refinement_plan(
        self,
        payload: RefinerInput,
        *,
        add_context: bool,
        define_intent: bool,
        tag: str,
    ) -> RefinementPlan:
        hint_obj = self._build_hint(payload)
        intent = self.get_intent(hint_obj, self.helper_model) if define_intent else None

        is_system_intent = "system" in str(intent).lower()
        prompt_template = ACTION_REFINEMENT_TEMPLATE if is_system_intent else REFINEMENT_TEMPLATE
        query = None
        search_results: List[Dict[str, str]] = []
        inventory_items: List[InventoryItemSchema] | None = None
        inventory_context: str | None = None

        if add_context and not is_system_intent:
            assert self.retriever is not None, "Retriever is required to add context"
            logger.info(f"not inventory_service: {self.inventory_service}")
            query = self.get_search_query(hint_obj, self.helper_model)
            search_results = self.retriever.retrieve_information(query, extract_content=True, max_search_results=5)
            search_results = search_results[: self.max_context_chunks]
        elif is_system_intent and self.inventory_service:
            logger.info(f"fetch from  inventory_service: {self.inventory_service}")
            lookup_source = hint_obj.last_message
            logger.info(f'SOURCE TO LOOK UP:{lookup_source}')
            inventory_items = self.inventory_service.lookup(lookup_source)
            logger.info(f'inventory_items:{inventory_items}')
            if inventory_items:
                table = InventoryService.to_prompt_table(inventory_items)
                inventory_context = (
                    "Внутренние данные аптеки по найденным товарам:\n"
                    f"{table}\n"
                    "Используй только эти сведения, не выдумывай внутренние данные или цены."
                )

        logger.info(f'inventory context: {inventory_context}')
        prompt = self.format_refinement_prompt(
            hint_obj,
            prompt_template=prompt_template,
            search_results=search_results,
            tag=tag,
            inventory_context=inventory_context,
        )

        return RefinementPlan(
            prompt=prompt,
            tag=tag,
            intent=intent,
            search_query=query,
            search_results=search_results,
            inventory_items=inventory_items or None,
        )

    def _complete_refinement(self, plan: RefinementPlan) -> str:
        messages: Messages = [{"role": "user", "content": plan.prompt}]
        response = self.refiner_model.generate(messages=messages)
        return parse_answer(response, tag=plan.tag)

    def _scores_to_mapping(self, scores: HintScores) -> Dict[str, int | str]:
        completeness_map = {
            "complete": "COMPLETE",
            "incomplete": "INCOMPLETE",
            "excessive": "REDUNDANT",
        }
        #TODO: поменять
        return {
            "RELEVANCE": 1 if scores.relevance == "relevant" else 0,
            "CORRECTNESS": 1 if scores.correctness == "correct" else 0,
            "COMPLETENESS": completeness_map.get(scores.completeness, "COMPLETE"),
        }

    def _to_search_documents(self, raw_results: Iterable[Dict[str, str]]) -> List[SearchDocument]:
        documents: List[SearchDocument] = []
        for result in raw_results:
            try:
                documents.append(
                    SearchDocument(
                        url=result.get("url", ""),
                        title=result.get("title", "") or result.get("url", ""),
                        snippet=result.get("snippet", result.get("body", "")).strip(),
                        content=result.get("content"),
                    )
                )
            except Exception as exc:  # pragma: no cover - guard against malformed data
                logger.debug("Failed to convert search result %s: %s", result, exc)
        return documents


class TagContentExtractor:
    """Utility to strip wrapper tags from streaming LLM responses."""

    def __init__(self, tag: str) -> None:
        self.tag = tag
        self._open = f"<{tag}>"
        self._close = f"</{tag}>"
        self._started = False
        self._finished = False
        self._buffer = ""

    def feed(self, chunk: str) -> str:
        if self._finished or not chunk:
            return ""
        self._buffer += chunk
        pieces: list[str] = []

        if not self._started:
            start_idx = self._buffer.find(self._open)
            if start_idx == -1:
                self._retain_tail(len(self._open))
                return ""
            self._buffer = self._buffer[start_idx + len(self._open) :]
            self._started = True

        while self._started and not self._finished:
            end_idx = self._buffer.find(self._close)
            if end_idx != -1:
                pieces.append(self._buffer[:end_idx])
                self._buffer = self._buffer[end_idx + len(self._close) :]
                self._finished = True
            else:
                emit_len = max(len(self._buffer) - (len(self._close) - 1), 0)
                if emit_len == 0:
                    break
                pieces.append(self._buffer[:emit_len])
                self._buffer = self._buffer[emit_len:]

        return "".join(pieces)

    def finalize(self) -> str:
        """Return any buffered content if the model never closed the tag."""
        if self._finished:
            return ""
        residual = self._buffer
        self._buffer = ""
        self._finished = True
        return residual

    def _retain_tail(self, max_tail: int) -> None:
        if len(self._buffer) > max_tail:
            self._buffer = self._buffer[-max_tail:]
