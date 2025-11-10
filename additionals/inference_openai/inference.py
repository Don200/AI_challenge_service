import asyncio
import argparse
import json
import os
import sys
import time
from datetime import datetime
import warnings
from typing import Any, Dict, List, Tuple, Union

from tqdm import tqdm
import pandas as pd
import numpy as np
import fire
from sklearn.metrics import f1_score

from model_wrappers import OpenaiAPIModel, ModelBase, Messages
from utils import format_sample, parse_answer, aspects_info

class HintEvaluator:
    def __init__(
        self,
        model: ModelBase,
        input_file: str,
        output_file:str,
        system_prompt_path: str,
        evaluate: bool=False,
        next_n_messages: int=5,
        prev_n_messages: int=5,
    ):
        self.model = model
        self.input_filename = input_file
        self.output_filename = output_file
        self.system_prompt_path = system_prompt_path
        with open(self.system_prompt_path, "r") as f:
            self.system_prompt = f.read()
        self.do_evaluate = evaluate
        self.next_n_messages = next_n_messages
        self.prev_n_messages = prev_n_messages

    def load_data(self) -> Tuple[List[Dict[str, Any]], List[str]]:
        """Loads input data and forms prompts for generation

        Returns:
            List[Dict[str, Any]]: Input data
            List[str]: Prompts for generation
        """
        def get_messages(row):
            user_query = format_sample(
                    history=row['dialog_history'],
                    further_dialog=row['further_dialog'],
                    last_message=row['last_message'],
                    hint_text=row['hint_text'],
                    next_n_messages=self.next_n_messages,
                    prev_n_messages=self.prev_n_messages,
            )
            messages = [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_query}
            ]
            return messages
        data = pd.read_csv(self.input_filename)
        data[["dialog_history", "further_dialog"]] = data[["dialog_history", "further_dialog"]].fillna("")

        if self.do_evaluate:
            column_mapping = {}
            for info in aspects_info.values():
                adj = info["adj"]
                column_mapping[f"hint_{adj}"] = f"hint_{adj}_gt"
            data.rename(columns=column_mapping, inplace=True)

        data["messages"] = data.apply(get_messages, axis=1)
        messages = data["messages"].tolist()
        return data, messages

    def generate(
        self,
        input_data: List[Union[str, Messages]],
        chunk_size: int,
        sync: bool = False,
    ) -> List[str]:
        """Generates completions for the given prompts or messages

        Args:
            input_data (List[Union[str, Messages]]): Prompts or messages to generate for
            chunk_size (int): Number of inputs to process at a time
            sync (bool, optional): Whether to use synchronous generation (for API only)

        Returns:
            List[str]: Generated completions
        """
        completions = []
        chunks = [
            input_data[i : i + chunk_size]
            for i in range(0, len(input_data), chunk_size)
        ]
        bar = tqdm(total=len(input_data))
        for chunk in chunks:
            if isinstance(self.model, OpenaiAPIModel) and chunk_size > 1 and not sync:
                result = asyncio.run(self.model.generate_async(messages=chunk))
            else:
                result = self.model.generate(messages=chunk)
            assert len(result) == len(chunk)
            bar.update(len(result))
            completions.extend(result)
        return completions

    def process_completion(self, completion: str) -> Any:
        preds = {}
        final_answer = parse_answer(completion)
        for aspect, info in aspects_info.items():
            pattern = info["pattern"]
            adj = info["adj"]
            default = info["default"]
            matches = pattern.findall(final_answer)
            if matches:
                pred = matches[-1]
                if aspect in ["RELEVANCE", "CORRECTNESS"]:
                    try:
                        pred = float(pred)
                    except ValueError:
                        warnings.warn(f"Could not convert {pred} to int. Using default value: {default}.")
                        pred = default
            else:
                warnings.warn(f"Could not find {aspect} in the completion: {final_answer}. Using default value: {default}.")
                pred = default
            preds[f"hint_{adj}"] = pred
        return preds

    def evaluate(self, sub: pd.DataFrame) -> Dict[str, float]:
        f1s = {}
        for aspect, info in aspects_info.items():
            adj = info["adj"]
            predictions = sub[f'hint_{adj}'].tolist()
            targets = sub[f'hint_{adj}_gt'].tolist()
            if aspect in ["RELEVANCE", "CORRECTNESS"]:
                f1s[f"{aspect}"] = f1_score(targets, predictions)
            else:
                f1s[f"{aspect}"] = f1_score(targets, predictions, average="macro")
        f1s["overall"] = np.mean(list(f1s.values()))
        return f1s

    def run(
        self, chunk_size: int = 1, sync: bool = False, save: bool = True
    ) -> Tuple[Dict[str, float], List[Dict[str, Any]]]:
        """Runs generation and evaluation and saves the results

        Args:
            chunk_size (int): Number of inputs to process at a time
            sync (bool, optional): Whether to use synchronous generation (for API only)

        Returns:
            Dict[str, float]: Dict of metrics aggregated across all samples
            List[Dict[str, Any]]: Samples with predictions and scores added

        """
        data, messages = self.load_data()
        completions = self.generate(messages, chunk_size, sync)
        assert len(completions) == len(data)
        data["completions"] = completions
        preds = [self.process_completion(completion) for completion in completions]
        assert len(preds) == len(data)
        res_df = pd.DataFrame(preds)
        sub = data.join(res_df, how="left")
        if save:
            sub.to_csv(self.output_filename, index=False)
            print(f"Saved results to {self.output_filename}")
        for aspect, info in aspects_info.items():
            adj = info["adj"]
            print(f"{aspect}:", sub[f'hint_{adj}'].value_counts(normalize=True))
        if self.do_evaluate:
            f1s = self.evaluate(sub)
            print(f"F1: {f1s}")
        return sub


def main(
            model_name,
            base_url,
            system_prompt_path,
            input_file,
            output_dir,
            output_filename=None,
            evaluate=False,
            save_results=True,
            temperature=None,
            top_p=None,
            frequency_penalty=None,
            max_gen_length=4096,
            use_reasoning=False,
            next_n_messages=5,
            prev_n_messages=5,
            chunk_size=200,
            sync=False,
            ):
    model = OpenaiAPIModel(
        model_name=model_name,
        base_url=base_url,
        temperature=temperature,
        top_p=top_p,
        frequency_penalty=frequency_penalty,
        max_gen_length=max_gen_length,
        use_reasoning=use_reasoning
    )

    os.makedirs(output_dir, exist_ok=True)

    if output_filename is None:
        model_name_s = model_name.split("/")[-1]
        prompt_version = system_prompt_path.split("/")[-1].replace(".txt", "").strip()
        datetime_str = datetime.now().strftime("%Y%m%d%H%M%S")
        source = input_file.split("/")[-1].split("_")[0].replace(".csv", "").strip()
        params = model.stringify_params()
        cuts = f"n{next_n_messages}_p{prev_n_messages}"
        if use_reasoning:
            model_name_s += "-think"
        output_filename = f"{source}_{model_name_s}_{prompt_version}_{params}_{cuts}_{max_gen_length}.csv"

    output_file = os.path.join(output_dir, output_filename)
    evaluator = HintEvaluator(
        model=model,
        input_file=input_file,
        output_file=output_file,
        system_prompt_path=system_prompt_path,
        evaluate=evaluate,
        next_n_messages=next_n_messages,
        prev_n_messages=prev_n_messages
        )
    result = evaluator.run(chunk_size=chunk_size, save=save_results, sync=sync)
    return result


if __name__ == "__main__":
    fire.Fire(main)