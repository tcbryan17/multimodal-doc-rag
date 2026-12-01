"""`mask_phone_like` (ADR 0026): what the reranker's content filter rejects is masked, and
ordinary numbers a reranker can use are left alone."""

import pytest

from multimodal_doc_rag.models.redact import PLACEHOLDER, mask_phone_like


@pytest.mark.parametrize(
    "phone",
    [
        "(408) 996-1010",  # 10-K cover page
        "(405)555-4149",
        "800-468-8185",  # FAA contact
        "425.882.8080",
        "+1 425 882 8080",
        "1-800-468-8185",
        "0707300100",  # NOTAM date-time group, YYMMDDHHMM
        "7641014109848",  # 13-digit reference number
    ],
)
def test_masks_phone_like_strings(phone: str) -> None:
    assert mask_phone_like(f"Call {phone} now.") == f"Call {PLACEHOLDER} now."


@pytest.mark.parametrize(
    "text",
    [
        "Net sales were $391,035 million in 2026.",
        "See page 3-13 and Figure 8-37.",
        "Fiscal year 2026, 12,345,678 shares.",
        "Altitude 12500 ft, frequency 121.5 MHz.",
        "Phone extension 555-4149 alone is seven digits.",
        "Part number 123456789 has nine digits.",
    ],
)
def test_leaves_ordinary_numbers(text: str) -> None:
    assert mask_phone_like(text) == text


def test_notam_validity_range_masks_both_ends() -> None:
    assert mask_phone_like("0707152000-0707152200") == f"{PLACEHOLDER}-{PLACEHOLDER}"
