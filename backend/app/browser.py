import time

from playwright.async_api import Error, async_playwright, expect

from app.schemas import AssertVisible, Click, Fill, Navigate, RunResult, Status, TestSpec


async def execute(spec: TestSpec) -> RunResult:
    started = time.monotonic()
    status = Status.PASSED
    message = None
    try:
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch()
            try:
                page = await browser.new_page()
                page.set_default_timeout(10_000)
                for step in spec.steps:
                    if isinstance(step, Navigate):
                        await page.goto(str(step.url), wait_until='domcontentloaded')
                    elif isinstance(step, Click):
                        await page.get_by_role(step.role, name=step.name).click()
                    elif isinstance(step, Fill):
                        await page.get_by_label(step.label).fill(step.value)
                    elif isinstance(step, AssertVisible):
                        await expect(page.get_by_role(step.role, name=step.name)).to_be_visible()
            finally:
                await browser.close()
    except AssertionError as exc:
        status, message = Status.FAILED, str(exc)
    except Error as exc:
        status, message = Status.ERROR, str(exc)
    return RunResult(name=spec.name, status=status, message=message,
                     duration_ms=int((time.monotonic() - started) * 1000))
