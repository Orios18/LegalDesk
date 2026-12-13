"""US4: the code matrix equals contracts/access-matrix.md, row by row (T053).

The contract file is parsed directly, so changing one without the other fails this test.
"""

import re
from pathlib import Path

import pytest

from app.modules.access.matrix import MATRIX, Action, Scope, scope_for
from app.modules.access.service import can
from app.modules.users.models import Role

SPECS = Path(__file__).resolve().parents[3] / "specs"
CONTRACT = SPECS / "001-foundation" / "contracts" / "access-matrix.md"
# Feature 002 extends the matrix in its own contract file, with words instead of symbols.
CONTRACT_002 = SPECS / "002-case-qa-assistant" / "contracts" / "access-matrix.md"
CELL_002 = {
    "all cases": Scope.ALL,
    "assigned cases only": Scope.ASSIGNED_CASES,
    "yes": Scope.ALL,
    "— (denied)": None,
}
COLUMNS = (Role.MANAGING_PARTNER, Role.ADMIN, Role.LAWYER)
CELL = {"✓": Scope.ALL, "A": Scope.ASSIGNED_CASES, "": None}


def _contract_matrix() -> dict[str, dict[Role, Scope]]:
    rows: dict[str, dict[Role, Scope]] = {}
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| `"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        actions = re.findall(r"`([a-z_.]+)`", cells[0])
        if not actions or len(cells) < 4 or cells[1] not in CELL:
            continue  # the target-rules table has a different shape
        roles = {role: CELL[cells[i + 1]] for i, role in enumerate(COLUMNS) if CELL[cells[i + 1]]}
        for action in actions:
            rows[action] = roles
    for line in CONTRACT_002.read_text(encoding="utf-8").splitlines():
        if not line.startswith("| `"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        (action,) = re.findall(r"`([a-z_.]+)`", cells[0])
        roles = {role: CELL_002[cells[i + 1]] for i, role in enumerate(COLUMNS)}
        rows[action] = {role: scope for role, scope in roles.items() if scope}
    return rows


def test_contract_parses():
    contract = _contract_matrix()
    assert "auth.login" in contract and "ai_summary.request" in contract
    assert "assistant.case_ask" in contract and "assistant.public_ask" in contract
    assert len(contract) >= 25


def test_matrix_matches_contract_exactly():
    contract = _contract_matrix()
    contract.pop("auth.login")  # sign-in is for anonymous callers; not a matrix decision
    code = {a.value: dict(roles) for a, roles in MATRIX.items()}
    assert code == contract


def test_every_action_has_a_matrix_row():
    assert set(MATRIX) == set(Action)


@pytest.mark.parametrize(
    ("action", "role", "expected"),
    [
        (Action.CONFLICT_DECIDE, Role.MANAGING_PARTNER, Scope.ALL),  # I6 base
        (Action.CONFLICT_DECIDE, Role.ADMIN, None),
        (Action.CASE_READ, Role.LAWYER, Scope.ASSIGNED_CASES),  # I7 base
        (Action.AI_SUMMARY_REQUEST, Role.ADMIN, None),  # I8 base
        (Action.AUDIT_READ, Role.ADMIN, None),
    ],
)
def test_invariant_rows(action, role, expected):
    assert scope_for(role, action) == expected


def test_unknown_action_and_role_are_denied(make_user):
    assert scope_for(Role.MANAGING_PARTNER, "nuke.everything") is None
    assert scope_for("intern", Action.USER_LIST) is None
    partner = make_user(Role.MANAGING_PARTNER)
    assert can(partner, "nuke.everything").reason == "unknown_action"
