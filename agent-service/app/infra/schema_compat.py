"""Small, idempotent compatibility upgrades for existing course databases.

The API documentation exposes ``budget_note`` and ``version`` for insurance
plans, while older copies of the initialization SQL did not contain them.  A
fresh database gets the columns from the updated init script; this helper lets
an already-initialized database keep working without a separate migration
tool.
"""

from sqlalchemy import text

from app.core.logging import get_logger
from app.infra.database import engine

logger = get_logger(__name__)


async def ensure_schema_compatibility() -> None:
    async with engine.begin() as connection:
        table_exists = await connection.scalar(
            text("SELECT to_regclass('public.insurance_plans')")
        )
        if table_exists is None:
            return

        columns = set(
            (
                await connection.execute(
                    text(
                        "SELECT column_name FROM information_schema.columns "
                        "WHERE table_schema = current_schema() "
                        "AND table_name = 'insurance_plans'"
                    )
                )
            )
            .scalars()
            .all()
        )
        if "budget_note" not in columns:
            logger.info("兼容升级：为 insurance_plans 添加 budget_note 字段")
            await connection.execute(
                text("ALTER TABLE insurance_plans ADD COLUMN budget_note TEXT")
            )
        if "version" not in columns:
            logger.info("兼容升级：为 insurance_plans 添加 version 字段")
            await connection.execute(
                text(
                    "ALTER TABLE insurance_plans "
                    "ADD COLUMN version INTEGER NOT NULL DEFAULT 1"
                )
            )
