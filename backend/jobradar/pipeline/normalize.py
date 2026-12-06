import re

_SUFFIXES = {"inc", "llc", "ltd", "corp", "corporation", "co", "gmbh"}


def normalize_company_name(name: str) -> str:
    words = re.sub(r"[^\w\s]", "", name.lower()).split()
    while words and words[-1] in _SUFFIXES:
        words.pop()
    return " ".join(words)
