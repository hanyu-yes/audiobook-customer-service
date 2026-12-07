import re

from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.app.models.models import AgentToolCall
from atguigu.common.utils import normalized_resource_id

# 听书平台的业务单号：订单 ORD+12 位数字，退款单 RFD+12 位数字
RESOURCE_ID_RE = re.compile(r"\b(?:ORD|RFD)\d{12}\b", re.IGNORECASE)

NUMBER_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块|笔|单)")
MONEY_SYMBOL_RE = re.compile(r"[¥￥]\s*(\d+(?:\.\d+)?)")

STATUS_CODE_MAP = {
    "待支付": "created",
    "待付款": "created",
    "支付中": "paying",
    "已支付": "paid",
    "已付款": "paid",
    "已取消": "cancelled",
    "退款中": "refunding",
    "已退款": "refunded",
    "已关闭": "closed",
    "待处理": "requested",
    "已通过": "approved",
    "已拒绝": "rejected",
    "退款成功": "success",
    "退款失败": "failed",
}


# 规则/条件句里的状态词是在讲政策，不是断言当前单据状态（语义一致性另有 Jev 兜底）
POLICY_SENTENCE_RE = re.compile(r"才能|才可|才支持|才允许|才受理|只有|仅支持|仅限|适用于|通常|一般|如果|若|需要先|需先")

SENTENCE_SPLIT_RE = re.compile(r"[。！？!?；;\n]")


def _mentions_status_code(text: str, status_code: str) -> bool:
    # 英文状态码按整词匹配，避免 unpaid 里的 paid 被误命中
    return re.search(rf"(?<![A-Za-z0-9_]){re.escape(status_code)}(?![A-Za-z0-9_])", text) is not None


def validate_answer(reply_text: str,
                    successful_bs_tool_calls: list[AgentToolCall]) -> None:
    """
    职责：事实校验
    回复内容一定要基于工具返回的结果。
    方案：关键字/正则匹配（速度快，在内存直接比较）；缺点：误判、漏判。
    """

    unsupported_facts = []

    evidence_text, evidence_number = _collect_evidence(successful_bs_tool_calls)

    for resource_id in set(re.findall(RESOURCE_ID_RE, reply_text)):
        normalized_id = normalized_resource_id(resource_id)
        resource_digits = re.sub(r"\D", "", normalized_id)
        supported = normalized_id in evidence_text or resource_digits in evidence_text
        if not supported and resource_digits:
            supported = float(resource_digits) in evidence_number
        if not supported:
            unsupported_facts.append(normalized_id)

    for number in set(re.findall(NUMBER_RE, reply_text)) | set(re.findall(MONEY_SYMBOL_RE, reply_text)):
        if float(number) not in evidence_number:
            unsupported_facts.append(number)

    for sentence in SENTENCE_SPLIT_RE.split(reply_text):
        if not sentence.strip() or POLICY_SENTENCE_RE.search(sentence):
            continue
        for label, status_code in STATUS_CODE_MAP.items():
            if (label in sentence or _mentions_status_code(sentence, status_code)) \
                    and status_code not in evidence_text:
                unsupported_facts.append(f"{label}({status_code})")

    if unsupported_facts:
        values = "、".join(dict.fromkeys(unsupported_facts))
        raise ValidatedAgentOutputError(
            f"回复中的业务事实缺少工具支持：{values}，请仅根据工具返回结果回答"
        )


def _collect_evidence(successful_bs_tool_calls: list[AgentToolCall]) -> tuple[set[str], set[float]]:
    """
    职责：收集工具调用结果的证据
    """

    evidence_text: set[str] = set()
    evidence_number: set[float] = set()

    def collect(value: object):
        """
        递归提取参数或返回数据中的值：字符串进 evidence_text，数值进 evidence_number
        """

        if isinstance(value, dict):
            for item in value.values():
                collect(item)

        if isinstance(value, list):
            evidence_number.add(len(value))
            for item in value:
                collect(item)

        if isinstance(value, str):
            evidence_text.add(value)

        if isinstance(value, int | float):
            evidence_number.add(float(value))

    for tool_call_record in successful_bs_tool_calls:
        collect(tool_call_record.arguments)
        collect(tool_call_record.result.get('data'))

    return evidence_text, evidence_number
