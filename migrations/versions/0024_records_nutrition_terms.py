"""exercise records, nutrition plans, and terms for remote students

Revision ID: 0024
Revises: 0023
Create Date: 2026-12-24 14:00:00
"""

import csv
from collections.abc import Sequence
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision: str = '0024'
down_revision: str | None = '0023'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _food_bank() -> list[dict]:
    """The starting bank (migrations/seed/foods.csv). Here and not at startup: it goes in once,
    so a food the coach deletes later does not come back."""
    path = Path(__file__).resolve().parent.parent / 'seed' / 'foods.csv'
    with path.open(encoding='utf-8', newline='') as file:
        return [
            {
                'name': row['name'],
                'units': [
                    {'name': name, 'grams': float(grams)}
                    for name, _, grams in (u.rpartition(':') for u in row['units'].split('|') if u)
                ],
                **{key: float(row[key]) if row[key] else None
                   for key in ('kcal', 'protein', 'carbs', 'fat')},
            }
            for row in csv.DictReader(file)
        ]


def upgrade() -> None:
    op.create_table(
        'exercise_records',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('person_id', sa.Integer(), sa.ForeignKey('persons.id', ondelete='CASCADE'), nullable=False),
        sa.Column('exercise_id', sa.Integer(), sa.ForeignKey('exercises.id'), nullable=False),
        sa.Column('weight', sa.Float(), nullable=False),
        sa.Column('reps', sa.Integer(), nullable=False),
        sa.Column('recorded_on', sa.Date(), nullable=False),
        sa.Column('by_student', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_exercise_records_person_id', 'exercise_records', ['person_id'])
    op.create_index('ix_exercise_records_exercise_id', 'exercise_records', ['exercise_id'])
    op.create_table(
        'nutrition_plans',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('person_id', sa.Integer(), sa.ForeignKey('persons.id', ondelete='CASCADE'), nullable=False),
        sa.Column('assignment_id', sa.Integer(), sa.ForeignKey('plan_assignments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('made_on', sa.Date(), nullable=False),
        sa.Column('gender', sa.Enum('MALE', 'FEMALE', name='gender', native_enum=False, length=10), nullable=False),
        sa.Column('age', sa.Integer(), nullable=False),
        *(sa.Column(name, sa.Float(), nullable=name == 'body_fat')
          for name in ('height_cm', 'weight', 'body_fat', 'activity', 'change', 'protein', 'fat')),
        *(sa.Column(name, sa.Float(), nullable=True)
          for name in ('rest_activity', 'rest_change', 'rest_protein', 'rest_fat')),
        sa.Column('note', sa.String(length=1000), nullable=True),
        sa.Column('title', sa.String(length=150), nullable=True),
        sa.Column('week', sa.JSON(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index('ix_nutrition_plans_person_id', 'nutrition_plans', ['person_id'])
    op.create_index('ix_nutrition_plans_assignment_id', 'nutrition_plans', ['assignment_id'], unique=True)
    foods = op.create_table(
        'foods',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(length=120), nullable=False, unique=True),
        sa.Column('units', sa.JSON(), nullable=False),
        *(sa.Column(name, sa.Float(), nullable=True) for name in ('kcal', 'protein', 'carbs', 'fat')),
    )
    op.bulk_insert(foods, _food_bank())
    # A plain ADD COLUMN: rebuilding `courses` would touch every row for nothing.
    op.add_column('courses', sa.Column('end_date', sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('courses') as batch:
        batch.drop_column('end_date')
    op.drop_table('foods')
    op.drop_table('nutrition_plans')
    op.drop_table('exercise_records')
