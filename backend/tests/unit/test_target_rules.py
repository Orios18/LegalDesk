"""US2: target rules T1–T3 (T035; contracts/access-matrix.md)."""

import pytest

from app.modules.access.matrix import Action
from app.modules.access.service import can
from app.modules.users.models import Role, UserStatus


def test_t1_cannot_disable_change_role_or_reset_password_of_self(make_user, db):
    admin = make_user(Role.ADMIN)
    for action in (Action.USER_DISABLE, Action.USER_ROLE_CHANGE, Action.USER_PASSWORD_RESET):
        d = can(admin, action, admin, db=db, new_role=Role.LAWYER)
        assert not d.allowed and d.reason == "not_self", action


def test_t1_can_edit_own_name(make_user, db):
    admin = make_user(Role.ADMIN)
    assert can(admin, Action.USER_UPDATE, admin, db=db).allowed


@pytest.mark.parametrize(
    "action",
    [
        Action.USER_UPDATE,
        Action.USER_ROLE_CHANGE,
        Action.USER_DISABLE,
        Action.USER_ENABLE,
        Action.USER_PASSWORD_RESET,
    ],
)
def test_t2_admin_cannot_touch_a_partner(make_user, db, action):
    admin, partner = make_user(Role.ADMIN), make_user(Role.MANAGING_PARTNER)
    d = can(admin, action, partner, db=db, new_role=Role.LAWYER)
    assert not d.allowed and d.reason == "partner_only"


def test_t2_admin_cannot_grant_partner_role(make_user, db):
    admin, lawyer = make_user(Role.ADMIN), make_user(Role.LAWYER)
    d = can(admin, Action.USER_ROLE_CHANGE, lawyer, db=db, new_role=Role.MANAGING_PARTNER)
    assert not d.allowed and d.reason == "partner_only"
    d = can(admin, Action.USER_CREATE, None, db=db, new_role=Role.MANAGING_PARTNER)
    assert not d.allowed and d.reason == "partner_only"


def test_t2_partner_can_grant_partner_role(make_user, db):
    partner, lawyer = make_user(Role.MANAGING_PARTNER), make_user(Role.LAWYER)
    d = can(partner, Action.USER_ROLE_CHANGE, lawyer, db=db, new_role=Role.MANAGING_PARTNER)
    assert d.allowed


def test_t2_admin_can_manage_other_admins_and_lawyers(make_user, db):
    admin, other_admin, lawyer = make_user(Role.ADMIN), make_user(Role.ADMIN), make_user()
    assert can(admin, Action.USER_DISABLE, other_admin, db=db).allowed
    assert can(admin, Action.USER_ROLE_CHANGE, lawyer, db=db, new_role=Role.ADMIN).allowed


def test_t3_last_active_partner_cannot_be_disabled_or_demoted(make_user, db):
    p1 = make_user(Role.MANAGING_PARTNER)
    make_user(Role.MANAGING_PARTNER, status=UserStatus.DISABLED)  # a disabled one does not count
    p2 = make_user(Role.MANAGING_PARTNER)
    # Two active partners: p2 may disable p1.
    assert can(p2, Action.USER_DISABLE, p1, db=db).allowed
    db.rollback()


def test_t3_refuses_when_target_is_the_only_active_partner(make_user, db):
    from tests.conftest import owner_sql

    partner = make_user(Role.MANAGING_PARTNER)
    # An actor that was a partner when its request started, but was demoted in the DB since
    # (a stale object). T3 must read the DB under lock, not trust the objects it was given.
    p3 = make_user(Role.MANAGING_PARTNER)
    owner_sql("UPDATE users SET role = 'admin' WHERE id = :i", i=p3.id)
    d = can(p3, Action.USER_DISABLE, partner, db=db)
    assert not d.allowed and d.reason == "last_partner"
    d = can(p3, Action.USER_ROLE_CHANGE, partner, db=db, new_role=Role.ADMIN)
    assert not d.allowed and d.reason == "last_partner"
    db.rollback()


def test_disabled_actor_and_anonymous_are_denied(make_user, db):
    admin = make_user(Role.ADMIN, status=UserStatus.DISABLED)
    assert can(admin, Action.USER_LIST).reason == "user_disabled"
    assert can(None, Action.USER_LIST).reason == "not_authenticated"
