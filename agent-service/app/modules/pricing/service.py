from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.common.utils import format_datetime, format_money, to_decimal, utc_now
from app.modules.pricing.models import PremiumQuote
from app.modules.pricing.repository import PricingRepository
from app.modules.pricing.schemas import (
    PremiumBreakdownItem,
    PremiumBreakdownSource,
    PremiumCalculateRequest,
    PremiumCalculateResponse,
    PricingSchemaResponse,
)


class PricingService:
    """产品试算模板与教学 mock 保费试算。"""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = PricingRepository(session)

    async def get_schema(
        self,
        product_id: int,
        scenario: str = "premium_by_coverage",
    ) -> PricingSchemaResponse:
        schema = await self.repository.get_active_schema(product_id, scenario)
        if schema is None:
            raise AppError(
                "Pricing schema not found",
                code="PRICING_SCHEMA_NOT_FOUND",
                status_code=404,
            )
        return PricingSchemaResponse(
            product_id=schema.product_id,
            scenario=schema.scenario,
            schema_version=schema.schema_version,
            schema_payload=schema.schema_json,
        )

    @staticmethod
    def _invalid_params(message: str) -> AppError:
        return AppError(
            message,
            code="INVALID_PRICING_PARAMS",
            status_code=400,
        )

    @staticmethod
    def _missing_params(keys: list[str]) -> AppError:
        return AppError(
            f"Missing required pricing parameters: {', '.join(keys)}",
            code="MISSING_PRICING_PARAMS",
            status_code=400,
        )

    @staticmethod
    def _match_age_factor(config: dict[str, Any], age: Decimal) -> Decimal:
        bands = config.get("age_factor") or []
        if not isinstance(bands, list):
            return Decimal(1)
        for band in bands:
            if not isinstance(band, dict):
                continue
            lower = to_decimal(band.get("min"))
            upper = to_decimal(band.get("max"))
            factor = to_decimal(band.get("factor"))
            if factor is None:
                continue
            if (lower is None or age >= lower) and (upper is None or age <= upper):
                return factor
        raise PricingService._invalid_params(
            f"insured.age {age} is outside the configured range"
        )

    @staticmethod
    def _factor_key(value: Any) -> str:
        decimal_value = to_decimal(value)
        if decimal_value is not None:
            if decimal_value == decimal_value.to_integral_value():
                return str(int(decimal_value))
            return format(decimal_value.normalize(), "f")
        return str(value).strip()

    @classmethod
    def _apply_mapping_factor(
        cls,
        total: Decimal,
        config: dict[str, Any],
        config_key: str,
        answers: dict[str, Any],
        answer_key: str,
    ) -> Decimal:
        mapping = config.get(config_key)
        if not isinstance(mapping, dict) or not mapping:
            return total
        value = answers.get(answer_key)
        if value is None or value == "":
            # 可选维度未填写时不调整价格。
            return total
        key = cls._factor_key(value)
        if key not in mapping:
            raise cls._invalid_params(f"Unsupported value for {answer_key}: {value}")
        factor = to_decimal(mapping[key])
        if factor is None:
            raise cls._invalid_params(f"Invalid pricing factor for {answer_key}")
        return total * factor

    async def calculate(
        self,
        payload: PremiumCalculateRequest,
    ) -> PremiumCalculateResponse:
        if payload.product_id is None:
            raise self._invalid_params("product_id is required")
        product_id = payload.product_id
        if product_id <= 0:
            raise self._invalid_params("product_id is invalid")

        scenario = (payload.scenario or "premium_by_coverage").strip()
        if not scenario:
            scenario = "premium_by_coverage"
        answers = dict(payload.answers or {})

        binding_row = await self.repository.get_active_binding(product_id, scenario)
        if binding_row is None:
            raise AppError(
                "Pricing binding not found",
                code="PRICING_BINDING_NOT_FOUND",
                status_code=404,
            )
        binding, schema, adapter = binding_row
        schema_definition = schema.schema_json or {}
        mock_config = binding.mock_config or {}

        base_by_plan = mock_config.get("base_premium_by_plan") or {}
        if not isinstance(base_by_plan, dict) or not base_by_plan:
            raise self._invalid_params("Pricing mock configuration is incomplete")

        # 文档约定 plan_code 默认 basic。若某产品的 mock 配置没有 basic，
        # 则使用该产品配置里的第一个计划，避免把不存在的计划当成必填错误。
        plan_value = answers.get("plan_code")
        if plan_value is None or plan_value == "":
            plan_value = (
                "basic" if "basic" in base_by_plan else next(iter(base_by_plan))
            )
            answers["plan_code"] = plan_value
        plan_code = str(plan_value)

        required_fields = [
            field
            for field in (schema_definition.get("fields") or [])
            if isinstance(field, dict) and field.get("required") is True
        ]
        missing_keys = [
            str(field.get("key"))
            for field in required_fields
            if field.get("key") != "plan_code"
            and (
                field.get("key") not in answers
                or answers.get(field.get("key")) is None
                or answers.get(field.get("key")) == ""
            )
        ]
        if missing_keys:
            raise self._missing_params(missing_keys)
        # 文档示例对部分产品使用 standard 等计划编码，而 mock 配置可能只
        # 提供 basic/classic/premium。未知计划回退到基础计划，而不是拒绝
        # 文档中展示的请求；返回的 plan_code 仍保留用户提交的值。
        base_plan_code = plan_code
        if base_plan_code not in base_by_plan:
            base_plan_code = (
                "basic" if "basic" in base_by_plan else next(iter(base_by_plan))
            )

        base_premium = to_decimal(base_by_plan[base_plan_code])
        if base_premium is None or base_premium < 0:
            raise self._invalid_params("Invalid base premium configuration")
        total = base_premium

        # 1) 年龄因子（按 mock_config.age_factor 的区间匹配）
        age_value = answers.get("insured.age")
        if age_value is not None and age_value != "":
            age = to_decimal(age_value)
            if age is None:
                raise self._invalid_params("insured.age must be a number")
            if mock_config.get("age_factor"):
                total *= self._match_age_factor(mock_config, age)

        # 2) 性别、社保、免赔额、职业类别等离散因子
        for config_key, answer_key in (
            ("gender_factor", "insured.gender"),
            ("social_security_factor", "insured.social_security"),
            ("deductible_factor", "coverage.deductible"),
            ("occupation_factor", "insured.occupation_class"),
        ):
            total = self._apply_mapping_factor(
                total,
                mock_config,
                config_key,
                answers,
                answer_key,
            )

        # 3) 保额因子：保额 / coverage_unit
        if mock_config.get("coverage_factor_enabled"):
            coverage_value = answers.get("coverage.coverage_amount")
            if coverage_value is not None and coverage_value != "":
                coverage_amount = to_decimal(coverage_value)
                coverage_unit = to_decimal(mock_config.get("coverage_unit"))
                if coverage_amount is None or coverage_amount <= 0:
                    raise self._invalid_params(
                        "coverage.coverage_amount must be a positive number"
                    )
                if coverage_unit is None or coverage_unit <= 0:
                    raise self._invalid_params("Invalid coverage_unit configuration")
                total *= coverage_amount / coverage_unit

        annual_premium = format_money(
            total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        )
        if annual_premium is None:
            raise self._invalid_params("Unable to calculate premium")

        now = utc_now()
        expires_at = now + timedelta(minutes=30)
        quote_id = uuid4()
        source = PremiumBreakdownSource(
            adapter=adapter.insurer_code,
            mode=adapter.adapter_type,
        )
        breakdown = [
            PremiumBreakdownItem(
                item="main",
                name=plan_code,
                premium=annual_premium,
                source=source,
            )
        ]
        warnings = [
            "本结果由教学 mock adapter 生成，不构成真实保险报价",
            "真实产品保费以保险公司试算接口和核保结果为准",
        ]
        response = PremiumCalculateResponse(
            quote_id=str(quote_id),
            product_id=product_id,
            plan_code=plan_code,
            pricing_mode="mock_adapter",
            annual_premium=annual_premium,
            payment_frequency="annual",
            breakdown=breakdown,
            warnings=warnings,
            expires_at=format_datetime(expires_at) or "",
        )

        quote = PremiumQuote(
            id=quote_id,
            user_id=None,
            product_id=product_id,
            request_params={
                "product_id": product_id,
                "scenario": scenario,
                "answers": answers,
            },
            result=response.model_dump(mode="json"),
            total_premium=Decimal(annual_premium),
            pricing_mode="mock_adapter",
            expires_at=expires_at,
            pricing_schema_id=schema.id,
            schema_version=schema.schema_version,
            adapter_id=adapter.id,
            answers=answers,
            external_request={"answers": answers},
            external_response={
                "annual_premium": annual_premium,
                "plan_code": plan_code,
            },
        )
        self.repository.add_quote(quote)
        await self.session.commit()
        return response
