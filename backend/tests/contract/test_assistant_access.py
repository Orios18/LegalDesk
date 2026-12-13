"""002 access delta (contracts/access-matrix.md; I7): who may ask about which case."""

import pytest

from app.modules.access.matrix import Action
from app.modules.access.service import can
from app.modules.users.models import Role


@pytest.mark.parametrize("case_id", ["A-101", "B-202"])
def test_partner_may_ask_about_any_case(make_user, case_id):
    partner = make_user(Role.MANAGING_PARTNER)
    assert can(partner, Action.ASSISTANT_CASE_ASK, case_id=case_id).allowed


def test_lawyer_may_ask_about_an_assigned_case(make_user):
    lawyer = make_user(Role.LAWYER, username="lawyer")  # assigned in data/cases/registry.json
    assert can(lawyer, Action.ASSISTANT_CASE_ASK, case_id="A-101").allowed
    assert can(lawyer, Action.ASSISTANT_CASE_ASK, case_id="B-202").allowed


def test_lawyer_is_denied_an_unassigned_case(make_user):
    other = make_user(Role.LAWYER, username="other.lawyer")
    decision = can(other, Action.ASSISTANT_CASE_ASK, case_id="A-101")
    assert not decision.allowed and decision.reason == "not_assigned"


def test_lawyer_is_denied_an_unknown_case(make_user):
    lawyer = make_user(Role.LAWYER, username="lawyer")
    assert not can(lawyer, Action.ASSISTANT_CASE_ASK, case_id="Z-999").allowed


def test_admin_may_not_ask_about_cases(make_user):
    admin = make_user(Role.ADMIN)
    decision = can(admin, Action.ASSISTANT_CASE_ASK, case_id="A-101")
    assert not decision.allowed and decision.reason == "not_in_matrix"


def test_case_ask_needs_a_case(make_user):
    partner = make_user(Role.MANAGING_PARTNER)
    assert can(partner, Action.ASSISTANT_CASE_ASK).reason == "case_required"


@pytest.mark.parametrize("role", list(Role))
def test_everyone_may_ask_public_sources(make_user, role):
    assert can(make_user(role), Action.ASSISTANT_PUBLIC_ASK).allowed
