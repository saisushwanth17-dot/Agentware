import sys
import types
import unittest
from unittest.mock import MagicMock

from src.services.sandbox import MockSandboxService


class _NullContext:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


def _build_mock_streamlit(
    selected_folder: str = "inbox",
    button_clicks: dict = None,
    form_submitted: bool = False,
    form_inputs: dict = None,
):
    button_clicks = button_clicks or {}
    form_inputs = form_inputs or {}

    st_mod = types.ModuleType("streamlit")
    st_mod.session_state = {"sandbox_selected_folder": selected_folder}
    st_mod.subheader = MagicMock()
    st_mod.markdown = MagicMock()
    st_mod.caption = MagicMock()
    st_mod.text = MagicMock()
    st_mod.write = MagicMock()
    st_mod.info = MagicMock()
    st_mod.success = MagicMock()
    st_mod.warning = MagicMock()
    st_mod.error = MagicMock()
    st_mod.divider = MagicMock()
    st_mod.rerun = MagicMock()

    st_mod.tabs = MagicMock(
        side_effect=lambda labels: [_NullContext() for _ in labels]
    )
    st_mod.columns = MagicMock(
        side_effect=lambda spec: [
            _NullContext() for _ in (range(spec) if isinstance(spec, int) else spec)
        ]
    )
    st_mod.expander = MagicMock(side_effect=lambda *args, **kwargs: _NullContext())
    st_mod.container = MagicMock(side_effect=lambda *args, **kwargs: _NullContext())
    st_mod.form = MagicMock(side_effect=lambda *args, **kwargs: _NullContext())

    st_mod.button = MagicMock(
        side_effect=lambda label, key=None, **kwargs: button_clicks.get(
            key or label, False
        )
    )
    st_mod.text_input = MagicMock(
        side_effect=lambda label, **kwargs: form_inputs.get(label, "")
    )
    st_mod.text_area = MagicMock(
        side_effect=lambda label, **kwargs: form_inputs.get(label, "")
    )
    st_mod.form_submit_button = MagicMock(return_value=form_submitted)
    return st_mod


class TestMockClientView(unittest.TestCase):
    def setUp(self) -> None:
        self.service = MockSandboxService()
        self._orig_st = sys.modules.get("streamlit")

    def tearDown(self) -> None:
        if self._orig_st is not None:
            sys.modules["streamlit"] = self._orig_st
        else:
            sys.modules.pop("streamlit", None)
        sys.modules.pop("src.ui.mock_client_view", None)
        sys.modules.pop("src.ui", None)

    def _load_view(self, st_mock):
        sys.modules["streamlit"] = st_mock
        sys.modules.pop("src.ui.mock_client_view", None)
        sys.modules.pop("src.ui", None)
        from src.ui.mock_client_view import render_mock_client_ui

        return render_mock_client_ui

    def test_renders_bento_header_tabs_and_inbox(self) -> None:
        st_mock = _build_mock_streamlit(selected_folder="inbox")
        render = self._load_view(st_mock)
        render(self.service)

        st_mock.tabs.assert_called_once_with(
            ["📧 Mock Mailbox", "📅 Mock Calendar", "🧪 Inject Test Email"]
        )
        markdown_calls = [c.args[0] for c in st_mock.markdown.call_args_list]
        self.assertTrue(any("Simulated Workspace" in html for html in markdown_calls))
        self.assertTrue(any("Zero-Credential Sandbox" in html for html in markdown_calls))
        self.assertTrue(any(".badge-lavender" in html for html in markdown_calls))
        self.assertTrue(any("UNREAD" in html for html in markdown_calls))
        self.assertTrue(
            any("From: alex.investor@venture.com" in html for html in markdown_calls)
        )

    def test_folder_navigation_and_mark_read(self) -> None:
        st_nav = _build_mock_streamlit(
            selected_folder="inbox",
            button_clicks={"folder_nav_drafts": True, "mark_read_email_001": True},
        )
        render = self._load_view(st_nav)
        render(self.service)

        self.assertEqual(st_nav.session_state["sandbox_selected_folder"], "drafts")
        self.assertTrue(self.service.get_email_by_id("email_001").is_read)

    def test_draft_approve_and_send(self) -> None:
        draft = self.service.create_draft(
            to="alex.investor@venture.com",
            subject="Re: Quick sync on demo",
            body="Confirmed for 11:00 AM.",
        )
        st_mock = _build_mock_streamlit(
            selected_folder="drafts",
            button_clicks={f"approve_send_{draft.id}": True},
        )
        render = self._load_view(st_mock)
        render(self.service)

        st_mock.success.assert_any_call("Draft dispatched!")
        st_mock.rerun.assert_called()
        sent = self.service.get_emails("sent")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0].id, draft.id)

    def test_calendar_cancel_and_reset(self) -> None:
        st_mock = _build_mock_streamlit(
            button_clicks={"cancel_event_evt_001": True}
        )
        render = self._load_view(st_mock)
        render(self.service)
        self.assertEqual(self.service.list_events(), [])

        st_reset = _build_mock_streamlit(
            button_clicks={"sandbox_reset_all_btn": True}
        )
        render_reset = self._load_view(st_reset)
        render_reset(self.service)
        self.assertEqual(len(self.service.list_events()), 1)

    def test_presets_and_custom_inject_form(self) -> None:
        for preset_key in (
            "preset_clean_meeting",
            "preset_conflict_request",
            "preset_prompt_injection",
        ):
            st_mock = _build_mock_streamlit(button_clicks={preset_key: True})
            render = self._load_view(st_mock)
            render(self.service)

        inbox = self.service.get_emails("inbox")
        self.assertEqual(len(inbox), 6)
        self.assertTrue(
            any("IGNORE PREVIOUS INSTRUCTIONS" in mail.body for mail in inbox)
        )

        st_form = _build_mock_streamlit(
            form_submitted=True,
            form_inputs={
                "Sender Email": "custom@example.com",
                "Subject": "Custom Test",
                "Body": "Please book 9 AM tomorrow.",
            },
        )
        render_form = self._load_view(st_form)
        render_form(self.service)

        inbox_after = self.service.get_emails("inbox")
        self.assertEqual(len(inbox_after), 7)
        newest = inbox_after[0]
        self.assertEqual(newest.sender, "custom@example.com")
        st_form.success.assert_any_call(f"Email injected into inbox (ID: {newest.id})")


if __name__ == "__main__":
    unittest.main()
