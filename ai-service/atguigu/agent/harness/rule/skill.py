from dataclasses import dataclass
from enum import StrEnum


class SkillCode(StrEnum):
    CONTENT_SERVICE = "content_service"
    ORDER_SERVICE = "order_service"
    REFUND_SERVICE = "refund_service"
    MEMBERSHIP_SERVICE = "membership_service"
    LISTENING_SERVICE = "listening_service"
    POLICY_SERVICE = "policy_service"


@dataclass(slots=True, frozen=True)
class SkillDefinition:
    skill_code: SkillCode
    description: str
    tools: list[str]
    guidance: list[str]


class SkillCatalog:

    def __init__(self, skill_definitions: list[SkillDefinition]):
        self.skill_definitions = skill_definitions
        self.code_mapping = {skill.skill_code: skill for skill in skill_definitions}

    def get_skill_definition(self, skill_code: SkillCode) -> SkillDefinition:
        return self.code_mapping[skill_code]

    def get_skill_index(self) -> str:
        return "\n".join(
            f"{skill_definition.skill_code}: {skill_definition.description}"
            for skill_definition in self.skill_definitions
        )

    def get_skill_definitions(self) -> list[SkillDefinition]:
        return self.skill_definitions


SKILL_CATALOG = SkillCatalog(
    skill_definitions=[
        SkillDefinition(
            skill_code=SkillCode.CONTENT_SERVICE,
            description="专辑搜索、专辑详情、章节数量、价格与播放数据",
            tools=["search_albums", "get_album"],
            guidance=[
                "用户想找书、找节目但没有明确专辑编号时，先使用 search_albums 按关键词搜索专辑。",
                "已知专辑编号并查询专辑简介、章节数、价格或播放数据时，使用 get_album。",
            ],
        ),
        SkillDefinition(
            skill_code=SkillCode.ORDER_SERVICE,
            description="内容订单列表、订单详情、订单状态与金额及取消订单页面跳转",
            tools=["list_orders", "get_order"],
            guidance=[
                "用户未提供订单编号时，先使用 list_orders 查询订单列表。",
                "已知订单编号并查询状态、金额或购买内容明细时，使用 get_order。",
                "当用户要求取消订单时，必须先调用 get_order 确认订单，再生成对应的 page_action；仅查询订单信息时不生成 page_action。",
                "用户询问支付、取消订单等通用规则而不是自己的具体订单时，使用 search_knowledge 查询平台规则。",
            ],
        ),
        SkillDefinition(
            skill_code=SkillCode.REFUND_SERVICE,
            description="退款申请记录、处理进度及申请退款页面跳转",
            tools=["get_order", "list_refunds"],
            guidance=[
                "用户询问自己实际的退款进度、退款金额时，使用 list_refunds 查询退款记录。",
                "当用户要求申请退款时，必须先调用 get_order 确认订单，再生成对应的 page_action；仅查询退款进度时不生成 page_action。",
                "用户询问退款流程、退款条件等通用规则时，使用 search_knowledge 查询平台退款规则，不要反问订单号。",
            ],
        ),
        SkillDefinition(
            skill_code=SkillCode.MEMBERSHIP_SERVICE,
            description="VIP 会员套餐、会员价格和用户已购权益有效期",
            tools=["list_vip_plans", "list_entitlements"],
            guidance=[
                "用户咨询会员套餐种类、价格或权益内容时，使用 list_vip_plans 查询在售套餐。",
                "用户询问自己会员是否生效、何时到期或已购买哪些内容时，使用 list_entitlements 查询当前权益。",
                "用户询问续费、退订、会员通用规则时，使用 search_knowledge 查询会员服务说明。",
            ],
        ),
        SkillDefinition(
            skill_code=SkillCode.LISTENING_SERVICE,
            description="收听进度、最近播放的专辑章节和播放位置",
            tools=["get_listening_progress"],
            guidance=[
                "用户询问上次听到哪里、收听历史或播放进度时，使用 get_listening_progress 查询。",
                "收听进度中的 positionSeconds 是已播放秒数，请换算成分钟向用户描述。",
                "用户询问跨设备同步、离线下载、播放异常等通用规则时，使用 search_knowledge 查询播放与设备说明。",
            ],
        ),
        SkillDefinition(
            skill_code=SkillCode.POLICY_SERVICE,
            description="听书平台退款规则、会员服务条款及常见问题说明",
            tools=["search_knowledge"],
            guidance=[
                "用户询问平台退款政策、会员规则或帮助说明时，使用 search_knowledge 查询知识库。",
                "知识库内容仅用于解释平台通用规则，不用于判断用户实际的退款申请进度。",
            ],
        ),
    ]
)
