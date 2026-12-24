"""site_registrations — products, order questions, website and panel orders, one-time bot links

Revision ID: 0025
Revises: 0024
Create Date: 2026-12-24 11:38:59.664521
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0025'
down_revision: str | None = '0024'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('order_questions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('label', sa.String(length=300), nullable=False),
    sa.Column('kind', sa.Enum('TEXT', 'LONG', 'CHOICE', 'MULTI', name='questionkind', native_enum=False, length=20), nullable=False),
    sa.Column('options', sa.Text(), nullable=False),
    sa.Column('required', sa.Boolean(), nullable=False),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('products',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('price', sa.BigInteger(), nullable=False),
    sa.Column('package_id', sa.Integer(), nullable=True),
    sa.Column('days', sa.Integer(), nullable=True),
    sa.Column('active', sa.Boolean(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['package_id'], ['program_packages.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('site_registrations',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('source_key', sa.String(length=200), nullable=False),
    sa.Column('intent', sa.Enum('LEAD', 'SIGNUP', 'RENEWAL', name='siteintent', native_enum=False, length=20), nullable=False),
    sa.Column('form_title', sa.String(length=200), nullable=True),
    sa.Column('mode', sa.String(length=10), nullable=False),
    sa.Column('submitted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('claimed_phone', sa.String(length=40), nullable=True),
    sa.Column('payload', sa.Text(), nullable=False),
    sa.Column('person_id', sa.Integer(), nullable=True),
    sa.Column('confirmed', sa.Boolean(), nullable=False),
    sa.Column('made_person', sa.Boolean(), nullable=False),
    sa.Column('lead_id', sa.Integer(), nullable=True),
    sa.Column('product_id', sa.Integer(), nullable=True),
    sa.Column('product', sa.String(length=200), nullable=True),
    sa.Column('amount', sa.BigInteger(), nullable=True),
    sa.Column('order_status', sa.Enum('FREE', 'PENDING', 'RECEIPT_SENT', 'APPROVED', 'REJECTED', 'CANCELLED', name='orderstatus', native_enum=False, length=20), nullable=True),
    sa.Column('receipt_file', sa.String(length=80), nullable=True),
    sa.Column('reject_reason', sa.String(length=300), nullable=True),
    sa.Column('package_id', sa.Integer(), nullable=True),
    sa.Column('payment_id', sa.Integer(), nullable=True),
    sa.Column('reviewed_by', sa.String(length=64), nullable=True),
    sa.Column('reviewed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('measurement_id', sa.Integer(), nullable=True),
    sa.Column('link_hash', sa.String(length=64), nullable=True),
    sa.Column('link_expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('telegram_answered', sa.Boolean(), nullable=False),
    sa.Column('bale_answered', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['lead_id'], ['leads.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['measurement_id'], ['body_measurements.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['package_id'], ['program_packages.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['payment_id'], ['payments.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['person_id'], ['persons.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['product_id'], ['products.id'], ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('link_hash'),
    sa.UniqueConstraint('source_key')
    )
    with op.batch_alter_table('site_registrations', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_site_registrations_claimed_phone'), ['claimed_phone'], unique=False)
        batch_op.create_index(batch_op.f('ix_site_registrations_intent'), ['intent'], unique=False)
        batch_op.create_index(batch_op.f('ix_site_registrations_order_status'), ['order_status'], unique=False)
        batch_op.create_index(batch_op.f('ix_site_registrations_person_id'), ['person_id'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('site_registrations', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_site_registrations_person_id'))
        batch_op.drop_index(batch_op.f('ix_site_registrations_order_status'))
        batch_op.drop_index(batch_op.f('ix_site_registrations_intent'))
        batch_op.drop_index(batch_op.f('ix_site_registrations_claimed_phone'))

    op.drop_table('site_registrations')
    op.drop_table('products')
    op.drop_table('order_questions')
