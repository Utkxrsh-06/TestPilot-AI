import pytest
from pydantic import ValidationError

from app.generation import DraftSuite, validate_suite


def test_validate_generated_suite():
    draft = DraftSuite.model_validate({'cases': [{'name': 'Heading', 'steps': [
        {'action': 'navigate', 'url': 'https://example.com'},
        {'action': 'assert_visible', 'role': 'heading', 'name': 'Example Domain'},
    ]}]})
    assert validate_suite(draft)[0].name == 'Heading'


def test_reject_generated_case_without_assertion():
    draft = DraftSuite.model_validate({'cases': [{'name': 'Incomplete', 'steps': [
        {'action': 'navigate', 'url': 'https://example.com'},
    ]}]})
    with pytest.raises(ValidationError):
        validate_suite(draft)
