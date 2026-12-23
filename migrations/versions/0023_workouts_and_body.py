"""workouts and body — exercises, built programs, body profile, measurements, import links

Revision ID: 0023
Revises: 0022
Create Date: 2026-12-23 20:42:33.051510
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = '0023'
down_revision: str | None = '0022'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('exercises',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('image_version', sa.Integer(), server_default='0', nullable=False),
    sa.Column('active', sa.Boolean(), server_default=sa.true(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('exercises', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_exercises_active'), ['active'], unique=False)
        batch_op.create_index(batch_op.f('ix_exercises_name'), ['name'], unique=True)

    op.create_table('import_links',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('source', sa.String(length=40), nullable=False),
    sa.Column('kind', sa.String(length=40), nullable=False),
    sa.Column('old_id', sa.Integer(), nullable=False),
    sa.Column('new_id', sa.Integer(), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('source', 'kind', 'old_id', name='uq_import_link')
    )
    op.create_table('body_measurements',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('person_id', sa.Integer(), nullable=False),
    sa.Column('measured_on', sa.Date(), nullable=False),
    sa.Column('weight', sa.Float(), nullable=True),
    sa.Column('chest', sa.Float(), nullable=True),
    sa.Column('waist', sa.Float(), nullable=True),
    sa.Column('abdomen', sa.Float(), nullable=True),
    sa.Column('hip', sa.Float(), nullable=True),
    sa.Column('thigh', sa.Float(), nullable=True),
    sa.Column('calf', sa.Float(), nullable=True),
    sa.Column('biceps', sa.Float(), nullable=True),
    sa.Column('wrist', sa.Float(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['person_id'], ['persons.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('body_measurements', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_body_measurements_measured_on'), ['measured_on'], unique=False)
        batch_op.create_index(batch_op.f('ix_body_measurements_person_id'), ['person_id'], unique=False)

    op.create_table('body_profiles',
    sa.Column('person_id', sa.Integer(), autoincrement=False, nullable=False),
    sa.Column('gender', sa.Enum('MALE', 'FEMALE', name='gender', native_enum=False, length=10), nullable=True),
    sa.Column('birth_date', sa.Date(), nullable=True),
    sa.Column('height_cm', sa.Float(), nullable=True),
    sa.Column('job', sa.String(length=150), nullable=True),
    sa.Column('goal', sa.String(length=300), nullable=True),
    sa.Column('injuries', sa.String(length=500), nullable=True),
    sa.Column('description', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['person_id'], ['persons.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('person_id')
    )
    op.create_table('body_photos',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('measurement_id', sa.Integer(), nullable=False),
    sa.Column('slot', sa.Integer(), nullable=False),
    sa.Column('file', sa.String(length=80), nullable=False),
    sa.ForeignKeyConstraint(['measurement_id'], ['body_measurements.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('measurement_id', 'slot', name='uq_body_photo_slot')
    )
    with op.batch_alter_table('body_photos', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_body_photos_measurement_id'), ['measurement_id'], unique=False)

    op.create_table('workouts',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('person_id', sa.Integer(), nullable=False),
    sa.Column('assignment_id', sa.Integer(), nullable=True),
    sa.Column('title', sa.String(length=150), nullable=False),
    sa.Column('program_date', sa.Date(), nullable=False),
    sa.Column('rest_between', sa.String(length=60), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.Column('created_by', sa.String(length=64), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['assignment_id'], ['plan_assignments.id'], ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['person_id'], ['persons.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('workouts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workouts_assignment_id'), ['assignment_id'], unique=True)
        batch_op.create_index(batch_op.f('ix_workouts_person_id'), ['person_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_workouts_program_date'), ['program_date'], unique=False)

    op.create_table('workout_items',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('workout_id', sa.Integer(), nullable=False),
    sa.Column('section', sa.Enum('WARMUP', 'MAIN', 'CORE', 'CARDIO', name='workoutsection', native_enum=False, length=20), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('exercise_id', sa.Integer(), nullable=True),
    sa.Column('pair_id', sa.Integer(), nullable=True),
    sa.Column('name', sa.String(length=150), nullable=True),
    sa.Column('amount', sa.String(length=60), nullable=True),
    sa.Column('pair_amount', sa.String(length=60), nullable=True),
    sa.Column('speed', sa.String(length=60), nullable=True),
    sa.Column('one_rm', sa.String(length=60), nullable=True),
    sa.Column('note', sa.Text(), nullable=True),
    sa.ForeignKeyConstraint(['exercise_id'], ['exercises.id'], ),
    sa.ForeignKeyConstraint(['pair_id'], ['exercises.id'], ),
    sa.ForeignKeyConstraint(['workout_id'], ['workouts.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('workout_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workout_items_exercise_id'), ['exercise_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_workout_items_pair_id'), ['pair_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_workout_items_workout_id'), ['workout_id'], unique=False)

    op.create_table('workout_sets',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('item_id', sa.Integer(), nullable=False),
    sa.Column('sort_order', sa.Integer(), nullable=False),
    sa.Column('intensity', sa.String(length=60), nullable=True),
    sa.Column('sets', sa.String(length=60), nullable=True),
    sa.Column('reps', sa.String(length=60), nullable=True),
    sa.Column('weight', sa.String(length=60), nullable=True),
    sa.Column('tempo', sa.String(length=60), nullable=True),
    sa.Column('rest', sa.String(length=60), nullable=True),
    sa.ForeignKeyConstraint(['item_id'], ['workout_items.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('workout_sets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workout_sets_item_id'), ['item_id'], unique=False)


    op.create_table('workout_checks',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('item_id', sa.Integer(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('(CURRENT_TIMESTAMP)'), nullable=False),
    sa.ForeignKeyConstraint(['item_id'], ['workout_items.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('item_id', 'day', name='uq_workout_check_day')
    )
    with op.batch_alter_table('workout_checks', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_workout_checks_item_id'), ['item_id'], unique=False)


def downgrade() -> None:
    op.drop_table('workout_checks')
    with op.batch_alter_table('workout_sets', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workout_sets_item_id'))

    op.drop_table('workout_sets')
    with op.batch_alter_table('workout_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workout_items_workout_id'))
        batch_op.drop_index(batch_op.f('ix_workout_items_pair_id'))
        batch_op.drop_index(batch_op.f('ix_workout_items_exercise_id'))

    op.drop_table('workout_items')
    with op.batch_alter_table('workouts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_workouts_program_date'))
        batch_op.drop_index(batch_op.f('ix_workouts_person_id'))
        batch_op.drop_index(batch_op.f('ix_workouts_assignment_id'))

    op.drop_table('workouts')
    with op.batch_alter_table('body_photos', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_body_photos_measurement_id'))

    op.drop_table('body_photos')
    op.drop_table('body_profiles')
    with op.batch_alter_table('body_measurements', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_body_measurements_person_id'))
        batch_op.drop_index(batch_op.f('ix_body_measurements_measured_on'))

    op.drop_table('body_measurements')
    op.drop_table('import_links')
    with op.batch_alter_table('exercises', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_exercises_name'))
        batch_op.drop_index(batch_op.f('ix_exercises_active'))

    op.drop_table('exercises')
