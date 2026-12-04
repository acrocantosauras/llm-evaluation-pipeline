"""Make quality gate and baseline names unique per project instead of globally.

Previously one project's gate/baseline name blocked every other project from using
it (and a baseline collision surfaced as a 500).

Revision ID: 006_project_scoped_names
Revises: 005_api_key_hardening
Create Date: 2026-11-24
"""

from alembic import op

revision = "006_project_scoped_names"
down_revision = "005_api_key_hardening"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("quality_gates_name_key", "quality_gates", type_="unique")
    op.create_unique_constraint("uq_quality_gates_project_name", "quality_gates", ["project_id", "name"])
    op.drop_constraint("evaluation_baselines_name_key", "evaluation_baselines", type_="unique")
    op.create_unique_constraint("uq_baselines_project_name", "evaluation_baselines", ["project_id", "name"])


def downgrade() -> None:
    op.drop_constraint("uq_baselines_project_name", "evaluation_baselines", type_="unique")
    op.create_unique_constraint("evaluation_baselines_name_key", "evaluation_baselines", ["name"])
    op.drop_constraint("uq_quality_gates_project_name", "quality_gates", type_="unique")
    op.create_unique_constraint("quality_gates_name_key", "quality_gates", ["name"])
