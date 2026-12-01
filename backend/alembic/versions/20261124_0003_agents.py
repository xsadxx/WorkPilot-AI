"""create agents versions executions and tool logs

Revision ID: 20261124_0003
Revises: 20261124_0002
Create Date: 2026-11-24
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261124_0003"
down_revision: Union[str, Sequence[str], None] = "20261124_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table("agents",
        sa.Column("id", sa.String(36), nullable=False), sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("user_id", sa.String(36), nullable=False), sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.String(500), nullable=False), sa.Column("system_prompt", sa.Text(), nullable=False),
        sa.Column("model_config_id", sa.String(36), nullable=True), sa.Column("tools_json", sa.Text(), nullable=False),
        sa.Column("is_enabled", sa.Integer(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False), sa.ForeignKeyConstraint(["model_config_id"], ["model_configs.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"))
    op.create_index("ix_agents_workspace_id", "agents", ["workspace_id"], unique=False)
    op.create_index("ix_agents_user_id", "agents", ["user_id"], unique=False)
    op.create_table("agent_versions",
        sa.Column("id", sa.String(36), nullable=False), sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("workspace_id", sa.String(36), nullable=False), sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("config_json", sa.Text(), nullable=False), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"), sa.UniqueConstraint("agent_id", "version", name="ix_agent_versions_agent_version"))
    op.create_index("ix_agent_versions_workspace_id", "agent_versions", ["workspace_id"], unique=False)
    op.create_table("agent_executions",
        sa.Column("id", sa.String(36), nullable=False), sa.Column("agent_id", sa.String(36), nullable=False),
        sa.Column("workspace_id", sa.String(36), nullable=False), sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("input_text", sa.Text(), nullable=False), sa.Column("output_text", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=True), sa.Column("started_at", sa.DateTime(), nullable=False), sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["agent_id"], ["agents.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"))
    op.create_index("ix_agent_executions_agent_id", "agent_executions", ["agent_id"], unique=False)
    op.create_index("ix_agent_executions_workspace_id", "agent_executions", ["workspace_id"], unique=False)
    op.create_table("tool_execution_logs",
        sa.Column("id", sa.String(36), nullable=False), sa.Column("execution_id", sa.String(36), nullable=False), sa.Column("workspace_id", sa.String(36), nullable=False),
        sa.Column("tool_name", sa.String(120), nullable=False), sa.Column("arguments_json", sa.Text(), nullable=False), sa.Column("result_json", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False), sa.Column("error_message", sa.Text(), nullable=True), sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(["execution_id"], ["agent_executions.id"], ondelete="CASCADE"), sa.ForeignKeyConstraint(["workspace_id"], ["workspaces.id"], ondelete="CASCADE"), sa.PrimaryKeyConstraint("id"))
    op.create_index("ix_tool_execution_logs_execution_id", "tool_execution_logs", ["execution_id"], unique=False)
    op.create_index("ix_tool_execution_logs_workspace_id", "tool_execution_logs", ["workspace_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_tool_execution_logs_workspace_id", table_name="tool_execution_logs"); op.drop_index("ix_tool_execution_logs_execution_id", table_name="tool_execution_logs"); op.drop_table("tool_execution_logs")
    op.drop_index("ix_agent_executions_workspace_id", table_name="agent_executions"); op.drop_index("ix_agent_executions_agent_id", table_name="agent_executions"); op.drop_table("agent_executions")
    op.drop_index("ix_agent_versions_workspace_id", table_name="agent_versions"); op.drop_table("agent_versions")
    op.drop_index("ix_agents_user_id", table_name="agents"); op.drop_index("ix_agents_workspace_id", table_name="agents"); op.drop_table("agents")
