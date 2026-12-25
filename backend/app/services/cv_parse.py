"""Mock CV parser — deterministic heuristics, no real LLM calls."""

from __future__ import annotations

import logging
import re
from pathlib import Path

log = logging.getLogger(__name__)

# Common tech / soft skills we sniff for in demo CVs
KNOWN_SKILLS = [
    "python",
    "javascript",
    "typescript",
    "react",
    "vue",
    "angular",
    "fastapi",
    "django",
    "flask",
    "sql",
    "postgresql",
    "mysql",
    "sqlite",
    "mongodb",
    "redis",
    "docker",
    "kubernetes",
    "aws",
    "azure",
    "gcp",
    "java",
    "kotlin",
    "swift",
    "go",
    "rust",
    "c++",
    "c#",
    ".net",
    "nodejs",
    "node.js",
    "express",
    "graphql",
    "rest",
    "git",
    "ci/cd",
    "terraform",
    "linux",
    "agile",
    "scrum",
    "machine learning",
    "ml",
    "data science",
    "pandas",
    "numpy",
    "excel",
    "tableau",
    "power bi",
    "figma",
    "ux",
    "ui",
    "html",
    "css",
    "sass",
    "communication",
    "leadership",
    "project management",
    "sales",
    "crm",
    "recruiting",
    "hr",
]


def extract_text_from_file(path: Path) -> str:
    """Try pdfplumber / docx / plain text. Fail soft."""
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        try:
            import pdfplumber

            chunks: list[str] = []
            with pdfplumber.open(path) as pdf:
                for page in pdf.pages:
                    chunks.append(page.extract_text() or "")
            return "\n".join(chunks).strip()
        except Exception:
            log.warning("could not read PDF %s, falling back to plain text", path.name, exc_info=True)
    if suffix in {".docx"}:
        try:
            from docx import Document

            doc = Document(str(path))
            return "\n".join(p.text for p in doc.paragraphs).strip()
        except Exception:
            log.warning("could not read DOCX %s, falling back to plain text", path.name, exc_info=True)
    # plaintext / unknown
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""


def _find_email(text: str) -> str | None:
    m = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    return m.group(0).lower() if m else None


def _find_phone(text: str) -> str:
    m = re.search(r"(\+?\d[\d\s().-]{7,}\d)", text)
    return m.group(1).strip() if m else ""


def _find_name(text: str, email: str | None) -> str:
    # First non-empty line that doesn't look like contact junk
    for line in text.splitlines():
        line = line.strip()
        if not line or len(line) > 60:
            continue
        if "@" in line or re.search(r"\d{3,}", line):
            continue
        if any(k in line.lower() for k in ("curriculum", "resume", "cv", "experience", "skills")):
            continue
        # Prefer 2–4 capitalized words
        words = line.split()
        if 1 <= len(words) <= 4:
            return line
    if email:
        local = email.split("@")[0].replace(".", " ").replace("_", " ")
        return local.title()
    return "Unknown Candidate"


def _find_years(text: str) -> float:
    # "5 years", "8+ years of experience", etc.
    patterns = [
        r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)\s+(?:of\s+)?(?:experience|exp)",
        r"experience[:\s]+(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)",
        r"(\d+(?:\.\d+)?)\+?\s*(?:years|yrs)",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.I)
        if m:
            return float(m.group(1))
    # crude fallback from date ranges like 2018-2023
    years = re.findall(r"(20\d{2}|19\d{2})\s*[-–]\s*(20\d{2}|present|now)", text, re.I)
    if years:
        total = 0.0
        for start, end in years:
            end_y = 2026 if end.lower() in {"present", "now"} else int(end)
            total += max(0, end_y - int(start))
        return min(total, 40.0)
    return 0.0


def _find_skills(text: str) -> list[str]:
    lower = text.lower()
    found = []
    for skill in KNOWN_SKILLS:
        # word-ish boundary so "go" doesn't match "good"
        if re.search(rf"(?<![a-z]){re.escape(skill)}(?![a-z])", lower):
            found.append(skill)
    # de-dupe preserving order
    seen = set()
    out = []
    for s in found:
        if s not in seen:
            seen.add(s)
            out.append(s)
    return out


def _find_education(text: str) -> str:
    lines = text.splitlines()
    edu_bits = []
    capture = False
    for line in lines:
        low = line.lower().strip()
        if "education" in low or "university" in low or "degree" in low or "bachelor" in low or "master" in low:
            capture = True
        if capture and line.strip():
            edu_bits.append(line.strip())
            if len(edu_bits) >= 4:
                break
    return " | ".join(edu_bits)[:500]


def _find_summary(text: str) -> str:
    # first ~400 chars of body after name-ish header
    cleaned = re.sub(r"\s+", " ", text).strip()
    return cleaned[:400]


def parse_cv_text(text: str, fallback_email: str | None = None, fallback_name: str | None = None) -> dict:
    """Deterministic mock parse. Name is extracted but matching must ignore it."""
    email = _find_email(text) or (fallback_email or "").lower() or None
    name = fallback_name or _find_name(text, email)
    skills = _find_skills(text)
    return {
        "email": email,
        "full_name": name,
        "phone": _find_phone(text),
        "skills": ", ".join(skills),
        "years_experience": _find_years(text),
        "education": _find_education(text),
        "summary": _find_summary(text),
        "raw_cv_text": text,
    }


def parse_cv_file(
    path: Path, fallback_email: str | None = None, fallback_name: str | None = None
) -> dict:
    text = extract_text_from_file(path)
    return parse_cv_text(text, fallback_email=fallback_email, fallback_name=fallback_name)
