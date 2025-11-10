from __future__ import annotations

from typing import Dict, List, Union

from ..inference.interfaces import Messages
from .utils import aspects_info, get_utterances, stringify_list

COML2SCORES = {
    "COMPLETE": 1,
    "REDUNDANT": 0.5,
    "INCOMPLETE": 0,
}

class Hint:
    def __init__(
            self,
            hint_text: str,
            full_history: Messages,
            further_dialog: str | None = None,
            last_message: str | None = None,
            scores: Dict[str, Union[str, int]] | None = None,
            ):
        self.text = hint_text
        history_copy: Messages = [{"role": msg["role"], "content": msg["content"]} for msg in full_history]
        if last_message:
            history_copy = history_copy + [{"role": "user", "content": last_message}]
        self.chatml_history = history_copy
        self.further_dialog = further_dialog or ""
        self.last_message = last_message or ""
        self.set_scores(scores)
        self.str_history = "\n".join(get_utterances(messages=self.chatml_history))

    def __str__(self):
        return self.text

    def __repr__(self):
        return self.text

    def get_flaws(self):
        flaws = []
        for aspect, score in self.scores.items():
            if score == 0:
                flaws.append(aspects_info[aspect]["neg"])
            elif isinstance(score, str) and score != "COMPLETE":
                flaws.append(score.lower())
        return flaws

    def set_scores(self, scores):
        if scores is not None:
            self.scores = scores
            self.str_scores = "\n".join(f"{aspect}:{score}" for aspect, score in scores.items())
            self.flaws = self.get_flaws()
            self.flaws_str = stringify_list(self.flaws)
