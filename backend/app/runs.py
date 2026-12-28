import asyncio
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.storage import Project, RunEvent, Session, TestRun, event, initialize, now
from app.workflow import WorkflowRequest, run_workflow
from app.evaluation import Evaluation, evaluate, render_html, render_pdf

router = APIRouter(prefix='/api/v1')
tasks: dict[str, asyncio.Task] = {}


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    website_url: HttpUrl


class RunCreate(BaseModel):
    project_id: UUID
    instructions: str = Field(min_length=1, max_length=4000)
    error_retries: int = Field(default=0, ge=0, le=2)


def project_data(project: Project) -> dict:
    return {'id': project.id, 'name': project.name, 'website_url': project.website_url,
            'created_at': project.created_at.isoformat()}


def run_data(run: TestRun) -> dict:
    return {'id': run.id, 'project_id': run.project_id, 'instructions': run.instructions,
            'status': run.status, 'state': run.state, 'created_at': run.created_at.isoformat(),
            'completed_at': run.completed_at.isoformat() if run.completed_at else None}


async def ready():
    try:
        await initialize()
    except SQLAlchemyError as exc:
        raise HTTPException(status_code=503, detail='Database unavailable') from exc


async def worker(run_id: str, request: WorkflowRequest):
    async def update(payload):
        async with Session.begin() as session:
            session.add(event(run_id, 'progress', payload))

    async def finish(status, state=None):
        async with Session.begin() as session:
            run = await session.get(TestRun, run_id)
            if run is None:
                return
            run.status, run.state, run.completed_at = status, state, now()
            session.add(event(run_id, status))

    try:
        async with Session.begin() as session:
            run = await session.get(TestRun, run_id)
            run.status = 'running'
            session.add(event(run_id, 'running'))
        state = await run_workflow(run_id, request, on_update=update)
        await finish('completed', state)
    except asyncio.CancelledError:
        await finish('cancelled')
        raise
    except Exception:
        await finish('failed')
    finally:
        tasks.pop(run_id, None)


@router.post('/projects', status_code=201)
async def create_project(body: ProjectCreate):
    await ready()
    async with Session.begin() as session:
        project = Project(name=body.name, website_url=str(body.website_url))
        session.add(project)
        await session.flush()
        return project_data(project)


@router.get('/projects')
async def list_projects():
    await ready()
    async with Session() as session:
        return [project_data(p) for p in (await session.scalars(select(Project).order_by(Project.created_at.desc())))]


@router.post('/test-runs', status_code=202)
async def create_run(body: RunCreate):
    await ready()
    run_id = str(uuid4())
    async with Session.begin() as session:
        project = await session.get(Project, str(body.project_id))
        if project is None:
            raise HTTPException(status_code=404, detail='Project not found')
        request = WorkflowRequest(url=project.website_url, instructions=body.instructions,
                                  error_retries=body.error_retries)
        session.add(TestRun(id=run_id, project_id=project.id, instructions=body.instructions))
        await session.flush()
        session.add(event(run_id, 'queued'))
    task = asyncio.create_task(worker(run_id, request))
    tasks[run_id] = task
    return {'run_id': run_id, 'status': 'queued'}


@router.get('/test-runs')
async def list_runs():
    await ready()
    async with Session() as session:
        return [run_data(r) for r in (await session.scalars(select(TestRun).order_by(TestRun.created_at.desc()).limit(100)))]


@router.get('/test-runs/{run_id}')
async def get_run(run_id: UUID):
    await ready()
    async with Session() as session:
        run = await session.get(TestRun, str(run_id))
        if run is None:
            raise HTTPException(status_code=404, detail='Run not found')
        return run_data(run)


@router.post('/test-runs/{run_id}/cancel', status_code=202)
async def cancel_run(run_id: UUID):
    task = tasks.get(str(run_id))
    if task is None:
        raise HTTPException(status_code=409, detail='Run is not active in this process')
    task.cancel()
    return {'run_id': str(run_id), 'status': 'cancelling'}


@router.get('/test-runs/{run_id}/results')
async def run_results(run_id: UUID):
    run = await get_run(run_id)
    if run['status'] != 'completed':
        raise HTTPException(status_code=409, detail='Run is not complete')
    return {'results': run['state'].get('results', []), 'evaluation': run['state'].get('evaluation', {})}


async def completed_evaluation(run_id: UUID) -> Evaluation:
    run = await get_run(run_id)
    if run['status'] != 'completed':
        raise HTTPException(status_code=409, detail='Run is not complete')
    return evaluate(run['state'])


@router.get('/test-runs/{run_id}/report')
async def run_report(run_id: UUID, format: str = 'html'):
    report = await completed_evaluation(run_id)
    if format == 'html':
        return HTMLResponse(render_html(report), headers={'Content-Disposition': 'attachment; filename="report.html"'})
    if format == 'pdf':
        return Response(render_pdf(report), media_type='application/pdf',
                        headers={'Content-Disposition': 'attachment; filename="report.pdf"'})
    raise HTTPException(status_code=422, detail='Format must be html or pdf')


@router.websocket('/test-runs/{run_id}/events')
async def stream_events(websocket: WebSocket, run_id: UUID):
    await websocket.accept()
    try:
        await initialize()
        async with Session() as session:
            if await session.get(TestRun, str(run_id)) is None:
                await websocket.close(code=1008)
                return
        cursor = 0
        while True:
            async with Session() as session:
                events = (await session.scalars(select(RunEvent).where(
                    RunEvent.run_id == str(run_id), RunEvent.id > cursor).order_by(RunEvent.id))).all()
            for item in events:
                await websocket.send_json({'id': item.id, 'kind': item.kind, 'payload': item.payload,
                                           'created_at': item.created_at.isoformat()})
                cursor = item.id
                if item.kind in {'completed', 'failed', 'cancelled'}:
                    await websocket.close()
                    return
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=0.5)
            except asyncio.TimeoutError:
                pass
    except WebSocketDisconnect:
        return
    except SQLAlchemyError:
        await websocket.close(code=1011)
