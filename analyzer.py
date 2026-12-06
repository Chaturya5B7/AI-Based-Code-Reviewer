"""
Rule-based + ML-inspired code analysis engine.
Supports: Python, JavaScript, Java, C, C++, PHP, Ruby, Go.
"""

import re
from typing import Tuple

# ─── Language-specific patterns ───────────────────────────────────────────────

PATTERNS = {
    "Python": {
        "function": r"\bdef\s+\w+",
        "comment":  r"#[^\n]*|\"\"\".*?\"\"\"|'''.*?'''",
        "loop":     r"\b(for|while)\b",
        "class":    r"\bclass\s+\w+",
    },
    "JavaScript": {
        "function": r"\b(function\s+\w+|\w+\s*=\s*(async\s*)?\(.*?\)\s*=>|\bconst\s+\w+\s*=\s*function)",
        "comment":  r"//[^\n]*|/\*.*?\*/",
        "loop":     r"\b(for|while|forEach|map|filter)\b",
        "class":    r"\bclass\s+\w+",
    },
    "Java": {
        "function": r"\b(public|private|protected|static)[\w\s<>\[\]]*\s+\w+\s*\(",
        "comment":  r"//[^\n]*|/\*.*?\*/",
        "loop":     r"\b(for|while|do)\b",
        "class":    r"\bclass\s+\w+",
    },
    "C": {
        "function": r"\w[\w\s\*]+\s+\w+\s*\([^;]*\)\s*\{",
        "comment":  r"//[^\n]*|/\*.*?\*/",
        "loop":     r"\b(for|while|do)\b",
        "class":    r"struct\s+\w+",
    },
    "C++": {
        "function": r"\w[\w\s\*:<>]+\s+\w+\s*\([^;]*\)\s*(const\s*)?\{",
        "comment":  r"//[^\n]*|/\*.*?\*/",
        "loop":     r"\b(for|while|do)\b",
        "class":    r"\b(class|struct)\s+\w+",
    },
    "HTML": {
        "function": r"<(div|section|article|header|footer|main|nav|form|table)\b",
        "comment":  r"<!--.*?-->",
        "loop":     r"<(ul|ol|table|select)\b",
        "class":    r'class=["\'][^"\']+["\']',
    },
    "CSS": {
        "function": r"[\w\-]+\s*\{",
        "comment":  r"/\*.*?\*/",
        "loop":     r"@(media|keyframes|supports)\b",
        "class":    r"\.([\w\-]+)\s*\{",
    },
}

# Generic fallback
_DEFAULT_PATTERNS = PATTERNS["Python"]

# ─── Security / bug smell keywords ────────────────────────────────────────────

SECURITY_SMELLS = [
    (r"eval\s*\(", "Use of eval() — potential code injection risk"),
    (r"exec\s*\(", "Use of exec() — potential code injection risk"),
    (r"os\.system\s*\(", "Shell injection risk via os.system()"),
    (r"subprocess\.call\s*\(.*shell\s*=\s*True", "Shell=True subprocess — command injection risk"),
    (r"password\s*=\s*['\"][^'\"]+['\"]", "Hardcoded password detected"),
    (r"secret\s*=\s*['\"][^'\"]+['\"]", "Hardcoded secret detected"),
    (r"SELECT\s+\*\s+FROM", "Wildcard SQL SELECT — consider specifying columns"),
    (r"md5\s*\(", "MD5 is cryptographically weak; use SHA-256+"),
    (r"TODO|FIXME|HACK|XXX", "Unresolved TODO / FIXME in code"),
]

BUG_SMELLS = [
    (r"except\s*:", "Bare except clause — catches all exceptions, including system exits"),
    (r"pass\s*$", "Empty pass block — may silently swallow errors"),
    (r"print\s*\(", "Debug print statement left in code"),
    (r"\bNone\s*==", "Comparison to None with == — use 'is None'"),
    (r"==['\"]true['\"]|==['\"]false['\"]", "String comparison to boolean — likely a bug"),
    (r"\binfinity\b", "Infinite value without guard"),
]

EFFICIENCY_SMELLS = [
    (r"for.*in.*range.*len\(", "Use enumerate() instead of range(len())"),
    (r"\+\s*=.*str\(", "String concatenation in loop — use list + join()"),
    (r"import \*", "Wildcard import — pollutes namespace"),
    (r"global\s+\w+", "Use of global variable — consider refactoring"),
    (r"time\.sleep\(0\)", "time.sleep(0) — no-op, consider removing"),
]

# ─── Public API ───────────────────────────────────────────────────────────────

def _get_patterns(language: str) -> dict:
    return PATTERNS.get(language, _DEFAULT_PATTERNS)


