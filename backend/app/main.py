from fastapi import FastAPI, HTTPException
from playwright.async_api import Error

from app.browser import execute
from app.explorer import ExploreRequest, PageInventory, explore
from app.generation import GenerateRequest, GeneratedSuite, generate
from pydantic import ValidationError
from app.schemas import RunResult, TestSpec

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
