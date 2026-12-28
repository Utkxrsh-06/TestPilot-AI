import time
from pathlib import Path
from uuid import uuid4

from playwright.async_api import Error, async_playwright, expect

from app.schemas import AssertVisible, Click, Fill, Navigate, RunResult, Status, TestSpec


async def execute(spec: TestSpec) -> RunResult:
    started = time.monotonic()
    status = Status.PASSED
    message = None
    screenshot = None
    console_errors = []
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page()
                def record_console(entry):
                    if entry.type == 'error' and len(console_errors) < 30:
                        console_errors.append(entry.text[:1000])
                page.on('console', record_console)
                page.set_default_timeout(10_000)
                try:
                    for step in spec.steps:
                        if isinstance(step, Navigate):
                            await page.goto(str(step.url), wait_until='domcontentloaded')
                        elif isinstance(step, Click):
                            await page.get_by_role(step.role, name=step.name).click()
                        elif isinstance(step, Fill):
                            await page.get_by_label(step.label).fill(step.value)
                        elif isinstance(step, AssertVisible):
                            await expect(page.get_by_role(step.role, name=step.name)).to_be_visible()
                except (AssertionError, Error):
                    try:
                        directory = Path('evidence')
                        directory.mkdir(exist_ok=True)
                        filename = f'{uuid4()}.png'
                        await page.screenshot(path=str(directory / filename), timeout=5000)
                        screenshot = filename
                    except (Error, OSError):
                        pass
                    raise
            finally:
                await browser.close()
    except AssertionError as exc:
        status, message = Status.FAILED, str(exc)
    except Error as exc:
        status, message = Status.ERROR, str(exc)
    return RunResult(name=spec.name, status=status, message=message, screenshot=screenshot, console_errors=console_errors,
                     duration_ms=int((time.monotonic() - started) * 1000))
