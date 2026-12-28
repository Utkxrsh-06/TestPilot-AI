from fastapi import FastAPI

from app.browser import execute
from app.schemas import RunResult, TestSpec

app = FastAPI(title='TestPilot AI', version='0.1.0')


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.post('/api/v1/execute', response_model=RunResult)
async def run_test(spec: TestSpec) -> RunResult:
    return await execute(spec)
