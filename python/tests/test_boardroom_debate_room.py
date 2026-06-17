import sys
from types import SimpleNamespace

import pytest

from histock.agents.boardroom.debate_room import DebateRoom


class FakeAgent:
    def __init__(self, agent_id: str, name: str):
        self.id = agent_id
        self.name = name
        self.conversation_history = []

    def add_to_history(self, role: str, content: str) -> None:
        self.conversation_history.append({"role": role, "content": content})


class FakeFactory:
    def create_agents(self, master_ids, stock_data_text):
        return [FakeAgent(master_id, f"Agent {master_id}") for master_id in master_ids]


@pytest.mark.asyncio
async def test_streaming_debate_opening_includes_factor_analysis(monkeypatch):
    def evaluate_multiple_factors(stock_code, factors):
        return {
            "pass_rate": "50%",
            "triggered_count": 1,
            "total_factors": 2,
            "factors": [
                {
                    "factor": "低PE",
                    "is_triggered": True,
                    "value": 9.8,
                    "description": "估值较低",
                }
            ],
        }

    monkeypatch.setitem(
        sys.modules,
        "histock.agents.quantitative_agent.tools",
        SimpleNamespace(evaluate_multiple_factors=evaluate_multiple_factors),
    )

    room = DebateRoom(factory=FakeFactory(), use_super_agent=False)

    async def fetch_stock_data(stock_code):
        room.stock_info = {"name": "测试股票", "code": stock_code}
        return "股票基础数据"

    monkeypatch.setattr(room, "_fetch_stock_data", fetch_stock_data)

    stream = room.start_debate_streaming(
        stock_code="600519",
        master_ids=["a", "b"],
        factors=["低PE"],
    )

    try:
        opening_chunk = await anext(stream)
    finally:
        await stream.aclose()

    assert opening_chunk.agent_id == "host"
    assert "量化因子分析报告" in opening_chunk.content
    assert "低PE" in opening_chunk.content
