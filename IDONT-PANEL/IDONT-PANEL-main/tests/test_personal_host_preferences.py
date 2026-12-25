from app.models.personal_host import PersonalHostPreference, PersonalHostPreferenceList, PersonalHostView


def test_personal_host_visibility_defaults_to_enabled():
    preference = PersonalHostPreference(host_id=1)
    assert preference.enabled is True


def test_personal_host_visibility_can_be_disabled_for_admin_subscription():
    preference = PersonalHostPreference(host_id=1, enabled=False)
    assert preference.enabled is False


def test_personal_host_preferences_reject_duplicate_host_ids():
    try:
        PersonalHostPreferenceList(items=[
            PersonalHostPreference(host_id=1),
            PersonalHostPreference(host_id=1, enabled=False),
        ])
    except Exception as exc:
        assert "only once" in str(exc)
    else:
        raise AssertionError("duplicate host preferences should be rejected")


def test_personal_host_view_exposes_visibility():
    view = PersonalHostView(
        host_id=1, original_remark="Main", remark="Main",
        original_priority=0, priority=0, enabled=False,
    )
    assert view.enabled is False
