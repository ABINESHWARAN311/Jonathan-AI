"""Local writing helpers for common workplace email drafts."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EmailDraft:
    subject: str
    body: str


def draft_sick_leave(days: int = 2) -> EmailDraft:
    if not 1 <= days <= 30:
        raise ValueError("Leave duration must be between 1 and 30 days.")
    duration = f"{days} day" if days == 1 else f"{days} days"
    body = (
        "Hi [Manager's Name],\n\n"
        f"I'm feeling unwell and would like to request sick leave for the next {duration}. "
        "I'll keep you updated if I need any additional time to recover.\n\n"
        "I'll ensure any urgent work is handed over or shared before I step away, "
        "where possible.\n\n"
        "Thank you for your understanding.\n\n"
        "Regards,\n[Your Name]"
    )
    return EmailDraft(subject=f"Sick Leave Request – {duration}", body=body)
