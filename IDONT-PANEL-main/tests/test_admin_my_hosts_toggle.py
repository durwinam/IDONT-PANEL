from app.models.admin import AdminCreate, AdminDetails, AdminModify


def test_admin_details_defaults_my_hosts_to_enabled_for_existing_accounts():
    admin = AdminDetails(username="legacy-admin")
    assert admin.my_hosts_enabled is True


def test_admin_create_defaults_my_hosts_to_enabled():
    admin = AdminCreate(
        username="new-admin",
        password="StrongPass123!",
        role_id=3,
    )
    assert admin.my_hosts_enabled is True


def test_admin_modify_accepts_disabling_my_hosts():
    modified = AdminModify(my_hosts_enabled=False)
    assert modified.my_hosts_enabled is False
    assert "my_hosts_enabled" in modified.model_fields_set
