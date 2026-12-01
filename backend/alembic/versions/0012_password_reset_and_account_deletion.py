"""Password reset tokens, and let deleting a user remove their generation logs.

generation_logs.user_id was the only users FK without ON DELETE CASCADE, so
deleting an account that had ever used AI generation raised a foreign-key
error. Every other user-owned table already cascades.

Revision ID: 0012
Revises: 0011
"""
from alembic import op
import sqlalchemy as sa


revision = "0012"
down_revision = "0011"
branch_labels = None
depends_on = None


def _replace_user_fk(on_delete: str) -> None:
    # The original constraint was created unnamed, so look it up.
    op.execute("""
        DO $$
        DECLARE fk_name text;
        BEGIN
            SELECT con.conname INTO fk_name
            FROM pg_constraint con
            JOIN pg_attribute att
              ON att.attrelid = con.conrelid AND att.attnum = ANY (con.conkey)
            WHERE con.contype = 'f'
              AND con.conrelid = 'generation_logs'::regclass
              AND con.confrelid = 'users'::regclass
              AND att.attname = 'user_id';
            IF fk_name IS NOT NULL THEN
                EXECUTE format('ALTER TABLE generation_logs DROP CONSTRAINT %I', fk_name);
            END IF;
        END $$;
    """)
    op.create_foreign_key(
        "generation_logs_user_id_fkey", "generation_logs", "users",
        ["user_id"], ["id"], ondelete=on_delete,
    )


def upgrade() -> None:
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("used_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_password_reset_tokens_user_id", "password_reset_tokens", ["user_id"])
    _replace_user_fk("CASCADE")


def downgrade() -> None:
    _replace_user_fk("NO ACTION")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
