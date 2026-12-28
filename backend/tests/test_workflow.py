import asyncio

from langgraph.checkpoint.memory import InMemorySaver

from app import workflow
from app.explorer import PageInventory
from app.generation import GeneratedSuite
from app.schemas import RunResult, Status


def test_workflow_routes_through_cases(monkeypatch):
    async def explore(_):
        return PageInventory(url='https://example.com', title='Example', elements=[], truncated=False)

    async def generate(_):
        case = {'name': 'Heading', 'steps': [
            {'action': 'navigate', 'url': 'https://example.com'},
            {'action': 'assert_visible', 'role': 'heading', 'name': 'Example'}]}
        return GeneratedSuite.model_validate({'plan': {'scenarios': [
            {'name': 'Heading', 'category': 'positive', 'expected': 'Visible'}]}, 'tests': [case, case]})

    async def execute(spec):
        return RunResult(name=spec.name, status=Status.PASSED, duration_ms=1)

    monkeypatch.setattr(workflow, 'explore', explore)
    monkeypatch.setattr(workflow, 'generate', generate)
    monkeypatch.setattr(workflow, 'execute', execute)
    graph = workflow.build_graph(InMemorySaver())
    state = asyncio.run(graph.ainvoke({'request': {'url': 'https://example.com', 'instructions': 'Check heading'}},
                                     {'configurable': {'thread_id': 'test'}, 'recursion_limit': 50}))
    assert state['stage'] == 'completed'
    assert len(state['results']) == 2
