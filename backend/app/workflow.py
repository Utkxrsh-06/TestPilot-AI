import os
from typing import TypedDict

from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field, HttpUrl

from app.browser import execute
from app.evaluation import evaluate
from app.explorer import ExploreRequest, PageInventory, explore
from app.generation import GenerateRequest, GeneratedSuite, generate
from app.schemas import RunResult, Status, TestSpec


class WorkflowRequest(BaseModel):
    url: HttpUrl
    instructions: str = Field(min_length=1, max_length=4000)
    error_retries: int = Field(default=0, ge=0, le=2)


class WorkflowState(TypedDict, total=False):
    request: dict
    inventory: dict
    suite: dict
    results: list[dict]
    next_index: int
    stage: str
    attempts: list[list[dict]]
    evaluation: dict


async def explore_node(state: WorkflowState) -> dict:
    inventory = await explore(ExploreRequest(url=state['request']['url']))
    return {'inventory': inventory.model_dump(mode='json'), 'stage': 'explored'}


async def generate_node(state: WorkflowState) -> dict:
    suite = await generate(GenerateRequest(instructions=state['request']['instructions'],
                                            inventory=PageInventory.model_validate(state['inventory'])))
    return {'suite': suite.model_dump(mode='json'), 'stage': 'generated', 'results': [], 'next_index': 0,
            'attempts': []}


async def execute_node(state: WorkflowState) -> dict:
    suite = GeneratedSuite.model_validate(state['suite'])
    spec: TestSpec = suite.tests[state['next_index']]
    result: RunResult = await execute(spec)
    attempts = [result.model_dump(mode='json')]
    for _ in range(state['request'].get('error_retries', 0)):
        if result.status != Status.ERROR:
            break
        result = await execute(spec)
        attempts.append(result.model_dump(mode='json'))
    return {'results': [*state['results'], result.model_dump(mode='json')],
            'attempts': [*state['attempts'], attempts],
            'next_index': state['next_index'] + 1, 'stage': 'executing'}


def route(state: WorkflowState) -> str:
    return 'execute' if state['next_index'] < len(state['suite']['tests']) else 'finish'


async def finish_node(state: WorkflowState) -> dict:
    return {'stage': 'completed', 'evaluation': evaluate(state).model_dump(mode='json')}


def build_graph(checkpointer):
    graph = StateGraph(WorkflowState)
    graph.add_node('explore', explore_node)
    graph.add_node('generate', generate_node)
    graph.add_node('execute', execute_node)
    graph.add_node('finish', finish_node)
    graph.add_edge(START, 'explore')
    graph.add_edge('explore', 'generate')
    graph.add_edge('generate', 'execute')
    graph.add_conditional_edges('execute', route, {'execute': 'execute', 'finish': 'finish'})
    graph.add_edge('finish', END)
    return graph.compile(checkpointer=checkpointer)


async def run_workflow(run_id: str, request: WorkflowRequest | None = None, on_update=None) -> dict:
    config = {'configurable': {'thread_id': run_id}, 'recursion_limit': 50}
    async with AsyncSqliteSaver.from_conn_string(os.getenv('TESTPILOT_CHECKPOINT_DB', 'checkpoints.sqlite')) as saver:
        graph = build_graph(saver)
        if request is None:
            snapshot = await graph.aget_state(config)
            if not snapshot.values:
                raise KeyError(run_id)
            if not snapshot.next:
                return snapshot.values
        initial = {'request': request.model_dump(mode='json')} if request else None
        if on_update is not None:
            final = {}
            async for state in graph.astream(initial, config, stream_mode='values'):
                final = state
                if 'stage' in state:
                    await on_update({'stage': state['stage'], 'completed_cases': state.get('next_index', 0),
                                     'total_cases': len(state.get('suite', {}).get('tests', []))})
            return final
        return await graph.ainvoke(initial, config)


async def read_workflow(run_id: str) -> dict:
    config = {'configurable': {'thread_id': run_id}}
    async with AsyncSqliteSaver.from_conn_string(os.getenv('TESTPILOT_CHECKPOINT_DB', 'checkpoints.sqlite')) as saver:
        snapshot = await build_graph(saver).aget_state(config)
        if not snapshot.values:
            raise KeyError(run_id)
        return snapshot.values
