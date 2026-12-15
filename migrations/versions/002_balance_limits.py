from alembic import op

revision = "002"
down_revision = "001"


def upgrade():
    with op.batch_alter_table("wallet") as batch:
        batch.create_check_constraint(
            "wallet_balance_range", "balance >= 0 AND balance <= 99999999999999"
        )


def downgrade():
    with op.batch_alter_table("wallet") as batch:
        batch.drop_constraint("wallet_balance_range", type_="check")
