# SPDX-FileCopyrightText: 2026 ClassQuiz contributors
#
# SPDX-License-Identifier: MPL-2.0

from classquiz.oauth.github import select_verified_email


def test_select_verified_email_prefers_primary():
    emails = [
        {"email": "secondary@example.com", "primary": False, "verified": True},
        {"email": "primary@example.com", "primary": True, "verified": True},
    ]

    assert select_verified_email(emails) == "primary@example.com"


def test_select_verified_email_falls_back_to_any_verified_address():
    emails = [
        {"email": "unverified@example.com", "primary": True, "verified": False},
        {"email": "verified@example.com", "primary": False, "verified": True},
    ]

    assert select_verified_email(emails) == "verified@example.com"


def test_select_verified_email_rejects_malformed_or_unverified_responses():
    assert select_verified_email(None) is None
    assert select_verified_email({"email": "primary@example.com"}) is None
    assert select_verified_email([{"email": "unverified@example.com", "verified": False}]) is None
    assert select_verified_email([{"verified": True}, "not-an-object"]) is None
