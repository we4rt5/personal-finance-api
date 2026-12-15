import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade():
    connection = op.get_bind()
    existing = set(sa.inspect(connection).get_table_names()) - {"alembic_version"}
    if existing:
        raise RuntimeError(
            "Unversioned database: back up and migrate legacy monetary values before upgrading. No data was changed."
        )
    op.create_table(
        "user",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("login", sa.String, nullable=False, unique=True),
        sa.Column("hashed_password", sa.String, nullable=False),
        sa.Column("token_version", sa.Integer, nullable=False, server_default="0"),
    )
    op.create_table(
        "wallet",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String, nullable=False),
        sa.Column("balance", sa.BigInteger, nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.UniqueConstraint("user_id", "name"),
    )
    op.create_table(
        "operation",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("wallet_id", sa.Integer, sa.ForeignKey("wallet.id"), nullable=False),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("user.id"), nullable=False),
        sa.Column("request_key", sa.String),
        sa.Column("kind", sa.String, nullable=False),
        sa.Column("amount", sa.BigInteger, nullable=False),
        sa.Column("balance_after", sa.BigInteger, nullable=False),
        sa.Column("description", sa.String),
        sa.Column("created_at", sa.DateTime, nullable=False),
        sa.UniqueConstraint("user_id", "request_key"),
    )
    op.create_index("ix_operation_wallet_id", "operation", ["wallet_id"])


def downgrade():
    raise RuntimeError("Destructive downgrade is disabled")
