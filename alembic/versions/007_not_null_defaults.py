"""Make api_keys.enabled and projects.description NOT NULL, matching the models.

Both already have server defaults; existing NULLs are backfilled first.

Revision ID: 007_not_null_defaults
Revises: 006_project_scoped_names
Create Date: 2026-12-04
"""

import sqlalchemy as sa

from alembic import op

revision = "007_not_null_defaults"
down_revision = "006_project_scoped_names"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE api_keys SET enabled = TRUE WHERE enabled IS NULL")
    op.alter_column("api_keys", "enabled", existing_type=sa.Boolean(), nullable=False)
    op.execute("UPDATE projects SET description = '' WHERE description IS NULL")
    op.alter_column("projects", "description", existing_type=sa.String(1000), nullable=False)


def downgrade() -> None:
    op.alter_column("projects", "description", existing_type=sa.String(1000), nullable=True)
    op.alter_column("api_keys", "enabled", existing_type=sa.Boolean(), nullable=True)
