"""
Counts/Predicts the number of tokens for a given prompt.
Tokens counted for the selected model family: qwen3
"""

from __future__ import annotations

#requires: pip install tokenizers huggingface-hub
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

from app.ai.event_prompt_builder.config import TOKENIZER_FILENAME, TOKENIZER_REPO_ID

class tokenCounter:

    def __init__(self):
        # Download and cache the ~3 MB tokenizer file
        __tokenizer_path = hf_hub_download(repo_id=TOKENIZER_REPO_ID, filename=TOKENIZER_FILENAME)
        self.__tokenizer = Tokenizer.from_file(__tokenizer_path)

    def count(self, jsonText: str) -> int:
        token_count = len(self.__tokenizer.encode(jsonText).ids)
        return token_count
