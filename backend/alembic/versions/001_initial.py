"""Initial migration

Revision ID: 001_initial
Revises: 
Create Date: 2025-01-15

"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Organizations / Workspaces
    op.create_table(
        'organizations',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('slug', sa.String(100), nullable=False, unique=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    
    op.create_table(
        'workspaces',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('organization_id', sa.String(32), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    
    # Users
    op.create_table(
        'users',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('email', sa.String(255), nullable=False, unique=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('password_hash', sa.String(500), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('is_verified', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('avatar_color', sa.String(20), nullable=False, server_default='#0A84FF'),
        sa.Column('last_login', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_users_email', 'users', ['email'])
    
    op.create_table(
        'organization_users',
        sa.Column('organization_id', sa.String(32), sa.ForeignKey('organizations.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('user_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('role', sa.String(20), nullable=False, server_default='owner'),
    )
    
    # Projects
    op.create_table(
        'projects',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('organization_id', sa.String(32), sa.ForeignKey('organizations.id', ondelete='CASCADE'), nullable=True),
        sa.Column('is_archived', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_projects_owner_id', 'projects', ['owner_id'])
    op.create_index('ix_projects_organization_id', 'projects', ['organization_id'])
    
    # Datasets
    op.create_table(
        'datasets',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('source_type', sa.String(30), nullable=False, server_default='csv'),
        sa.Column('original_filename', sa.String(300), nullable=False, server_default=''),
        sa.Column('file_id', sa.String(64), nullable=False, unique=True),
        sa.Column('format', sa.String(20), nullable=False, server_default='table'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('row_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('column_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('size_bytes', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('quality_score', sa.Float(), nullable=False, server_default='100.0'),
        sa.Column('tags', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('owner_id', sa.Integer(), sa.ForeignKey('users.id', ondelete='SET NULL'), nullable=True),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_datasets_project_id', 'datasets', ['project_id'])
    op.create_index('ix_datasets_file_id', 'datasets', ['file_id'])
    op.create_index('ix_datasets_owner_id', 'datasets', ['owner_id'])
    
    # Dataset Versions
    op.create_table(
        'dataset_versions',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('version', sa.Integer(), nullable=False),
        sa.Column('file_id', sa.String(64), nullable=False),
        sa.Column('row_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('column_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('change_note', sa.Text(), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_dataset_versions_dataset_id', 'dataset_versions', ['dataset_id'])
    
    # Dataset Columns
    op.create_table(
        'dataset_columns',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('index', sa.Integer(), nullable=False),
        sa.Column('data_type', sa.String(30), nullable=False, server_default='unknown'),
        sa.Column('semantic_type', sa.String(30), nullable=False, server_default='raw'),
        sa.Column('nullable', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_dataset_columns_dataset_id', 'dataset_columns', ['dataset_id'])
    
    # Transformations
    op.create_table(
        'transformations',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('steps', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('version_after', sa.Integer(), nullable=True),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_transformations_dataset_id', 'transformations', ['dataset_id'])
    
    # Pipelines
    op.create_table(
        'pipelines',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('nodes', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('edges', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_pipelines_project_id', 'pipelines', ['project_id'])
    
    # SQL Queries
    op.create_table(
        'queries',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=True),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=True),
        sa.Column('sql', sa.Text(), nullable=False),
        sa.Column('is_saved', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('name', sa.String(200), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('execution_time_ms', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('row_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_queries_project_id', 'queries', ['project_id'])
    op.create_index('ix_queries_dataset_id', 'queries', ['dataset_id'])
    
    # Charts
    op.create_table(
        'charts',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('chart_type', sa.String(50), nullable=False, server_default='bar'),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('data', sa.JSON(), nullable=True),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_charts_project_id', 'charts', ['project_id'])
    op.create_index('ix_charts_dataset_id', 'charts', ['dataset_id'])
    
    # Dashboards
    op.create_table(
        'dashboards',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('layout', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_dashboards_project_id', 'dashboards', ['project_id'])
    
    # Dashboard Elements
    op.create_table(
        'dashboard_elements',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('dashboard_id', sa.String(32), sa.ForeignKey('dashboards.id', ondelete='CASCADE'), nullable=False),
        sa.Column('element_type', sa.String(30), nullable=False),
        sa.Column('position', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('is_locked', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('is_hidden', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_dashboard_elements_dashboard_id', 'dashboard_elements', ['dashboard_id'])
    
    # Analyses
    op.create_table(
        'analyses',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(50), nullable=False),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('result', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_by_id', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_analyses_dataset_id', 'analyses', ['dataset_id'])
    
    # ML Models
    op.create_table(
        'ml_models',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('dataset_id', sa.String(32), sa.ForeignKey('datasets.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('task', sa.String(30), nullable=False),
        sa.Column('target', sa.String(200), nullable=False),
        sa.Column('metrics', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('feature_importance', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('path', sa.String(500), nullable=True),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_ml_models_dataset_id', 'ml_models', ['dataset_id'])
    
    # ML Runs
    op.create_table(
        'ml_runs',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('model_id', sa.String(32), sa.ForeignKey('ml_models.id', ondelete='CASCADE'), nullable=False),
        sa.Column('algorithm', sa.String(100), nullable=False),
        sa.Column('metrics', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('duration_ms', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_ml_runs_model_id', 'ml_runs', ['model_id'])
    
    # Notebooks
    op.create_table(
        'notebooks',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('cells', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_notebooks_project_id', 'notebooks', ['project_id'])
    
    # Notebook Cells
    op.create_table(
        'notebook_cells',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('notebook_id', sa.String(32), sa.ForeignKey('notebooks.id', ondelete='CASCADE'), nullable=False),
        sa.Column('cell_type', sa.String(20), nullable=False),
        sa.Column('source', sa.Text(), nullable=False, server_default=''),
        sa.Column('output', sa.JSON(), nullable=True),
        sa.Column('execution_count', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_notebook_cells_notebook_id', 'notebook_cells', ['notebook_id'])
    
    # Reports
    op.create_table(
        'reports',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('project_id', sa.String(32), sa.ForeignKey('projects.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('sections', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('template', sa.String(50), nullable=False, server_default='blank'),
        sa.Column('version', sa.Integer(), nullable=False, server_default='1'),
        sa.Column('is_favorite', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_reports_project_id', 'reports', ['project_id'])
    
    # Report Elements
    op.create_table(
        'report_elements',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('report_id', sa.String(32), sa.ForeignKey('reports.id', ondelete='CASCADE'), nullable=False),
        sa.Column('element_type', sa.String(30), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('config', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_report_elements_report_id', 'report_elements', ['report_id'])
    
    # AI Conversations
    op.create_table(
        'ai_conversations',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('project_id', sa.String(32), nullable=True),
        sa.Column('title', sa.String(200), nullable=False, server_default='New Analysis'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_ai_conversations_user_id', 'ai_conversations', ['user_id'])
    
    # AI Messages
    op.create_table(
        'ai_messages',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('conversation_id', sa.String(32), sa.ForeignKey('ai_conversations.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', sa.String(20), nullable=False),
        sa.Column('content', sa.Text(), nullable=False, server_default=''),
        sa.Column('artifacts', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_ai_messages_conversation_id', 'ai_messages', ['conversation_id'])
    
    # Audit Logs
    op.create_table(
        'audit_logs',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('organization_id', sa.String(32), nullable=True),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('resource', sa.String(100), nullable=False),
        sa.Column('resource_id', sa.String(64), nullable=True),
        sa.Column('detail', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_audit_logs_user_id', 'audit_logs', ['user_id'])
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_created_at', 'audit_logs', ['created_at'])
    
    # Jobs
    op.create_table(
        'jobs',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('task', sa.String(100), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('status', sa.String(20), nullable=False, server_default='queued'),
        sa.Column('progress', sa.Float(), nullable=False, server_default='0.0'),
        sa.Column('result', sa.JSON(), nullable=True),
        sa.Column('error', sa.JSON(), nullable=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('organization_id', sa.String(32), nullable=True),
        sa.Column('started_at', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_jobs_status', 'jobs', ['status'])
    op.create_index('ix_jobs_user_id', 'jobs', ['user_id'])
    op.create_index('ix_jobs_created_at', 'jobs', ['created_at'])
    
    # Favorites
    op.create_table(
        'favorites',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('resource_type', sa.String(30), nullable=False),
        sa.Column('resource_id', sa.String(64), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index('ix_favorites_user_id', 'favorites', ['user_id'])
    op.create_index('ix_favorites_resource', 'favorites', ['resource_type', 'resource_id'])
    
    # SQL Snippets
    op.create_table(
        'sql_snippets',
        sa.Column('id', sa.String(32), primary_key=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('sql', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_sql_snippets_user_id', 'sql_snippets', ['user_id'])
    
    # History Entries
    op.create_table(
        'history_entries',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('user_id', sa.Integer(), nullable=True),
        sa.Column('project_id', sa.String(32), nullable=True),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('resource', sa.String(50), nullable=False),
        sa.Column('resource_id', sa.String(64), nullable=True),
        sa.Column('label', sa.String(300), nullable=False, server_default=''),
        sa.Column('detail', sa.JSON(), nullable=False, server_default='{}'),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(), nullable=False, server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index('ix_history_entries_user_id', 'history_entries', ['user_id'])
    op.create_index('ix_history_entries_project_id', 'history_entries', ['project_id'])


def downgrade() -> None:
    # Drop in reverse order to handle foreign keys
    op.drop_table('history_entries')
    op.drop_table('sql_snippets')
    op.drop_table('favorites')
    op.drop_table('jobs')
    op.drop_table('audit_logs')
    op.drop_table('ai_messages')
    op.drop_table('ai_conversations')
    op.drop_table('report_elements')
    op.drop_table('reports')
    op.drop_table('notebook_cells')
    op.drop_table('notebooks')
    op.drop_table('ml_runs')
    op.drop_table('ml_models')
    op.drop_table('analyses')
    op.drop_table('dashboard_elements')
    op.drop_table('dashboards')
    op.drop_table('charts')
    op.drop_table('queries')
    op.drop_table('pipelines')
    op.drop_table('transformations')
    op.drop_table('dataset_columns')
    op.drop_table('dataset_versions')
    op.drop_table('datasets')
    op.drop_table('projects')
    op.drop_table('workspaces')
    op.drop_table('organization_users')
    op.drop_table('organizations')
    op.drop_table('users')
