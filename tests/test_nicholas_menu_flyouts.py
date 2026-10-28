"""Проверки боковых подменю Николаса и сохранности команд."""
import ast
from pathlib import Path
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
APP = next(node for node in TREE.body
           if isinstance(node, ast.ClassDef) and node.name == "NicholasApp")
MENU = next(node for node in APP.body
            if isinstance(node, ast.FunctionDef) and node.name == "build_menu")


def calls(receiver, action):
    return [
        node for node in ast.walk(MENU)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
        and node.func.attr == action
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == receiver
    ]


def labels(receiver, method):
    return [
        node.args[0].value for node in calls(receiver, method)
        if node.args and isinstance(node.args[0], ast.Constant)
        and isinstance(node.args[0].value, str)
    ]


def call_code(receiver, method):
    return "\n".join(ast.unparse(node) for node in calls(receiver, method))


class NicholasMenuFlyoutTests(unittest.TestCase):
    def test_root_uses_qmenu_flyouts_like_npcore(self):
        self.assertEqual(
            labels("m", "addMenu"),
            ["Действия", "NPCore", "Настройки Николаса", "LaptopCare"],
        )
        self.assertNotIn("Болтливость", labels("m", "addMenu"))
        self.assertNotIn("Звуки для спокойствия", labels("m", "addMenu"))

    def test_actions_flyout_preserves_all_character_commands(self):
        text = call_code("actions", "addAction")
        for name in (
            "Налить кофе", "Пусть поработает", "Разбудить", "Уложить спать",
            "Как дела у компьютера?", "Расскажи анекдот", "Станцуй!",
            "Позвать к курсору", "Дай пять!", "Слезай с окна",
        ):
            self.assertIn(name, text, name)
        for callback in (
            "pet.coffee()", "pet.work", "pet.toggle_sleep", "pet.status_report",
            "pet.tell_joke", "pet.dance", "pet.call_here", "pet.offer_five",
            "pet.climb_down",
        ):
            self.assertIn(callback, text)
        self.assertNotIn("Налить кофе", call_code("m", "addAction"))
        self.assertIn("if pet.platform is not None:", ast.unparse(MENU))

    def test_settings_flyout_preserves_all_marked_green_commands(self):
        self.assertEqual(labels("settings", "addMenu"), [
            "Болтливость", "Реплики", "Размер", "Гардероб",
            "Поведение", "Голосовые ответы", "Появление при запуске", "Звуки для спокойствия",
        ])
        self.assertIn("Карточка Николаса", call_code("settings", "addAction"))
        settings_actions = call_code("settings", "addAction")
        self.assertIn("Полупрозрачный режим (50%)", settings_actions)
        self.assertIn("Спрятать Николаса", settings_actions)
        self.assertIn("Показать Николаса", settings_actions)
        self.assertIn("self.show_stats", settings_actions)
        self.assertIn("pet.hide_pet", settings_actions)
        self.assertIn("pet.show_pet", settings_actions)
        self.assertIn("transparency.toggled.connect(self._toggle_transparency)", ast.unparse(MENU))

    def test_behavior_flyout_preserves_all_purple_features(self):
        behavior = call_code("behavior", "addAction")
        for name in (
            "Игра с курсором", "Звук хлопка при «дай пять»",
            "Инерция одежды и ноутбука", "Комментировать мои программы",
        ):
            self.assertIn(name, behavior)
        self.assertEqual(labels("behavior", "addMenu"), ["Чувствительность микрофона"])
        self.assertEqual(labels("settings", "addMenu").count("Появление при запуске"), 1)
        code = ast.unparse(MENU)
        for key in ("social_gestures", "sound_effects", "inertia",
                    "entrance", "app_comments"):
            self.assertIn(key, code)
        self.assertIn("a.triggered.connect(lambda _c=False, k=key: self._set('entrance', k))", code)

    def test_settings_preserve_controls_and_action_groups(self):
        code = ast.unparse(MENU)
        for owner, var in [
            ("chat", "g1"), ("size", "g2"), ("ward", "g3"),
            ("ent", "g4"), ("cm", "g5"), ("vm", "g6"),
            ("tm", "g7"), ("sp", "g8"), ("weather", "g9"),
        ]:
            self.assertIn(f"{var} = QActionGroup({owner})", code)
            self.assertIn(f"{var}.addAction(a)", code)
        for key in ("chattiness", "speech", "size", "wardrobe", "seasonal",
                    "weather_on", "weather_src", "night_mode", "transparency_mode",
                    "calm", "volume", "timer"):
            self.assertIn(key, code)
        self.assertIn("self.calm_play(k)", code)
        self.assertIn("self.calm_stop", code)
        self.assertIn("self.weather.poll", code)

    def test_npcore_and_other_untouched_entries_remain_available(self):
        root = call_code("m", "addAction")
        for label in ("Обновить с GitHub", "Выход"):
            self.assertIn(label, root)
        self.assertNotIn("Горячая клавиша", root)
        self.assertNotIn("Прятаться в полноэкранных приложениях", root)
        self.assertIn("Горячая клавиша", call_code("npcore", "addAction"))
        self.assertIn("hk.toggled.connect(self._toggle_hotkey)", ast.unparse(MENU))
        self.assertIn("Прятаться в полноэкранных приложениях", call_code("settings", "addAction"))
        self.assertIn("a.toggled.connect(lambda v: self._set('hide_fullscreen', v))", ast.unparse(MENU))
        self.assertIn("self.update_from_github", root)
        npcore = ast.unparse(MENU)
        self.assertIn("npcore.addAction", npcore)
        self.assertIn("npcore.addMenu('Задачи и отчёты')", npcore)
        self.assertIn("npcore.addMenu('Подключение и напоминания')", npcore)
        self.assertIn("self.open_npcore_chat", npcore)
        self.assertIn("self.open_npcore_tasks", npcore)
        self.assertIn("self.ask_pair", npcore)
        self.assertIn("self.rem.status_line()", npcore)
        self.assertIn("self.companion.report('morning')", npcore)
        self.assertIn("self.companion.report('evening')", npcore)
        self.assertIn("self.lc.open_tab('')", npcore)
        self.assertIn("HOTKEY_TEXT", npcore)


if __name__ == "__main__":
    unittest.main()
