from alembic import op

revision = "V002"
down_revision = "V001"


def upgrade():
    op.execute("CREATE INDEX idx_bookings_created_at ON bookings(created_at)")


def downgrade():
    op.execute("DROP INDEX idx_bookings_created_at")
