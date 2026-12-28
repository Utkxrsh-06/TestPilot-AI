from app.evaluation import evaluate, render_html


def test_failed_assertion_is_untriaged_and_html_escaped():
    state = {'results': [{'name': '<Heading>', 'status': 'FAILED', 'duration_ms': 5, 'message': 'Missing'}],
             'suite': {'tests': [{'name': '<Heading>', 'steps': [
                 {'action': 'navigate', 'url': 'https://example.com'},
                 {'action': 'assert_visible', 'role': 'heading', 'name': 'Welcome'}]}]}}
    report = evaluate(state)
    assert report.counts == {'FAILED': 1}
    assert report.findings[0].severity == 'Untriaged'
    assert '&lt;Heading&gt;' in render_html(report)


def test_retry_success_is_flagged():
    state = {'results': [{'name': 'Heading', 'status': 'PASSED', 'duration_ms': 1}],
             'attempts': [[{'status': 'ERROR'}, {'status': 'PASSED'}]],
             'suite': {'tests': [{'name': 'Heading', 'steps': [
                 {'action': 'navigate', 'url': 'https://example.com'},
                 {'action': 'assert_visible', 'role': 'heading', 'name': 'Welcome'}]}]}}
    assert evaluate(state).counts == {'FLAKY': 1}
