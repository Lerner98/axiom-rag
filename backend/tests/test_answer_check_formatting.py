"""
The answer check must not penalise an answer for formatting it copied from the source.

Live finding (2026-11-30 benchmark): in all four runs, the answer to "What should I do if my
laptop is stolen?" was marked as not supported, although it repeats the policy almost word for
word (section 4). The word-triple overlap compared the raw texts. The source wraps a line
between "within" and "4 hours", and the answer ends with "hours." (with a full stop). So
"within 4 hours" never matched, the score fell below 0.8, and the LLM made the final decision.

Uses the real sample document. The LLM is a mock that fails the test if it is called.
"""
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from rag.nodes import RAGNodes

POLICY = (Path(__file__).resolve().parents[2] / "sample-docs" / "northwind-remote-work-policy.md").read_text(
    encoding="utf-8"
)
SECURITY_SECTION = POLICY[POLICY.index("## 4. Security"):POLICY.index("## 5.")]

# The two answers given in the four benchmark runs (llama3.1:8b on GPU; llama3.2:3b on GPU and CPU)
LIVE_ANSWERS = [
    "You should report the lost or stolen device to security@northwind.example within 4 hours.",
    "If your laptop is stolen, you should report it to security@northwind.example within 4 hours.",
]


def nodes_without_llm():
    nodes = RAGNodes.__new__(RAGNodes)
    nodes.llm = MagicMock()
    nodes.llm.ainvoke = AsyncMock(side_effect=AssertionError("the LLM should not be needed"))
    return nodes


def state(answer, content=SECURITY_SECTION):
    return {
        "answer": answer,
        "query_complexity": "simple",
        "iteration": 0,
        "relevant_documents": [
            {"content": content, "metadata": {"source": "northwind-remote-work-policy.md"}, "relevance_score": 80.0}
        ],
    }


def test_source_wraps_the_line_the_answer_quotes():
    # Guards the premise: if the sample document is re-wrapped, this test needs a new example.
    assert "within\n  4 hours." in SECURITY_SECTION


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", LIVE_ANSWERS)
async def test_copied_answer_passes_without_the_llm(answer):
    result = await nodes_without_llm().check_hallucination(state(answer))

    assert result["is_grounded"] is True
    assert result["processing_steps"] == ["hallucination_fast_pass"]


@pytest.mark.parametrize("answer", LIVE_ANSWERS)
def test_line_breaks_and_end_punctuation_do_not_lower_the_score(answer):
    one_line = " ".join(SECURITY_SECTION.split())
    wrapped = nodes_without_llm()._fast_groundedness_check(answer, [{"content": SECURITY_SECTION}])
    unwrapped = nodes_without_llm()._fast_groundedness_check(answer.rstrip("."), [{"content": one_line}])
    assert wrapped == pytest.approx(unwrapped)


@pytest.mark.asyncio
async def test_invented_deadline_is_still_flagged():
    result = await nodes_without_llm().check_hallucination(
        state("You should report it to security@northwind.example within 24 hours.")
    )
    assert result["is_grounded"] is False
    assert "24" in result["hallucination_details"]
