"""Local browser smoke test with a deterministic Gemini substitute.

Requires a migrated PostgreSQL database, installed frontend dependencies and Chromium.
Run from backend with: python tests/smoke_e2e.py
"""
import os
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'backend'))

import uvicorn
from playwright.sync_api import sync_playwright, expect
from app.generation import GeneratedSuite
from app import workflow
from app.main import app


class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(b'<html><title>QA fixture</title><body><h1>Welcome</h1></body></html>')


async def fake_generate(request):
    url = request.inventory.url
    def case(name, heading):
        return {'name': name, 'steps': [{'action': 'navigate', 'url': url},
                                       {'action': 'assert_visible', 'role': 'heading', 'name': heading}]}
    return GeneratedSuite.model_validate({'plan': {'scenarios': [
        {'name': 'Heading', 'category': 'positive', 'expected': 'Welcome is visible'}]},
        'tests': [case('Heading', 'Welcome'), case('Missing heading', 'Absent')]})


def wait_for(predicate, seconds=40):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if predicate():
                return
        except Exception:
            pass
        time.sleep(.25)
    raise RuntimeError('Service did not become ready')


def main():
    import urllib.request
    def reachable(url):
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200

    workflow.generate = fake_generate
    fixture = ThreadingHTTPServer(('127.0.0.1', 0), Fixture)
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=8000, log_level='warning'))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    node = shutil.which('node')
    if not node:
        raise RuntimeError('Node must be on PATH')
    vite = subprocess.Popen([node, str(ROOT / 'frontend/node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', '5173', '--strictPort'],
                            cwd=ROOT / 'frontend', creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    try:
        wait_for(lambda: reachable('http://127.0.0.1:8000/health'))
        wait_for(lambda: reachable('http://127.0.0.1:5173'))
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.goto('http://127.0.0.1:5173')
            expect(page.get_by_role('heading', name='QA dashboard')).to_be_visible()
            page.get_by_role('link', name='New test run').first.click()
            page.get_by_label('Project name').fill('Smoke test ' + str(int(time.time())))
            page.get_by_label('Website URL').fill(f'http://127.0.0.1:{fixture.server_port}')
            page.get_by_label('Test instructions').fill('Check the heading')
            page.get_by_role('button', name='Start testing').click()
            expect(page.get_by_text('completed', exact=True).first).to_be_visible(timeout=90000)
            expect(page.get_by_text('Missing heading', exact=True)).to_be_visible()
            expect(page.get_by_text('FAILED', exact=True)).to_be_visible()
            page.locator('details summary').filter(has_text='Missing heading').click()
            expect(page.get_by_alt_text('Failure screenshot')).to_be_visible()
            expect(page.get_by_alt_text('Failure screenshot')).to_have_js_property('complete', True)
            assert page.get_by_alt_text('Failure screenshot').evaluate('(img) => img.naturalWidth') > 0
            with page.expect_download() as download:
                page.get_by_role('link', name='PDF').click()
            assert download.value.suggested_filename.endswith('.pdf')
            browser.close()
        print('PASS: dashboard, project creation, workflow, live run, findings, screenshot and PDF download')
    finally:
        vite.terminate()
        vite.wait(timeout=15)
        server.should_exit = True
        thread.join(timeout=15)
        fixture.shutdown()
        fixture.server_close()


if __name__ == '__main__':
    main()
