"""Rule-based recruitment email detection and classification."""

from dataclasses import dataclass

from app.models.application import ApplicationStatus


@dataclass(frozen=True)
class ClassificationResult:
    """Output of rule-based email classification."""

    is_recruitment_email: bool
    classification: str | None
    suggested_status: ApplicationStatus | None
    matched_rule: str | None


_CONTEXT_KEYWORDS = (
    "application",
    "applied",
    "candidate",
    "interview",
    "recruiting",
    "recruitment",
    "talent",
    "hiring",
    "position",
    "role",
    "career",
    "careers",
    "offer",
    "shortlisted",
    "resume",
    "greenhouse",
    "lever.co",
    "myworkday",
    "workday",
    "ashbyhq",
    "smartrecruiters",
    "icims",
    "jobvite",
)

# Ordered from most decisive outcomes to initial receipt confirmations.
_CLASSIFICATION_RULES: tuple[tuple[str, ApplicationStatus, tuple[str, ...]], ...] = (
    (
        "rejection_email",
        ApplicationStatus.REJECTED,
        (
            "not be moving forward",
            "not moving forward",
            "moved forward with other candidates",
            "moving forward with other candidates",
            "decided not to proceed",
            "regret to inform you",
            "unfortunately",
            "position has been filled",
            "application was unsuccessful",
            "not selected for",
            "cannot offer you",
        ),
    ),
    (
        "offer_email",
        ApplicationStatus.SELECTED,
        (
            "pleased to offer",
            "delighted to offer",
            "thrilled to offer",
            "excited to offer",
            "extend an offer",
            "formal offer",
            "offer of employment",
            "offer letter",
            "job offer",
            "congratulations on your offer",
        ),
    ),
    (
        "interview_invitation",
        ApplicationStatus.INTERVIEW,
        (
            "invite you to an interview",
            "invite you to interview",
            "interview invitation",
            "schedule an interview",
            "schedule a call",
            "schedule your interview",
            "technical interview",
            "phone screen",
            "hiring manager screen",
            "onsite interview",
            "final round",
            "availability for an interview",
            "book a time for an interview",
        ),
    ),
    (
        "shortlisting",
        ApplicationStatus.SHORTLISTED,
        (
            "shortlisted",
            "short-listed",
            "short list",
            "selected to move forward",
            "advancing to the next step",
            "moved to the next stage",
            "advancing to the next round",
            "passed the initial review",
        ),
    ),
    (
        "under_review",
        ApplicationStatus.UNDER_REVIEW,
        (
            "under review",
            "currently reviewing your application",
            "reviewing your application",
            "reviewing your resume",
            "being reviewed by",
            "hiring team is reviewing",
            "in review",
        ),
    ),
    (
        "application_confirmation",
        ApplicationStatus.RECEIVED,
        (
            "thank you for applying",
            "thanks for applying",
            "thank you for your application",
            "thanks for your application",
            "application received",
            "received your application",
            "we have received your application",
            "successfully submitted your application",
            "application confirmation",
            "confirm receipt of your application",
        ),
    ),
)


def classify_email(sender: str, subject: str, body_text: str) -> ClassificationResult:
    """Classify an email deterministically using recruitment rules."""
    combined = f"{sender}\n{subject}\n{body_text}".lower()

    has_recruitment_context = any(keyword in combined for keyword in _CONTEXT_KEYWORDS)
    if not has_recruitment_context:
        return ClassificationResult(
            is_recruitment_email=False,
            classification=None,
            suggested_status=None,
            matched_rule=None,
        )

    for classification, target_status, phrases in _CLASSIFICATION_RULES:
        for phrase in phrases:
            if phrase in combined:
                return ClassificationResult(
                    is_recruitment_email=True,
                    classification=classification,
                    suggested_status=target_status,
                    matched_rule=phrase,
                )

    return ClassificationResult(
        is_recruitment_email=False,
        classification=None,
        suggested_status=None,
        matched_rule=None,
    )

