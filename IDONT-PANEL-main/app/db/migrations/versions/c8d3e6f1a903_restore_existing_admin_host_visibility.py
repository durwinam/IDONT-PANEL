"""Restore Host grants invalidated by the explicit-assignment migration.

Revision ID: c8d3e6f1a903
Revises: a7c9e2f4b6d8
"""
from alembic import op
import sqlalchemy as sa

revision = "c8d3e6f1a903"
down_revision = "a7c9e2f4b6d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # a7c9e2f4b6d8 blanket-cleared every non-owner assignment. That made
    # previously working admin subscriptions render as empty even though the
    # Host remained active and the user's inbound was still assigned. Restore
    # those legacy grants while preserving explicit per-admin hidden state
    # (`is_enabled = false`). Administrators can still hide their own Hosts,
    # and globally inactive Hosts remain filtered by the canonical Host state.
    op.execute(
        sa.text(
            """
            UPDATE admin_host_preferences
            SET is_assigned = TRUE, updated_at = CURRENT_TIMESTAMP
            WHERE is_assigned = FALSE AND is_enabled = TRUE
              AND admin_id IN (
                SELECT admins.id
                FROM admins
                JOIN admin_roles ON admins.role_id = admin_roles.id
                WHERE admin_roles.is_owner IS NOT TRUE
              )
            """
        )
    )


def downgrade() -> None:
    # Do not revoke access on downgrade; that would silently break subscriptions.
    pass
