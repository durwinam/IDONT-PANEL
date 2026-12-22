"""Add scoped sub-operators, per-user MTProto assignments and external resources."""
from alembic import op
import sqlalchemy as sa

revision = "9c4e7a1d2f60"
down_revision = "e31c7a9b5d42"
branch_labels = None
depends_on = None


def _has_column(inspector, table: str, column: str) -> bool:
    return column in {c["name"] for c in inspector.get_columns(table)}


def _has_index(inspector, table: str, name: str) -> bool:
    return name in {i["name"] for i in inspector.get_indexes(table)}


def upgrade() -> None:
    # MySQL/MariaDB DDL is not transactional: a failed earlier run may have left
    # some columns/tables behind, so every step below is safe to re-run.
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if not _has_column(inspector, "admins", "created_by_admin_id"):
        op.add_column("admins", sa.Column("created_by_admin_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True))
    if not _has_column(inspector, "admins", "suboperators_enabled"):
        op.add_column("admins", sa.Column("suboperators_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    if not _has_column(inspector, "admins", "parent_blocked"):
        op.add_column("admins", sa.Column("parent_blocked", sa.Boolean(), nullable=False, server_default=sa.false()))
    if not _has_column(inspector, "admins", "mtproto_operator_enabled"):
        op.add_column("admins", sa.Column("mtproto_operator_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    if not _has_column(inspector, "admins", "subscription_template_key"):
        op.add_column("admins", sa.Column("subscription_template_key", sa.String(64), nullable=True))
    dialect = op.get_bind().dialect.name
    if _has_column(inspector, "users", "mtproto_proxy_ids"):
        pass
    elif dialect in ("mysql", "mariadb"):
        # MySQL does not allow a literal DEFAULT on JSON columns (error 1101).
        # Add the column as nullable, back-fill existing rows, then make it NOT NULL.
        op.add_column("users", sa.Column("mtproto_proxy_ids", sa.JSON(), nullable=True))
        op.execute("UPDATE users SET mtproto_proxy_ids = '[]'")
        op.alter_column("users", "mtproto_proxy_ids", existing_type=sa.JSON(), nullable=False)
    else:
        op.add_column("users", sa.Column("mtproto_proxy_ids", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))

    # url is VARCHAR(8192): a UNIQUE index over it exceeds InnoDB's 3072-byte key
    # limit on MySQL/MariaDB (error 1071), so the constraint is only created on
    # engines that can hold it. Duplicate protection on MySQL is not enforced by the DB.
    external_resource_constraints = []
    if dialect not in ("mysql", "mariadb"):
        external_resource_constraints.append(
            sa.UniqueConstraint("user_id", "url", name="uq_user_external_resource_url")
        )

    if "user_external_resources" not in tables:
        op.create_table(
        "user_external_resources",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("admin_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("admins.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resource_type", sa.String(32), nullable=False, server_default="share_link"),
        sa.Column("name", sa.String(128), nullable=False, server_default=""),
        sa.Column("url", sa.String(8192), nullable=False),
        sa.Column("prefix", sa.String(64), nullable=False, server_default=""),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(512), nullable=True),
        *external_resource_constraints,
    )
    if not _has_index(sa.inspect(op.get_bind()), "user_external_resources", "ix_user_external_resources_user_id"):
        op.create_index("ix_user_external_resources_user_id", "user_external_resources", ["user_id"])
    if not _has_index(sa.inspect(op.get_bind()), "user_external_resources", "ix_user_external_resources_admin_id"):
        op.create_index("ix_user_external_resources_admin_id", "user_external_resources", ["admin_id"])

    if "admin_mtproto_proxies" not in tables:
        op.create_table(
        "admin_mtproto_proxies",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("admin_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("admins.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_proxy_id", sa.String(128), nullable=False),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("public_host", sa.String(253), nullable=False),
        sa.Column("port", sa.Integer(), nullable=False),
        sa.Column("secret", sa.String(512), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("data_limit", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), nullable=True),
        sa.Column("expire_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("node_id", "node_proxy_id", name="uq_admin_mtproto_node_proxy"),
    )
    if not _has_index(sa.inspect(op.get_bind()), "admin_mtproto_proxies", "ix_admin_mtproto_proxies_admin_id"):
        op.create_index("ix_admin_mtproto_proxies_admin_id", "admin_mtproto_proxies", ["admin_id"])
    if not _has_index(sa.inspect(op.get_bind()), "admin_mtproto_proxies", "ix_admin_mtproto_proxies_node_id"):
        op.create_index("ix_admin_mtproto_proxies_node_id", "admin_mtproto_proxies", ["node_id"])

    # Preserve hierarchical quota accounting if this migration is applied to a
    # database that already contains sub-operator records from a staged rollout.
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, created_by_admin_id, COALESCE(used_traffic, 0) FROM admins")).all()
    parent_map = {int(row[0]): (int(row[1]) if row[1] is not None else None) for row in rows}
    totals = {int(row[0]): int(row[2] or 0) for row in rows}
    for admin_id, parent_id, used in rows:
        current = int(parent_id) if parent_id is not None else None
        visited = {int(admin_id)}
        while current is not None and current not in visited:
            visited.add(current)
            if current not in totals:
                break
            totals[current] += int(used or 0)
            current = parent_map.get(current)
    for admin_id, total in totals.items():
        bind.execute(sa.text("UPDATE admins SET used_traffic = :value WHERE id = :admin_id"), {"value": total, "admin_id": admin_id})


def downgrade() -> None:
    op.drop_table("admin_mtproto_proxies")
    op.drop_table("user_external_resources")
    op.drop_column("users", "mtproto_proxy_ids")
    op.drop_column("admins", "subscription_template_key")
    op.drop_column("admins", "mtproto_operator_enabled")
    op.drop_column("admins", "parent_blocked")
    op.drop_column("admins", "suboperators_enabled")
    op.drop_column("admins", "created_by_admin_id")
