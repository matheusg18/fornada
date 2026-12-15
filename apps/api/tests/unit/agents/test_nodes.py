import pytest
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import tool

from fornada_api.agents.attendant.nodes import make_call_model
from fornada_api.agents.attendant.prompt import load_system_prompt
from fornada_api.agents.attendant.state import AttendantState
from tests.unit.agents.fakes import ScriptedChatModel

pytestmark = pytest.mark.anyio

PROMPT = load_system_prompt("Você é a atendente.")


@tool
def search_catalog() -> str:
    """Lista os produtos."""
    return "[]"


async def run_node(model: ScriptedChatModel):
    node = make_call_model(model, [search_catalog], PROMPT)
    config: RunnableConfig = {"configurable": {"thread_id": "t1"}}
    state: AttendantState = {
        "messages": [HumanMessage("oi")],
        "prompt_version": "",
        "today": "2026-03-09",
    }
    return await node(state, config)


async def test_model_sees_the_system_prompt_and_the_date_first() -> None:
    model = ScriptedChatModel(answers=[AIMessage("olá")])
    await run_node(model)
    first, second = model.calls[0]
    assert first == SystemMessage("Você é a atendente.\n\nHoje é segunda-feira, 09/03/2026.")
    assert second.content == "oi"


async def test_answer_carries_the_prompt_version() -> None:
    update = await run_node(ScriptedChatModel(answers=[AIMessage("olá")]))
    assert update["messages"][0].response_metadata["prompt_version"] == PROMPT.version
    assert update["prompt_version"] == PROMPT.version


async def test_update_has_no_system_message() -> None:
    update = await run_node(ScriptedChatModel(answers=[AIMessage("olá")]))
    assert not [m for m in update["messages"] if isinstance(m, SystemMessage)]


def test_factory_binds_the_tools_to_the_model() -> None:
    model = ScriptedChatModel(answers=[AIMessage("olá")])
    make_call_model(model, [search_catalog], PROMPT)
    assert model.bound_tools == [search_catalog]
