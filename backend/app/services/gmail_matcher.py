"""Match detected recruitment emails against the authenticated user's companies and applications."""

import re
import uuid
from dataclasses import dataclass
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models.application import JobApplication
from app.models.company import Company

_EMAIL_DOMAIN_RE = re.compile(r"@([a-z0-9.-]+\.[a-z]{2,})", re.IGNORECASE)
_SENDER_NAME_RE = re.compile(r'^\s*"?([^"<]+?)"?\s*<')
_COMMON_ATS_DOMAINS = frozenset(
    {
        "greenhouse.io",
        "lever.co",
        "ashbyhq.com",
        "workday.com",
        "myworkday.com",
        "smartrecruiters.com",
        "icims.com",
        "jobvite.com",
        "gmail.com",
        "outlook.com",
        "yahoo.com",
    }
)


@dataclass
class MatchResult:
    """Best company and job application match for a synced email."""

    company_id: uuid.UUID | None
    company_name: str | None
    application_id: uuid.UUID | None
    confidence: str | None
    reason: str | None


def _extract_domain_root(sender: str) -> str | None:
    match = _EMAIL_DOMAIN_RE.search(sender)
    if not match:
        return None
    domain = match.group(1).lower()
    for ats in _COMMON_ATS_DOMAINS:
        if domain == ats or domain.endswith(f".{ats}"):
            return None
    parts = domain.split(".")
    return parts[-2] if len(parts) >= 2 else domain


def _hostname_from_url(url: str | None) -> str | None:
    if not url:
        return None
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    return host or None


def _extract_sender_display_name(sender: str) -> str | None:
    match = _SENDER_NAME_RE.match(sender)
    if not match:
        return None
    cleaned = re.sub(
        r"\b(recruiting|recruitment|careers|talent|jobs|hiring|team|hr)\b",
        "",
        match.group(1),
        flags=re.IGNORECASE,
    ).strip(" -|")
    return cleaned or None


def match_email_to_user_records(
    db: Session,
    user_id: uuid.UUID,
    *,
    sender: str,
    subject: str,
    body_text: str,
) -> MatchResult:
    """Find the best company and application match strictly within user_id's records."""
    companies = list(
        db.scalars(select(Company).where(Company.user_id == user_id)).all()
    )
    applications = list(
        db.scalars(
            select(JobApplication)
            .options(joinedload(JobApplication.company))
            .where(JobApplication.user_id == user_id)
            .order_by(JobApplication.applied_at.desc(), JobApplication.created_at.desc())
        ).all()
    )

    combined = f"{sender}\n{subject}\n{body_text}".lower()
    domain_root = _extract_domain_root(sender)
    sender_domain_match = _EMAIL_DOMAIN_RE.search(sender)
    sender_domain = sender_domain_match.group(1).lower() if sender_domain_match else None

    matched_company: Company | None = None
    company_reason: str | None = None

    for company in companies:
        name_pattern = rf"\b{re.escape(company.normalized_name)}\b"
        if re.search(name_pattern, combined):
            matched_company = company
            company_reason = f"Matched company name '{company.name}'"
            break

        if domain_root and domain_root == company.normalized_name.replace(" ", ""):
            matched_company = company
            company_reason = f"Matched sender domain to '{company.name}'"
            break

        for url in (company.website_url, company.careers_url):
            host = _hostname_from_url(url)
            if host and sender_domain and (sender_domain == host or sender_domain.endswith(f".{host}")):
                matched_company = company
                company_reason = f"Matched sender domain '{sender_domain}' to '{company.name}'"
                break
        if matched_company is not None:
            break

    candidate_company_name = (
        matched_company.name if matched_company is not None else _extract_sender_display_name(sender)
    )

    best_app: JobApplication | None = None
    best_score = 0
    best_reason = company_reason

    for app in applications:
        score = 0
        reasons: list[str] = []

        if matched_company is not None and app.company_id == matched_company.id:
            score += 2
            reasons.append(f"company '{matched_company.name}'")
        elif matched_company is not None:
            continue

        title_pattern = rf"\b{re.escape(app.normalized_job_title)}\b"
        if re.search(title_pattern, combined):
            score += 3
            reasons.append(f"role '{app.job_title}'")
        else:
            keywords = [word for word in app.normalized_job_title.split() if len(word) >= 4]
            keyword_hits = sum(1 for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", combined))
            if keywords and keyword_hits == len(keywords):
                score += 2
                reasons.append(f"role keywords '{app.job_title}'")
            elif keyword_hits > 0:
                score += 1
                reasons.append(f"partial role match '{app.job_title}'")

        if score > best_score:
            best_score = score
            best_app = app
            best_reason = "Matched " + " & ".join(reasons)

    if best_app is not None:
        confidence = "high" if best_score >= 5 else ("medium" if best_score >= 2 else "low")
        return MatchResult(
            company_id=best_app.company_id,
            company_name=best_app.company.name,
            application_id=best_app.id,
            confidence=confidence,
            reason=best_reason,
        )

    if matched_company is not None:
        return MatchResult(
            company_id=matched_company.id,
            company_name=matched_company.name,
            application_id=None,
            confidence="medium",
            reason=company_reason,
        )

    return MatchResult(
        company_id=None,
        company_name=candidate_company_name,
        application_id=None,
        confidence=None,
        reason=None,
    )

