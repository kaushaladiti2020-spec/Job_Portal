import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
_SPECIAL_TOKEN = re.compile(r"(?<![\w])(?:c\+\+|c#|\.net|node\.js)(?![\w])", re.I)
_TOKEN = re.compile(r"(?<![\w])(?:c\+\+|c#|\.net|node\.js|[a-z0-9]+(?:[.+#/-][a-z0-9+#]+)*)(?![\w])", re.I)


def tokenize(text):
    prepared = _SPECIAL_TOKEN.sub(lambda match: match.group(0).lower().replace(".", "dot").replace("+", "plus").replace("#", "sharp"), text)
    tokens = _TOKEN.findall(prepared.lower())
    stopwords = {word.strip().lower() for word in (DATA_DIR / "stopwords.txt").read_text(encoding="utf-8").splitlines() if word.strip()}
    return [token for token in tokens if token not in stopwords]


def preprocess(text):
    return " ".join(tokenize(text))
