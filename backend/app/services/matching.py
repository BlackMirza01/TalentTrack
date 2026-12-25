"""Hybrid ranking: must-have filter + skill overlap + experience + keyword similarity.

Important: scoring ignores the candidate's name field (fairness-ish baseline).
AI suggests ranks — never auto-rejects.
"""

from __future__ import annotations

import math
import re
from collections import Counter


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9+#.]{2,}", (text or "").lower())


def _skill_set(skills_csv: str) -> set[str]:
    return {s.strip().lower() for s in (skills_csv or "").split(",") if s.strip()}


def _cosine_tfidf(a: str, b: str) -> float:
    """Tiny bag-of-words cosine — fine for a demo, no sklearn needed."""
    ta, tb = _tokenize(a), _tokenize(b)
    if not ta or not tb:
        return 0.0
    ca, cb = Counter(ta), Counter(tb)
    vocab = set(ca) | set(cb)
    # idf-ish weighting so rare tokens matter a bit more
    n = 2
    def tfidf(c: Counter, term: str) -> float:
        df = (1 if term in ca else 0) + (1 if term in cb else 0)
        idf = math.log((n + 1) / (df + 1)) + 1
        return c[term] * idf

    va = [tfidf(ca, t) for t in vocab]
    vb = [tfidf(cb, t) for t in vocab]
    dot = sum(x * y for x, y in zip(va, vb, strict=True))
    na = math.sqrt(sum(x * x for x in va))
    nb = math.sqrt(sum(y * y for y in vb))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def score_candidate(
    *,
    job_must_haves: str,
    job_nice_to_haves: str,
    job_description: str,
    job_min_years: int,
    candidate_skills: str,
    candidate_years: float,
    candidate_summary: str,
    candidate_raw_text: str,
    candidate_name: str = "",  # intentionally unused in scoring
) -> dict:
    """Return score 0-100, must_haves_met, missing list, explanation.

    `candidate_name` is accepted so callers don't have to strip it, but we
    never feed it into the similarity features.
    """
    _ = candidate_name  # fairness: name must not influence score

    must = _skill_set(job_must_haves)
    nice = _skill_set(job_nice_to_haves)
    cand = _skill_set(candidate_skills)

    # also peek at raw CV tokens for skills written as prose
    raw_tokens = set(_tokenize(candidate_raw_text + " " + candidate_summary))
    cand_expanded = cand | {s for s in must | nice if s.replace(" ", "") in "".join(raw_tokens) or s in raw_tokens}

    missing = sorted(must - cand_expanded)
    must_haves_met = len(missing) == 0

    if must:
        must_ratio = (len(must) - len(missing)) / len(must)
    else:
        must_ratio = 1.0

    if nice:
        nice_hits = len(nice & cand_expanded)
        nice_ratio = nice_hits / len(nice)
    else:
        nice_ratio = 0.0

    # experience: full credit at/above min, soft penalty below
    if job_min_years <= 0:
        exp_score = 1.0
    else:
        exp_score = min(1.0, candidate_years / job_min_years)

    # keyword similarity over job description vs CV body (no name)
    body = f"{candidate_skills} {candidate_summary} {candidate_raw_text}"
    # scrub name tokens if somehow present in body — belt & suspenders
    if candidate_name:
        for part in candidate_name.lower().split():
            if len(part) > 2:
                body = re.sub(rf"\b{re.escape(part)}\b", " ", body, flags=re.I)
    keyword_sim = _cosine_tfidf(job_description + " " + job_must_haves + " " + job_nice_to_haves, body)

    # weighted hybrid — must-haves dominate
    raw = (
        0.45 * must_ratio
        + 0.20 * nice_ratio
        + 0.20 * exp_score
        + 0.15 * keyword_sim
    )
    # if must-haves fail, cap score so they sort below passers but still visible
    if not must_haves_met:
        raw = min(raw, 0.49)

    score = round(raw * 100, 1)

    bits = []
    if must_haves_met:
        bits.append(f"Meets all must-haves ({', '.join(sorted(must)) or 'none listed'}).")
    else:
        bits.append(f"Missing must-haves: {', '.join(missing)}.")
    if nice:
        hits = sorted(nice & cand_expanded)
        bits.append(f"Nice-to-haves matched: {', '.join(hits) or 'none'} ({int(nice_ratio * 100)}%).")
    bits.append(
        f"Experience {candidate_years:.0f}y vs required {job_min_years}y "
        f"({int(exp_score * 100)}% credit)."
    )
    bits.append(f"Keyword similarity {keyword_sim:.2f}.")
    bits.append("Suggestion only — a human decides next stage (no auto-reject).")

    return {
        "score": score,
        "must_haves_met": must_haves_met,
        "missing_must_haves": missing,
        "explanation": " ".join(bits),
        "components": {
            "must_ratio": must_ratio,
            "nice_ratio": nice_ratio,
            "exp_score": exp_score,
            "keyword_sim": keyword_sim,
        },
    }
