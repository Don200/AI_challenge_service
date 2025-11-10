import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional

from .inference.openai import Messages, OpenAIChatModel
from .inference.parsing import aspects_info, parse_answer, parse_prob, parse_reasoning
from ..schemas.evaluation import HintScores, HintProbs

logger = logging.getLogger(__name__)


@dataclass
class JudgeResult:
    scores: HintScores
    probs: HintProbs
    comments: Dict[str, str] | None = None


class JudgePredictor(ABC):

    @abstractmethod
    def evaluate(
        self,
        hint: str,
        last_message: str | None = None,
        history: str | None = None,
    ) -> Optional[JudgeResult]:
        raise NotImplementedError

# заглушка
class RuleBasedJudge(JudgePredictor):

    def evaluate(
        self,
        hint: str,
        last_message: str | None = None,
        history: str | None = None,
    ) -> JudgeResult:
        lowered = hint.lower()

        relevance = "irrelevant"
        if any(token in lowered for token in ("лекар", "препарат", "таблет", "капсул", "симптом")):
            relevance = "relevant"

        correctness = "correct"
        if "извините" in lowered or "не знаю" in lowered:
            correctness = "incorrect"

        completeness = "complete"
        if "непол" in lowered or "..." in hint:
            completeness = "incomplete"
        elif len(hint.split()) < 10:
            completeness = "incomplete"
        elif len(hint.split()) > 80:
            completeness = "excessive"

        comments: Dict[str, str] = {}
        if relevance == "irrelevant":
            comments["relevance"] = "Подсказка не отвечает на медицинский запрос пользователя."
        if correctness == "incorrect":
            comments["correctness"] = "Формулировка выглядит сомнительной и требует проверки."
        if completeness == "incomplete":
            comments["completeness"] = "Ответу не хватает деталей, добавьте противопоказания или схему приема."
        if completeness == "excessive":
            comments["completeness"] = "Подсказка слишком перегружена, стоит сократить текст."

        return JudgeResult(
            scores=HintScores(
                relevance=relevance,
                correctness=correctness,
                completeness=completeness,
                relevance_prob=1.0 if relevance == "relevant" else 0.0,
                correctness_prob=1.0 if correctness == "correct" else 0.0,
                completeness_prob=1.0 if completeness == "complete" else 0.0,
            ),
            comments=comments or None,
        )


class OpenAIJudgePredictor(JudgePredictor):
    def __init__(self, model: OpenAIChatModel, system_prompt: str, thresholds:Dict[str, float]=None) -> None:
        self.model = model
        self.system_prompt = system_prompt.strip()
        self.set_thresholds(thresholds)

    def set_thresholds(self, thresholds:Dict[str, float]):
        if thresholds is None:
            thresholds = {}

        for aspect in aspects_info:
            if aspect not in thresholds:
                thresholds[aspect] = 0.5
        self.thresholds = thresholds

    def evaluate(
        self,
        hint: str,
        last_message: str | None = None,
        history: str | None = None,
    ) -> Optional[JudgeResult]:
        messages = self._build_messages(hint=hint, last_message=last_message, history=history)
        try:
            response = self.model.generate(messages=messages)
        except Exception as exc:
            logger.warning("OpenAI judge request failed: %s", exc)
            return None

        if not response:
            logger.warning("OpenAI judge returned empty response.")
            return None

        scores_block = parse_answer(response, tag="scores")
        parsed_scores: Dict[str, str] = {}
        for aspect, info in aspects_info.items():
            value = parse_prob(scores_block, aspect)
            parsed_scores[aspect] = value or default

        reasoning_block = parse_answer(response, tag="reasoning")
        if reasoning_block != response:
            comments: Dict[str, str] = {}
            for aspect, info in aspects_info.items():
                comment = parse_reasoning(reasoning_block, aspect)
                comments[aspect] = comment or ""
        else:
            comments = None


        results = {}
        probs = {}

        for aspect, info in aspects_info.items():
            default = info["default"]
            aspect_prob = str(parsed_scores.get(aspect, "0")).strip()
            try:
                aspect_prob = float(aspect_prob)
            except ValueError:
                aspect_prob = float(default)
            if aspect_prob >= self.thresholds[aspect]:
                result = info["positive"]
            else:
                result = info["negative"]

            probs[aspect] = aspect_prob
            results[aspect] = result

        # conciseness is included in completeness
        if results["completeness"] == "complete" and results["conciseness"] == "excessive":
            results["completeness"] = "excessive"
        results.pop("conciseness", None)

        return JudgeResult(
            scores=HintScores(**results),
            probs=HintProbs(**probs),
            comments=comments or None,
        )

    def _build_messages(
        self,
        hint: str,
        last_message: str | None,
        history: str | None,
    ) -> Messages:
        user_sections = []
        if history:
            user_sections.append("<Dialog History>")
            user_sections.append(history.strip())
        if last_message:
            user_sections.append("<Last Message>")
            user_sections.append(last_message.strip())
        user_sections.append("<AI Hint>")
        user_sections.append(hint.strip())
        user_sections.append("Оцени подсказку и верни метрики в требуемом формате.")
        user_prompt = "\n".join(user_sections)

        return [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": user_prompt},
        ]


class JudgeService:

    def __init__(self, predictor: JudgePredictor) -> None:
        self.predictor = predictor

    def evaluate(
        self,
        hint: str,
        *,
        last_message: str | None = None,
        history: str | None = None,
    ) -> JudgeResult:
        result = self.predictor.evaluate(hint, last_message=last_message, history=history)
        if result:
            return result
        raise ValueError #TODO: мб стоит какую-то обработку сделать
