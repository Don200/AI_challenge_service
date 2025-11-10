import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional

from .inference.openai import Messages, OpenAIChatModel
from .inference.parsing import aspects_info, parse_answer, parse_prob, parse_reasoning
from ..schemas.evaluation import HintScores, HintProbs

logger = logging.getLogger(__name__)


@dataclass
class HintUsedResult:
    score: bool
    prob: float
    comments: str | None = None


class HintUsedPredictor(ABC):

    @abstractmethod
    def evaluate(self, hint: str, history: str | None = None) -> Optional[HintUsedResult]:
        raise NotImplementedError


class OpenAIHintUsedPredictor(HintUsedPredictor):
    def __init__(self, model: OpenAIChatModel, system_prompt: str, threshold=0.5, default_score=1) -> None:
        self.model = model
        self.system_prompt = system_prompt.strip()
        self.threshold = threshold
        self.default_score = default_score

    def evaluate(self, hint: str, further_dialog: str, history: str | None = None) -> Optional[HintUsedResult]:
        messages = self._build_messages(hint=hint, further_dialog=further_dialog, history=history)
        try:
            response = self.model.generate(messages=messages)
        except Exception as exc:
            logger.warning("OpenAI judge request failed: %s", exc)
            return None

        if not response:
            logger.warning("OpenAI judge returned empty response.")
            return None

        parsed_score = parse_answer(response, tag="score").strip()
        reasoning = parse_answer(response, tag="reasoning")
        if reasoning:
            comment = reasoning.strip()
        else:
            comment = None

        try:
            prob = float(parsed_score)
        except ValueError:
            prob = self.default_score
        result = prob >= self.threshold

        return HintUsedResult(
            score=result,
            prob=prob,
            comments=comment,
        )

    def _build_messages(self, hint: str, further_dialog: str, history: str | None) -> Messages:
        user_sections = []
        if history:
            user_sections.append("<Dialog History>")
            user_sections.append(history.strip())
        user_sections.append("<AI Hint>")
        user_sections.append(hint.strip())
        user_sections.append("<Further Dialog>")
        user_sections.append(further_dialog.strip())
        user_sections.append("Оцени, была ли использована подсказка, и верни ответ в требуемом формате.")
        user_prompt = "\n".join(user_sections)

        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_prompt},
        ]


class HintUsedService:
    def __init__(self, predictor: HintUsedPredictor) -> None:
        self.predictor = predictor

    def evaluate(self, hint: str, further_dialog: str, history: str | None = None) -> HintUsedResult:
        result = self.predictor.evaluate(hint, further_dialog=further_dialog, history=history)
        if result:
            return result
        raise ValueError #TODO: мб стоит какую-то обработку сделать
