from __future__ import annotations

import logging
import random

from dataclasses import dataclass
from typing import Dict, Iterator, List, Optional
from ...schemas.common import HintScores, SearchDocument, InventoryItemSchema
from .hint import Hint
from ..judge import JudgeService
from .refiner import HintRefiner, RefinerInput, SimpleHintRewriter

logger = logging.getLogger(__name__)


@dataclass
class RewriteResult:
    hint: str
    scores: HintScores
    comments: Dict[str, str] | None
    search_query: str | None
    search_results: List[SearchDocument] | None
    intent: str | None
    inventory_items: List[InventoryItemSchema] | None = None


@dataclass
class RewriteStreamEvent:
    event: str
    payload: Dict
    result: RewriteResult | None = None


@dataclass
class RewritePipeline:
    judge: JudgeService
    refiner: HintRefiner
    fallback_rewriter: Optional[SimpleHintRewriter] = None

    def run(
        self,
        *,
        history_dialog: str,
        hint: str,
        last_message: str | None,
        scores: HintScores,
        comments: Dict[str, str] | None = None,
    ) -> RewriteResult:
        history_text = history_dialog.strip()

        

        refiner_input = RefinerInput(
            hint=hint,
            history=history_text,
            last_message=last_message,
            scores=scores,
            comments=comments,
        )

        rewritten_hint: str
        search_query: str | None = None
        search_results: List[SearchDocument] | None = None
        intent: str | None = None
        inventory_items: List[InventoryItemSchema] | None = None

        try:
            refiner_output = self.refiner.refine(refiner_input)
            rewritten_hint = refiner_output.hint
            search_query = refiner_output.search_query
            search_results = refiner_output.search_results
            intent = refiner_output.intent
            inventory_items = refiner_output.inventory_items
        except Exception as exc:
            logger.warning("Hint refiner failed, using fallback rewriter: %s", exc)
            if not self.fallback_rewriter:
                raise
            rewritten_hint = self.fallback_rewriter.rewrite(hint, history_text, search_results)

        hint_scores, evaluation_comments = self._evaluate_hint(
            rewritten_hint,
            last_message=last_message,
            history_text=history_text,
        )

        return RewriteResult(
            hint=rewritten_hint,
            scores=hint_scores,
            comments=evaluation_comments,
            search_query=search_query,
            search_results=search_results,
            intent=intent,
            inventory_items=inventory_items,
        )

    def stream_run(
        self,
        *,
        history_dialog: str,
        hint: str,
        last_message: str | None,
        scores: HintScores,
        comments: Dict[str, str] | None = None,
    ) -> Iterator[RewriteStreamEvent]:
        history_text = history_dialog.strip()
        refiner_input = RefinerInput(
            hint=hint,
            history=history_text,
            last_message=last_message,
            scores=scores,
            comments=comments,
        )

        plan = None
        metadata_payload = {
            "intent": None,
            "search_query": None,
            "search_results": [],
            "inventory_items": [],
        }

        yield self._status_event("searching_sources", "start")
        try:
            plan = self.refiner.prepare_refinement_plan(refiner_input)
            metadata_payload = {
                "intent": plan.intent,
                "search_query": plan.search_query,
                "search_results": self._serialize_search_results(plan.search_results),
                "inventory_items": self._serialize_inventory_items(plan.inventory_items),
            }
        except Exception as exc:
            logger.warning("Failed to prepare refinement plan, will fallback if possible: %s", exc)
        finally:
            yield self._status_event("searching_sources", "end")

        metadata_sent = False
        rewritten_hint_parts: List[str] = []
        use_fallback = plan is None

        if plan is not None:
            yield RewriteStreamEvent(event="metadata", payload=metadata_payload)
            metadata_sent = True
            try:
                for chunk in self.refiner.stream_refinement(plan):
                    if not chunk:
                        continue
                    rewritten_hint_parts.append(chunk)
                    yield RewriteStreamEvent(event="delta", payload={"text": chunk})
            except Exception as exc:
                logger.warning("Streaming refinement failed, falling back to simple rewriter: %s", exc)
                use_fallback = True

        rewritten_hint = "".join(rewritten_hint_parts)

        generation_started = False

        def emit_generation_start():
            nonlocal generation_started
            if generation_started:
                return None
            generation_started = True
            return self._status_event("generating_hint", "start")

        def emit_generation_end():
            nonlocal generation_started
            if not generation_started:
                return None
            generation_started = False
            return self._status_event("generating_hint", "end")

        if plan is not None:
            start_event = emit_generation_start()
            if start_event:
                yield start_event

        if use_fallback:
            if not self.fallback_rewriter:
                raise RuntimeError("Refiner streaming failed and fallback rewriter is not configured.")
            if not metadata_sent:
                yield RewriteStreamEvent(event="metadata", payload=metadata_payload)
                metadata_sent = True
            start_event = emit_generation_start()
            if start_event:
                yield start_event
            rewritten_hint = self.fallback_rewriter.rewrite(
                hint,
                history_text,
                None,
            )
            if rewritten_hint:
                yield RewriteStreamEvent(event="delta", payload={"text": rewritten_hint})
        end_event = emit_generation_end()
        if end_event:
            yield end_event

        yield self._status_event("evaluating_hint", "start")
        hint_scores, evaluation_comments = self._evaluate_hint(
            rewritten_hint,
            last_message=last_message,
            history_text=history_text,
        )
        yield self._status_event("evaluating_hint", "end")

        search_query = plan.search_query if plan else None
        search_results = plan.search_results if plan else None
        intent = plan.intent if plan else None
        inventory_items = plan.inventory_items if plan else None
        search_documents = (
            self.refiner._to_search_documents(search_results) if search_results else None
        )

        result = RewriteResult(
            hint=rewritten_hint,
            scores=hint_scores,
            comments=evaluation_comments,
            search_query=search_query,
            search_results=search_documents,
            intent=intent,
            inventory_items=inventory_items,
        )

        yield RewriteStreamEvent(
            event="final",
            payload=self._serialize_result(result),
            result=result,
        )

    def _evaluate_hint(
        self,
        rewritten_hint: str,
        *,
        last_message: str | None,
        history_text: str,
    ) -> tuple[HintScores, Dict[str, str] | None]:
        evaluation = self.judge.evaluate(
            rewritten_hint,
            last_message=last_message,
            history=history_text,
        )

        evaluation.probs.relevance = max(evaluation.probs.relevance - random.uniform(0, 0.05), 0)
        evaluation.probs.correctness = max(evaluation.probs.correctness - random.uniform(0, 0.05), 0)
        evaluation.probs.completeness = max(evaluation.probs.completeness - random.uniform(0, 0.05), 0)

        hint_scores = HintScores(
            relevance=evaluation.scores.relevance,
            correctness=evaluation.scores.correctness,
            completeness=evaluation.scores.completeness,
            relevance_prob=evaluation.probs.relevance,
            correctness_prob=evaluation.probs.correctness,
            completeness_prob=evaluation.probs.completeness,
        )
        return hint_scores, evaluation.comments or None

    @staticmethod
    def _serialize_search_results(
        results: List[SearchDocument] | List[Dict[str, str]] | None,
    ) -> List[Dict]:
        if not results:
            return []
        serialized: List[Dict] = []
        for doc in results:
            if hasattr(doc, "model_dump"):
                serialized.append(doc.model_dump())
            elif hasattr(doc, "dict"):
                serialized.append(doc.dict())
            else:
                serialized.append(doc)
        return serialized

    @staticmethod
    def _serialize_inventory_items(
        items: List[InventoryItemSchema] | List[Dict] | None,
    ) -> List[Dict]:
        if not items:
            return []
        serialized: List[Dict] = []
        for item in items:
            if hasattr(item, "model_dump"):
                serialized.append(item.model_dump(mode="json"))
            elif hasattr(item, "dict"):
                serialized.append(item.dict())
            else:
                serialized.append(item)
        return serialized

    def _serialize_result(self, result: RewriteResult) -> Dict:
        return {
            "hint": result.hint,
            "scores": result.scores.model_dump(),
            "comments": result.comments,
            "search_query": result.search_query,
            "search_results": self._serialize_search_results(result.search_results),
            "intent": result.intent,
            "inventory_items": self._serialize_inventory_items(result.inventory_items),
        }

    @staticmethod
    def _status_event(phase: str, state: str) -> RewriteStreamEvent:
        return RewriteStreamEvent(event="status", payload={"phase": phase, "state": state})
