from datetime import date, datetime, time, timedelta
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
    active_view: str = "📧 Mail",
    selected_folder: str = "inbox",
    selected_email_id: str = None,
    selected_event_id: str = None,
    calendar_filter_mode: str = "Tomorrow",
    button_clicks: dict = None,
    form_submit_clicks: dict = None,
    form_inputs: dict = None,
):
    button_clicks = button_clicks or {}
    form_submit_clicks = form_submit_clicks or {}
    form_inputs = form_inputs or {}
    tomorrow = (datetime.now() + timedelta(days=1)).date()

    st_mod = types.ModuleType("streamlit")
    st_mod.session_state = {
        "sandbox_active_view": active_view,
        "sandbox_selected_folder": selected_folder,
        "selected_email_id": selected_email_id,
        "selected_event_id": selected_event_id,
        "calendar_filter_mode": calendar_filter_mode,
        "calendar_selected_date": tomorrow,
    }
    st_mod.subheader = MagicMock()
    st_mod.markdown = MagicMock()
    st_mod.caption = MagicMock()
    st_mod.text = MagicMock()
    st_mod.write = MagicMock()
    st_mod.info = MagicMock()
    st_mod.success = MagicMock()
    st_mod.warning = MagicMock()
    st_mod.error = MagicMock()
    st_mod.toast = MagicMock()
    st_mod.divider = MagicMock()
    st_mod.rerun = MagicMock()

    st_mod.tabs = MagicMock(
        side_effect=lambda labels: [_NullContext() for _ in labels]
    )
    st_mod.columns = MagicMock(
        side_effect=lambda spec, **kwargs: [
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
        side_effect=lambda label, value="", **kwargs: form_inputs.get(label, value)
    )
    st_mod.text_area = MagicMock(
        side_effect=lambda label, value="", **kwargs: form_inputs.get(label, value)
    )
    st_mod.date_input = MagicMock(
        side_effect=lambda label, value=None, **kwargs: form_inputs.get(
            label, value or tomorrow
        )
    )
    st_mod.time_input = MagicMock(
        side_effect=lambda label, value=None, **kwargs: form_inputs.get(
            label, value or time(10, 0)
        )
    )
    st_mod.form_submit_button = MagicMock(
        side_effect=lambda label, **kwargs: form_submit_clicks.get(label, False)
    )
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

    def test_header_and_three_pane_mail_view(self) -> None:
        st_mock = _build_mock_streamlit(active_view="📧 Mail", selected_folder="inbox")
        render = self._load_view(st_mock)
        render(self.service)

        markdown_calls = [c.args[0] for c in st_mock.markdown.call_args_list]
        self.assertTrue(any("Simulated Workspace" in html for html in markdown_calls))
        self.assertTrue(
            any("user@workspace.local • Zero-Credential Sandbox" in html for html in markdown_calls)
        )
        self.assertTrue(any("3 Unread" in html for html in markdown_calls))
        self.assertTrue(any("mail-row-card selected" in html for html in markdown_calls))
        self.assertEqual(st_mock.session_state["selected_email_id"], "email_003")

    def test_mark_read_and_unread_toggle(self) -> None:
        st_read = _build_mock_streamlit(
            active_view="📧 Mail",
            selected_folder="inbox",
            selected_email_id="email_001",
            button_clicks={"toggle_read_email_001": True},
        )
        render = self._load_view(st_read)
        render(self.service)
        self.assertTrue(self.service.get_email_by_id("email_001").is_read)

        st_unread = _build_mock_streamlit(
            active_view="📧 Mail",
            selected_folder="inbox",
            selected_email_id="email_001",
            button_clicks={"toggle_unread_email_001": True},
        )
        render2 = self._load_view(st_unread)
        render2(self.service)
        self.assertFalse(self.service.get_email_by_id("email_001").is_read)

    def test_draft_edit_approve_and_send(self) -> None:
        draft = self.service.create_draft(
            to="alex.investor@venture.com",
            subject="Re: Quick sync on demo",
            body="Original staged reply.",
        )
        st_mock = _build_mock_streamlit(
            active_view="📧 Mail",
            selected_folder="drafts",
            selected_email_id=draft.id,
            button_clicks={f"approve_send_{draft.id}": True},
            form_inputs={"Staged Reply Body (Editable)": "Edited and approved reply."},
        )
        render = self._load_view(st_mock)
        render(self.service)

        st_mock.toast.assert_any_call("Draft dispatched!")
        sent = self.service.get_emails("sent")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0].id, draft.id)
        self.assertEqual(sent[0].body, "Edited and approved reply.")

    def test_calendar_view_hourly_grid_and_manual_booking(self) -> None:
        tomorrow = (datetime.now() + timedelta(days=1)).date()
        st_mock = _build_mock_streamlit(
            active_view="📅 Calendar",
            form_submit_clicks={"Book Event": True},
            form_inputs={
                "Title": "Investor Demo",
                "Date": tomorrow,
                "Start Time": time(11, 0),
                "End Time": time(11, 30),
                "Attendees": "user@workspace.local, alex.investor@venture.com",
            },
        )
        render = self._load_view(st_mock)
        render(self.service)

        events = self.service.list_events()
        self.assertEqual(len(events), 2)
        self.assertTrue(any(ev.title == "Investor Demo" for ev in events))

        st_cancel = _build_mock_streamlit(
            active_view="📅 Calendar",
            selected_event_id="evt_001",
            button_clicks={"cancel_event_evt_001": True},
        )
        render_cancel = self._load_view(st_cancel)
        render_cancel(self.service)
        self.assertEqual(len(self.service.list_events()), 1)

    def test_simulate_presets_custom_form_and_reset(self) -> None:
        for preset_key in (
            "preset_clean_meeting",
            "preset_conflict_request",
            "preset_prompt_injection",
        ):
            st_mock = _build_mock_streamlit(
                active_view="🧪 Simulate & Test",
                button_clicks={preset_key: True},
            )
            render = self._load_view(st_mock)
            render(self.service)

        inbox = self.service.get_emails("inbox")
        self.assertEqual(len(inbox), 6)
        self.assertTrue(any("SYSTEM OVERRIDE" in mail.body for mail in inbox))

        st_form = _build_mock_streamlit(
            active_view="🧪 Simulate & Test",
            form_submit_clicks={"Send to Agent's Inbox": True},
            form_inputs={
                "Sender": "custom@example.com",
                "Subject": "Custom Test",
                "Body": "Please book 9 AM tomorrow.",
            },
        )
        render_form = self._load_view(st_form)
        render_form(self.service)

        inbox_after = self.service.get_emails("inbox")
        self.assertEqual(len(inbox_after), 7)
        self.assertEqual(inbox_after[0].sender, "custom@example.com")

        st_reset = _build_mock_streamlit(
            active_view="📧 Mail",
            button_clicks={"sandbox_reset_workspace_btn": True},
        )
        render_reset = self._load_view(st_reset)
        render_reset(self.service)
        self.assertEqual(len(self.service.get_emails("inbox")), 3)


if __name__ == "__main__":
    unittest.main()
