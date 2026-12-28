from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse, HTMLResponse
from pathlib import Path
from uuid import UUID, uuid4
from playwright.async_api import Error

from app.browser import execute
from app.explorer import ExploreRequest, PageInventory, explore
from app.generation import GenerateRequest, GeneratedSuite, generate
from pydantic import ValidationError
from app.schemas import RunResult, TestSpec
from app.workflow import WorkflowRequest, run_workflow
from app.workflow import read_workflow
from app.evaluation import Evaluation, evaluate, render_html, render_pdf
from app.runs import router as runs_router

app = FastAPI(title='TestPilot AI', version='0.1.0')
app.include_router(runs_router)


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


async def get_evaluation(run_id: UUID) -> Evaluation:
    try:
        state = await read_workflow(str(run_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail='Workflow not found') from exc
    if state.get('stage') != 'completed':
        raise HTTPException(status_code=409, detail='Workflow is not complete')
    return evaluate(state)


@app.get('/api/v1/workflows/{run_id}/evaluation', response_model=Evaluation)
async def workflow_evaluation(run_id: UUID) -> Evaluation:
    return await get_evaluation(run_id)


@app.get('/api/v1/workflows/{run_id}/report.html')
async def html_report(run_id: UUID) -> HTMLResponse:
    return HTMLResponse(render_html(await get_evaluation(run_id)),
                        headers={'Content-Disposition': 'attachment; filename="testpilot-report.html"'})


@app.get('/api/v1/workflows/{run_id}/report.pdf')
async def pdf_report(run_id: UUID) -> Response:
    return Response(render_pdf(await get_evaluation(run_id)), media_type='application/pdf',
                    headers={'Content-Disposition': 'attachment; filename="testpilot-report.pdf"'})


@app.get('/api/v1/evidence/{image_id}')
async def evidence(image_id: UUID) -> FileResponse:
    path = Path('evidence') / f'{image_id}.png'
    if not path.is_file():
        raise HTTPException(status_code=404, detail='Evidence not found')
    return FileResponse(path, media_type='image/png')
