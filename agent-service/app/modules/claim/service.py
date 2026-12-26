from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.common.exceptions import AppError
from app.common.utils import format_datetime
from app.modules.auth.models import User
from app.modules.claim.models import Claim
from app.modules.claim.repository import ClaimRepository
from app.modules.claim.schemas import (
    ClaimGuideResponse,
    ClaimListResponse,
    ClaimMaterialResponse,
    ClaimPolicyBrief,
    ClaimResponse,
    ClaimStepResponse,
)
from app.modules.policy.repository import PolicyRepository

CLAIM_STATUS_MESSAGES: dict[str, str] = {
    "submitted": "理赔申请已提交，等待保险公司受理",
    "reviewing": "保险公司正在审核材料，可能要求补充资料",
    "approved": "理赔审核已通过，等待保险公司赔付",
    "rejected": "理赔申请未通过，具体以保险公司结论为准",
    "paid": "理赔款已支付",
}


def _claim_response(claim: Claim) -> ClaimResponse:
    policy_brief = None
    if claim.policy is not None:
        policy_brief = ClaimPolicyBrief(
            id=str(claim.policy.id),
            policy_number=claim.policy.policy_number,
        )
    return ClaimResponse(
        id=str(claim.id),
        user_id=claim.user_id,
        policy_id=str(claim.policy_id) if claim.policy_id else None,
        claim_number=claim.claim_number or "",
        claim_type=claim.claim_type,
        amount=claim.amount,
        description=claim.description,
        status=claim.status,
        status_message=CLAIM_STATUS_MESSAGES.get(
            claim.status,
            "理赔申请处理中",
        ),
        policy=policy_brief,
        submitted_at=format_datetime(claim.submitted_at) or "",
        updated_at=format_datetime(claim.updated_at) or "",
    )


def _guide_steps() -> list[ClaimStepResponse]:
    return [
        ClaimStepResponse(
            title="准备材料",
            description="按保单责任和就诊情况准备理赔材料。",
        ),
        ClaimStepResponse(
            title="联系承保公司",
            description="商城仅提供指引，实际理赔申请由承保公司受理。",
        ),
        ClaimStepResponse(
            title="提交理赔申请",
            description="通过承保公司官方渠道提交申请，并保留受理凭证。",
        ),
        ClaimStepResponse(
            title="跟进审核与赔付",
            description="配合补充材料，及时关注承保公司的审核结论。",
        ),
    ]


def _guide_materials(category: str) -> list[ClaimMaterialResponse]:
    base = [
        ClaimMaterialResponse(
            name="理赔申请书",
            required=True,
            remark="可下载教学版申请表参考填写。",
        ),
        ClaimMaterialResponse(
            name="被保险人身份证明",
            required=True,
            remark="具体证件要求以承保公司为准。",
        ),
        ClaimMaterialResponse(
            name="收款银行卡信息",
            required=True,
            remark="用于接收保险公司赔付的款项。",
        ),
    ]
    category_materials: dict[str, list[tuple[str, bool, str]]] = {
        "medical": [
            ("门急诊或住院病历", True, "需包含就诊日期、诊断及治疗记录。"),
            ("医疗费用发票原件", True, "请保存原始票据及费用清单。"),
            ("诊断证明", True, "由就诊医院出具。"),
        ],
        "critical_illness": [
            ("二级及以上医院诊断证明", True, "需满足条款约定的确诊标准。"),
            ("病理检查报告等确诊资料", True, "按所申请疾病提供相关检查报告。"),
            ("完整住院病历", False, "保险公司要求时补充。"),
        ],
        "accident": [
            ("事故证明", True, "如交通事故责任认定书、单位事故说明等。"),
            ("门急诊或住院病历", True, "需与事故经过相互印证。"),
            ("伤残鉴定报告", False, "申请伤残责任时提供。"),
        ],
        "life": [
            ("身故证明或户籍注销证明", True, "受益人或法定继承人按承保公司要求提供。"),
            ("受益人或继承人身份证明", True, "及相应关系证明。"),
            ("保险合同及缴费凭证", False, "便于承保公司核实保单信息。"),
        ],
    }
    return base + [
        ClaimMaterialResponse(name=name, required=required, remark=remark)
        for name, required, remark in category_materials.get(category, [])
    ]


class ClaimService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = ClaimRepository(session)
        self.policy_repository = PolicyRepository(session)

    async def list_claims(
        self,
        user: User,
        policy_id: UUID | None = None,
        status: str | None = None,
    ) -> ClaimListResponse:
        claims = await self.repository.list_by_user(
            user.id,
            policy_id=policy_id,
            status=status.strip() if status else None,
        )
        return ClaimListResponse(items=[_claim_response(c) for c in claims])

    async def get_claim(self, claim_id: UUID, user: User) -> ClaimResponse:
        claim = await self.repository.find_owned(claim_id, user.id)
        if claim is None:
            raise AppError(
                "Claim not found",
                code="CLAIM_NOT_FOUND",
                status_code=404,
            )
        return _claim_response(claim)

    async def get_claim_guide(
        self,
        policy_id: UUID,
        user: User,
    ) -> ClaimGuideResponse:
        policy = await self.policy_repository.find_owned(policy_id, user.id)
        if policy is None:
            raise AppError(
                "Policy not found",
                code="POLICY_NOT_FOUND",
                status_code=404,
            )
        product = policy.product
        return ClaimGuideResponse(
            policy_id=str(policy.id),
            product_id=policy.product_id,
            product_name=product.name,
            download_uri="/api/v1/claim-guides/application-form",
            steps=_guide_steps(),
            materials=_guide_materials(product.category),
            notes=[
                "本商城不直接受理、审核或支付理赔。",
                "具体材料、时效和结论以承保公司要求为准。",
            ],
        )
