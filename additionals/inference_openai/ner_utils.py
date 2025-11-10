from typing import Callable, List
import asyncio

from utils import parse_answer, get_utterances
from hint import Hint
from model_wrappers import ModelBase

# pipe = pipeline("token-classification", model="Mykes/med_ner_SDDCS")
# pipe = pipeline("token-classification", model="ekaterinatao/nerel-bio-RuBioRoBERTa-base")

def extract_entities(text):
    ents_str = []
    cur_ent = ""
    ents = pipe(text)
    for ent in ents:
        if "DRUG" in ent["entity"]:
            print(ent)
            if ent["word"].startswith("##"):
                cur_ent += ent["word"][2:]
            else:
                ents_str.append(cur_ent)
                cur_ent = ent["word"]
    return [ent for ent in ents_str if ent]

def extract_entities(text):
    prev_end = 0
    ents_str = []
    cur_ent = ""
    ents = pipe(text)
    for ent in ents:
#         if "CHEM" in ent["entity"]:
            print(ent)
            start, end = ent["start"], ent["end"]
            if start == prev_end:
                cur_ent += text[start:end]
            else:
                ents_str.append(cur_ent)
                cur_ent = text[start:end]
            prev_end = end
    return [ent for ent in ents_str if ent]


def extract_entities(text, pipe):
    ents_str = []
    cur_ent = ""
    ents = pipe(text)
    for ent in ents:
        if "DRUG" in ent["entity"]:
            if ent["word"].startswith("##"):
                cur_ent += ent["word"][2:]
            else:
                ents_str.append(cur_ent)
                cur_ent = ent["word"]
    return [ent for ent in ents_str if ent]