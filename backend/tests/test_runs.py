import asyncio
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app import runs
from app.storage import Base


def test_project_and_background_run(monkeypatch, tmp_path):
    async def scenario():
        engine = create_async_engine(f'sqlite+aiosqlite:///{tmp_path / "test.sqlite"}')
        session = async_sessionmaker(engine, expire_on_commit=False)

        async def initialize():
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)

        async def workflow(run_id, request, on_update):
            await on_update({'stage': 'executing', 'completed_cases': 1, 'total_cases': 1})
            return {'stage': 'completed', 'results': []}

        monkeypatch.setattr(runs, 'Session', session)
        monkeypatch.setattr(runs, 'initialize', initialize)
        monkeypatch.setattr(runs, 'run_workflow', workflow)
        project = await runs.create_project(runs.ProjectCreate(name='Demo', website_url='https://example.com'))
        run = await runs.create_run(runs.RunCreate(project_id=UUID(project['id']), instructions='Check heading'))
        await runs.tasks[run['run_id']]
        saved = await runs.get_run(UUID(run['run_id']))
        assert saved['status'] == 'completed'
        await engine.dispose()

    asyncio.run(scenario())
