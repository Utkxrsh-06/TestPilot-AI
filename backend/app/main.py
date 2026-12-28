from fastapi import FastAPI, HTTPException
from uuid import UUID, uuid4
from playwright.async_api import Error

from app.browser import execute
from app.explorer import ExploreRequest, PageInventory, explore
from app.generation import GenerateRequest, GeneratedSuite, generate
from pydantic import ValidationError
from app.schemas import RunResult, TestSpec
from app.workflow import WorkflowRequest, run_workflow

app = FastAPI(title='TestPilot AI', version='0.1.0')


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.post('/api/v1/execute', response_model=RunResult)
async def run_test(spec: TestSpec) -> RunResult:
    return await execute(spec)


@app.post('/api/v1/explore', response_model=PageInventory)
async def explore_page(request: ExploreRequest) -> PageInventory:
    try:
        return await explore(request)
    except Error as exc:
        raise HTTPException(status_code=502, detail='Browser exploration failed') from exc


@app.post('/api/v1/generate', response_model=GeneratedSuite)
async def generate_tests(request: GenerateRequest) -> GeneratedSuite:
    try:
        return await generate(request)
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail='Gemini is not configured') from exc
    except ValidationError as exc:
        raise HTTPException(status_code=502, detail='Generated test specification was invalid') from exc


@app.post('/api/v1/workflows')
async def start_workflow(request: WorkflowRequest) -> dict:
    run_id = str(uuid4())
    try:
        return {'run_id': run_id, 'state': await run_workflow(run_id, request)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail={'message': 'Workflow stopped', 'run_id': run_id}) from exc


@app.post('/api/v1/workflows/{run_id}/resume')
async def resume_workflow(run_id: UUID) -> dict:
    try:
        return {'run_id': str(run_id), 'state': await run_workflow(str(run_id))}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Workflow not found') from exc
