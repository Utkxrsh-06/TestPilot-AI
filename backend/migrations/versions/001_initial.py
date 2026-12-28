from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('projects', sa.Column('id', sa.String(36), primary_key=True),
                    sa.Column('name', sa.String(200), nullable=False),
                    sa.Column('website_url', sa.Text(), nullable=False),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('test_runs', sa.Column('id', sa.String(36), primary_key=True),
                    sa.Column('project_id', sa.String(36), sa.ForeignKey('projects.id'), nullable=False),
                    sa.Column('instructions', sa.Text(), nullable=False),
                    sa.Column('status', sa.String(32), nullable=False), sa.Column('state', sa.JSON()),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
                    sa.Column('completed_at', sa.DateTime(timezone=True)))
    op.create_index('ix_test_runs_project_id', 'test_runs', ['project_id'])
    op.create_index('ix_test_runs_status', 'test_runs', ['status'])
    op.create_table('run_events', sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
                    sa.Column('run_id', sa.String(36), sa.ForeignKey('test_runs.id'), nullable=False),
                    sa.Column('kind', sa.String(64), nullable=False), sa.Column('payload', sa.JSON(), nullable=False),
                    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_index('ix_run_events_run_id', 'run_events', ['run_id'])


def downgrade():
    op.drop_table('run_events')
    op.drop_table('test_runs')
    op.drop_table('projects')
