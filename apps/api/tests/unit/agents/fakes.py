"""A scripted chat model for graph tests: no network, answers from a queue."""

import datetime as dt
from collections.abc import Sequence
from typing import Any

from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models import LangSmithParams
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable
from pydantic import Field

from fornada_api.services.clock import FixedClock

# The graph's clock in tests that do not look at the date: the seed's Monday.
CLOCK = FixedClock(dt.date(2026, 3, 9))


class ScriptedChatModel(BaseChatModel):
    """Returns the queued `AIMessage`s in order and records each call's messages
    and the tools it was bound to."""

    answers: list[AIMessage]
    calls: list[list[BaseMessage]] = Field(default_factory=list)
    bound_tools: list[Any] = Field(default_factory=list)
    # What `_get_ls_params()` reports; by default what `ChatAnthropic` reports,
    # so spans name a real provider and model.
    ls_provider: str = "anthropic"
    ls_model_name: str = "claude-haiku-4-5"

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _get_ls_params(self, stop: list[str] | None = None, **kwargs: Any) -> LangSmithParams:
        return LangSmithParams(ls_provider=self.ls_provider, ls_model_name=self.ls_model_name)

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> Runnable[Any, Any]:
        self.bound_tools = list(tools)
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.calls.append(list(messages))
        # Loops on the last answer when the queue runs out of fresh ones.
        answer = self.answers.pop(0) if len(self.answers) > 1 else self.answers[0]
        # A copy each time: `add_messages` replaces a message that comes back with the same id.
        return ChatResult(generations=[ChatGeneration(message=answer.model_copy(deep=True))])


def tool_call(name: str, args: dict[str, Any], call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])
