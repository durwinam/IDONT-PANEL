"""Pydantic/API models for IDONT PANEL.

This explicit package marker prevents Python from resolving ``app.models``
through an unrelated module during application startup and Docker builds.
Model classes remain imported from their dedicated submodules to avoid
introducing import cycles.
"""
