import re
import unicodedata

_SUFFIX_RE = re.compile(r"\b(llc|inc|corp|co|company|l\.l\.c\.|ltd|limited)\b", re.I)
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")

def norm_name(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKD", s).encode("ascii","ignore").decode("ascii")
    s = s.lower()
    s = _SUFFIX_RE.sub(" ", s)
    s = _NON_ALNUM_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s
