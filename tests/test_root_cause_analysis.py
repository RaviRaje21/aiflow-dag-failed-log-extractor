"""Tests for root cause confidence scoring helpers."""

from src.agents.root_cause_agent.analysis import calculate_confidence_score
from src.agents.root_cause_agent.analysis import count_agreeing_sources


def test_count_agreeing_sources_detects_matching_403_evidence():
    agreeing = count_agreeing_sources(
        kb_root_cause="Composer worker service account lacks IAM role.",
        runbook_root_cause="403 Access Denied: missing bigquery.dataEditor",
        error_message="403 Access Denied: User does not have permission",
    )

    assert agreeing == 3


def test_calculate_confidence_score_returns_high_when_sources_agree():
    label = calculate_confidence_score(
        agreeing_sources=3,
        kb_pattern_found=True,
    )

    assert label == "high"


def test_calculate_confidence_score_returns_low_without_pattern():
    label = calculate_confidence_score(
        agreeing_sources=1,
        kb_pattern_found=False,
    )

    assert label == "low"
