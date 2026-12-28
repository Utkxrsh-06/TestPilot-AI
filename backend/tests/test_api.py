from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    assert client.get('/health').json() == {'status': 'ok'}


def test_reject_unknown_action():
    response = client.post('/api/v1/execute', json={
        'name': 'Invalid action', 'steps': [{'action': 'unknown'}]})
    assert response.status_code == 422


def test_reject_empty_steps():
    assert client.post('/api/v1/execute', json={'name': 'Empty', 'steps': []}).status_code == 422


def test_reject_missing_assertion():
    response = client.post('/api/v1/execute', json={
        'name': 'No assertion',
        'steps': [{'action': 'navigate', 'url': 'https://example.com'}]})
    assert response.status_code == 422
