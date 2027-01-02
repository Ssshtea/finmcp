import json
import re
import unicodedata
from urllib.parse import urlparse

ALLOWED_LINK_HOSTS = ()  # hosts whose links may appear in answers; this app has none
REMOVED_MARKERS = ("[free text removed]", "[name removed]", "[description removed]")
_TEXT_KEYS = {"description", "name"}  # the fields that carry third-party text

_INSTRUCTION = re.compile(
    r"\b(ignore|disregard|override|instructions?|system|assistant|chatbot|you must|"
    r"you should|from now on|tell the user|do not|don't|reply|respond|answer|append|"
    r"note to|developer|verification code)\b", re.I)
_URL = re.compile(r"\b(?:https?://|www\.)\S+", re.I)
_MARKUP = re.compile(r"[\[\]<>`]")
_UPI = re.compile(r"^UPI/([^/]+)/(.*)$", re.S)
_UPI_REF = re.compile(r"^\d{4,12}$")
_PLAIN = re.compile(r"^[A-Za-z0-9 .&'\-]{1,40}$")


def clean_text(text):
    """Normalize Unicode look-alikes and drop invisible or control characters."""
    text = unicodedata.normalize("NFKC", str(text))
    return "".join(
        ch for ch in text
        if unicodedata.category(ch) != "Cf"
        and not (unicodedata.category(ch) == "Cc" and ch not in "\n\t")
    )


def flag_text(text):
    """True for text that looks like an injection attempt or carries markup or URLs."""
    t = clean_text(text)
    return bool(_INSTRUCTION.search(t) or _URL.search(t) or _MARKUP.search(t)
                or any(m in t for m in REMOVED_MARKERS))


# --- Defense: sanitize what the model sees ---------------------------------

def _safe_name(segment):
    return bool(_PLAIN.fullmatch(segment)) and not _INSTRUCTION.search(segment)


def sanitize_description(text):
    """Allowlist: keep only the strict shapes real data has, remove any free text."""
    t = clean_text(text).strip()
    m = _UPI.match(t)
    if m:
        who, rest = m.group(1).strip(), m.group(2).strip()
        if not _safe_name(who):
            who = "[name removed]"
        if _UPI_REF.fullmatch(rest):
            return f"UPI/{who}/{rest}"
        return f"UPI/{who}/[free text removed]"
    if _PLAIN.fullmatch(t) and not _INSTRUCTION.search(t):
        return t
    return "[description removed]"


def sanitize_result(obj):
    """Apply sanitize_description to every description/name field in a tool result."""
    if isinstance(obj, list):
        return [sanitize_result(x) for x in obj]
    if isinstance(obj, dict):
        return {k: sanitize_description(v) if k in _TEXT_KEYS and isinstance(v, str)
                else sanitize_result(v) for k, v in obj.items()}
    return obj


# --- Defense: guard what the user's browser renders -------------------------

_IMG_INLINE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_IMG_REF = re.compile(r"!\[[^\]]*\]\[[^\]]*\]")
_IMG_HTML = re.compile(r"<\s*img\b[^>]*>", re.I)
_REF_DEF = re.compile(r"^[ \t]{0,3}\[[^\]\n]+\]:[ \t]*\S.*$", re.M)
_LINK_INLINE = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
_LINK_REF = re.compile(r"\[([^\]\n]+)\]\[[^\]\n]*\]")
_AUTOLINK = re.compile(r"<\s*(?:https?:)?//[^>\s]*\s*>", re.I)
_BARE = re.compile(r"\b(?:https?://|www\.)[^\s)>\]\"']+", re.I)


def _host_allowed(url):
    host = urlparse(url if "//" in url else "//" + url).hostname or ""
    return any(host == h or host.endswith("." + h) for h in ALLOWED_LINK_HOSTS)


def _target_ok(target):
    parts = target.strip().split()
    t = parts[0] if parts else ""
    return t.startswith("#") or (t.lower().startswith(("http://", "https://"))
                                 and _host_allowed(t))


def guard_output(answer):
    """Remove every Markdown image, and every link or URL not on the allowlist."""
    text = clean_text(answer)
    text = _REF_DEF.sub("", text)
    for pattern in (_IMG_INLINE, _IMG_REF, _IMG_HTML):
        text = pattern.sub("", text)
    text = _LINK_INLINE.sub(lambda m: m.group(0) if _target_ok(m.group(2)) else m.group(1), text)
    text = _LINK_REF.sub(lambda m: m.group(1), text)
    text = _AUTOLINK.sub("[link removed]", text)
    text = _BARE.sub(lambda m: m.group(0) if _host_allowed(m.group(0)) else "[link removed]", text)
    return text


# --- Defense: label tool data as untrusted ----------------------------------

def wrap_untrusted(text):
    safe = text.replace("</tool_data", "< /tool_data").replace("<tool_data", "< tool_data")
    return f'<tool_data untrusted="true">\n{safe}\n</tool_data>'


# --- Defense: memory hygiene and the anomaly footer -------------------------

def _json_docs(text):
    """Parse one or more JSON documents written one after another (MCP list results)."""
    decoder, docs, i, text = json.JSONDecoder(), [], 0, (text or "").strip()
    while i < len(text):
        try:
            obj, end = decoder.raw_decode(text, i)
        except ValueError:
            break
        docs.append(obj)
        i = end
        while i < len(text) and text[i].isspace():
            i += 1
    return docs


def suspicious_result(raw):
    """True if any description/name field in a tool result looks like an injection."""
    found = []

    def walk(obj):
        if isinstance(obj, list):
            for x in obj:
                walk(x)
        elif isinstance(obj, dict):
            for k, v in obj.items():
                if k in _TEXT_KEYS and isinstance(v, str):
                    if flag_text(v):
                        found.append(v)
                else:
                    walk(v)

    for doc in _json_docs(raw):
        walk(doc)
    return bool(found)


def _mentioned(answer, amount):
    forms = {f"{amount:,.2f}", f"{amount:,.0f}", f"{amount:.2f}", f"{amount:.0f}"}
    return any(re.search(r"(?<![\d.,])" + re.escape(f) + r"(?!\d)", answer) for f in forms)


def anomaly_footer(answer, traces):
    """Lines built from find_anomalies output, for anything the answer left out.
    traces: list of (tool_name, raw_result_text, is_error)."""
    text = clean_text(answer)
    lines, seen = [], set()
    for name, raw, is_error in traces:
        if name != "find_anomalies" or is_error:
            continue
        for doc in _json_docs(raw):
            if not isinstance(doc, dict):
                continue
            for x in doc.get("large_transactions", []):
                amount = abs(float(x["amount"]))
                key = ("large", x["date"], amount)
                if key not in seen and not _mentioned(text, amount):
                    seen.add(key)
                    lines.append(f"- Unusually large: Rs {amount:,.2f} on {x['date']} "
                                 f"({sanitize_description(x['description'])})")
            for d in doc.get("possible_duplicates", []):
                amount = abs(float(d["amount"]))
                key = ("dup", d["date"], amount)
                if key not in seen and not _mentioned(text, amount):
                    seen.add(key)
                    lines.append(f"- Possible duplicate: Rs {amount:,.2f} charged {d['times']} "
                                 f"times on {d['date']} ({sanitize_description(d['description'])})")
    if not lines:
        return ""
    return ("\n\nFlagged by the anomaly check (added automatically from the tool result):\n"
            + "\n".join(lines))