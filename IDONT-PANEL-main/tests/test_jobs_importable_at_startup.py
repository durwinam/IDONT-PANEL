def test_all_scheduled_jobs_are_importable_during_application_startup():
    import app.jobs  # noqa: F401
