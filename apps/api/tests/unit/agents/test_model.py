from langchain_anthropic import ChatAnthropic
from langchain_deepseek import ChatDeepSeek
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from fornada_api.agents.attendant.model import build_chat_model
from fornada_api.core.config import (
    AnthropicSettings,
    DeepSeekSettings,
    LlmSettings,
    OpenAISettings,
)


def test_default_provider_is_deepseek_flash() -> None:
    llm = LlmSettings(deepseek=DeepSeekSettings(api_key=SecretStr("sk-ds-test")))
    model = build_chat_model(llm)
    assert isinstance(model, ChatDeepSeek)
    assert model.model_name == "deepseek-flash"
    assert model._get_ls_params().get("ls_provider") == "deepseek"


def test_deepseek_asks_for_non_thinking_mode() -> None:
    llm = LlmSettings(deepseek=DeepSeekSettings(api_key=SecretStr("sk-ds-test")))
    model = build_chat_model(llm)
    assert isinstance(model, ChatDeepSeek)
    # `extra_body` goes into every request's JSON body.
    assert model._default_params["extra_body"] == {"thinking": {"type": "disabled"}}


def test_anthropic_provider_is_haiku() -> None:
    llm = LlmSettings(
        provider="anthropic", anthropic=AnthropicSettings(api_key=SecretStr("sk-ant-test"))
    )
    model = build_chat_model(llm)
    assert isinstance(model, ChatAnthropic)
    assert model.model == "claude-haiku-4-5"


def test_openai_provider() -> None:
    llm = LlmSettings(provider="openai", openai=OpenAISettings(api_key=SecretStr("sk-test")))
    model = build_chat_model(llm)
    assert isinstance(model, ChatOpenAI)
    assert model.model_name == "gpt-5-mini"