def analyze_code(code: str, language: str) -> dict:
    """Return a structured review dict."""
    p = _get_patterns(language)
    flags = re.DOTALL | re.IGNORECASE

    functions = len(re.findall(p["function"], code))
    comments  = len(re.findall(p["comment"],  code, re.DOTALL))
    loops     = len(re.findall(p["loop"],     code))

    # Bug analysis
    bug_hits = [(msg) for pat, msg in BUG_SMELLS if re.search(pat, code, flags)]
    if bug_hits:
        bugs = "⚠️ " + " | ".join(bug_hits[:3])
    else:
        bugs = "✅ No obvious bugs detected."

    # Security analysis
    sec_hits = [msg for pat, msg in SECURITY_SMELLS if re.search(pat, code, flags)]
    if sec_hits:
        security = "🔴 " + " | ".join(sec_hits[:3])
    else:
        security = "✅ No obvious security issues."

    # Efficiency analysis
    eff_hits = [msg for pat, msg in EFFICIENCY_SMELLS if re.search(pat, code, flags)]
    if eff_hits:
        efficiency = "⚡ " + " | ".join(eff_hits[:2])
    else:
        efficiency = "✅ Code appears efficient."

    # Readability heuristic
    lines = code.splitlines()
    avg_len = sum(len(l) for l in lines) / max(len(lines), 1)
    long_lines = sum(1 for l in lines if len(l) > 100)
    if long_lines > 3:
        readability = f"⚠️ {long_lines} lines exceed 100 chars — consider breaking them up."
    elif comments == 0 and len(lines) > 20:
        readability = "⚠️ No comments found — add docstrings / inline comments."
    else:
        readability = "✅ Readability looks good."

    return {
        "functions":  functions,
        "comments":   comments,
        "loops":      loops,
        "bugs":       bugs,
        "security":   security,
        "efficiency": efficiency,
        "readability": readability,
    }


def get_score(code: str, language: str) -> Tuple[float, dict]:
    """Return overall score (1-10) and per-dimension breakdown."""
    p = _get_patterns(language)
    flags = re.DOTALL | re.IGNORECASE
    lines = code.splitlines()
    total_lines = max(len(lines), 1)

    # ── Dimension scores (each 0-10) ──────────────────────────────────────────
    # 1. Comments quality (0-10)
    comment_count = len(re.findall(p["comment"], code, re.DOTALL))
    comment_ratio = comment_count / total_lines
    comments_score = min(10, round(comment_ratio * 50 + 3))   # baseline 3, max 10

    # 2. Structure (functions & classes) (0-10)
    func_count  = len(re.findall(p["function"], code))
    class_count = len(re.findall(p.get("class", r"^\b$"), code))
    structure_score = min(10, 3 + func_count * 1.5 + class_count * 1)

    # 3. Loops / control flow (0-10)
    loop_count  = len(re.findall(p["loop"], code))
    loops_score = min(10, 4 + loop_count * 0.8)

    # 4. Cleanliness — penalise smells (0-10)
    penalties = sum(1 for pat, _ in (BUG_SMELLS + SECURITY_SMELLS + EFFICIENCY_SMELLS)
                    if re.search(pat, code, flags))
    clean_score = max(1, 10 - penalties * 1.5)

    # 5. Length / completeness (0-10)
    length_score = min(10, 3 + total_lines * 0.15)

    # ── Weighted overall ──────────────────────────────────────────────────────
    weights = {
        "Comments":  (comments_score,  0.20),
        "Structure": (structure_score, 0.25),
        "Loops":     (loops_score,     0.15),
        "Cleanliness":(clean_score,    0.30),
        "Length":    (length_score,    0.10),
    }
    overall = sum(v * w for v, w in weights.values())
    overall = round(min(10, max(1, overall)), 1)

    breakdown = {k: round(min(10, max(1, v)), 1) for k, (v, _) in weights.items()}
    return overall, breakdown


def get_suggestions(code: str, language: str) -> list:
    """Return a list of actionable improvement suggestions."""
    suggestions = []
    flags = re.DOTALL | re.IGNORECASE
    p = _get_patterns(language)
    lines = code.splitlines()

    if not re.search(p["function"], code):
        suggestions.append("Wrap reusable logic into functions to improve modularity.")

    if not re.search(p["comment"], code, re.DOTALL) and len(lines) > 10:
        suggestions.append("Add comments / docstrings to explain complex sections.")

    long_lines = [i+1 for i, l in enumerate(lines) if len(l) > 100]
    if long_lines:
        suggestions.append(f"Lines {long_lines[:3]} exceed 100 chars — break them into shorter statements.")

    for pat, msg in SECURITY_SMELLS:
        if re.search(pat, code, flags):
            suggestions.append(f"Security: {msg}")

    for pat, msg in EFFICIENCY_SMELLS:
        if re.search(pat, code, flags):
            suggestions.append(f"Efficiency: {msg}")

    for pat, msg in BUG_SMELLS:
        if re.search(pat, code, flags):
            suggestions.append(f"Potential bug: {msg}")

    if len(lines) > 200:
        suggestions.append("File is large (>200 lines) — consider splitting into modules.")

    # Deduplicate
    seen = set()
    unique = []
    for s in suggestions:
        if s not in seen:
            seen.add(s)
            unique.append(s)

    return unique[:8]
