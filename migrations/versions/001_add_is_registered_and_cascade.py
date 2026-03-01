"""add is_registered and fix FK cascade

Revision ID: 001
Revises: 
Create Date: 2026-03-01
"""
from alembic import op
import sqlalchemy as sa

revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Добавляем колонку is_registered если её нет
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    columns = [c['name'] for c in inspector.get_columns('users')]
    if 'is_registered' not in columns:
        op.add_column('users', sa.Column('is_registered', sa.Boolean(), nullable=False, server_default='false'))

    # 2. Все пользователи у которых есть full_name (не дефолтное) — считаем зарегистрированными
    op.execute("UPDATE users SET is_registered = true WHERE full_name IS NOT NULL AND full_name != ''")

    # 3. Пересоздаём FK с CASCADE для PostgreSQL
    # Для SQLite — FK constraints при создании, изменить нельзя без пересоздания таблицы
    # Для PostgreSQL делаем DROP + ADD CONSTRAINT
    try:
        # slots.master_id → masters.id CASCADE
        op.drop_constraint('slots_master_id_fkey', 'slots', type_='foreignkey')
        op.create_foreign_key('slots_master_id_fkey', 'slots', 'masters', ['master_id'], ['id'], ondelete='CASCADE')

        # appointments.master_id CASCADE
        op.drop_constraint('appointments_master_id_fkey', 'appointments', type_='foreignkey')
        op.create_foreign_key('appointments_master_id_fkey', 'appointments', 'masters', ['master_id'], ['id'], ondelete='CASCADE')

        # appointments.slot_id CASCADE
        op.drop_constraint('appointments_slot_id_fkey', 'appointments', type_='foreignkey')
        op.create_foreign_key('appointments_slot_id_fkey', 'appointments', 'slots', ['slot_id'], ['id'], ondelete='CASCADE')

        # portfolio.master_id CASCADE
        op.drop_constraint('portfolio_master_id_fkey', 'portfolio', type_='foreignkey')
        op.create_foreign_key('portfolio_master_id_fkey', 'portfolio', 'masters', ['master_id'], ['id'], ondelete='CASCADE')
    except Exception:
        # SQLite не поддерживает изменение FK — пропускаем
        pass


def downgrade() -> None:
    pass
