from auth_core import PermissionChecker, UserContext


class FakeDBProvider:
    """В реальности: UserRole.objects.filter(user_sub=..., domain=...) или SQLAlchemy select."""

    ROWS = {("alice", "project:5"): {"editor"}}

    def __init__(self):
        self.calls = 0

    def get_user_roles(self, user_sub, domain):
        self.calls += 1
        return self.ROWS.get((user_sub, domain), set())


def test_jwt_role_works_everywhere():
    checker = PermissionChecker()
    user = UserContext(sub="bob", jwt_roles={"viewer"})
    assert checker.can(user, "project:1", "invoices", "read")
    assert not checker.can(user, "project:1", "invoices", "write")


def test_local_role_is_scoped_to_domain():
    provider = FakeDBProvider()
    checker = PermissionChecker(provider)
    alice = UserContext(sub="alice")
    assert checker.can(alice, "project:5", "invoices", "write")  # editor в project:5
    assert checker.can(alice, "project:5", "invoices", "read")  # editor наследует viewer
    assert not checker.can(alice, "project:6", "invoices", "write")  # в project:6 прав нет


def test_local_roles_loaded_once_per_domain():
    provider = FakeDBProvider()
    checker = PermissionChecker(provider)
    alice = UserContext(sub="alice")
    for _ in range(3):
        checker.can(alice, "project:5", "invoices", "read")
    assert provider.calls == 1


def test_domain_specific_policy_and_key_match():
    checker = PermissionChecker()
    approver = UserContext(sub="c", jwt_roles={"billing-approver"})
    assert checker.can(approver, "org:acme", "invoices", "approve")
    assert not checker.can(approver, "org:other", "invoices", "approve")

    auditor = UserContext(sub="d", jwt_roles={"auditor"})
    assert checker.can(auditor, "org:acme", "reports/finance", "read")
    assert not checker.can(auditor, "org:acme", "invoices", "read")


def test_admin_wildcard():
    checker = PermissionChecker()
    admin = UserContext(sub="root", jwt_roles={"admin"})
    assert checker.can(admin, "project:42", "anything", "delete")
