from app.models.admin import AdminDetails, AdminRoleData


def test_system_admin_model_is_fully_defined_and_constructible():
    admin = AdminDetails(username="system", role=AdminRoleData(is_owner=True))
    assert admin.username == "system"
    assert admin.is_owner is True
    assert admin.validity_started_at is None
    assert admin.expires_at is None
