"""Add explicit Owner-controlled host assignments per admin."""

from alembic import op
import sqlalchemy as sa

revision = "d6f6a1b9c204"
down_revision = "c8d5f1a2b7e9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "admin_host_preferences",
        sa.Column("is_assigned", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    # Preserve the existing subscription behavior during upgrade: all hosts
    # that were previously implicitly visible remain assigned. The Owner can
    # then explicitly revoke or reassign them in the management dialog.
    op.execute(sa.text("UPDATE admin_host_preferences SET is_enabled = TRUE"))
    op.execute(sa.text("""
        INSERT INTO admin_host_preferences (admin_id, host_id, is_assigned, is_enabled, updated_at)
        SELECT admins.id, hosts.id, TRUE, TRUE, CURRENT_TIMESTAMP
        FROM admins CROSS JOIN hosts
        WHERE NOT EXISTS (
            SELECT 1 FROM admin_host_preferences prefs
            WHERE prefs.admin_id = admins.id AND prefs.host_id = hosts.id
        )
    """))


def downgrade() -> None:
    op.drop_column("admin_host_preferences", "is_assigned")
