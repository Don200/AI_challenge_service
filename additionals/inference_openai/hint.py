from typing import Dict, Union


from utils import aspects_info, parse_to_chatml, get_utterances, stringify_list
from model_wrappers import Messages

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
            further_dialog: str,
            scores: Dict[str, Union[str, int]]=None
            ):
        self.text = hint_text
        self.chatml_history = full_history
        self.further_dialog = further_dialog
        self.set_scores(scores)
        self.str_history = "\n".join(get_utterances(messages=self.chatml_history))

    @staticmethod
    def from_pd(row):
        hint_text = row['hint_text']
        dialog_history = row['dialog_history']
        further_dialog = row['further_dialog']
        last_message = row["last_message"]
        full_history = parse_to_chatml(dialog_history) + [{"role": "user", "content": last_message}]
        scores = {k: row[f'hint_{v["adj"]}'] for k, v in aspects_info.items()}
        for k, v in scores.items():
            if isinstance(v, float):
                scores[k] = int(v)
        return Hint(hint_text, full_history, further_dialog, scores)

    def __str__(self):
        return self.text

    def __repr__(self):
        return self.text

    def better(self, other):
        cur_values = list(self.scores.values())
        cur_values[-1] = COML2SCORES[cur_values[-1]]
        other_values = list(other.scores.values())
        other_values[-1] = COML2SCORES[other_values[-1]]
        return sum(cur_values) > sum(other_values)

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