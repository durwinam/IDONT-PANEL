"""Require explicit Owner assignment of Hosts to non-owner admins.

Revision ID: a7c9e2f4b6d8
Revises: f1a6c9d2e840
"""
from alembic import op
import sqlalchemy as sa

revision = "a7c9e2f4b6d8"
down_revision = "f1a6c9d2e840"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Keep legacy Host visibility grants. Owner-controlled per-admin disable
    # state is represented by is_enabled; a blanket unassignment here caused
    # all non-owner subscription payloads to become empty after upgrade.
    pass


def downgrade() -> None:
    # Do not recreate broad grants on downgrade: that would silently widen
    # subscription access. The Owner can restore specific assignments.
    pass
