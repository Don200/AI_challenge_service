import re
import warnings
from typing import Union, List

from model_wrappers import Messages

aspects_info = {
     "RELEVANCE": {"adj": "relevant", "neg":"irrelevant", "pattern": re.compile(r"RELEVANCE:\s?([01])"), "default": 1},
     "CORRECTNESS": {"adj": "correct", "neg":"incorrect", "pattern": re.compile(r"CORRECTNESS:\s?([01])"), "default": 1},
     "COMPLETENESS": {"adj": "complete", "neg":"incomplete", "pattern": re.compile(r"COMPLETENESS:\s?(COMPLETE|INCOMPLETE|REDUNDANT)"), "default": "COMPLETE"},
}

def stringify_list(items):
    if len(items) == 0:
        return ""
    if len(items) == 1:
        return items[0]
    prefix = ", ".join(items[:-1])
    suffix = f" and {items[-1]}"
    return prefix + suffix

def parse_answer(completion, tag="result"):
    ans_pattern = re.compile(f"<{tag}>(.*?)</{tag}>", re.DOTALL)
    match = ans_pattern.search(completion)
    if match:
        answer = match.group(1)
        return answer
    # warnings.warn(f"Could not find <{tag}> in the completion: {completion}. Using full completion as answer.")
    return completion

def parse_to_chatml(text, merge_consecutive=True):
        lines = [line.strip() for line in text.strip().split('\n') if line.strip()]

        messages = []
        current_speaker = None
        current_message_parts = []

        pharmacist_patterns = ['Фармацевт:', 'фармацевт:', 'Pharmacist:', 'pharmacist:', 'Оператор:', 'оператор:']
        client_patterns = ['Клиент:', 'клиент:', 'Client:', 'client:', 'Пользователь:', 'пользователь:']

        def save_current_message():
            if current_speaker and current_message_parts:
                content = ' '.join(current_message_parts).strip()
                if content:
                    messages.append({
                        "role": current_speaker,
                        "content": content
                    })

        for line in lines:
            is_pharmacist = any(line.startswith(pattern) for pattern in pharmacist_patterns)
            is_client = any(line.startswith(pattern) for pattern in client_patterns)

            if is_pharmacist or is_client:
                new_speaker = "assistant" if is_pharmacist else "user"

                if current_speaker != new_speaker or not merge_consecutive:
                    save_current_message()

                    current_speaker = new_speaker
                    current_message_parts = []

                message_text = line
                for pattern in pharmacist_patterns + client_patterns:
                    if line.startswith(pattern):
                        message_text = line[len(pattern):].strip()
                        break

                if message_text:
                    current_message_parts.append(message_text)

            else:
                if current_speaker and line:
                    current_message_parts.append(line)

        save_current_message()
        return messages


def get_utterances(text:str=None, messages:Messages=None, n_prev:int=None, n_next:int=None) -> List[str]:
    assert text is not None or messages is not None, "Provide either messages or text"
    utterances = []
    if messages is None:
        messages = parse_to_chatml(text)
    start = max(0, len(messages) - n_prev) if n_prev is not None else 0
    end = n_next if n_next is not None else len(messages)
    for message in messages[start:end]:
        if message['role'] == 'user':
            role = 'Client'
        else:
            role = 'Pharmacist'
        utterances.append(f'{role}: {message["content"]}')
    return utterances


def format_sample(history, further_dialog, last_message, hint_text, next_n_messages: int = 5, prev_n_messages: int = 2) -> str:
    prev_utterances = get_utterances(text=history, n_prev=prev_n_messages)
    prev_utterances.append(f'**Client: {last_message}**')
    prev_dialog = "\n".join(prev_utterances)
    output = f"<Dialog History>: {prev_dialog}\n"
    output += f"**<AI Hint>: {hint_text}**\n"
    further_utterances = get_utterances(text, further_dialog, n_next=next_n_messages)
    further_dialog = "\n".join(further_utterances)
    if further_dialog:
        output += f"<Further Dialog>: {further_dialog}\n"
    return output

def format_context(search_results, subtitle="CHUNK", show_url=False):
    chunks = [res for res in search_results if res["content"]]
    context = []
    for i, chunk in enumerate(chunks):
        content = chunk["content"]
        if show_url:
            url = chunk["url"]
            context.append(f"SOURCE #{i}\n{url}\n{content}")
        else:
            context.append(f"SOURCE #{i}\n{content}")
    return "\n".join(context)