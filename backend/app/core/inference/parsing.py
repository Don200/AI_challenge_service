from __future__ import annotations

import re
from typing import Dict

PROB_PATTERN = r"(1(?:\.0+)?|0(?:\.\d+)?|\.\d+)"

aspects_info: Dict[str, Dict[str, object]] = {
    "relevance": {"positive": "relevant", "negative": "irrelevant", "pattern": re.compile(r"RELEVANCE:\s?"+PROB_PATTERN), "default": "1"},
    "correctness": {"positive": "correct", "negative": "incorrect", "pattern": re.compile(r"CORRECTNESS:\s?"+PROB_PATTERN), "default": "1"},
    "completeness": {"positive": "complete", "negative": "incomplete", "pattern": re.compile(r"COMPLETENESS:\s?"+PROB_PATTERN), "default": "1"},
    "conciseness": {"positive": "concise", "negative": "excessive", "pattern": re.compile(r"CONCISENESS:\s?"+PROB_PATTERN), "default": "1"},
}

def parse_answer(completion: str, tag: str = "result") -> str:
    match = re.search(fr"<{tag}>(.*?)</{tag}>", completion, flags=re.DOTALL)
    if match:
        return match.group(1)
    return completion

def parse_prob(text: str, aspect: str) -> str:
    pattern = re.compile(aspect.upper() + r":\s?" + PROB_PATTERN)
    matches = pattern.findall(text)
    prob = matches[-1].strip() if matches else None
    return prob

def parse_reasoning(text: str, aspect: str) -> str:
    pattern = re.compile(aspect.upper() + r":\s?" + "(.*?)\n")
    matches = pattern.findall(text)
    reasoning = matches[-1].strip() if matches else None
    return reasoning
