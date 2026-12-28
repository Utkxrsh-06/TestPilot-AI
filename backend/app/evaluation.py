from collections import Counter
from html import escape
from io import BytesIO

from pydantic import BaseModel, Field

from app.schemas import RunResult, Status, TestSpec


class Finding(BaseModel):
    name: str
    classification: str
    severity: str
    confidence: str
    expected: str
    actual: str
    steps: list[str] = Field(default_factory=list)
    screenshot: str | None = None
    console_errors: list[str] = Field(default_factory=list)


class Evaluation(BaseModel):
    counts: dict[str, int]
    findings: list[Finding]


def evaluate(state: dict) -> Evaluation:
    counts = Counter()
    findings = []
    for index, raw in enumerate(state.get('results', [])):
        result = RunResult.model_validate(raw)
        attempts = state.get('attempts', [])[index] if index < len(state.get('attempts', [])) else []
        status = 'FLAKY' if result.status == Status.PASSED and any(
            attempt['status'] != 'PASSED' for attempt in attempts) else result.status.value
        counts[status] += 1
        if status == 'PASSED':
            continue
        spec = TestSpec.model_validate(state['suite']['tests'][index])
        steps = []
        expected = []
        for step in spec.steps:
            if step.action == 'navigate':
                steps.append(f'Navigate to {step.url}')
            elif step.action == 'fill':
                steps.append(f'Fill {step.label} (value omitted)')
            else:
                steps.append(f'{step.action} {step.role}: {step.name}')
                if step.action == 'assert_visible':
                    expected.append(f'{step.role} {step.name} is visible')
        classification = {'FAILED': 'Application assertion failure', 'ERROR': 'Browser or execution error',
                          'FLAKY': 'Inconsistent outcome across attempts'}[status]
        findings.append(Finding(name=result.name, classification=classification,
                                severity='Untriaged', confidence='Needs review',
                                expected='; '.join(expected), actual=result.message or status,
                                steps=steps, screenshot=result.screenshot, console_errors=result.console_errors))
    return Evaluation(counts=dict(counts), findings=findings)


def render_html(report: Evaluation) -> str:
    sections = []
    for finding in report.findings:
        steps = ''.join(f'<li>{escape(step)}</li>' for step in finding.steps)
        evidence = f'<p>Screenshot: {escape(finding.screenshot)}</p>' if finding.screenshot else ''
        logs = ''.join(f'<li>{escape(line)}</li>' for line in finding.console_errors)
        sections.append(f'<section><h2>{escape(finding.name)}</h2>'
                        f'<p>{escape(finding.classification)} · {escape(finding.confidence)}</p>'
                        f'<p>Expected: {escape(finding.expected)}</p><p>Actual: {escape(finding.actual)}</p>'
                        f'<ol>{steps}</ol>{evidence}<ul>{logs}</ul></section>')
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>TestPilot report</title>' \
        '<h1>TestPilot report</h1><p>' + escape(str(report.counts)) + '</p>' + ''.join(sections) + '</html>'


def render_pdf(report: Evaluation) -> bytes:
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    output = BytesIO()
    styles = getSampleStyleSheet()
    story = [Paragraph('TestPilot report', styles['Title']), Paragraph(escape(str(report.counts)), styles['Normal'])]
    for finding in report.findings:
        story.append(Paragraph(escape(finding.name), styles['Heading2']))
        for text in [finding.classification, f'Expected: {finding.expected}', f'Actual: {finding.actual}',
                     *finding.steps, *finding.console_errors]:
            story.append(Paragraph(escape(text[:4000]).replace('\n', '<br/>'), styles['Normal']))
        story.append(Spacer(1, 12))
    SimpleDocTemplate(output).build(story)
    return output.getvalue()
