import asyncio
from typing import List, Dict, Callable
import warnings
from functools import partial

from tqdm import tqdm

from utils import aspects_info, stringify_list, parse_answer, format_context
from model_wrappers import Messages, ModelBase
from hint import Hint
from retriever import Retriever
from prompt_templates import REFINEMENT_TEMPLATE, INTENT_TEMPLATE, SEARCH_QUERY_TEMPLATE, ACTION_REFINEMENT_TEMPLATE

def ask_llm_sync(hint: Hint, model: ModelBase, pronpt_fn: Callable, tag: str = "result") -> str:
    prompt = pronpt_fn(hint, tag=tag)
    response = model.generate(prompt)
    result = parse_answer(response, tag=tag)
    return result

def ask_llm_async(hints: List[Hint], model: ModelBase, prompt_fn: Callable, tag: str = "result") -> str:
    prompts = [prompt_fn(hint, tag=tag) for hint in hints]
    responses = asyncio.run(model.generate_async(prompts))
    results = [parse_answer(response, tag=tag) for response in responses]
    return results

def ask_llm(inp: Hint, model: ModelBase, pronpt_fn: Callable, tag: str = "result", sync: bool = True) -> str:
    if sync:
        return ask_llm_sync(inp, model, pronpt_fn, tag)
    else:
        return ask_llm_async(inp, model, pronpt_fn, tag)

class HintRefiner:
    def __init__(self, refiner_model, helper_model, retriever:Retriever=None, max_context_chunks=3):
        self.refiner_model = refiner_model
        self.helper_model = helper_model
        self.retriever = retriever
        self.max_context_chunks = max_context_chunks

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

    def format_refinement_prompt(self, hint: Hint, prompt_template: str, search_results: List[Dict[str, str]], tag="refined") -> str:
        requirements = self.get_required_refinements(hint)
        context = format_context(search_results)
        output = prompt_template.format(
                        history=hint.str_history,
                        hint_text=hint.text,
                        evaluations=hint.str_scores,
                        requirements=requirements,
                        flaws=hint.flaws_str,
                        context=context,
                        context_prefix="You can use this context:\n" if context else "",
                        tag=tag
                )
        return output


    def get_search_query(self, inp: Hint, sync: bool = True) -> str:
        tag = "query"
        def format_search_prompt(hint: Hint, tag):
            return SEARCH_QUERY_TEMPLATE.format(history=hint.str_history, tag=tag)
        return ask_llm(inp, self.helper_model, format_search_prompt, tag=tag, sync=sync)

    def get_intent(self, inp: Hint, sync: bool = True) -> str:
        tag = "intent"
        def format_intents_prompt(hint: Hint, tag):
            return INTENT_TEMPLATE.format(history=hint.str_history, tag=tag)
        return ask_llm(inp, self.helper_model, format_intents_prompt, tag="intent", sync=sync)

    def get_refinement(self, inp: Hint, prompt_template: str, search_results: List[Dict[str, str]], sync: bool = True) -> str:
        if sync:
            refinement_prompt_fn = partial(self.format_refinement_prompt, prompt_template=prompt_template, search_results=search_results)
            return ask_llm(inp, self.refiner_model, refinement_prompt_fn, tag="refined")
        else:
            prompts = [self.format_refinement_prompt(hint, prompt_template, search_results[i]) for i, hint in enumerate(inp)]
            responses = asyncio.run(self.refiner_model.generate_async(prompts))
            return [parse_answer(response, tag="refined") for response in responses]

    def refine(self, hint: Hint, add_context=False, define_intent=False) -> str:
        if define_intent:
            intent = self.get_intent(hint, self.helper_model)
            print(intent)
        else:
            intent = None
        if "system" in str(intent).lower():
            # refined_hint_text = "Вопрос касается сервиса аптеки. Для ответа нужен дополнительный функционал."
            query = None
            search_results = []
            prompt_template = ACTION_REFINEMENT_TEMPLATE
        else:
            prompt_template = REFINEMENT_TEMPLATE
            if add_context:
                assert self.retriever is not None, "Retriever is required to add context"
                query = self.get_search_query(hint, self.helper_model)
                print(query)
                search_results = self.retriever.retrieve_information(query, extract_content=True, max_search_results=5)
                search_results = search_results[:self.max_context_chunks]
            else:
                query = None
                search_results = []
        refined_hint_text = self.get_refinement(hint, prompt_template, search_results=search_results, sync=True)
        refined_hint = Hint(
                    hint_text=refined_hint_text,
                    full_history=hint.chatml_history,
                    further_dialog=hint.further_dialog,
                    scores=None
            )
        return {
            "old_hint": hint,
            "refined_hint": refined_hint,
            "intent": intent,
            "query": query,
            "search_results": search_results,
        }

    def batch_refine(self, hints: List[Hint], add_context=False, chunk_size=100) -> List[Dict]:
        results = []
        chunks = [hints[i : i + chunk_size] for i in range(0, len(hints), chunk_size)]
        bar = tqdm(total=len(hints))
        for chunk in chunks:
            result = [{
            "old_hint": hint,
            "refined_hint_text": None,
            "refined_hint": None,
            "intent": None,
            "query": None,
            "search_results": [],
            } for hint in chunk]
            hints_to_refine = []
            hints_mask = []
            intents = self.get_intent(hints, self.helper_model, sync=False)
            for i, intent in enumerate(intents):
                result[i]["intent"] = intent
                if "system" in intent.lower():
                    #TODO: generate with action_prompt
                    result[i]["refined_hint_text"] = "Вопрос касается сервиса аптеки. Для ответа нужен дополнительный функционал."
                    hints_mask.append(False)
                else:
                    hints_to_refine.append(result[i]["old_hint"])
                    hints_mask.append(True)
            if add_context:
                assert self.retriever is not None, "Retriever is required to add context"
                queries = self.get_search_query(hints_to_refine, self.helper_model, sync=False)
                search_results = [self.retriever.retrieve_information(query, extract_content=True, max_search_results=3) for query in queries]
            else:
                queries [None] * len(hints_to_refine)
                search_results = [[]] * len(hints_to_refine)
            refined_hint_texts = self.get_refinement(hints_to_refine, search_results=search_results, sync=False)
            j = 0
            for i in range(len(result)):
                if hints_mask[i]:
                    result[i]["refined_hint_text"] = refined_hint_texts[j]
                    result[i]["query"] = queries[j]
                    result[i]["search_results"] = search_results[j]
                    j += 1
                result[i]["refined_hint"] = Hint(
                        hint_text=result[i]["refined_hint_text"],
                        full_history=chunk[i].chatml_history,
                        further_dialog=chunk[i].further_dialog,
                        scores=None)
            results.extend(result)
            bar.update(len(result))

        return results