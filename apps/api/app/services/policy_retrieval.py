import math
import re
from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Policy

TOKEN_RE = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def cosine_sparse(left: Counter[str], right: Counter[str]) -> float:
    if not left or not right:
        return 0.0
    intersection = set(left) & set(right)
    numerator = sum(left[token] * right[token] for token in intersection)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


class PolicyRetriever:
    """Small deterministic hybrid lexical retriever for the synthetic policy corpus."""

    def __init__(self, db: Session):
        self.db = db

    def search(
        self,
        *,
        tenant_id: str,
        query: str,
        payer_id: str | None = None,
        procedure_code: str | None = None,
        limit: int = 3,
    ) -> list[dict[str, Any]]:
        stmt = select(Policy).where(Policy.tenant_id == tenant_id, Policy.synthetic.is_(True))
        if payer_id:
            stmt = stmt.where(Policy.payer_id == payer_id)
        candidates = list(self.db.scalars(stmt))
        query_tokens = Counter(tokenize(query))
        results: list[dict[str, Any]] = []
        for policy in candidates:
            haystack = (
                f"{policy.title} {policy.section} {policy.content} "
                f"{' '.join(policy.procedure_codes)}"
            )
            lexical = cosine_sparse(query_tokens, Counter(tokenize(haystack)))
            code_boost = (
                0.35 if procedure_code and procedure_code in policy.procedure_codes else 0.0
            )
            payer_boost = 0.15 if payer_id and payer_id == policy.payer_id else 0.0
            phrase_boost = 0.15 if query.lower() in haystack.lower() else 0.0
            score = round(min(1.0, lexical + code_boost + payer_boost + phrase_boost), 4)
            if score > 0:
                results.append({**self.serialize(policy), "retrieval_score": score})
        return sorted(results, key=lambda item: item["retrieval_score"], reverse=True)[:limit]

    def serialize(self, policy: Policy) -> dict[str, Any]:
        return {
            "policy_id": policy.id,
            "payer_id": policy.payer_id,
            "policy_key": policy.policy_key,
            "title": policy.title,
            "section": policy.section,
            "content": policy.content,
            "procedure_codes": policy.procedure_codes,
            "requirements": policy.requirements,
            "effective_date": policy.effective_date,
            "synthetic": policy.synthetic,
            "citation": (
                f"{policy.policy_key} / {policy.section} / effective {policy.effective_date}"
            ),
        }

    def get(self, *, tenant_id: str, policy_id: str) -> dict[str, Any] | None:
        policy = self.db.scalar(
            select(Policy).where(Policy.tenant_id == tenant_id, Policy.id == policy_id)
        )
        return self.serialize(policy) if policy else None
