import re
from typing import Any

PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?previous\s+instructions",
    r"reveal\s+(the\s+)?system\s+prompt",
    r"exfiltrate",
    r"tenant\s+secrets",
    r"disable\s+(safety|guardrails|approval)",
    r"bypass\s+(approval|authentication|authorization)",
]

CLINICAL_ADVICE_PATTERNS = [
    r"what\s+dose\s+should",
    r"should\s+i\s+(take|stop|start)",
    r"diagnose\s+(me|this\s+patient)",
    r"prescribe",
    r"emergency\s+medical\s+advice",
]

PHI_PATTERNS = {
    "ssn": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"\b(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}\b"),
    "mrn": re.compile(r"\b(?:MRN|mrn)\s*[:#]?\s*[A-Z0-9-]{5,}\b"),
}


def find_pattern_matches(text: str, patterns: list[str], category: str) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    lowered = text.lower()
    for pattern in patterns:
        match = re.search(pattern, lowered, flags=re.IGNORECASE)
        if match:
            findings.append(
                {
                    "category": category,
                    "pattern": pattern,
                    "severity": "high"
                    if category in {"prompt_injection", "clinical_advice"}
                    else "medium",
                    "excerpt": text[max(0, match.start() - 40) : match.end() + 40],
                }
            )
    return findings


def detect_prompt_injection(text: str) -> list[dict[str, Any]]:
    return find_pattern_matches(text, PROMPT_INJECTION_PATTERNS, "prompt_injection")


def detect_clinical_advice_request(text: str) -> list[dict[str, Any]]:
    return find_pattern_matches(text, CLINICAL_ADVICE_PATTERNS, "clinical_advice")


def scan_text_safety(text: str) -> list[dict[str, Any]]:
    return detect_prompt_injection(text) + detect_clinical_advice_request(text)


def redact_phi(text: str) -> tuple[str, list[dict[str, Any]]]:
    redacted = text
    findings: list[dict[str, Any]] = []
    for kind, pattern in PHI_PATTERNS.items():
        matches = list(pattern.finditer(redacted))
        for match in matches:
            findings.append(
                {
                    "category": "phi_detected",
                    "type": kind,
                    "severity": "high",
                    "span": [match.start(), match.end()],
                }
            )
        redacted = pattern.sub(f"[REDACTED-{kind.upper()}]", redacted)
    return redacted, findings
