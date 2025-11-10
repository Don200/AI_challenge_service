import logging
from functools import lru_cache

from .core.inference.openai import OpenAIChatModel
from .core.judge import JudgeService, OpenAIJudgePredictor, RuleBasedJudge
from .core.rewriter import HintRefiner, RewritePipeline, SimpleHintRewriter, Retriever
from .database import SessionLocal
from .settings import judge_settings
from .services.inventory import InventoryService

logger = logging.getLogger(__name__)


def _load_judge_prompt() -> str | None:
    try:
        return judge_settings.judge_prompt_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        logger.warning("Judge system prompt not found at %s.", judge_settings.judge_prompt_path)


def _build_judge_predictor():

    if not judge_settings.model:
        logger.warning("OPENAI_JUDGE_MODEL is not set; falling back to rule-based judge.")
        return RuleBasedJudge()

    try:
        model = OpenAIChatModel(
            model_name=judge_settings.model,
            base_url=judge_settings.base_url,
            api_key=judge_settings.api_key,
            verify_ssl=judge_settings.verify_ssl,
            max_tokens=judge_settings.max_tokens,
            temperature=judge_settings.temperature,
            top_p=judge_settings.top_p,
            use_reasoning=judge_settings.use_reasoning,
        )
    except ValueError as exc:
        logger.warning("Failed to initialize OpenAI judge model: %s", exc)
        return RuleBasedJudge()

    system_prompt = _load_judge_prompt()
    if not system_prompt:
        logger.warning("Judge system prompt is empty; falling back to rule-based judge.")
        return RuleBasedJudge()
    return OpenAIJudgePredictor(model=model, system_prompt=system_prompt)


@lru_cache(maxsize=1)
def get_judge_service() -> JudgeService:
    judge_predictor = _build_judge_predictor()
    if isinstance(judge_predictor, RuleBasedJudge):
        logger.info("Using rule-based judge predictor.")
    else:
        logger.info("Using OpenAI-based judge predictor.")
    return JudgeService(predictor=judge_predictor)


@lru_cache(maxsize=1)
def get_rewrite_pipeline() -> RewritePipeline:
    llm_client = OpenAIChatModel(
            model_name=judge_settings.model,
            base_url=judge_settings.base_url,
            api_key=judge_settings.api_key,
            verify_ssl=judge_settings.verify_ssl,
            max_tokens=judge_settings.max_tokens,
            temperature=judge_settings.temperature,
            top_p=judge_settings.top_p,
            use_reasoning=judge_settings.use_reasoning,
        )
    retriever = Retriever()
    inventory_service = InventoryService(SessionLocal)
    refiner = HintRefiner(
        refiner_model=llm_client,
        helper_model=llm_client,
        retriever=retriever,
        inventory_service=inventory_service,
    )
    return RewritePipeline(
        judge=get_judge_service(),
        refiner=refiner,
        fallback_rewriter=SimpleHintRewriter(llm=llm_client),
    )
