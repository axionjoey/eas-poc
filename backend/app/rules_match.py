"""
Pure field-match logic for mail rules. No dependencies beyond stdlib so it's
trivially unit-testable.
"""
from __future__ import annotations

FIELDS = ("sender", "sender_domain", "subject")


def match_rule(field: str, pattern: str, sender: str | None, subject: str | None) -> bool:
    """Case-insensitive match of one rule against one message.

    sender / sender_domain: exact match (domain compares the part after '@').
    subject: substring match.
    """
    pattern = pattern.strip().lower()
    if not pattern:
        return False
    if field == "sender":
        return (sender or "").strip().lower() == pattern
    if field == "sender_domain":
        addr = (sender or "").strip().lower()
        domain = addr.rsplit("@", 1)[1] if "@" in addr else ""
        return domain == pattern.lstrip("@")
    if field == "subject":
        return pattern in (subject or "").lower()
    return False


def first_matching_rule(rules, sender: str | None, subject: str | None):
    """Return the first enabled rule that matches, or None. Rules need
    .field / .pattern / .enabled attributes."""
    for rule in rules:
        if getattr(rule, "enabled", True) and match_rule(rule.field, rule.pattern, sender, subject):
            return rule
    return None
