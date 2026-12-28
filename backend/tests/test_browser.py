import asyncio
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest

from app.browser import execute
from app.explorer import ExploreRequest, explore
from app.schemas import Status, TestSpec


class FixturePage(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b'<html><title>Fixture</title><body><h1>Welcome</h1><label>Email<input type="email"></label><button>Submit</button></body></html>'
        self.send_response(200)
        self.send_header('Content-Type', 'text/html')
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture
def fixture_url():
    server = ThreadingHTTPServer(('127.0.0.1', 0), FixturePage)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}'
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize(('heading', 'status'), [('Welcome', Status.PASSED), ('Missing', Status.FAILED)])
def test_browser_assertion(fixture_url, heading, status):
    spec = TestSpec.model_validate({'name': 'Heading', 'steps': [
        {'action': 'navigate', 'url': fixture_url},
        {'action': 'assert_visible', 'role': 'heading', 'name': heading},
    ]})
    assert asyncio.run(execute(spec)).status == status


def test_explore_inventory(fixture_url):
    inventory = asyncio.run(explore(ExploreRequest(url=fixture_url)))
    assert inventory.title == 'Fixture'
    assert [(item.role, item.name) for item in inventory.elements] == [
        ('textbox', 'Email'), ('button', 'Submit')]


def test_explore_limit(fixture_url):
    inventory = asyncio.run(explore(ExploreRequest(url=fixture_url, max_elements=1)))
    assert len(inventory.elements) == 1
    assert inventory.truncated
