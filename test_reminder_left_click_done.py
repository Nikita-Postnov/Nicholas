import ast
import datetime as dt
import random
import time
import types
import unittest
from collections import deque
from pathlib import Path
from unittest.mock import Mock


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def method(class_name, name, env=None):
    cls = next(node for node in TREE.body
               if isinstance(node, ast.ClassDef) and node.name == class_name)
    fn = next(node for node in cls.body
              if isinstance(node, ast.FunctionDef) and node.name == name)
    scope = dict(env or {})
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "Nicholas.py", "exec"), scope)
    return scope[name]


class FakeTimer:
    def __init__(self):
        self.active = False
        self.delay = None

    def isActive(self):
        return self.active

    def start(self, delay):
        self.active = True
        self.delay = delay

    def stop(self):
        self.active = False


class ReminderLeftClickTests(unittest.TestCase):
    def test_windows_tray_click_signal_is_connected(self):
        self.assertIn(
            "self.tray.messageClicked.connect(self.rem.tray_message_clicked)",
            SOURCE,
        )

    def test_hidden_reminder_is_enqueued_for_tray(self):
        enqueue = method("ReminderLink", "show", {
            "dt": dt, "random": random, "REM_INTRO": ["Напоминание:"]})
        pending = deque()
        obj = types.SimpleNamespace(
            app=types.SimpleNamespace(
                state={"hidden": True}, pet=Mock(), tray=Mock()),
            _tray_queue=pending, _show_next_tray_reminder=Mock(),
        )
        item = {"id": 17, "ts": 10000, "text": "Проверить тесты"}
        enqueue(obj, item)
        self.assertEqual(list(pending), [item])
        obj._show_next_tray_reminder.assert_called_once()
        obj.app.pet.notify.assert_not_called()

    def test_reminder_notification_click_completes_exactly_once(self):
        deliver = method("ReminderLink", "_show_next_tray_reminder", {
            "QSystemTrayIcon": types.SimpleNamespace(
                MessageIcon=types.SimpleNamespace(Information=1)),
        })
        click = method("ReminderLink", "tray_message_clicked")
        timer, tray, done = FakeTimer(), Mock(), Mock()
        item = {"id": 29, "ts": 123, "text": "Позвонить"}
        obj = types.SimpleNamespace(
            _tray_active=None, _tray_queue=deque([dict(item)]),
            _tray_timer=timer,
            app=types.SimpleNamespace(tray=tray),
            mark_done=done,
        )
        deliver(obj)
        self.assertEqual(obj._tray_active, item)
        tray.showMessage.assert_called_once_with(
            "Николас · напоминание", "Позвонить", 1, 15000)
        self.assertEqual(timer.delay, 16000)
        click(obj)
        click(obj)
        done.assert_called_once_with(item)
        self.assertIsNone(obj._tray_active)
        self.assertEqual(timer.delay, 300)

    def test_multiple_reminders_are_not_mismatched(self):
        deliver = method("ReminderLink", "_show_next_tray_reminder", {
            "QSystemTrayIcon": types.SimpleNamespace(
                MessageIcon=types.SimpleNamespace(Information=1)),
        })
        expire = method("ReminderLink", "_tray_finished")
        click = method("ReminderLink", "tray_message_clicked")
        items = [
            {"id": 1, "ts": 10, "text": "Первое"},
            {"id": 2, "ts": 11, "text": "Второе"},
        ]
        obj = types.SimpleNamespace(
            _tray_active=None, _tray_queue=deque(items),
            _tray_timer=FakeTimer(),
            app=types.SimpleNamespace(tray=Mock()),
            mark_done=Mock(),
        )
        obj._show_next_tray_reminder = lambda: deliver(obj)
        deliver(obj)
        self.assertEqual(obj._tray_active["id"], 1)
        self.assertEqual(len(obj._tray_queue), 1)
        click(obj)
        self.assertIsNone(obj._tray_active)
        self.assertEqual(len(obj._tray_queue), 1)
        obj._tray_timer.stop()
        expire(obj)
        self.assertEqual(obj._tray_active["id"], 2)
        click(obj)
        self.assertEqual(
            [call.args[0]["id"] for call in obj.mark_done.call_args_list],
            [1, 2],
        )

    def test_unrelated_tray_click_does_not_complete_reminder(self):
        click = method("ReminderLink", "tray_message_clicked")
        obj = types.SimpleNamespace(
            _tray_active=None, _tray_timer=FakeTimer(), mark_done=Mock())
        click(obj)
        obj.mark_done.assert_not_called()

    def test_other_tray_notification_temporarily_suspends_reminder(self):
        suspend = method("ReminderLink", "suspend_tray_reminder")
        item = {"id": 41, "ts": 100, "text": "Тест"}
        obj = types.SimpleNamespace(
            _tray_active=item, _tray_queue=deque(),
            _tray_timer=FakeTimer())
        suspend(obj, 12)
        self.assertIsNone(obj._tray_active)
        self.assertEqual(obj._tray_queue[0], item)
        self.assertEqual(obj._tray_timer.delay, 12000)

    def test_bubble_left_click_still_marks_reminder_done(self):
        click = method("Pet", "bubble_clicked")
        action = Mock()
        obj = types.SimpleNamespace(
            notice={"t0": 10, "action": action},
            bubble=("Тест", 10, 90),
            _notice_live=lambda: True)
        click(obj, True)
        action.assert_called_once()
        self.assertIsNone(obj.notice)
        self.assertIsNone(obj.bubble)
        obj.notice = {"t0": 11, "action": action}
        obj.bubble = ("Тест", 11, 90)
        click(obj, False)
        action.assert_called_once()

    def test_done_sends_existing_npcore_api_and_avoids_inflight_duplicate(self):
        api = Mock(return_value={"ok": True})
        done = method("ReminderLink", "mark_done", {"http_json": api})
        jobs = []
        obj = types.SimpleNamespace(
            link=("https://example.test", "secret"),
            _busy=set(),
            _run=lambda name, job: jobs.append((name, job)),
            app=types.SimpleNamespace(pet=Mock()))
        done(obj, {"id": 44})
        self.assertEqual(jobs[0][0], "done:44")
        jobs[0][1]()
        api.assert_called_once_with(
            "POST", "https://example.test/api/desk/reminders/44/done",
            "secret", {})
        obj._busy.add("done:44")
        done(obj, {"id": 44})
        self.assertEqual(len(jobs), 1)

    def test_confirmed_done_updates_local_list_then_refreshes(self):
        result = method("ReminderLink", "_on_result", {
            "random": types.SimpleNamespace(choice=lambda values: values[1]),
        })
        pet = Mock()
        obj = types.SimpleNamespace(
            _busy={"done:17"},
            app=types.SimpleNamespace(
                pet=pet, state={"hidden": False}, tray=None),
            items={
                "17:100": {"id": 17, "ts": 100},
                "18:200": {"id": 18, "ts": 200},
            },
            poll=Mock(),
        )
        result(obj, "done:17", {"ok": True}, None)
        self.assertNotIn("17:100", obj.items)
        self.assertIn("18:200", obj.items)
        obj.poll.assert_called_once()
        self.assertNotIn("done:17", obj._busy)
        self.assertEqual(pet.say.call_args.kwargs["report"], "Готово! Вычеркнул.")

    def test_failed_done_does_not_remove_item(self):
        result = method("ReminderLink", "_on_result", {"random": random})
        pet = Mock()
        obj = types.SimpleNamespace(
            _busy={"done:17"},
            app=types.SimpleNamespace(
                pet=pet, state={"hidden": False}, tray=None),
            items={"17:100": {"id": 17, "ts": 100}},
            poll=Mock(),
        )
        result(obj, "done:17", None, ("net", "Нет сети"))
        self.assertIn("17:100", obj.items)
        obj.poll.assert_not_called()
        self.assertIn("Не смог", str(pet.say.call_args))

    def test_hidden_user_receives_completion_confirmation(self):
        result = method("ReminderLink", "_on_result", {
            "random": random,
            "QSystemTrayIcon": types.SimpleNamespace(
                MessageIcon=types.SimpleNamespace(
                    Information=1, Warning=2))
        })
        tray = Mock()
        obj = types.SimpleNamespace(
            _busy={"done:10"},
            app=types.SimpleNamespace(
                pet=Mock(), tray=tray, state={"hidden": True}),
            items={"10:100": {"id": 10, "ts": 100}},
            poll=Mock(), suspend_tray_reminder=Mock(),
        )
        result(obj, "done:10", {"ok": True}, None)
        obj.suspend_tray_reminder.assert_called_once_with(5)
        self.assertEqual(tray.showMessage.call_args.args[0],
                         "Николас · напоминание")
        self.assertEqual(tray.showMessage.call_args.args[2], 1)
        self.assertEqual(obj.items, {})


    def test_reminder_bubble_receives_left_click_and_ignores_right_click(self):
        # Проверяем путь от Qt mousePressEvent до обработчика Пет при событии мыши.
        on_click = method("BubbleWin", "mousePressEvent", {
            "Qt": types.SimpleNamespace(MouseButton=types.SimpleNamespace(LeftButton=1)),
        })
        pet = types.SimpleNamespace(bubble_hover=True, bubble_clicked=Mock())
        bubble = types.SimpleNamespace(pet=pet, hide=Mock())
        on_click(bubble, types.SimpleNamespace(button=lambda: 1))
        pet.bubble_clicked.assert_called_once_with(True)
        bubble.hide.assert_called_once()

        pet.bubble_clicked.reset_mock()
        on_click(bubble, types.SimpleNamespace(button=lambda: 2))
        pet.bubble_clicked.assert_called_once_with(False)

    def test_pass_through_does_not_silence_bubble_child(self):
        # WA_TransparentForMouseEvents на Pet заглушает и BubbleWin по правилам Qt.
        # Прозрачность самого персонажа обеспечивают WindowTransparentForInput/Win32.
        for cls_name, fn_name in (("Pet", "__init__"),
                                  ("NicholasApp", "_apply_click_through")):
            cls = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                       and n.name == cls_name)
            fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                      and n.name == fn_name)
            calls = [
                n for n in ast.walk(fn)
                if isinstance(n, ast.Call)
                and isinstance(n.func, ast.Attribute)
                and n.func.attr == "setAttribute"
                and len(n.args) == 2
                and ast.unparse(n.args[0]) == "Qt.WidgetAttribute.WA_TransparentForMouseEvents"
            ]
            self.assertEqual(len(calls), 1, f"{cls_name}.{fn_name}")
            self.assertIsInstance(calls[0].args[1], ast.Constant)
            self.assertIs(calls[0].args[1].value, False)
            self.assertIn("WindowTransparentForInput", ast.unparse(fn))


    def test_fullscreen_auto_hide_falls_back_to_tray(self):
        show = method("ReminderLink", "show", {
            "dt": dt, "random": random, "REM_INTRO": ["Напоминание:"]})
        pet, tray = Mock(), Mock()
        pet.hidden_by_fullscreen = True
        pet.isVisible.return_value = False
        obj = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"hidden": False}, pet=pet, tray=tray),
            _tray_queue=deque(), _show_next_tray_reminder=Mock(),
        )
        reminder = {"id": 7, "ts": 1700000000, "text": "ТЕСТ"}
        show(obj, reminder)
        self.assertEqual(list(obj._tray_queue), [reminder])
        obj._show_next_tray_reminder.assert_called_once()
        pet.notify.assert_not_called()

    def test_visible_reminder_stays_clickable_even_with_tray_available(self):
        show = method("ReminderLink", "show", {
            "dt": dt, "random": types.SimpleNamespace(choice=lambda items: items[0]),
            "REM_INTRO": ["Напоминание:"]})
        pet = Mock()
        pet.hidden_by_fullscreen = False
        pet.isVisible.return_value = True
        obj = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"hidden": False}, pet=pet, tray=Mock()),
            _tray_queue=deque(), _show_next_tray_reminder=Mock(),
            mark_done=Mock(),
        )
        item = {"id": 8, "ts": 1700000000, "text": "Проверить"}
        show(obj, item)
        self.assertEqual(len(obj._tray_queue), 0)
        args = pet.notify.call_args.args
        self.assertEqual(args[0], "reminder")
        self.assertIn("Готово", args[2])
        args[3]()
        obj.mark_done.assert_called_once_with(item)

    def test_reminder_polling_is_faster_than_bot_reschedule_window(self):
        value = next(n.value for n in TREE.body
                     if isinstance(n, ast.Assign)
                     and any(isinstance(t, ast.Name) and t.id == "REM_POLL_SEC"
                             for t in n.targets))
        self.assertLessEqual(value.value, 30)


if __name__ == "__main__":
    unittest.main()
