"""Russian Qt UI regression tests without requiring the desktop Qt runtime."""
import ast
from enum import IntEnum, IntFlag
from pathlib import Path
import unittest


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
FUNCTIONS = {node.name: node for node in TREE.body if isinstance(node, ast.FunctionDef)}
APP = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "NicholasApp")


class FakeMessageBox:
    class StandardButton(IntFlag):
        Yes = 0x4000
        No = 0x10000
        Ok = 0x400

    class Icon(IntEnum):
        Question = 4
        Information = 1
        Warning = 2
        Critical = 3

    instances = []
    next_result = StandardButton.No

    def __init__(self, parent):
        self.parent = parent
        self.labels = {}
        self.default = None
        self.escape = None
        self.icon = None
        self.title = ""
        self.text = ""
        self.buttons = None
        self.instances.append(self)

    def setIcon(self, v):
        self.icon = v

    def setWindowTitle(self, v):
        self.title = v

    def setText(self, v):
        self.text = v

    def setStandardButtons(self, v):
        self.buttons = v

    def setDefaultButton(self, v):
        self.default = v

    def setEscapeButton(self, v):
        self.escape = v

    def button(self, key):
        class Button:
            def __init__(self, owner, key):
                self.owner, self.key = owner, key

            def setText(self, text):
                self.owner.labels[self.key] = text

            def setFocus(self):
                self.owner.focus = self.key
        return Button(self, key)

    def exec(self):
        return self.next_result


class FakeQInputDialog:
    class InputMode(IntEnum):
        TextInput = 0

    instances = []
    next_result = 0

    def __init__(self, parent):
        self.parent = parent
        self.title = ""
        self.label = ""
        self.value = ""
        self.accept_label = ""
        self.cancel_label = ""
        self.mode = None
        self.instances.append(self)

    def setWindowTitle(self, v):
        self.title = v

    def setLabelText(self, v):
        self.label = v

    def setInputMode(self, v):
        self.mode = v

    def setTextValue(self, v):
        self.value = v

    def setOkButtonText(self, v):
        self.accept_label = v

    def setCancelButtonText(self, v):
        self.cancel_label = v

    def textValue(self):
        return self.value

    def exec(self):
        return self.next_result


class FakeDialog:
    class DialogCode(IntEnum):
        Accepted = 1


NS = {"QMessageBox": FakeMessageBox, "QInputDialog": FakeQInputDialog,
      "QDialog": FakeDialog}

for name in ("russian_question", "russian_notice", "russian_information",
             "russian_warning", "russian_critical", "russian_text_input"):
    node = FUNCTIONS[name]
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "<nicholas-russian-ui>", "exec"), NS)


class RussianUiTests(unittest.TestCase):
    def setUp(self):
        FakeMessageBox.instances.clear()
        FakeMessageBox.next_result = FakeMessageBox.StandardButton.No
        FakeQInputDialog.instances.clear()
        FakeQInputDialog.next_result = 0

    def test_all_confirmation_buttons_are_russian_and_cancel_by_default(self):
        yes, no = FakeMessageBox.StandardButton.Yes, FakeMessageBox.StandardButton.No
        result = NS["russian_question"](None, "Подтвердить", "Выполнить?")
        self.assertEqual(result, no)
        dialog = FakeMessageBox.instances[-1]
        self.assertEqual(dialog.labels, {yes: "Да", no: "Нет"})
        self.assertEqual(dialog.default, no)
        self.assertEqual(dialog.escape, no)
        self.assertEqual(dialog.text, "Выполнить?")
        FakeMessageBox.next_result = yes
        self.assertEqual(NS["russian_question"](None, "Голос", "Включить?",
                                                  yes | no, yes), yes)
        self.assertEqual(FakeMessageBox.instances[-1].default, yes)
        self.assertEqual(FakeMessageBox.instances[-1].focus, yes)
        self.assertEqual(FakeMessageBox.instances[-1].escape, no)

    def test_every_notice_type_has_russian_ok_button(self):
        for func in ("russian_information", "russian_warning", "russian_critical"):
            NS[func](None, "Николас", "Тест")
            box = FakeMessageBox.instances[-1]
            self.assertEqual(box.buttons, FakeMessageBox.StandardButton.Ok)
            self.assertEqual(box.labels[FakeMessageBox.StandardButton.Ok], "ОК")
            self.assertEqual(box.title, "Николас")
        self.assertEqual([x.icon for x in FakeMessageBox.instances], [
            FakeMessageBox.Icon.Information, FakeMessageBox.Icon.Warning,
            FakeMessageBox.Icon.Critical])

    def test_text_input_has_russian_ok_cancel_and_keeps_prefill(self):
        value, accepted = NS["russian_text_input"](
            None, "Николас · погода", "Город:", text="Москва")
        self.assertEqual(value, "Москва")
        self.assertFalse(accepted)
        dialog = FakeQInputDialog.instances[-1]
        self.assertEqual(dialog.title, "Николас · погода")
        self.assertEqual(dialog.label, "Город:")
        self.assertEqual(dialog.mode, FakeQInputDialog.InputMode.TextInput)
        self.assertEqual((dialog.accept_label, dialog.cancel_label), ("ОК", "Отмена"))
        FakeQInputDialog.next_result = FakeDialog.DialogCode.Accepted
        self.assertEqual(NS["russian_text_input"](None, "Задачи", "Название:"),
                         ("", True))

    def test_application_installs_qt_russian_locale_after_qapplication(self):
        main = FUNCTIONS["main"]
        source = ast.unparse(main)
        self.assertIn("app = QApplication(sys.argv)", source)
        self.assertIn("enable_russian_qt_ui(app)", source)
        self.assertLess(source.index("app = QApplication("),
                        source.index("enable_russian_qt_ui(app)"))
        fn = ast.unparse(FUNCTIONS["enable_russian_qt_ui"])
        self.assertIn("QLocale.setDefault", fn)
        self.assertIn("qtbase_ru", fn)
        self.assertIn("app.installTranslator(translator)", fn)

    def test_no_default_english_qt_dialogs_remain_in_code(self):
        source = ast.unparse(TREE)
        for name in ("QMessageBox.question(", "QMessageBox.information(",
                     "QMessageBox.warning(", "QMessageBox.critical(",
                     "QInputDialog.getText("):
            self.assertNotIn(name, source, name)
        self.assertIn("russian_question(", source)
        self.assertIn("russian_text_input(", source)
        self.assertIn("russian_information(", source)

    def test_preserved_approval_checks_on_dangerous_actions(self):
        wizard = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                      and node.name == "WorkstationHandoverDialog")
        for name in ("disable_voice_activation", "disconnect_npcore"):
            node = next(n for n in wizard.body if isinstance(n, ast.FunctionDef)
                        and n.name == name)
            source = ast.unparse(node)
            self.assertIn("russian_question(", source)
            self.assertIn("if answer != QMessageBox.StandardButton.Yes:", source)
        ui = next(node for node in APP.body if isinstance(node, ast.FunctionDef)
                  and node.name == "_github_update_finished")
        self.assertIn("ask_russian_confirmation(", ast.unparse(ui))


if __name__ == "__main__":
    unittest.main()
