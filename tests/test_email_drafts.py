from jonathan.tools.email_drafts import draft_sick_leave


def test_sick_leave_draft_has_subject_and_requested_duration():
    draft = draft_sick_leave(2)
    assert "2 days" in draft.subject
    assert "next 2 days" in draft.body


def test_sick_leave_duration_is_validated():
    import pytest

    with pytest.raises(ValueError):
        draft_sick_leave(0)
