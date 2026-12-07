import asyncio
import logging
import re
import time
from typing import Any, AsyncGenerator

from fastapi import HTTPException, status
from langchain_core.callbacks import UsageMetadataCallbackHandler
from langchain_core.messages import BaseMessage, SystemMessage, AIMessage
from sqlalchemy.ext.asyncio import AsyncSession

from atguigu.agent.harness.run.context import AgentRunContext, build_message_context
from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.agent.harness.validator.jev import check_input
from atguigu.agent.harness.validator.validator import Validator, build_result
from atguigu.app.models.enums import AgentTraceStatus, ReplyType
from atguigu.app.models.models import AgentTrace
from atguigu.app.schemas import AgentRunRequest, CurrentUser
from atguigu.common.settings import get_settings
from atguigu.infrastructure.db import async_session_factory

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class StructuredTextExtractor:
    """从结构化输出工具调用的增量 JSON 参数中提取 text 字段，用于流式下发。"""

    _TEXT_FIELD = re.compile(r'"text"\s*:\s*"')
    _ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f"}

    def __init__(self) -> None:
        self._buffers: dict[tuple[Any, Any], str] = {}
        self._emitted: dict[tuple[Any, Any], int] = {}

    def feed(self, chunk: Any) -> list[str]:
        deltas: list[str] = []
        for tool_chunk in getattr(chunk, "tool_call_chunks", None) or []:
            fragment = tool_chunk.get("args") or ""
            if not fragment:
                continue
            key = (getattr(chunk, "id", None), tool_chunk.get("index"))
            buffer = self._buffers.get(key, "") + fragment
            self._buffers[key] = buffer
            text = self._extract_partial_text(buffer)
            if text is None:
                continue
            emitted = self._emitted.get(key, 0)
            if len(text) > emitted:
                deltas.append(text[emitted:])
                self._emitted[key] = len(text)
        return deltas

    def _extract_partial_text(self, buffer: str) -> str | None:
        match = self._TEXT_FIELD.search(buffer)
        if match is None:
            return None
        result: list[str] = []
        index = match.end()
        while index < len(buffer):
            char = buffer[index]
            if char == '"':
                break
            if char == "\\":
                if index + 1 >= len(buffer):
                    break
                escape = buffer[index + 1]
                if escape == "u":
                    if index + 6 > len(buffer):
                        break
                    try:
                        result.append(chr(int(buffer[index + 2:index + 6], 16)))
                    except ValueError:
                        break
                    index += 6
                    continue
                result.append(self._ESCAPES.get(escape, escape))
                index += 2
                continue
            result.append(char)
            index += 1
        return "".join(result)


