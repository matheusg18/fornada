"""The attendant's chat model, chosen by `LLM__PROVIDER`."""

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI

from fornada_api.core.config import LlmSettings

# DeepSeek turns thinking mode on by default. Off, because `ChatDeepSeek` does
# not send `reasoning_content` back, which thinking mode with tool calls needs
# on later rounds (switch-attendant-to-deepseek design, decision 3).
DEEPSEEK_NON_THINKING = {"thinking": {"type": "disabled"}}


def build_chat_model(llm: LlmSettings) -> BaseChatModel:
    """The active provider's model with its configured name and key."""
    if llm.provider == "deepseek":
        return ChatDeepSeek(
            model=llm.deepseek.model,
            api_key=llm.deepseek.api_key,
            extra_body=DEEPSEEK_NON_THINKING,
        )
    if llm.provider == "anthropic":
        return ChatAnthropic(
            model_name=llm.anthropic.model,
            # LlmSettings already rejects a missing key for the active provider.
            api_key=llm.anthropic.api_key,  # pyright: ignore[reportArgumentType]
            timeout=None,
            stop=None,
        )
    return ChatOpenAI(model=llm.openai.model, api_key=llm.openai.api_key)
