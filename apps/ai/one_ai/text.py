import re
import unicodedata

WORD_PATTERN = re.compile(r"\S+")
NO_WORD_PATTERN = re.compile(r"[^a-z0-9 ]+")
WHITESPACE_PATTERN = re.compile(r"\s+")
EDGE_PUNCTUATION = " ,.!?;:-\u2013\u2014"

def normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    without_accents = "".join(char for char in decomposed if not unicodedata.combining(char))
    return WHITESPACE_PATTERN.sub(" ", NO_WORD_PATTERN.sub(" ", without_accents)).strip()

def strip_wake_word(text: str, wake_word: str) -> str:
    words = list(WORD_PATTERN.finditer(text))
    tokens = normalize(wake_word.replace("_", " ")).split()

    if not words or not tokens:
        return text.strip()

    for candidate in (tokens, tokens[-1:]):
        matched = _matched_prefix_length(words, candidate)
        if matched:
            return text[words[matched - 1].end():].strip(EDGE_PUNCTUATION).strip()

    return text.strip()

def _matched_prefix_length(words: list[re.Match[str]], tokens: list[str]) -> int:
    if len(words) < len(tokens):
        return 0

    for index, token in enumerate(tokens):
        if normalize(words[index].group()) != token:
            return 0

    return len(tokens)