class AgentExecute:
    def __init__(self,
                 session: AsyncSession | None = None,
                 *,
                 agent: Any
                 ):
        self.settings = get_settings()
        self._session = session
        self._agent = agent
        self._validator = Validator(session) if session is not None else None

    async def start_run(self,
                        payload: AgentRunRequest,
                        current_user: CurrentUser
                        ) -> dict[str, Any]:
        agent_traces = AgentTrace(
            conversation_id=payload.conversation_id,
            status=AgentTraceStatus.RUNNING,
            model_name=self.settings.llm_model,
            prompt_version=self.settings.prompt_version,
        )
        self._session.add(agent_traces)
        await self._session.commit()

        start_time = time.perf_counter()
        try:
            ai_result: dict[str, Any] = await self._invoke_agent(payload, agent_traces, current_user)
        except Exception as exc:
            logger.exception("AI 智能体执行出错，异常原因: %s", str(exc))
            agent_traces.status = AgentTraceStatus.FAILED
            agent_traces.result = {"text": f"AI 智能体出错，异常原因:{str(exc)}"}
            agent_traces.latency_ms = int((time.perf_counter() - start_time) * 1000)
            await self._session.commit()
            raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="AI 智能体调用失败")

        agent_traces.status = AgentTraceStatus.COMPLETED
        agent_traces.result = ai_result
        agent_traces.latency_ms = int((time.perf_counter() - start_time) * 1000)

        await self._session.commit()
        return ai_result

    async def start_run_stream(self,
                               payload: AgentRunRequest,
                               current_user: CurrentUser
                               ) -> AsyncGenerator[dict[str, Any], None]:
        """流式执行：先按 token 增量下发 text，最后给出校验后的五字段结果。

        注意：流式过程可能持续几十秒，期间绝不持有 ORM Session/事务，
        否则 agent_traces 行会被长期锁住，工具子表插入（FK 校验）会锁等待超时。
        """
        agent_traces = await self._create_trace(payload.conversation_id)
        trace_id = agent_traces.id
        model_name = agent_traces.model_name

        start_time = time.perf_counter()
        callback_handler = UsageMetadataCallbackHandler()
        try:
            need_handoff, skill_code, _, _ = await check_input(payload.message)
            if need_handoff:
                ai_result = build_result(
                    ReplyType.REQUEST_HANDOFF,
                    text="已收到您的诉求，正在为您转接人工客服优先处理，请稍候。",
                    handoff_summary="用户要求转接人工客服或情绪较为焦急，请人工客服优先介入处理。",
                )
            else:
                ai_result = None
                context = AgentRunContext(
                    user_id=current_user.user_id,
                    trace_id=trace_id,
                )
                message_context: list[BaseMessage] = build_message_context(payload, skill_code)
                for attempt in range(self.settings.agent_max_attempts):
                    if attempt > 0:
                        yield {"type": "reset"}
                    state_result: dict[str, Any] | None = None
                    extractor = StructuredTextExtractor()
                    async for stream_mode, stream_item in self._agent.astream(
                        {"messages": message_context, "skill_code": skill_code},
                        context=context,
                        config={"callbacks": [callback_handler]},
                        stream_mode=["messages", "values"],
                    ):
                        if stream_mode == "values":
                            state_result = stream_item
                            continue
                        message_chunk, _ = stream_item
                        for delta in extractor.feed(message_chunk):
                            yield {"type": "delta", "text": delta}
                    if state_result is None:
                        raise ValidatedAgentOutputError(
                            "没有返回结构化结果，请按约定调用结构化输出工具，返回 reply_type、text 等全部字段")
                    model_name = self._actual_model_name(state_result['messages']) or model_name
                    try:
                        if state_result.get("structured_response") is None:
                            raise ValidatedAgentOutputError(
                                "没有返回结构化结果，请按约定调用结构化输出工具，返回 reply_type、text 等全部字段")
                        async with async_session_factory() as validator_session:
                            validator = Validator(validator_session)
                            ai_result = await validator.validate_agent_output(
                                agent_output=state_result["structured_response"],
                                trace_id=trace_id,
                                skill_code=state_result.get("skill_code"),
                            )
                        break
                    except ValidatedAgentOutputError as exc:
                        if attempt == self.settings.agent_max_attempts - 1:
                            raise
                        skill_code = state_result.get("skill_code")
                        message_context = [
                            *state_result["messages"],
                            SystemMessage(content=f"上一次回复未通过校验：{exc}，请修正后重新回复。"),
                        ]
            await self._finalize_trace(trace_id,
                                       status=AgentTraceStatus.COMPLETED,
                                       result=ai_result,
                                       latency_ms=int((time.perf_counter() - start_time) * 1000),
                                       callback_handler=callback_handler,
                                       model_name=model_name)
            yield {"type": "final", "result": ai_result}
        except asyncio.CancelledError:
            logger.warning("AI 智能体流式执行被取消 trace_id=%s", trace_id)
            await self._finalize_trace(trace_id,
                                       status=AgentTraceStatus.FAILED,
                                       result={"text": "流式会话被取消"},
                                       latency_ms=int((time.perf_counter() - start_time) * 1000),
                                       callback_handler=callback_handler,
                                       model_name=model_name)
            raise
        except Exception as exc:
            logger.exception("AI 智能体流式执行出错，异常原因: %s", str(exc))
            await self._finalize_trace(trace_id,
                                       status=AgentTraceStatus.FAILED,
                                       result={"text": f"AI 智能体出错，异常原因:{str(exc)}"},
                                       latency_ms=int((time.perf_counter() - start_time) * 1000),
                                       callback_handler=callback_handler,
                                       model_name=model_name)
            yield {"type": "error", "message": "AI 智能体调用失败"}

    async def _create_trace(self, conversation_id: str) -> AgentTrace:
        async with async_session_factory() as session:
            agent_traces = AgentTrace(
                conversation_id=conversation_id,
                status=AgentTraceStatus.RUNNING,
                model_name=self.settings.llm_model,
                prompt_version=self.settings.prompt_version,
            )
            session.add(agent_traces)
            await session.commit()
            return agent_traces

    async def _finalize_trace(self,
                              trace_id: str,
                              *,
                              status: AgentTraceStatus,
                              result: dict[str, Any],
                              latency_ms: int,
                              callback_handler: UsageMetadataCallbackHandler,
                              model_name: str | None = None) -> None:
        input_tokens, output_tokens = self._summary_tokens(callback_handler)
        async with async_session_factory() as session:
            agent_traces = await session.get(AgentTrace, trace_id)
            if agent_traces is None:
                return
            agent_traces.status = status
            agent_traces.result = result
            agent_traces.latency_ms = latency_ms
            agent_traces.input_tokens = input_tokens
            agent_traces.output_tokens = output_tokens
            if model_name:
                agent_traces.model_name = model_name
            await session.commit()

    async def _invoke_agent(self,
                            payload: AgentRunRequest,
                            agent_traces: AgentTrace,
                            current_user: CurrentUser
                            ) -> dict[str, Any]:
        callback_handler = UsageMetadataCallbackHandler()
        try:
            # Jev 前置检查：识别转人工/愤怒情绪，并预选技能
            need_handoff, skill_code, _, _ = await check_input(payload.message)
            if need_handoff:
                return build_result(
                    ReplyType.REQUEST_HANDOFF,
                    text="已收到您的诉求，正在为您转接人工客服优先处理，请稍候。",
                    handoff_summary="用户要求转接人工客服或情绪较为焦急，请人工客服优先介入处理。",
                )

            context = AgentRunContext(
                user_id=current_user.user_id,
                trace_id=agent_traces.id,
            )
            message_context: list[BaseMessage] = build_message_context(payload, skill_code)

            # 推理 + 校验 + 纠错重试
            for attempt in range(self.settings.agent_max_attempts):
                state_result: dict[str, Any] = await self._agent.ainvoke(
                    {"messages": message_context, "skill_code": skill_code},
                    context=context,
                    config={"callbacks": [callback_handler]},
                )
                actual_model_name = self._actual_model_name(state_result['messages'])
                if actual_model_name:
                    agent_traces.model_name = actual_model_name
                try:
                    if state_result.get("structured_response") is None:
                        raise ValidatedAgentOutputError(
                            "没有返回结构化结果，请按约定调用结构化输出工具，返回 reply_type、text 等全部字段")
                    return await self._validator.validate_agent_output(
                        agent_output=state_result["structured_response"],
                        trace_id=agent_traces.id,
                        skill_code=state_result.get("skill_code"),
                    )
                except ValidatedAgentOutputError as exc:
                    # 最后一次重试仍失败 → 抛出，触发 customer-service 的重试策略
                    if attempt == self.settings.agent_max_attempts - 1:
                        raise exc
                    # 保留上一轮已加载的技能，并把校验失败原因喂回模型
                    skill_code = state_result.get("skill_code")
                    message_context = [
                        *state_result["messages"],
                        SystemMessage(content=f"上一次回复未通过校验：{exc}，请修正后重新回复。"),
                    ]
        finally:
            input_tokens, output_tokens = self._summary_tokens(callback_handler)
            agent_traces.input_tokens = input_tokens
            agent_traces.output_tokens = output_tokens

    def _summary_tokens(self, callback_handler: UsageMetadataCallbackHandler) -> tuple[int, int]:
        all_model_tokens = list(callback_handler.usage_metadata.values())
        input_tokens = sum(model_token.get('input_tokens', 0) for model_token in all_model_tokens)
        output_tokens = sum(model_token.get('output_tokens', 0) for model_token in all_model_tokens)
        return input_tokens, output_tokens

    @staticmethod
    def _actual_model_name(messages: list[BaseMessage]) -> str | None:
        for message in reversed(messages):
            if isinstance(message, AIMessage):
                return message.response_metadata.get('model_name')
        return None
