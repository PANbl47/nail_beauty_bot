"""
Встроенные миграции БД — запускаются при каждом старте бота.
Каждая миграция идемпотентна (можно применять многократно).
"""
import logging
from sqlalchemy import text
from database.engine import engine

logger = logging.getLogger(__name__)



async def _migration_003_master_services_and_slot_service(conn):
    """
    Создаёт таблицу master_services и добавляет service_id в slots.
    Идемпотентна — безопасно запускать повторно.
    """
    try:
        # Создаём таблицу master_services если нет
        await conn.execute(text("""
            CREATE TABLE IF NOT EXISTS master_services (
                master_id INTEGER NOT NULL REFERENCES masters(id) ON DELETE CASCADE,
                service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
                PRIMARY KEY (master_id, service_id)
            )
        """))

        # Добавляем service_id в slots (PostgreSQL: ADD COLUMN IF NOT EXISTS)
        try:
            await conn.execute(text(
                "ALTER TABLE slots ADD COLUMN IF NOT EXISTS "
                "service_id INTEGER REFERENCES services(id) ON DELETE SET NULL"
            ))
        except Exception:
            # SQLite: пробуем без IF NOT EXISTS
            try:
                await conn.execute(text(
                    "ALTER TABLE slots ADD COLUMN service_id INTEGER "
                    "REFERENCES services(id)"
                ))
            except Exception:
                pass  # Колонка уже есть

        logger.info("Migration 003: master_services + slot.service_id OK")
    except Exception as e:
        logger.warning(f"Migration 003 failed: {e}")

async def run_migrations():
    """Применяет все накопленные миграции."""
    async with engine.begin() as conn:
        await _migration_001_is_registered(conn)
        await _migration_002_fk_cascade(conn)
        await _migration_003_master_services_and_slot_service(conn)
    logger.info("Миграции применены")


async def _migration_001_is_registered(conn):
    """Добавляет колонку is_registered в users если её нет."""
    try:
        # PostgreSQL
        await conn.execute(text(
            "ALTER TABLE users ADD COLUMN IF NOT EXISTS "
            "is_registered BOOLEAN NOT NULL DEFAULT FALSE"
        ))
        # Отмечаем существующих пользователей как зарегистрированных
        await conn.execute(text(
            "UPDATE users SET is_registered = TRUE "
            "WHERE is_registered = FALSE AND full_name IS NOT NULL AND full_name != ''"
        ))
        logger.info("Migration 001: is_registered OK")
    except Exception as e:
        # SQLite не поддерживает ADD COLUMN IF NOT EXISTS — пробуем без IF NOT EXISTS
        try:
            await conn.execute(text(
                "ALTER TABLE users ADD COLUMN is_registered BOOLEAN NOT NULL DEFAULT 0"
            ))
            await conn.execute(text(
                "UPDATE users SET is_registered = 1 WHERE full_name IS NOT NULL AND full_name != ''"
            ))
            logger.info("Migration 001 (SQLite): is_registered OK")
        except Exception:
            pass  # Колонка уже существует


async def _migration_002_fk_cascade(conn):
    """
    Для PostgreSQL: пересоздаёт FK constraints с ON DELETE CASCADE.
    Для SQLite: пропускает (SQLite игнорирует FK по умолчанию).
    """
    try:
        # Проверяем что это PostgreSQL
        result = await conn.execute(text("SELECT version()"))
        version = result.scalar()
        if "PostgreSQL" not in str(version):
            return

        migrations = [
            # (constraint_name, table, columns, ref_table, ref_columns)
            ("slots_master_id_fkey",        "slots",        ["master_id"], "masters", ["id"]),
            ("appointments_master_id_fkey", "appointments", ["master_id"], "masters", ["id"]),
            ("appointments_slot_id_fkey",   "appointments", ["slot_id"],   "slots",   ["id"]),
            ("portfolio_master_id_fkey",    "portfolio",    ["master_id"], "masters", ["id"]),
        ]

        for name, table, cols, ref_table, ref_cols in migrations:
            # Проверяем есть ли уже CASCADE
            result = await conn.execute(text(f"""
                SELECT confdeltype FROM pg_constraint c
                JOIN pg_class t ON t.oid = c.conrelid
                WHERE t.relname = '{table}' AND c.conname = '{name}'
            """))
            row = result.fetchone()
            if row and row[0] == 'c':
                continue  # Уже CASCADE

            # Пересоздаём
            try:
                await conn.execute(text(f"ALTER TABLE {table} DROP CONSTRAINT IF EXISTS {name}"))
                col_str = ", ".join(cols)
                ref_str = ", ".join(ref_cols)
                await conn.execute(text(
                    f"ALTER TABLE {table} ADD CONSTRAINT {name} "
                    f"FOREIGN KEY ({col_str}) REFERENCES {ref_table} ({ref_str}) ON DELETE CASCADE"
                ))
                logger.info(f"Migration 002: {name} → CASCADE OK")
            except Exception as e:
                logger.warning(f"Migration 002: {name} failed: {e}")

    except Exception as e:
        logger.warning(f"Migration 002 skipped: {e}")
