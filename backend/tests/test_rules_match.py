"""Unit tests for app.rules_match — pure stdlib logic."""
from dataclasses import dataclass

from app.rules_match import match_rule, first_matching_rule


# ── match_rule ────────────────────────────────────────────────────────────────

def test_sender_exact_match_case_insensitive():
    assert match_rule("sender", "Alice@Example.com", "alice@example.com", "hi") is True


def test_sender_no_match_different_address():
    assert match_rule("sender", "alice@example.com", "bob@example.com", "hi") is False


def test_sender_domain_with_at_prefix():
    assert match_rule("sender_domain", "@example.com", "alice@example.com", None) is True


def test_sender_domain_without_at_prefix():
    assert match_rule("sender_domain", "example.com", "alice@example.com", None) is True


def test_sender_domain_no_match():
    assert match_rule("sender_domain", "other.com", "alice@example.com", None) is False


def test_subject_substring_match_case_insensitive():
    assert match_rule("subject", "invoice", None, "Your INVOICE is ready") is True


def test_subject_no_substring_match():
    assert match_rule("subject", "invoice", None, "Meeting notes") is False


def test_empty_pattern_never_matches():
    assert match_rule("sender", "   ", "alice@example.com", "invoice") is False
    assert match_rule("subject", "", None, "invoice") is False


def test_unknown_field_returns_false():
    assert match_rule("bogus", "x", "alice@example.com", "invoice") is False


# ── first_matching_rule ───────────────────────────────────────────────────────

@dataclass
class _Rule:
    field: str
    pattern: str
    enabled: bool = True


def test_first_matching_rule_returns_earliest_match():
    rules = [
        _Rule(field="subject", pattern="nomatch"),
        _Rule(field="sender", pattern="alice@example.com"),
        _Rule(field="subject", pattern="hello"),
    ]
    result = first_matching_rule(rules, "alice@example.com", "hello there")
    assert result is rules[1]


def test_first_matching_rule_skips_disabled():
    rules = [
        _Rule(field="sender", pattern="alice@example.com", enabled=False),
        _Rule(field="subject", pattern="hello"),
    ]
    result = first_matching_rule(rules, "alice@example.com", "hello there")
    assert result is rules[1]


def test_first_matching_rule_no_match_returns_none():
    rules = [_Rule(field="sender", pattern="bob@example.com")]
    assert first_matching_rule(rules, "alice@example.com", "hi") is None
