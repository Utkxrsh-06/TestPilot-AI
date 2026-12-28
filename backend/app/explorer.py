from pydantic import BaseModel, Field, HttpUrl
from playwright.async_api import async_playwright


class ExploreRequest(BaseModel):
    url: HttpUrl
    max_elements: int = Field(default=100, ge=1, le=300)


class UIElement(BaseModel):
    tag: str
    role: str
    name: str
    placeholder: str
    input_type: str


class PageInventory(BaseModel):
    url: str
    title: str
    elements: list[UIElement]
    truncated: bool


# A lightweight DOM-based inventory. Names are approximate and can be refined
# by Playwright's accessible locators during execution.
EXTRACT_ELEMENTS = '''limit => {
  const nodes = [...document.querySelectorAll('a[href], button, input, select, textarea, [role="button"], [role="link"]')]
    .filter(el => el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden' && el.type !== 'hidden');
  const elements = nodes.slice(0, limit).map(el => {
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute('type') || '').toLowerCase();
    const roles = {a: 'link', button: 'button', select: 'combobox', textarea: 'textbox', input: 'textbox'};
    const labelled = (el.getAttribute('aria-labelledby') || '').split(/\\s+/)
      .map(id => document.getElementById(id)?.textContent || '').join(' ').trim();
    const labels = [...(el.labels || [])].map(label => label.textContent).join(' ').trim();
    const name = labelled || el.getAttribute('aria-label') || labels ||
      (tag === 'button' || tag === 'a' || el.getAttribute('role') ? el.textContent : '') || '';
    return {tag, role: el.getAttribute('role') || (type === 'checkbox' ? 'checkbox' : type === 'radio' ? 'radio' : type === 'submit' ? 'button' : roles[tag] || ''),
      name: name.trim().slice(0, 300), placeholder: el.getAttribute('placeholder') || '', input_type: type};
  });
  return {elements, truncated: nodes.length > limit};
}'''


async def explore(request: ExploreRequest) -> PageInventory:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page()
            await page.goto(str(request.url), wait_until='domcontentloaded', timeout=20000)
            data = await page.evaluate(EXTRACT_ELEMENTS, request.max_elements)
            return PageInventory(url=page.url, title=await page.title(), **data)
        finally:
            await browser.close()
