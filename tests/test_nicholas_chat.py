import ast
from pathlib import Path
import unittest

SRC = (Path(__file__).resolve().parents[1] / 'Nicholas.py').read_text(encoding='utf8')
AST = ast.parse(SRC)
ns={}
exec(compile(ast.Module(body=[n for n in AST.body if isinstance(n,ast.FunctionDef) and n.name=='format_nicholas_chat'],type_ignores=[]),'<formatter>','exec'),ns)
format_answer=ns['format_nicholas_chat']

class ChatFormatTests(unittest.TestCase):
    def test_notes_markdown_table_is_readable(self):
        text='''## Заметки, доступные в текущей выборке
| ID | Дата создания | Теги | Краткое содержание |
|---|---|---|---|
| **48** | 2026-07-19 21:13 | Сервер, Инструкция | Инструкция по применению патч-скрипта **apply_patch.sh** на VPS |
| **91** | 2026-08-10 11:58 | Собеседование | Описание собственного проекта |
'''
        out=format_answer(text)
        self.assertIn('№48\nДата создания: 2026-07-19 21:13',out)
        self.assertIn('Теги: Сервер, Инструкция',out)
        self.assertIn('Краткое содержание: Инструкция по применению патч-скрипта apply_patch.sh',out)
        self.assertIn('№91',out)
        self.assertNotIn('|---|',out)
        self.assertNotIn('**',out)
        self.assertNotIn('## ',out)
    def test_non_table_text_preserves_content(self):
        self.assertEqual(format_answer('## Итоги\n\n- **Задачи:** 2\nПроверь `NPCore`.'),'Итоги\n\n- Задачи: 2\nПроверь NPCore.')
    def test_broken_table_retained(self):
        src='| A | B |\n|----|-----|\n| единственный столбец |'
        self.assertIn('единственный столбец',format_answer(src))
    def test_chat_clear_is_in_memory_only(self):
        cls=next(n for n in AST.body if isinstance(n,ast.ClassDef) and n.name=='NPCoreChatDialog')
        clear=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='clear_chat')
        body=ast.unparse(clear)
        self.assertIn('self.transcript.clear()',body)
        self.assertIn('self.history.clear()',body)
        self.assertNotIn('self.app.',body)
    def test_manual_five_ignores_automatic_gesture_toggle(self):
        cls=next(n for n in AST.body if isinstance(n,ast.ClassDef) and n.name=='Pet')
        release=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='mouseReleaseEvent')
        body=ast.unparse(release)
        self.assertIn("self.activity == 'high_five_offer'",body)
        self.assertIn('self._pressed_palm',body)
        self.assertIn('self.give_five()',body)
        self.assertLess(body.index("self.activity == 'high_five_offer'"),body.index('self.st.get(\'social_gestures\''))

if __name__=='__main__':unittest.main()
