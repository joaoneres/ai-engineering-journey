"""Worker flow as a LangGraph.

The nodes are the same steps ProcessRequest already runs: look at the cache,
classify, embed and search, then answer. The conditional edge skips the model
calls when the cache already has the answer.
"""

from typing import Literal

from langgraph.graph import END, START, StateGraph
from typing_extensions import TypedDict

from domain.document import FoundChunk
from domain.events import Prompt
from domain.request import Classification, OperatorAnswer, Request


class TriageState(TypedDict, total=False):
    request: Request
    classify_prompt: Prompt
    answer_prompt: Prompt
    cache_key: str
    from_cache: bool
    classification: Classification
    chunks: list[FoundChunk]
    answer: OperatorAnswer


def compile_triage_graph(cache, classify, search, answer):  # type: ignore[no-untyped-def]
    def after_cache(state: TriageState) -> Literal["classify", "end"]:
        return "end" if state["from_cache"] else "classify"

    graph = StateGraph(TriageState)
    graph.add_node("cache", cache)
    graph.add_node("classify", classify)
    graph.add_node("search", search)
    graph.add_node("answer", answer)
    graph.add_edge(START, "cache")
    graph.add_conditional_edges("cache", after_cache, {"classify": "classify", "end": END})
    graph.add_edge("classify", "search")
    graph.add_edge("search", "answer")
    graph.add_edge("answer", END)
    return graph.compile()
