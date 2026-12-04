"""Tests the prompt builder using 10 diffferent events, 8 with context, for each English and Arabic """

from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime

from app.ai.event_prompt_builder import *

from backend.tests.event_flow_tests.prompt_builder_tester.objectBuilding import toEvent, toContext
from backend.tests.event_flow_tests.prompt_builder_tester.eval import evaluate

DATA_PATH = Path(__file__).resolve().parent / "data.json"

RESULTS_PATH = Path(__file__).resolve().parent / "results"

MAX_PROMPT_TOKENS = 1900
UNIFIED_SYS_PROMPT_VERSION = "2.2"

prompt_builder = promptBuilder()

def _fetchData(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as file:
        data = json.load(file)
    return data

def _retrieveEvents(path: Path = DATA_PATH) -> tuple[list, list]:
    data = _fetchData(path)
    return data["en"]["events"], data["ar"]["events"]

def buildPrompt(fullEvent: dict, lang: str, site_id: str = "default") -> str:
    event = toEvent(fullEvent["event"])

    if fullEvent["context"]:
        context = toContext(fullEvent["context"], event.event_id, site_id)
    else:
        context = None

    total_token_count = 0
    context_freedom_level = 4
    min_context_freedom = 2

    sys_prompt = prompt_builder.getSystemPrompt(lang=lang, version=UNIFIED_SYS_PROMPT_VERSION)

    total_token_count += sys_prompt[1]
    # print(f"Total token count after sys: {total_token_count}")

    user_prompt = prompt_builder.getUserPrompt(event=event, context=context, lang=lang)
    # print(f"total token count after both first try: {total_token_count + user_prompt[1]}")

    while((user_prompt[1] + total_token_count) > MAX_PROMPT_TOKENS):
        if context_freedom_level < min_context_freedom:
            user_prompt = prompt_builder.getUserPrompt(
                event=event, event_compact=True, context=context, context_freedom_level=min_context_freedom, lang=lang
            )
            # print(f"Final count after all tries: {total_token_count + user_prompt[1]}")
            break

        user_prompt = prompt_builder.getUserPrompt(
            event=event, context=context, context_freedom_level=context_freedom_level, lang=lang
            )
        context_freedom_level -= 1
        # print(f"user counf after trying again: {total_token_count + user_prompt[1]}")
    total_token_count += user_prompt[1]

    return f"\n\nSystem:\n{sys_prompt[0]}\n\nUser:\n{user_prompt[0]}\n\n==== Token Count = {total_token_count}\n\n"

def writeToFile(txt: str, path: Path) -> bool:
    # return True
    with open(path, "a", encoding="utf-8") as file:
        file.write(txt)
        return True
    return False

def build() -> str:

    RESULTS_PATH.mkdir(parents=True, exist_ok=True)

    resultsFileName = datetime.now().strftime("%I-%M-%S_%p.txt")
    resultPath = RESULTS_PATH / resultsFileName

    count = 0
    countLimit = 100

    enEvents, arEvents = _retrieveEvents()

    print("appending English prompts...\n")
    writeToFile("===================\nEnglish\n==================\n\n", resultPath)
    for ev in enEvents:
        if count > countLimit:
            break
        try:
            prompt = buildPrompt(ev, "en")
        except Exception as e:
            print(f"Error while trying to build the prompt: {e}")
            return ""

        writeToFile(prompt, resultPath)
        count += 1

    print("appending Arabic prompts...\n")
    writeToFile("\n===================\nArabic\n==================\n\n", resultPath)
    for ev in arEvents:
        if count > countLimit:
            break
        try:
            prompt = buildPrompt(ev, "ar")
        except Exception as e:
            print(f"Error while trying to build the prompt: {e}")
            return ""

        writeToFile(prompt, resultPath)
        count += 1

    print(f"All good, Wrote {count} prompts")
    return resultPath

if __name__ == "__main__":
    resPath = build()

    if resPath:
        evaluate(resPath)