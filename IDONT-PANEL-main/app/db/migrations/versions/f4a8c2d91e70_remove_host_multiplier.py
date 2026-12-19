"""Remove the deprecated Host-level traffic multiplier.

Revision ID: f4a8c2d91e70
Revises: e92b1d4f7a30, 0f8a6c2d9e41
"""
from alembic import op
import sqlalchemy as sa

revision = "f4a8c2d91e70"
down_revision = ("e92b1d4f7a30", "0f8a6c2d9e41")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Intentionally a no-op: dropping hosts.multiplier needs an exclusive table lock and
    # makes the schema incompatible with the previous release. The ORM no longer maps the
    # column; it keeps its server default (1.0), so leaving it in place is harmless.
    pass


def downgrade() -> None:
    pass
