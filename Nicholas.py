# -*- coding: utf-8 -*-
"""
Nicholas.py — Николас, офисный питомец на рабочем столе. np::core

Взрослый мужчина в очках и костюме, с ноутбуком. Живёт на панели задач поверх окон:
ходит, работает за ноутбуком, пьёт кофе, засыпает, когда тебя нет, и встречает,
когда возвращаешься. Следит глазами за курсором и реагирует на компьютер:
  • процессор под нагрузкой — ослабляет галстук и обмахивается;
  • память почти кончилась — советует закрыть вкладки;
  • батарея садится — нервничает, подключили зарядку — радуется;
  • ты долго сидишь без перерыва — зовёт размяться;
  • полноэкранная игра или презентация — прячется сам.
У него есть энергия и настроение: кофе бодрит, сон восстанавливает, внимание радует.
Ноутбук всегда при нём: печатает в нём (клавиатура за крышкой), надолго кладёт плашмя на пол,
на короткий жест зажимает под мышкой; галстук, полы пиджака, шарф и ноутбук в руке — с инерцией.
Одевается по погоде (зонт, шарф, шапка, рубашка в жару); после 23:00 — худи и тапочки,
говорит тише, зевает и мягко отправляет спать.

Связи (меню → «NPCore → Подключение и напоминания», «LaptopCare»):
  • напоминания из бота — Mini App → Напоминания → «Николас на компьютере» → код; в нужную
    минуту он приносит записку, щелчок по облачку — «Готово» в боте, правой — скрыть;
  • запись в бота с рабочего стола — Ctrl+Alt+N, меню «Записать в NPCore…» или текст, брошенный
    на Николаса: «через 20 минут позвонить в цех» — напоминание, без времени — заметка;
  • погода дома — с того же сервера NPCore (или по городу через Open-Meteo);
  • LaptopCare — его находки (автозагрузка, мусор, прожорливые процессы, батарея) Николас
    пересказывает и по щелчку открывает нужную вкладку.
  • задачи NPCore — просмотр, добавление и завершение дел из MiniApp;
  • мини-диалог с ИИ MiniApp — вопросы с контекстом задач, без самостоятельного изменения данных;
  • ежедневные сводки — утром и вечером (вручную или автоматически через меню).

Мышь: щелчок — погладить · перетащить — взять за шиворот (и уронить) ·
двойной щелчок — «как дела компьютера» · правая кнопка — меню (то же в трее).
Курсор: задержи у его руки — протянет для рукопожатия; поднятая ладонь — щёлкни или «шлёпни»
по ней курсором (дай пять); быстрый курсор у лица — вздрогнет.

Запуск: положить в Launcher\\ и добавить в Choice. Работает как остальные программы
Launcher: свой Runtime\\NP_Nicholas.exe, закрывается вместе с Choice, данные —
Launcher\\Data\\Nicholas\\nicholas.json. Нужен только PySide6 (уже есть в Runtime).
"""
from __future__ import annotations

import array as array_mod
import base64
import ctypes
import ctypes.wintypes
import datetime as dt
import json
import hashlib
import logging
import math
import ntpath
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from collections import deque
from dataclasses import dataclass, replace as dc_replace
from functools import lru_cache
from pathlib import Path

try:
    from PySide6.QtCore import (QAbstractNativeEventFilter, QLibraryInfo, QLocale, QObject,
                            QPoint, QPointF, QRectF, Qt, QTimer, QTranslator, Signal, QEvent)
    from PySide6.QtGui import (QActionGroup, QColor, QCursor, QFont, QFontMetricsF,
                               QGuiApplication, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap,
                               QPolygonF, QTransform)
    from PySide6.QtNetwork import QLocalServer, QLocalSocket
    from PySide6.QtWidgets import (QApplication, QDialog, QGridLayout, QHBoxLayout, QInputDialog,
                                   QCheckBox, QFileDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSystemTrayIcon,
                                   QVBoxLayout, QWidget)
except ImportError:
    _py = os.path.join(os.path.dirname(sys.executable), "python.exe")
    _msg = ("Для Николаса нужен PySide6:\n\n"
            f'"{_py if os.path.isfile(_py) else sys.executable}" -m pip install PySide6')
    if sys.platform == "win32":
        ctypes.windll.user32.MessageBoxW(None, _msg, "Nicholas", 0x10)
    else:
        print(_msg)
    raise SystemExit(1)

IS_WIN = sys.platform == "win32"
APP_NAME = "Nicholas"
SIGNATURE = ">_ np::core"
SERVER_NAME = "npcore-nicholas"
OWN_EXE = "NP_Nicholas"
CREATE_NO_WINDOW = 0x08000000

log = logging.getLogger("nicholas")


class FrameTimings:
    def __init__(self, interval_s: float = 60.0, windows: int = 3):
        self.interval_s = interval_s
        self.remaining = windows
        self.started = None
        self.samples = {"tick": [0, 0.0, 0.0], "paint": [0, 0.0, 0.0]}

    def record(self, name: str, started_at: float) -> None:
        if self.remaining <= 0:
            return
        now = time.perf_counter()
        if self.started is None:
            self.started = now
        elapsed_ms = max(0.0, (now - started_at) * 1000.0)
        stat = self.samples[name]
        stat[0] += 1
        stat[1] += elapsed_ms
        stat[2] = max(stat[2], elapsed_ms)
        period = now - self.started
        if period < self.interval_s:
            return
        lines = []
        for stage in ("tick", "paint"):
            count, total, peak = self.samples[stage]
            average = total / count if count else 0.0
            lines.append(f"{stage}: {count} вызовов, среднее {average:.2f} мс, максимум {peak:.2f} мс")
        log.info("Профиль анимации за %.0f с: %s", period, "; ".join(lines))
        self.remaining -= 1
        self.started = now
        self.samples = {"tick": [0, 0.0, 0.0], "paint": [0, 0.0, 0.0]}


def cursor_pos() -> QPoint:
    """Где сейчас курсор (глобальные координаты). Отдельной функцией — проверки подставляют свой."""
    return QCursor.pos()


# ═══════════════════════════════════════════════════════════════════════════
#  Корень Launcher, данные, portable (как в laptop_care.py)
# ═══════════════════════════════════════════════════════════════════════════
SCRIPT_PATH = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve()


def _is_launcher_dir(p: Path) -> bool:
    return any((p / n).exists() for n in ("launcher_config.json", "Choice.exe", "Choice.pyw"))


def _not_data_dir(p: Path) -> Path:
    """Choice передаёт LAUNCHER_ROOT=...\\Data — корень тогда её родитель (иначе Data\\Data)."""
    if p.name.lower() == "data" and _is_launcher_dir(p.parent):
        return p.parent
    return p


def launcher_root() -> Path:
    env = (os.environ.get("LAUNCHER_ROOT") or "").strip()
    if env:
        return _not_data_dir(Path(env).resolve())
    cwd = Path.cwd().resolve()
    if _is_launcher_dir(cwd):
        return _not_data_dir(cwd)
    for p in [SCRIPT_PATH.parent] + list(SCRIPT_PATH.parents):
        if _is_launcher_dir(p):
            return _not_data_dir(p)
    return SCRIPT_PATH.parent


ROOT = launcher_root()
RUNTIME_DIR = ROOT / "Runtime"
DATA_DIR = Path(os.environ.get("NICHOLAS_DATA") or ROOT / "Data" / APP_NAME)


# Choice управляется только через общую локальную папку Launcher/Data/Choice/control.
# Системные команды не выполняются напрямую: Choice проверяет каждую цель по своему списку.
def parse_choice_voice_command(text: str) -> tuple[str, str] | None:
    command = str(text or "").casefold().strip()
    command = re.sub(r"^(?:николас|никола|ник)[,.:!?\s]+", "", command).strip()
    command = re.sub(r"[.!?\s]+$", "", command).strip()
    if re.fullmatch(
        r"(?:что|какие)\s+(?:сейчас\s+)?(?:работает|запущено|приложения запущены|скрипты запущены)\s+в\s+(?:choice|чойс|чойсе)",
        command,
    ) or command in ("статус choice", "состояние choice", "проверь choice", "статус чойс", "состояние чойс"):
        return "status", ""
    match = re.fullmatch(
        r"(запусти|открой|включи|останови|закрой|выключи|перезапусти|перезапуск|"
        r"проверь|статус|состояние)\s+(.+?)\s+(?:в|через)\s+(?:choice|чойс|чойсе)",
        command,
    )
    if match is None:
        return None
    action_map = {
        "запусти": "start", "открой": "start", "включи": "start",
        "останови": "stop", "закрой": "stop", "выключи": "stop",
        "перезапусти": "restart", "перезапуск": "restart",
        "проверь": "status", "статус": "status", "состояние": "status",
    }
    target = re.sub(r"^(?:скрипт|приложение|программу|программа)\s+", "", match.group(2)).strip()
    if not target or len(target) > 180 or re.search(r"\s+(?:и|затем|потом)\s+", target):
        return None
    return action_map[match.group(1)], target


def infer_choice_managed_intent(text: str) -> tuple[str, str] | None:
    command = str(text or "").casefold().strip()
    command = re.sub(r"^(?:николас|никола|ник)[,.:!?\s]+", "", command).strip()
    command = re.sub(r"[.!?\s]+$", "", command).strip()
    match = re.fullmatch(r"(запусти|открой|останови|закрой|перезапусти)\s+(.+)", command)
    if match is None:
        return None
    target = re.sub(r"^(?:скрипт|приложение|программу)\s+", "", match.group(2)).strip()
    if not target or re.search(r"\s+(?:и|затем|потом|а)\s+", target):
        return None
    status = ROOT / "Data" / "Choice" / "control" / "status.json"
    try:
        data = json.loads(status.read_text(encoding="utf-8"))
        if time.time() - float(data.get("ts", 0)) > 12:
            return None
        apps = data.get("apps", [])
        matches = []
        for app in apps:
            if not isinstance(app, dict):
                continue
            name = str(app.get("name") or "").casefold()
            stem = Path(str(app.get("path") or "")).stem.casefold()
            aliases = {name, stem, stem.replace("_", " ").replace("-", " ")}
            if "punto" in stem:
                aliases.update(("punto", "пунто", "пунто лайк"))
            if target in aliases and stem not in matches:
                matches.append(stem)
        if len(matches) != 1:
            return None
    except (OSError, UnicodeError, ValueError, TypeError, AttributeError):
        return None
    verbs = {"запусти":"start", "открой":"start", "останови":"stop",
             "закрой":"stop", "перезапусти":"restart"}
    return verbs[match.group(1)], target


def send_choice_voice_request(action: str, target: str = "") -> str:
    if action not in ("status", "start", "stop", "restart"):
        raise ValueError("Недопустимая команда Choice")
    base = ROOT / "Data" / "Choice" / "control"
    status = base / "status.json"
    try:
        info = json.loads(status.read_text(encoding="utf-8"))
        if not isinstance(info, dict) or time.time() - float(info.get("ts", 0)) > 12:
            raise ValueError("Choice не отвечает")
    except (OSError, TypeError, ValueError, UnicodeError) as exc:
        raise RuntimeError("Choice не запущен или не отвечает") from exc
    request_id = uuid.uuid4().hex
    folder = base / "inbox"
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / (request_id + ".json")
    temporary = folder / (request_id + ".tmp")
    try:
        temporary.write_text(json.dumps(
            {"id": request_id, "ts": time.time(), "action": action, "target": target},
            ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return request_id


def read_choice_voice_result(request_id: str) -> dict | None:
    if not re.fullmatch(r"[0-9a-f]{32}", request_id):
        return None
    source = ROOT / "Data" / "Choice" / "control" / "outbox" / (request_id + ".json")
    try:
        result = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None
    source.unlink(missing_ok=True)
    return result if isinstance(result, dict) else None


#НП: Обновления приватного Nicholas через защищённое подключение NPCore.

def fetch_nicholas_update_via_npcore() -> bytes:
    #НП: На компьютере нужен только ключ привязки NPCore, без GitHub CLI и PAT.
    link = load_link()
    if not link:
        raise RuntimeError("Подключи Николаса к NPCore через меню «NPCore → Подключение и напоминания».")
    server, token = link
    try:
        data = http_json("GET", server + "/api/desk/nicholas/update", token=token, timeout=35)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise RuntimeError("Сервер NPCore ещё не поддерживает обновление Николаса.") from exc
        if exc.code == 503:
            raise RuntimeError("Источник обновлений Nicholas на сервере NPCore ещё не настроен.") from exc
        if exc.code in (401, 403):
            raise RuntimeError("Нет доступа к обновлению. Переподключи Николаса к NPCore.") from exc
        raise RuntimeError(f"Сервер NPCore вернул HTTP {exc.code}.") from exc
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise RuntimeError("Не удалось связаться с NPCore для обновления Николаса.") from exc
    try:
        if not isinstance(data, dict) or not data.get("ok") or data.get("encoding") != "base64":
            raise ValueError("unexpected server response")
        content = base64.b64decode(data["content"], validate=True)
        actual_sha = hashlib.sha1(b"blob " + str(len(content)).encode("ascii") + b"\x00" + content).hexdigest()
        if actual_sha != data.get("sha"):
            raise ValueError("blob digest mismatch")
        validate_nicholas_source(content)
        return content
    except (ValueError, KeyError, UnicodeError, TypeError, SyntaxError) as exc:
        raise RuntimeError("Сервер вернул некорректный Nicholas.py: " + str(exc)) from exc


NICHOLAS_GITHUB_RELEASE_URL = (
    "https://api.github.com/repos/Nikita-Postnov/Nicholas/contents/Nicholas.py?ref=main"
)


def github_update_token_file() -> Path:
    return DATA_DIR / "github_update_token.json"


def load_nicholas_github_token() -> str:
    if not IS_WIN:
        return ""
    try:
        data = json.loads(github_update_token_file().read_text(encoding="utf-8"))
        payload = base64.b64decode(data["token_dpapi"], validate=True)
        return _dpapi(payload, False).decode("utf-8").strip()
    except (OSError, ValueError, KeyError, TypeError, UnicodeError):
        return ""


def save_nicholas_github_token(token: str) -> None:
    if not IS_WIN:
        return
    token = (token or "").strip()
    if not token:
        raise ValueError("Пустой токен GitHub")
    payload = base64.b64encode(_dpapi(token.encode("utf-8"), True)).decode("ascii")
    target = github_update_token_file()
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".tmp")
    try:
        tmp.write_text(json.dumps({"token_dpapi": payload}), encoding="utf-8")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)


def clear_nicholas_github_token() -> None:
    try:
        github_update_token_file().unlink(missing_ok=True)
    except OSError:
        pass


def fetch_nicholas_update_via_github(token: str = "") -> bytes:
    """Только фиксированный репозиторий; токен при необходимости отправляется GitHub."""
    if not isinstance(token, str) or "\n" in token or "\r" in token:
        raise ValueError("Некорректный токен GitHub")
    request = urllib.request.Request(
        NICHOLAS_GITHUB_RELEASE_URL,
        headers={
            **({"Authorization": "Bearer " + token.strip()} if token.strip() else {}),
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "NPCore-Nicholas-Updater",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=25) as response:
            raw = response.read(2_000_001)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403, 404):
            raise PermissionError(
                "GitHub не разрешил чтение Nicholas. "
                "Нужен fine-grained токен с Contents: Read для Nikita-Postnov/Nicholas."
            ) from exc
        raise RuntimeError(f"GitHub вернул HTTP {exc.code}") from exc
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise RuntimeError("Не удалось связаться с GitHub для резервного обновления.") from exc
    try:
        if len(raw) > 2_000_000:
            raise ValueError("ответ слишком большой")
        data = json.loads(raw)
        if not isinstance(data, dict) or data.get("type") != "file" or data.get("name") != "Nicholas.py":
            raise ValueError("неожиданный файл")
        if data.get("encoding") != "base64" or not isinstance(data.get("content"), str):
            raise ValueError("неожиданный формат содержимого")
        content = base64.b64decode(data["content"], validate=False)
        blob_sha = hashlib.sha1(
            b"blob " + str(len(content)).encode("ascii") + b"\0" + content
        ).hexdigest()
        if not isinstance(data.get("sha"), str) or blob_sha != data["sha"]:
            raise ValueError("контрольная сумма GitHub не совпадает")
        validate_nicholas_source(content)
        return content
    except (ValueError, UnicodeError, TypeError, SyntaxError, KeyError) as exc:
        raise RuntimeError("GitHub вернул некорректный Nicholas.py: " + str(exc)) from exc



def russian_question(parent, title: str, message: str,
                     buttons=QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                     default=QMessageBox.StandardButton.No):
    dialog = QMessageBox(parent)
    dialog.setIcon(QMessageBox.Icon.Question)
    dialog.setWindowTitle(title)
    dialog.setText(message)
    dialog.setStandardButtons(buttons)
    dialog.setDefaultButton(default)
    if buttons & QMessageBox.StandardButton.No:
        dialog.setEscapeButton(QMessageBox.StandardButton.No)
        dialog.button(QMessageBox.StandardButton.No).setText("Нет")
    if buttons & QMessageBox.StandardButton.Yes:
        yes_button = dialog.button(QMessageBox.StandardButton.Yes)
        yes_button.setText("Да")
        if default == QMessageBox.StandardButton.Yes:
            yes_button.setFocus()
    return dialog.exec()


def russian_notice(parent, title: str, message: str, icon):
    dialog = QMessageBox(parent)
    dialog.setIcon(icon)
    dialog.setWindowTitle(title)
    dialog.setText(message)
    dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
    dialog.button(QMessageBox.StandardButton.Ok).setText("ОК")
    return dialog.exec()


def russian_information(parent, title: str, message: str):
    return russian_notice(parent, title, message, QMessageBox.Icon.Information)


def russian_warning(parent, title: str, message: str):
    return russian_notice(parent, title, message, QMessageBox.Icon.Warning)


def russian_critical(parent, title: str, message: str):
    return russian_notice(parent, title, message, QMessageBox.Icon.Critical)


def russian_text_input(parent, title: str, label: str, *, text: str = ""):
    dialog = QInputDialog(parent)
    dialog.setWindowTitle(title)
    dialog.setLabelText(label)
    dialog.setInputMode(QInputDialog.InputMode.TextInput)
    dialog.setTextValue(text)
    dialog.setOkButtonText("ОК")
    dialog.setCancelButtonText("Отмена")
    accepted = dialog.exec() == QDialog.DialogCode.Accepted
    return dialog.textValue(), accepted


def enable_russian_qt_ui(app):
    QLocale.setDefault(QLocale("ru_RU"))
    translator = QTranslator(app)
    if translator.load("qtbase_ru", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(translator)
        app._nicholas_russian_translator = translator


def ask_russian_confirmation(parent, title: str, message: str) -> bool:
    return russian_question(parent, title, message) == QMessageBox.StandardButton.Yes


def validate_nicholas_source(content: bytes) -> None:
    if not 100_000 <= len(content) <= 1_250_000:
        raise ValueError("неожиданный размер Nicholas.py")
    source = content.decode("utf-8-sig")
    if ('APP_NAME = "Nicholas"' not in source or
            "class NicholasApp(QObject):" not in source or
            'if __name__ == "__main__":' not in source):
        raise ValueError("файл не похож на Nicholas.py")
    compile(source, "Nicholas.py", "exec")


def update_ready_token(arguments: list[str]) -> str | None:
    tokens = [arg.split("=", 1)[1] for arg in arguments
              if isinstance(arg, str) and arg.startswith("--nicholas-update-ready=")]
    if len(tokens) == 1 and re.fullmatch(r"[0-9a-f]{32}", tokens[0]):
        return tokens[0]
    return None


def acknowledge_nicholas_update(token: str, server, app) -> None:
    """Сигнализируем отдельному процессу, только когда GUI поднялся и запущен цикл Qt."""
    if (not isinstance(token, str) or not re.fullmatch(r"[0-9a-f]{32}", token)
            or not server.isListening() or app._quitting):
        return
    marker = SCRIPT_PATH.with_name(".Nicholas-update-ready-" + token)
    staging = marker.with_name(marker.name + ".tmp")
    try:
        with staging.open("x", encoding="ascii") as out:
            out.write(token)
            out.flush()
            os.fsync(out.fileno())
        if marker.exists():
            raise FileExistsError(str(marker))
        os.replace(staging, marker)
    except OSError:
        log.exception("Nicholas update startup acknowledgement")
    finally:
        staging.unlink(missing_ok=True)


def stage_nicholas_update(target: Path, content: bytes) -> Path:
    import tempfile
    fd, name = tempfile.mkstemp(prefix=".Nicholas-update-", suffix=".tmp", dir=str(target.parent))
    pending = Path(name)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(content)
            output.flush()
            os.fsync(output.fileno())
        return pending
    except BaseException:
        pending.unlink(missing_ok=True)
        raise


#НП: Скрытый процесс ждёт завершения Николаса и перезапускает обновлённый файл.
NICHOLAS_UPDATE_HELPER = r'''
import ctypes
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

pid = int(sys.argv[1])
target = Path(sys.argv[2])
pending = Path(sys.argv[3])
expected = sys.argv[4]
executable = sys.argv[5]
argc = int(sys.argv[6])
args = [arg for arg in sys.argv[7:7 + argc] if not arg.startswith("--nicholas-update-ready=")]
if sys.platform == "win32":
    kernel = ctypes.windll.kernel32
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if handle:
        result = kernel.WaitForSingleObject(handle, 30000)
        kernel.CloseHandle(handle)
        if result != 0:
            pending.unlink(missing_ok=True)
            sys.exit(2)
    else:
        time.sleep(2)
else:
    for _ in range(300):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        time.sleep(0.1)
    else:
        pending.unlink(missing_ok=True)
        sys.exit(2)

backup = target.with_name(target.name + ".backup-" + time.strftime("%Y%m%d-%H%M%S"))
token = os.urandom(16).hex()
ready = target.with_name(".Nicholas-update-ready-" + token)
flags = 0x08000000 if sys.platform == "win32" else 0
backup_created = False
replaced = False
verified = False
child = None

try:
    if hashlib.sha256(pending.read_bytes()).hexdigest() != expected:
        raise RuntimeError("Контрольная сумма подготовленного обновления не совпала")
    if backup.exists():
        raise RuntimeError("Резервная копия уже существует")
    if ready.exists():
        raise RuntimeError("Файл подтверждения запуска уже существует")
    shutil.copy2(target, backup)
    backup_created = True
    os.replace(pending, target)
    replaced = True
    child = subprocess.Popen(
        [executable, str(target), *args, "--nicholas-update-ready=" + token],
        cwd=str(target.parent), close_fds=True, creationflags=flags,
    )
    try:
        timeout = min(60, max(2, float(os.environ.get("NICHOLAS_UPDATE_READY_TIMEOUT", "35"))))
    except ValueError:
        timeout = 35
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise RuntimeError("Обновлённый Николас завершился до подтверждения успешного запуска")
        if ready.is_file():
            if ready.read_text(encoding="ascii").strip() != token:
                raise RuntimeError("Некорректное подтверждение запуска")
            # Проверяем, что процесс не завершился сразу после отправки сигнала.
            time.sleep(1.2)
            if child.poll() is not None:
                raise RuntimeError("Обновлённый Николас аварийно завершился сразу после запуска")
            verified = True
            break
        time.sleep(0.15)
    if not verified:
        raise RuntimeError("Новый Николас не подтвердил запуск в установленное время")
except Exception as exc:
    if child is not None and child.poll() is None:
        try:
            child.terminate()
            child.wait(timeout=6)
        except Exception:
            try:
                child.kill()
                child.wait(timeout=3)
            except Exception:
                pass
    recovery_problem = None
    try:
        if replaced and backup_created and backup.is_file():
            shutil.copy2(backup, target)
            subprocess.Popen([executable, str(target), *args],
                             cwd=str(target.parent), close_fds=True, creationflags=flags)
    except Exception as restore_exc:
        recovery_problem = restore_exc
    try:
        target.with_name("Nicholas-update-error.txt").write_text(
            "Ошибка обновления: " + str(exc) +
            ("\nОшибка восстановления: " + str(recovery_problem) if recovery_problem else "") +
            "\nРезервная копия: " + str(backup if backup_created else "не создавалась"),
            encoding="utf-8",
        )
    except Exception:
        pass
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.MessageBoxW(
                None, "Ошибка обновления Николаса: " + str(exc) +
                ("\nВосстановление не удалось: " + str(recovery_problem)
                 if recovery_problem else
                 "\nПредыдущая версия восстановлена." if replaced else ""),
                "Обновление Николаса", 0x10,
            )
        except Exception:
            pass
    sys.exit(1)
finally:
    ready.unlink(missing_ok=True)
    pending.unlink(missing_ok=True)
'''


def run_cmd(args: list[str], timeout: float = 60) -> tuple[int, str]:
    kw = {"creationflags": CREATE_NO_WINDOW} if IS_WIN else {}
    try:
        p = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           stdin=subprocess.DEVNULL, timeout=timeout, **kw)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)
    return p.returncode, p.stdout.decode("utf-8", errors="replace").strip()


def running_from_runtime() -> bool:
    try:
        return Path(sys.executable).resolve().parent == RUNTIME_DIR.resolve()
    except OSError:
        return False


def _script_key() -> str:
    try:
        return SCRIPT_PATH.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(SCRIPT_PATH)


def register_in_runtime_apps() -> None:
    """Choice читает Runtime\\apps.json и запускает скрипт сразу его exe — тогда он виден
    в «Запущенных» и закрывается вместе с Choice."""
    path = RUNTIME_DIR / "apps.json"
    try:
        apps = json.loads(path.read_text("utf-8")) if path.exists() else {}
    except Exception:
        return
    if not isinstance(apps, dict):
        return
    key, val = _script_key(), f"{OWN_EXE}.exe"
    norm = os.path.normcase(key.replace("\\", "/"))
    if any(os.path.normcase(str(k).replace("\\", "/")) == norm and v == val for k, v in apps.items()):
        return
    apps[key] = val
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(apps, ensure_ascii=False, indent=2), "utf-8")
    os.replace(tmp, path)


def _brand_exe(exe: Path) -> None:
    rcedit = next((p for p in (ROOT / "Data" / "rcedit-x64.exe", ROOT / "rcedit-x64.exe",
                               ROOT / "Tools" / "rcedit-x64.exe", RUNTIME_DIR / "rcedit-x64.exe")
                   if p.is_file()), None)
    if rcedit is None:
        return
    ico = DATA_DIR / "nicholas.ico"
    try:
        if not ico.exists():
            make_icon(256).pixmap(256, 256).save(str(ico), "ICO")
    except Exception:
        log.exception("иконка")
    args = [str(rcedit), str(exe), "--set-version-string", "FileDescription", "Николас",
            "--set-version-string", "ProductName", "Nicholas"]
    if ico.is_file():
        args += ["--set-icon", str(ico)]
    run_cmd(args, 60)


def ensure_own_exe() -> Path | None:
    exe = RUNTIME_DIR / f"{OWN_EXE}.exe"
    if exe.is_file():
        return exe
    pyw = RUNTIME_DIR / "pythonw.exe"
    if not pyw.is_file():
        return None
    try:
        shutil.copy2(pyw, exe)
    except OSError:
        log.exception("Не удалось создать %s", exe)
        return None
    _brand_exe(exe)
    return exe


# ── связь с Choice: закрываемся вместе с ним ──────────────────────────────
SYNCHRONIZE = 0x00100000
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32),
                ("th32ProcessID", ctypes.c_uint32), ("th32DefaultHeapID", ctypes.c_size_t),
                ("th32ModuleID", ctypes.c_uint32), ("cntThreads", ctypes.c_uint32),
                ("th32ParentProcessID", ctypes.c_uint32), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", ctypes.c_uint32), ("szExeFile", ctypes.c_wchar * 260)]


_K32 = None


def k32():
    global _K32
    if _K32 is None:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
        k.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
        k.Process32FirstW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
        k.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(PROCESSENTRY32W)]
        k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        k.OpenProcess.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        k.WaitForSingleObject.restype = ctypes.c_uint32
        k.GetProcessTimes.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
        _K32 = k
    return _K32


def _proc_ctime(h) -> int:
    c, x, kt, ut = (ctypes.c_ulonglong() for _ in range(4))
    return int(c.value) if k32().GetProcessTimes(h, ctypes.byref(c), ctypes.byref(x),
                                                 ctypes.byref(kt), ctypes.byref(ut)) else 0


def _pid_ctime(pid: int) -> int:
    h = k32().OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
    if not h:
        return 0
    try:
        return _proc_ctime(h)
    finally:
        k32().CloseHandle(h)


def launcher_in_ancestry(table: dict, start_pid: int, ctime_of, choice_pid: int = 0,
                         start_ctime: int = 0) -> tuple[int, int] | None:
    """Ищет Choice среди предков процесса.

    table: pid → (pid родителя, имя exe). Choice узнаётся по PID из переменной
    CHOICE_PID (её передаёт Choice.pyw, запущенный через python/pythonw) или по
    имени Choice.exe (старая сборка). Предок должен быть создан раньше потомка —
    иначе это чужой процесс, получивший освободившийся PID.
    """
    pid, child_ct, seen = start_pid, start_ctime, set()
    for _ in range(12):
        ppid = table.get(pid, (0, ""))[0]
        if not ppid or ppid in seen or ppid not in table:
            return None
        seen.add(ppid)
        pct = ctime_of(ppid)
        if not pct or (child_ct and pct > child_ct):
            return None
        if (choice_pid and ppid == choice_pid) or table[ppid][1].lower() == "choice.exe":
            return ppid, pct
        pid, child_ct = ppid, pct
    return None


def find_launcher_ancestor() -> tuple[int, int] | None:
    """Choice среди предков текущего процесса → (pid, время создания)."""
    if not IS_WIN:
        return None
    try:
        k = k32()
        snap = k.CreateToolhelp32Snapshot(0x2, 0)
        if not snap or snap == ctypes.c_void_p(-1).value:
            return None
        table = {}
        try:
            e = PROCESSENTRY32W()
            e.dwSize = ctypes.sizeof(e)
            ok = k.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                table[int(e.th32ProcessID)] = (int(e.th32ParentProcessID), e.szExeFile)
                ok = k.Process32NextW(snap, ctypes.byref(e))
        finally:
            k.CloseHandle(snap)
        try:
            choice_pid = int(os.environ.get("CHOICE_PID") or 0)
        except ValueError:
            choice_pid = 0
        return launcher_in_ancestry(table, os.getpid(), _pid_ctime, choice_pid,
                                    _pid_ctime(os.getpid()))
    except Exception:
        log.exception("поиск Choice")
    return None


def launcher_from_args(argv: list[str]) -> tuple[int, int] | None:
    for a in argv:
        if a.startswith("--launcher="):
            try:
                p, c = a.split("=", 1)[1].split(":")
                return int(p), int(c)
            except ValueError:
                return None
    return None


def launcher_arg(launcher: tuple[int, int] | None) -> list[str]:
    return [f"--launcher={launcher[0]}:{launcher[1]}"] if launcher else []


class LauncherWatch(QObject):
    """Держит дескриптор процесса Choice; когда тот завершается — сигнал gone."""
    gone = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.handle = None
        self.spec: tuple[int, int] | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._check)

    def attach(self, pid: int, ctime: int) -> bool:
        if not IS_WIN or not pid:
            return False
        h = k32().OpenProcess(SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION, 0, pid)
        if not h:
            return False
        real = _proc_ctime(h)
        if (ctime and real != ctime) or k32().WaitForSingleObject(h, 0) == 0:
            k32().CloseHandle(h)
            return False
        self.detach()
        self.handle, self.spec = h, (pid, real)
        self.timer.start(1500)
        return True

    def detach(self) -> None:
        self.timer.stop()
        if self.handle:
            k32().CloseHandle(self.handle)
        self.handle, self.spec = None, None

    def _check(self) -> None:
        if self.handle and k32().WaitForSingleObject(self.handle, 0) == 0:
            self.detach()
            self.gone.emit()


def relaunch_under_own_exe(launcher: tuple[int, int] | None) -> bool:
    """Свой exe → своё имя и значок в трее и Диспетчере задач (как у NP_Notes и др.)."""
    if not IS_WIN or getattr(sys, "frozen", False) or not running_from_runtime():
        return False
    try:
        register_in_runtime_apps()
    except Exception:
        log.exception("apps.json")
    if Path(sys.executable).stem.lower() == OWN_EXE.lower():
        return False
    exe = ensure_own_exe()
    if exe is None:
        return False
    args = [a for a in sys.argv[1:] if not a.startswith("--launcher=")]
    cmd = [str(exe), str(SCRIPT_PATH), *args, *launcher_arg(launcher)]
    for flags in (0x01000000, 0):        # сначала — выйти из Job Object лаунчера
        try:
            subprocess.Popen(cmd, cwd=str(Path.cwd()), close_fds=True, creationflags=flags)
            return True
        except OSError:
            continue
    return False


# ═══════════════════════════════════════════════════════════════════════════
#  Что происходит с компьютером (ctypes, без psutil)
# ═══════════════════════════════════════════════════════════════════════════
class _FILETIME(ctypes.Structure):
    _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]


class _MEMSTAT(ctypes.Structure):
    _fields_ = [("dwLength", ctypes.c_uint32), ("dwMemoryLoad", ctypes.c_uint32),
                ("ullTotalPhys", ctypes.c_uint64), ("ullAvailPhys", ctypes.c_uint64),
                ("ullTotalPageFile", ctypes.c_uint64), ("ullAvailPageFile", ctypes.c_uint64),
                ("ullTotalVirtual", ctypes.c_uint64), ("ullAvailVirtual", ctypes.c_uint64),
                ("ullAvailExtendedVirtual", ctypes.c_uint64)]


class _POWER(ctypes.Structure):
    _fields_ = [("ACLineStatus", ctypes.c_ubyte), ("BatteryFlag", ctypes.c_ubyte),
                ("BatteryLifePercent", ctypes.c_ubyte), ("SystemStatusFlag", ctypes.c_ubyte),
                ("BatteryLifeTime", ctypes.c_uint32), ("BatteryFullLifeTime", ctypes.c_uint32)]


class _LASTINPUT(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("dwTime", ctypes.c_uint32)]


class SysProbe:
    """Раз в секунду: процессор, память, питание, простой пользователя, полноэкранный режим."""

    def __init__(self):
        self.cpu = 0.0
        self.mem = 0.0
        self.on_ac: bool | None = None
        self.batt: int | None = None
        self.has_batt = False
        self.idle = 0.0
        self.busy = False
        self.cpu_hist: deque[float] = deque(maxlen=90)
        self._prev = None
        if IS_WIN:
            ctypes.windll.kernel32.GetTickCount.restype = ctypes.c_uint32

    def poll(self) -> None:
        if not IS_WIN:
            self.cpu_hist.append(self.cpu / 100)
            return
        k, u = ctypes.windll.kernel32, ctypes.windll.user32
        idle, kern, user = _FILETIME(), _FILETIME(), _FILETIME()
        if k.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(user)):
            cur = tuple((f.hi << 32) | f.lo for f in (idle, kern, user))
            if self._prev:
                di, dk, du = (c - p for c, p in zip(cur, self._prev))
                if dk + du > 0:
                    self.cpu = max(0.0, min(100.0, (dk + du - di) * 100.0 / (dk + du)))
            self._prev = cur
        ms = _MEMSTAT()
        ms.dwLength = ctypes.sizeof(ms)
        if k.GlobalMemoryStatusEx(ctypes.byref(ms)):
            self.mem = float(ms.dwMemoryLoad)
        ps = _POWER()
        if k.GetSystemPowerStatus(ctypes.byref(ps)):
            self.on_ac = {0: False, 1: True}.get(ps.ACLineStatus)
            self.has_batt = ps.BatteryFlag != 255 and not (ps.BatteryFlag & 128)
            self.batt = None if ps.BatteryLifePercent == 255 else int(ps.BatteryLifePercent)
        li = _LASTINPUT()
        li.cbSize = ctypes.sizeof(li)
        if u.GetLastInputInfo(ctypes.byref(li)):
            self.idle = ((k.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000.0
        st = ctypes.c_int(0)
        try:
            if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(st)) == 0:
                self.busy = st.value in (2, 3, 4)   # занят / полноэкранный D3D / презентация
        except Exception:
            self.busy = False
        self.cpu_hist.append(self.cpu / 100)

    def cpu_avg(self, secs: int = 15) -> float:
        h = list(self.cpu_hist)[-secs:]
        return 100 * sum(h) / len(h) if h else 0.0


# ═══════════════════════════════════════════════════════════════════════════
#  Внешность Николаса — векторная отрисовка (координаты: (0,0) — между ступнями,
#  y вверх отрицательный, рост ≈ 130 единиц при масштабе 1)
# ═══════════════════════════════════════════════════════════════════════════
SKIN, SKIN_SH = "#f0c8a8", "#d6a583"
HAIR, HAIR_GREY = "#3b2f27", "#a29b92"
BEARD = "#4a3b30"
SUIT, SUIT_D, SUIT_L = "#2e3a52", "#222b3d", "#3a4864"
SHIRT, TIE, TIE_D = "#f4f6f8", "#a3243b", "#7a1a2b"
PANTS, SHOE = "#262d3d", "#151515"
LAPTOP, LAPTOP_D, LAPTOP_L = "#15181d", "#0a0c0f", "#2b313a"     # чёрный корпус NPCore
LAPTOP_RIM = "#56606e"                    # светлая кромка — чтобы чёрный ноутбук читался на тёмных обоях
GLASSES = "#1b1b1b"
MUG, COFFEE = "#f2efe9", "#5a3a22"
SWEATER, SWEATER_D = "#4a6385", "#34485f"
HOME, HOME_D = "#605775", "#413a52"   # мягкий домашний свитер в ночном режиме
SHIRT_B, SHIRT_D = "#eef3f8", "#c4cfdb"
PANTS_D = "#1b2130"
PANTS_RIM = "#4a5672"          # светлый контур брюк — чтобы ноги читались на тёмной панели задач
SIT_DROP = 34.0                # насколько опускается корпус, когда сидит на полу (таз — на полу)
PAPER, PAPER_D = "#ece8de", "#b9b3a6"
P_ACCENT, P_CYAN, P_RED = "#4ade80", "#22d3ee", "#f87171"
HOOD, HOOD_D, HOOD_L = "#3d5a52", "#2a3f39", "#55786d"           # домашнее худи (ночной режим)
SWEATS, SWEATS_D, SWEATS_RIM = "#5d6472", "#4a505d", "#828ba0"   # серые спортивные штаны
SLIPPER, SLIPPER_L = "#6e4234", "#a8775f"                        # войлочные тапочки
BEANIE, BEANIE_D = "#384152", "#262d3a"                          # вязаная шапка в мороз
LAP_W, LAP_H, LAP_T = 25.0, 18.6, 2.6     # закрытый ноутбук-«коробка»: ширина, глубина, толщина
                                          # (стоя на камеру выглядит как _draw_laptop_closed: 25 × 18.4)
LAP_TOTAL = 18.4                          # стоя: от верхнего края до низа корпуса (как в _draw_laptop_closed)
_CAM_ELEV = math.radians(20.0)            # камера чуть сверху: лежащий ноутбук виден крышкой вверх
GROUND_X = -44.0                          # где лежит ноутбук на полу (слева от него)


@dataclass
class Pose:
    facing: int = 1                      # 1 — смотрит вправо, -1 — влево
    turn: float | None = None            # поворот головы −1…1 (плавно); None — как facing
    bob: float = 0.0                     # смещение корпуса по y (вниз — плюс)
    sit: bool = False
    walk: float | None = None            # фаза шага, рад
    hands: tuple = ((-23.5, -49.0), (23.5, -49.0))   # цели кистей (левая, правая)
    hand_shape: tuple = ("rest", "rest")              # rest | open | fist | point | thumb
    elbows: tuple | None = None                       # сгиб локтей (−1…1); None — выбрать по позе
    cup_tilt: float = 0.0                             # чашка наклонена к губам (0…1)
    tie_tug: tuple = (0.0, 0.0, 0.0)                  # узел галстука сдвинут: dx, dy, градусы
    coat_lift: float = 0.0                            # инерция пол пиджака
    laptop_sway: float = 0.0                          # инерция закрытого ноутбука; открытый стабилен
    sparks: tuple = (0.0, 0.0)                        # вспышки у кистей (щелчок, хруст пальцами)
    squeeze: float = 1.0                              # сжатие по ширине — поворот профиль ↔ анфас
    yaw: float = 0.0                                  # поворот всей фигуры вокруг вертикали, рад (+ — лицом вправо)
    lap_fly: tuple | None = None                      # ноутбук в движении: x, y (верх-центр), поворот
    prop_k: float = 1.0                               # газета разворачивается (0…1)
    seat_drop: float = 0.0                            # садится/встаёт: на сколько опущен таз (вне пружин)
    seat_morph: tuple | None = None                   # ("sit"|"edge", 0…1): ноги перетекают из приседа
    laptop: str = "none"                 # none | under | open | show | open_walk | hand_l | hand_r | ground
    cup: float = -1.0                    # -1 — нет; 0 — держит; 1 — у рта
    head_tilt: float = 0.0
    eyes: str = "open"                   # open | closed | half | happy | wide
    look: tuple = (0.0, 0.0)             # смещение зрачков (-1..1)
    brows: str = "neutral"               # neutral | raised | worried | angry | relaxed | focus
    mouth: str = "smile"                 # smile | neutral | grin | frown | o | yawn | flat
    tie_loose: bool = False
    sweat: float = 0.0
    blush: float = 0.0
    glasses_slip: float = 0.0
    dangle: float | None = None          # угол раскачивания, когда несут
    squash: float = 0.0
    glow: float = 0.0                    # подсветка лица экраном ноутбука
    shake: float = 0.0
    t: float = 0.0
    fx: tuple = ()                       # эффекты: zzz, notes, heart, bang, think
    puff: float = -1.0                   # облачко пыли при приземлении, 0..1
    chart: tuple = ()                    # точки графика для экрана в режиме show
    side: bool = False                   # вид в профиль (ходьба, бег, прыжок)
    leap: bool = False                   # в прыжке: ноги поджаты
    run: bool = False                    # бег (погоня за курсором)
    sit_edge: bool = False               # сидит на краю окна, ноги свисают
    head_drop: float = 0.0               # голова опущена (уснул за ноутбуком)
    prop: str = ""                       # newspaper | phone | note
    peek: float = 0.0                    # газета опущена (0..1) — выглядывает
    outfit: str = "suit"                 # suit | sweater | shirt
    hat: str = ""                        # santa | party
    scarf: bool = False
    tie: str = "classic"                 # classic | halloween
    air: bool = False                    # в воздухе — без тени
    lean: bool = False                   # стоит спиной к окну, опираясь на него ногой
    glasses_tilt: float = 0.0            # очки перекосились (после падения), градусы
    umbrella: bool = False               # спускается на зонтике
    hip_x: float = 0.0                   # таз смещён вбок (перенос веса в танце)
    body_tilt: float = 0.0               # корпус наклонён вокруг таза, градусы
    feet: tuple | None = None            # ((x, y), (x, y)) — ступни стоят не на месте; колени сгибаются
    grip: tuple = (False, False)         # кисть держит открытый ноутбук снаружи (видна поверх крышки)
    tie_swing: float = 0.0               # инерция: галстук качается маятником, градусы
    tie_lift: float = 0.0                # …и задирается встречным воздухом в полёте (0…1)
    flare: float = 0.0                   # полы пиджака / худи разлетаются (0…1)
    scarf_swing: float = 0.0             # конец шарфа, градусы
    slippers: bool = False               # ночью — в тапочках
    snow: float = 0.0                    # снежинки на плечах (0…1) — пришёл с мороза
    point_at: tuple | None = None        # куда показывает палец (координаты фигуры) — на курсор


def _pen(c, w, cap=Qt.PenCapStyle.RoundCap):
    pen = QPen(c if isinstance(c, QColor) else QColor(c), w)
    pen.setCapStyle(cap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return pen


class _Bend:
    """Объём при повороте. Всё, что рисуется через этот объект, считается лежащим на поверхности тела
    (эллипсоид: полуоси a — в ширину, b — в глубину, ry — по высоте с центром yc; без ry — цилиндр),
    и тело повёрнуто вокруг вертикали на угол yaw. Нос, очки, галстук «уезжают» по кругу к краю,
    а края остаются на месте — вместо плоского сжатия картинки. Что ушло за край, прижимается к силуэту."""

    _FINE = QTransform.fromScale(4.0, 4.0)      # кривые дробятся мельче: рисунок мелкий, а изгиб — сильный

    def __init__(self, p: QPainter, yaw: float, a: float, b: float, yc: float | None = None,
                 ry: float | None = None) -> None:
        self.p = p
        self.c, self.s = math.cos(yaw), math.sin(yaw)
        self.a, self.b, self.yc, self.ry = a, b, yc, ry
        self.base = QTransform(p.transform())
        self.inv = self.base.inverted()[0]

    def __getattr__(self, name):                 # перо, кисть, save/restore, translate… — у настоящего painter
        return getattr(self.p, name)

    def x(self, x: float, y: float) -> float:
        """Куда уезжает точка (x, y) рисунка «анфас» после поворота."""
        k = 1.0
        if self.ry:
            d = (y - self.yc) / self.ry
            k = math.sqrt(max(0.0, 1.0 - d * d))
        ay, by = self.a * k, self.b * k
        if ay < 1e-6:
            return x * self.c
        sil = math.hypot(ay * self.c, by * self.s)
        u = x / ay
        if abs(u) >= 1.0:                        # за краем (уши, дужки очков) — на «экваторе», глубина 0
            hidden = (x > 0) == (self.s > 0)
            return math.copysign(sil, self.s) if hidden and abs(self.s) > 1e-6 else x * self.c
        z = by * math.sqrt(1.0 - u * u)
        if -x * self.s / (ay * ay) + z * self.c / (by * by) < 0.0:      # отвернулось от зрителя
            return math.copysign(sil, self.s)
        return max(-sil, min(sil, x * self.c + z * self.s))

    def warp(self, path: QPainterPath) -> QPainterPath:
        """Контур в координатах кадра → изогнутый контур в координатах базы."""
        rel = self.p.transform() * self.inv
        out = QPainterPath()
        out.setFillRule(path.fillRule())
        for poly in path.toSubpathPolygons(rel * self._FINE):
            pts = [(q.x() * 0.25, q.y() * 0.25) for q in poly]
            if not pts:
                continue
            closed = len(pts) > 2 and abs(pts[0][0] - pts[-1][0]) < 1e-3 and abs(pts[0][1] - pts[-1][1]) < 1e-3
            x0, y0 = pts[0]
            out.moveTo(self.x(x0, y0), y0)
            for x1, y1 in pts[1:]:
                n = int(math.hypot(x1 - x0, y1 - y0) / 1.6)        # прямые тоже гнутся
                for j in range(1, n + 1):
                    t = j / (n + 1)
                    xx, yy = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
                    out.lineTo(self.x(xx, yy), yy)
                out.lineTo(self.x(x1, y1), y1)
                x0, y0 = x1, y1
            if closed:
                out.closeSubpath()
        return out

    def _put(self, path: QPainterPath, mode: str = "draw", pen: QPen | None = None) -> None:
        w = self.warp(path)
        p = self.p
        p.save()
        p.setTransform(self.base)
        if mode == "stroke":
            p.strokePath(w, pen)
        elif mode == "line":
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(w)
        else:
            p.drawPath(w)
        p.restore()

    def drawPath(self, path: QPainterPath) -> None:
        self._put(path)

    def strokePath(self, path: QPainterPath, pen: QPen) -> None:
        self._put(path, "stroke", pen)

    def drawEllipse(self, *a) -> None:
        path = QPainterPath()
        path.addEllipse(*a)
        self._put(path)

    def drawRoundedRect(self, r: QRectF, rx: float, ry: float) -> None:
        path = QPainterPath()
        path.addRoundedRect(r, rx, ry)
        self._put(path)

    def drawRect(self, r: QRectF) -> None:
        path = QPainterPath()
        path.addRect(r)
        self._put(path)

    def drawLine(self, a: QPointF, b: QPointF) -> None:
        path = QPainterPath(a)
        path.lineTo(b)
        self._put(path, "line")

    def drawArc(self, r: QRectF, start: int, span: int) -> None:
        path = QPainterPath()
        path.arcMoveTo(r, start / 16.0)
        path.arcTo(r, start / 16.0, span / 16.0)
        self._put(path, "line")

    def drawChord(self, r: QRectF, start: int, span: int) -> None:
        path = QPainterPath()
        path.arcMoveTo(r, start / 16.0)
        path.arcTo(r, start / 16.0, span / 16.0)
        path.closeSubpath()
        self._put(path)

    def drawPoint(self, pt: QPointF) -> None:
        q = (self.p.transform() * self.inv).map(QPointF(pt))
        p = self.p
        p.save()
        p.setTransform(self.base)
        p.drawPoint(QPointF(self.x(q.x(), q.y()), q.y()))
        p.restore()


_LAYERS: dict[int, QImage] = {}


def paint_with_opacity(widget: QWidget, opacity: float, draw) -> None:
    """Нарисовать окно целиком с прозрачностью. Сначала — в слой без прозрачности, потом слой —
    с нужной прозрачностью: иначе рука просвечивала бы сквозь пиджак, а фон облачка — сквозь текст."""
    try:
        op = 1.0 if opacity is None else max(0.05, min(1.0, float(opacity)))
    except (TypeError, ValueError):
        op = 1.0
    p = QPainter(widget)
    try:                       # painter закрывается всегда: зависший painter оставляет «шлейфы» в окне
        if op >= 0.995:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            draw(p)
            return
        dpr = widget.devicePixelRatioF()
        w, h = max(1, round(widget.width() * dpr)), max(1, round(widget.height() * dpr))
        img = _LAYERS.get(id(widget))
        if img is None or img.width() != w or img.height() != h:
            img = _LAYERS[id(widget)] = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        img.setDevicePixelRatio(dpr)
        img.fill(Qt.GlobalColor.transparent)
        q = QPainter(img)
        try:
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            draw(q)
        finally:
            q.end()
        p.setOpacity(op)
        p.drawImage(0, 0, img)
    finally:
        p.end()


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _palette(pose: Pose) -> dict:
    """Цвета корпуса и рукавов под наряд."""
    if pose.outfit == "home":                       # ночью: мягкое домашнее худи
        return {"body": HOOD, "body_d": HOOD_D, "sleeve": HOOD, "sleeve_d": HOOD_D,
                "lapels": False, "tie": False, "rolled": False}
    if pose.outfit == "sweater":
        return {"body": SWEATER, "body_d": SWEATER_D, "sleeve": SWEATER, "sleeve_d": SWEATER_D,
                "lapels": False, "tie": False, "rolled": False}
    if pose.outfit == "shirt":
        return {"body": SHIRT_B, "body_d": SHIRT_D, "sleeve": SHIRT_B, "sleeve_d": SHIRT_D,
                "lapels": False, "tie": True, "rolled": True}
    return {"body": SUIT, "body_d": SUIT_D, "sleeve": SUIT, "sleeve_d": SUIT_D,
            "lapels": True, "tie": True, "rolled": False}


def _tie_colors(pose: Pose) -> tuple[str, str]:
    return ("#f97316", "#1f1f1f") if pose.tie == "halloween" else (TIE, TIE_D)


def _legwear(pose: Pose) -> tuple[str, str, str, str]:
    """Брюки (цвет, тень, светлый контур) и обувь: ночью — серые треники и войлочные тапочки."""
    if pose.outfit == "home" or pose.slippers:
        return SWEATS, SWEATS_D, SWEATS_RIM, SLIPPER
    return PANTS, PANTS_D, PANTS_RIM, SHOE


def _ik(sx, sy, tx, ty, l1, l2, bend):
    """Двухзвенная рука: плечо (sx,sy) → цель (tx,ty). Возвращает (локоть, кисть)."""
    dx, dy = tx - sx, ty - sy
    d = math.hypot(dx, dy) or 0.001
    d2 = max(abs(l1 - l2) + 0.01, min(l1 + l2 - 0.01, d))
    ux, uy = dx / d, dy / d
    hx, hy = sx + ux * d2, sy + uy * d2
    a = math.atan2(uy, ux)
    cb = max(-1.0, min(1.0, (l1 * l1 + d2 * d2 - l2 * l2) / (2 * l1 * d2)))
    ang = a + bend * math.acos(cb)
    return (sx + math.cos(ang) * l1, sy + math.sin(ang) * l1), (hx, hy)


ARM_SH_Y, ARM_L1, ARM_L2 = -81.0, 18.0, 17.0


def elbow_score(side: int, target: tuple, bend: int) -> float:
    """Насколько естественен локоть: вниз и наружу — хорошо, вверх и к голове — плохо."""
    sx = side * 20.5
    (ex, ey), _h = _ik(sx, ARM_SH_Y, target[0], target[1], ARM_L1, ARM_L2, bend)
    return ((ex - sx) * side * 0.6 + (ey - ARM_SH_Y)) / ARM_L1


def natural_bend(side: int, target: tuple, current: int | None = None, margin: float = 0.25) -> int:
    """Сгиб локтя для кисти в target. С current — с запасом, чтобы локоть не перещёлкивал туда-сюда."""
    a, b = elbow_score(side, target, 1), elbow_score(side, target, -1)
    best = 1 if a >= b else -1
    if current in (1, -1) and current != best:
        cur_s, best_s = (a, b) if current == 1 else (b, a)
        if best_s - cur_s < margin:
            return current
    return best


def _squat_joints(side: int, hip_y: float) -> tuple:
    """Суставы приседа (как ноги с коленями в _draw_legs при ступнях на ±15)."""
    hip = (side * 7.0, hip_y)
    foot = (side * 15.0, -5.0)
    knee, _f = _ik(hip[0], hip[1], foot[0], foot[1], 19.05, 19.05, -side)
    mx, my = (hip[0] + foot[0]) / 2, (hip[1] + foot[1]) / 2
    return hip, (mx + (knee[0] - mx) * 0.55, my + (knee[1] - my) * 0.55), foot


def _draw_legs_morph(p: QPainter, pose: Pose, hip_y: float) -> None:
    """Ноги между приседом и «по-турецки» / свесив с окна: суставы плавно переезжают."""
    PANTS, PANTS_D, PANTS_RIM, SHOE = _legwear(pose)          # noqa: N806 — ночью треники и тапочки
    kind, m = pose.seat_morph
    e = m * m * (3 - 2 * m)
    lp = lambda a, b: (a[0] + (b[0] - a[0]) * e, a[1] + (b[1] - a[1]) * e)   # noqa: E731
    squat_hip_y = -43.0 + (SIT_DROP * 0.85 if kind == "sit" else 41.0 * 0.55)
    for side in ((1, -1) if kind == "sit" else (-1, 1)):
        sh, sk, sf = _squat_joints(side, squat_hip_y)
        if kind == "sit":
            th, tk = (side * 8.5, -43.0 + SIT_DROP), (side * 26.0, -8.5)
            tf, tc = (-side * 9.0, -5.5 if side > 0 else -4.0), (side * 10.0, -2.5)
        else:
            th, tk = (side * 8.0, -2.0), (side * 9.0, 3.0)
            tf, tc = (side * 9.5, 27.0), (side * 9.2, 15.0)
        hip, knee, foot = (sh[0] + (th[0] - sh[0]) * e, hip_y), lp(sk, tk), lp(sf, tf)
        ctrl = lp(((sk[0] + sf[0]) / 2, (sk[1] + sf[1]) / 2), tc)
        thigh = QPainterPath(QPointF(*hip))
        thigh.lineTo(*knee)
        shin = QPainterPath(QPointF(*knee))
        shin.quadTo(QPointF(*ctrl), QPointF(*foot))
        for path, w in ((thigh, 12.2), (shin, 11.5)):
            p.strokePath(path, _pen(PANTS_RIM, w + 2.0))
            p.strokePath(path, _pen(PANTS if side < 0 else PANTS_D, w))
        p.save()
        p.translate(*foot)
        p.rotate(-side * 25.0 * e if kind == "sit" else 0.0)
        p.setPen(_pen(_c("#2b2b2b"), 1))
        p.setBrush(_c(SHOE))
        p.drawRoundedRect(QRectF(-7.5, -3.5, 15, 7.5), 3.6, 3.6)
        p.restore()
        if kind == "edge" and e > 0.4:                 # колено к зрителю проявляется
            p.setPen(_pen(_c(SUIT_D if pose.outfit == "suit" else PANTS_D, (e - 0.4) / 0.6), 0.8))
            p.setBrush(_c(PANTS, (e - 0.4) / 0.6))
            p.drawEllipse(QPointF(knee[0], knee[1] - 2.5), 7.2, 6)


def _draw_legs(p: QPainter, pose: Pose, hip_y: float) -> None:
    PANTS, PANTS_D, PANTS_RIM, SHOE = _legwear(pose)          # noqa: N806 — ночью треники и тапочки
    if pose.seat_morph is not None:
        _draw_legs_morph(p, pose, hip_y)
        return
    if pose.sit_edge:
        # сидит на краю окна: бёдра на кромке (y≈0), голени свисают вниз
        for i, side in enumerate((-1, 1)):
            sw = math.sin(pose.t * 2.6 + i * math.pi)
            knee = QPointF(side * 9, 3)
            foot = QPointF(side * 9.5, 27 + sw * 2.5)
            shin = QPainterPath(knee)
            shin.lineTo(foot)
            p.strokePath(shin, _pen(PANTS_D, 11))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(SHOE))
            p.drawEllipse(QRectF(foot.x() - 6.5, foot.y() - 1 - sw * 1.2, 13, 8 + sw * 1.5))
            p.setPen(_pen(_c(SUIT_D if pose.outfit == "suit" else PANTS_D), 0.8))
            p.setBrush(_c(PANTS))
            p.drawEllipse(QPointF(knee.x(), knee.y() - 2.5), 7.2, 6)   # колено к зрителю
            p.setPen(_pen(_c("#ffffff", 0.16), 1.2))
            p.drawArc(QRectF(knee.x() - 5, knee.y() - 7.5, 10, 8), 30 * 16, 120 * 16)
        p.setPen(_pen(_c("#000000", 0.25), 1.2))                     # складка на сгибе
        p.drawLine(QPointF(-16, 2.5), QPointF(16, 2.5))
        return
    if pose.sit:
        # по-турецки: таз на полу, колени разведены и почти лежат, голени скрещены перед собой.
        # Сначала правая нога (её голень уходит назад), потом левая — её голень впереди.
        hy = hip_y
        for side in (1, -1):
            hip = QPointF(side * 8.5, hy)
            knee = QPointF(side * 26, -8.5)
            foot = QPointF(-side * 9, -5.5 if side > 0 else -4.0)
            thigh = QPainterPath(hip)
            thigh.lineTo(knee)
            shin = QPainterPath(knee)
            shin.quadTo(QPointF(side * 10, -2.5), foot)
            for path, w in ((thigh, 12.5), (shin, 11.0)):
                p.strokePath(path, _pen(PANTS_RIM, w + 2.4))
                p.strokePath(path, _pen(PANTS if side < 0 else PANTS_D, w))
            # стопа: подошвой к зрителю, носком вверх-наружу
            p.save()
            p.translate(foot)
            p.rotate(-side * 25)
            p.setPen(_pen(_c("#2b2b2b"), 1))
            p.setBrush(_c(SHOE))
            p.drawEllipse(QRectF(-7.5, -4, 15, 8))
            p.setBrush(_c("#3a3a3a"))
            p.drawEllipse(QRectF(-5, -2.2, 10, 4.4))
            p.restore()
        # складка на колене сверху — объём
        p.setPen(_pen(_c("#ffffff", 0.14), 1.2))
        for side in (-1, 1):
            p.drawArc(QRectF(side * 26 - 6, -15, 12, 9), 30 * 16, 120 * 16)
        return
    if pose.feet is not None:
        # ноги с коленями: таз может уйти вбок и опуститься, ступни стоят где сказано
        for i, side in enumerate((-1, 1)):
            hip = (side * 7 + pose.hip_x, hip_y)
            foot = pose.feet[i]
            knee, _f = _ik(hip[0], hip[1], foot[0], foot[1], 19.05, 19.05, -side)
            mx, my = (hip[0] + foot[0]) / 2, (hip[1] + foot[1]) / 2
            knee = (mx + (knee[0] - mx) * 0.55, my + (knee[1] - my) * 0.55)   # колени — вперёд, к зрителю
            path = QPainterPath(QPointF(*hip))
            path.lineTo(*knee)
            path.lineTo(*foot)
            p.strokePath(path, _pen(PANTS_RIM, 13.6))
            p.strokePath(path, _pen(PANTS if side < 0 else PANTS_D, 12))
            p.setPen(_pen(_c("#ffffff", 0.13), 1.1))
            p.drawPoint(QPointF(knee[0] - side * 1.5, knee[1]))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c(SHOE))
            heel = max(0.0, -5 - foot[1])          # ступня оторвана от пола — носок вниз
            p.save()
            p.translate(foot[0] + side * 1.5, foot[1])
            p.rotate(side * min(10.0, heel * 3))
            p.drawRoundedRect(QRectF(-8, -3, 15, 7), 3.5, 3.5)
            p.setBrush(_c("#ffffff", 0.12))
            p.drawEllipse(QRectF(-4, -2, 6, 2))
            p.restore()
        return
    lift = (0.0, 0.0)
    if pose.walk is not None:
        s = math.sin(pose.walk)
        lift = (max(0.0, s) * 6, max(0.0, -s) * 6)
    for i, side in enumerate((-1, 1)):
        sway = 0.0
        if pose.dangle is not None:
            sway = math.sin(pose.t * 5 + i) * 2
        hip = QPointF(side * 7, hip_y)
        foot = QPointF(side * 8 + sway, -5 - lift[i])
        path = QPainterPath(hip)
        path.lineTo(foot)
        p.strokePath(path, _pen(PANTS, 12, Qt.PenCapStyle.FlatCap))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(SHOE))
        p.drawRoundedRect(QRectF(foot.x() - 8 + side * 1.5, foot.y() - 3, 15, 7), 3.5, 3.5)
        p.setBrush(_c("#ffffff", 0.12))
        p.drawEllipse(QRectF(foot.x() - 4 + side * 1.5, foot.y() - 2, 6, 2))


def _draw_hoodie(p: QPainter, pose: Pose) -> None:
    """Домашнее худи: капюшон за шеей, шнурки, карман-«кенгуру», резинка внизу."""
    p.setPen(_pen(_c(HOOD_D), 1.0))                     # капюшон лежит на плечах за шеей
    p.setBrush(_c(HOOD_L))
    hood = QPainterPath(QPointF(-13.5, -86.5))
    hood.cubicTo(-12, -93, 12, -93, 13.5, -86.5)
    hood.cubicTo(8, -89.5, -8, -89.5, -13.5, -86.5)
    p.drawPath(hood)
    p.setBrush(_c(HOOD_D))                               # вырез у шеи
    p.drawChord(QRectF(-7.5, -90, 15, 8), 200 * 16, 140 * 16)
    p.setPen(_pen(_c("#e8e1d3"), 1.0))                  # шнурки с наконечниками
    sw = math.sin(pose.t * 1.3) * 0.6 + pose.tie_swing * 0.05
    for side in (-1, 1):
        p.drawLine(QPointF(side * 3.2, -85.5), QPointF(side * 3.8 + sw, -73.0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#c9c1b2"))
    for side in (-1, 1):
        p.drawRoundedRect(QRectF(side * 3.8 + sw - 0.8, -73.5, 1.6, 2.6), 0.6, 0.6)
    pocket = QPainterPath(QPointF(-12.5, -59))          # карман-«кенгуру»
    pocket.lineTo(12.5, -59)
    pocket.lineTo(15.5, -46.5)
    pocket.lineTo(-15.5, -46.5)
    pocket.closeSubpath()
    p.setPen(_pen(_c(HOOD_D), 0.9))
    p.setBrush(_c(HOOD_L, 0.55))
    p.drawPath(pocket)
    p.setPen(_pen(_c(HOOD_D), 0.9))
    for k in range(9):                                   # резинка по низу
        x = -18 + k * 4.5
        p.drawLine(QPointF(x, -45.5), QPointF(x, -41.5))


def _draw_snow_shoulders(p: QPainter, pose: Pose) -> None:
    """Пришёл с мороза: снежинки на плечах (тают, пока он их стряхивает)."""
    if pose.snow <= 0.02:
        return
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff", 0.92 * min(1.0, pose.snow)))
    for (x, y, r) in ((-21.0, -82.5, 1.7), (-17.5, -85.2, 2.1), (-12.5, -86.4, 1.6), (12.0, -86.4, 1.7),
                      (16.8, -85.4, 2.2), (21.0, -82.8, 1.5), (-19.5, -78.0, 1.2), (19.8, -77.5, 1.1)):
        p.drawEllipse(QPointF(x, y), r * (0.6 + 0.4 * min(1.0, pose.snow)), r * 0.8)


def _draw_torso(p: QPainter, pose: Pose) -> None:
    jacket = QPainterPath(QPointF(-12, -86))
    jacket.lineTo(12, -86)
    jacket.quadTo(22, -84, 23, -76)
    jacket.lineTo(21, -42)
    jacket.quadTo(0, -37, -21, -42)
    jacket.lineTo(-23, -76)
    jacket.quadTo(-22, -84, -12, -86)
    pal = _palette(pose)
    p.setPen(_pen(pal["body_d"], 1.2))
    p.setBrush(_c(pal["body"]))
    p.drawPath(jacket)
    if pose.outfit == "suit" and pose.coat_lift > 0.04:
        # Небольшой отворот пол пиджака после приземления, не затрагивает руки.
        k = min(1.0, pose.coat_lift)
        p.setPen(_pen(_c(SUIT_D, 0.7), 0.8))
        p.setBrush(_c(SUIT_L))
        for side in (-1, 1):
            flap = QPainterPath(QPointF(side * 17, -52))
            flap.lineTo(side * (23 + 5 * k), -41 - 5 * k)
            flap.lineTo(side * 15, -43)
            flap.closeSubpath()
            p.drawPath(flap)
    if pose.outfit == "home":
        _draw_hoodie(p, pose)
        return
    if pose.outfit == "sweater":
        # вязаная резинка внизу, воротник рубашки у шеи
        p.setPen(_pen(_c(SWEATER_D), 0.9))
        for k in range(9):
            x = -18 + k * 4.5
            p.drawLine(QPointF(x, -46), QPointF(x, -41.5))
        p.setPen(_pen(_c(SWEATER_D), 1.6))
        p.drawArc(QRectF(-8, -90, 16, 9), 200 * 16, 140 * 16)
        p.setPen(_pen(_c("#c9ced6"), 0.8))
        p.setBrush(_c(SHIRT))
        for side in (-1, 1):
            col_ = QPainterPath(QPointF(side * 1, -86))
            col_.lineTo(side * 7.5, -87)
            col_.lineTo(side * 4.5, -81.5)
            col_.closeSubpath()
            p.drawPath(col_)
        return
    if pose.outfit == "shirt":
        # без пиджака: планка с пуговицами, ремень
        p.setPen(_pen(_c(SHIRT_D), 0.9))
        p.drawLine(QPointF(0.5, -60), QPointF(0.5, -45))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#9aa6b4"))
        for by in (-55, -49):
            p.drawEllipse(QPointF(0.5, by), 0.9, 0.9)
        p.setBrush(_c("#3a2a20"))
        p.drawRect(QRectF(-20.5, -45, 41, 4))
        p.setBrush(_c("#c9a24a"))
        p.drawRoundedRect(QRectF(-2.2, -45.3, 4.4, 4.6), 0.8, 0.8)
    # рубашка
    shirt = QPainterPath(QPointF(-7.5, -86))
    shirt.lineTo(7.5, -86)
    shirt.lineTo(0, -60)
    shirt.closeSubpath()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(SHIRT))
    p.drawPath(shirt)
    flying_tie = pose.tie_lift > 0.35                   # в падении галстук задирается поверх лацкана
    if not flying_tie:
        _draw_tie_front(p, pose)
    if pose.tie_loose:     # расстёгнутый воротник
        p.setPen(_pen(_c("#c9ced6"), 1))
        p.drawLine(QPointF(-1, -86), QPointF(-4, -81))
        p.drawLine(QPointF(1, -86), QPointF(4, -81))
    if not pal["lapels"]:
        if flying_tie:
            _draw_tie_front(p, pose)
        return
    # лацканы
    for side in (-1, 1):
        lap = QPainterPath(QPointF(side * 7.5, -86))
        lap.lineTo(side * 13, -82)
        lap.lineTo(side * 9, -74)
        lap.lineTo(side * 11, -71)
        lap.lineTo(0.5 * side, -59)
        lap.closeSubpath()
        p.setPen(_pen(_c(SUIT_D), 0.8))
        p.setBrush(_c(SUIT_L))
        p.drawPath(lap)
    # платок в нагрудном кармане, пуговицы, шлица
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(SHIRT))
    sq = QPainterPath(QPointF(-17, -70))
    sq.lineTo(-11, -70)
    sq.lineTo(-13, -73.5)
    sq.lineTo(-15, -71.5)
    sq.closeSubpath()
    p.drawPath(sq)
    p.setPen(_pen(_c(SUIT_D), 1))
    p.drawLine(QPointF(-18, -69.6), QPointF(-10, -69.6))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#151a24"))
    for by in (-53, -46):
        p.drawEllipse(QPointF(1.2, by), 1.3, 1.3)
    p.setPen(_pen(_c(SUIT_D), 0.9))
    p.drawLine(QPointF(0.5, -59), QPointF(1, -39))
    if flying_tie:
        _draw_tie_front(p, pose)


def _tie_blade_angle(pose: Pose) -> float:
    """Угол «лопасти» галстука от узла: маятник (инерция) плюс встречный воздух в падении."""
    lift = max(0.0, min(1.0, pose.tie_lift))
    side = 1.0 if pose.tie_swing >= 0 else -1.0
    flutter = math.sin(pose.t * 23.0) * 9.0 + math.sin(pose.t * 37.0) * 4.0
    return pose.tie_swing * (1.0 - lift) + lift * side * (150.0 + flutter)


def _draw_tie_front(p: QPainter, pose: Pose) -> None:
    kx, ky, rot = (1.5, 5.0, 9.0) if pose.tie_loose else (0.0, 0.0, 0.0)
    kx, ky, rot = kx + pose.tie_tug[0], ky + pose.tie_tug[1], rot + pose.tie_tug[2]
    tie_c, tie_d = _tie_colors(pose)
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.translate(kx, -83 + ky)
    p.rotate(rot)
    knot = QPainterPath(QPointF(-3.2, -2))
    knot.lineTo(3.2, -2)
    knot.lineTo(2.2, 3)
    knot.lineTo(-2.2, 3)
    knot.closeSubpath()
    p.save()
    p.translate(0, 2.6)                                 # лопасть качается вокруг узла
    p.rotate(_tie_blade_angle(pose))
    p.translate(0, -2.6)
    blade = QPainterPath(QPointF(-2.2, 3))
    blade.lineTo(2.2, 3)
    blade.lineTo(4.2, 19 - ky)
    blade.lineTo(0, 24 - ky)
    blade.lineTo(-4.2, 19 - ky)
    blade.closeSubpath()
    p.setBrush(_c(tie_c))
    p.drawPath(blade)
    p.setPen(_pen(_c(tie_d, 0.7 if pose.tie != "halloween" else 1.0), 0.8 if pose.tie != "halloween" else 1.6))
    for k in range(3):
        p.drawLine(QPointF(-2.5, 7 + k * 5), QPointF(2.5, 4 + k * 5))
    p.restore()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(tie_d))
    p.drawPath(knot)
    p.restore()


def _draw_head(p: QPainter, pose: Pose) -> None:
    if abs(pose.yaw) > 1e-3:                     # поворачивается — голова объёмная
        _draw_head_yaw(p, pose)
        return
    f = pose.turn if pose.turn is not None else pose.facing
    fx = 1.6 * f
    p.save()
    p.translate(0, -88)
    p.rotate(pose.head_tilt)
    p.translate(0, 88)
    # шея
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(SKIN_SH))
    p.drawRoundedRect(QRectF(-5, -93, 10, 9), 2, 2)
    # уши
    p.setBrush(_c(SKIN_SH))
    for side in (-1, 1):
        p.drawEllipse(QPointF(fx + side * 17.6, -107), 3.6, 5.2)
    # лицо
    face = QRectF(fx - 17.5, -127, 35, 40)
    p.setPen(_pen(_c(SKIN_SH), 0.8))
    p.setBrush(_c(SKIN))
    p.drawEllipse(face)
    # подсветка экраном
    if pose.glow > 0:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(P_CYAN, 0.10 * pose.glow))
        p.drawEllipse(face.adjusted(2, 10, -2, 0))
    # борода (аккуратная, с проседью)
    beard = QPainterPath(QPointF(fx - 16.8, -104))
    beard.cubicTo(fx - 17, -94, fx - 9, -86.2, fx, -86.2)
    beard.cubicTo(fx + 9, -86.2, fx + 17, -94, fx + 16.8, -104)
    beard.cubicTo(fx + 14, -100, fx + 10, -99, fx + 7, -98.6)
    beard.cubicTo(fx + 3, -100.5, fx - 3, -100.5, fx - 7, -98.6)
    beard.cubicTo(fx - 10, -99, fx - 14, -100, fx - 16.8, -104)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(BEARD, 0.86))
    p.drawPath(beard)
    p.setBrush(_c(HAIR_GREY, 0.45))
    p.drawEllipse(QPointF(fx, -88.8), 4.5, 2.2)
    # волосы: короткая стрижка, пробор, седые виски
    hair = QPainterPath(QPointF(fx - 17.8, -108))
    hair.cubicTo(fx - 21, -133, fx + 21, -133, fx + 17.8, -108)
    hair.lineTo(fx + 16.2, -112)
    hair.cubicTo(fx + 12, -119, fx + 2, -120.5, fx - 6, -119.5)
    hair.lineTo(fx - 7.5, -122.5)
    hair.lineTo(fx - 9, -119)
    hair.cubicTo(fx - 13, -118, fx - 15.5, -115, fx - 16.2, -112)
    hair.closeSubpath()
    p.setBrush(_c(HAIR))
    p.drawPath(hair)
    p.setBrush(_c(HAIR_GREY, 0.85))
    for side in (-1, 1):
        temple = QPainterPath(QPointF(fx + side * 17.8, -108))
        temple.lineTo(fx + side * 16.2, -112)
        temple.lineTo(fx + side * 17.4, -115)
        temple.quadTo(fx + side * 19.2, -112, fx + side * 17.8, -108)
        p.drawPath(temple)
    p.setPen(_pen(_c("#ffffff", 0.18), 1.2))
    p.drawArc(QRectF(fx - 9, -126.5, 13, 7), 40 * 16, 90 * 16)     # блик
    _draw_face(p, pose, fx, f)
    _draw_hat(p, pose, fx)
    _draw_sweat(p, pose, fx)
    p.restore()


def _draw_face(p: QPainter, pose: Pose, fx: float, f: float) -> None:
    """Глаза, очки, брови, нос, румянец, усы и рот. p может быть и _Bend — тогда всё ляжет на объём."""
    # глаза
    ex = (fx - 6.8, fx + 6.8)
    ey = -108.5
    lx = max(-1.0, min(1.0, pose.look[0])) * 1.6 + f * 0.6
    ly = max(-1.0, min(1.0, pose.look[1])) * 1.1
    for x in ex:
        if pose.eyes == "dizzy":
            p.setPen(_pen(_c("#3a2a20"), 1.3))
            p.drawLine(QPointF(x - 2.4, ey - 2.2), QPointF(x + 2.4, ey + 2.2))
            p.drawLine(QPointF(x - 2.4, ey + 2.2), QPointF(x + 2.4, ey - 2.2))
        elif pose.eyes == "closed":
            p.setPen(_pen(_c("#3a2a20"), 1.3))
            p.drawArc(QRectF(x - 3.4, ey - 2.4, 6.8, 4.4), 200 * 16, 140 * 16)
        elif pose.eyes == "happy":
            p.setPen(_pen(_c("#3a2a20"), 1.4))
            p.drawArc(QRectF(x - 3.4, ey - 1, 6.8, 5), 20 * 16, 140 * 16)
        else:
            rx, ry = (3.6, 3.2) if pose.eyes == "wide" else (3.2, 2.6)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#ffffff"))
            p.drawEllipse(QPointF(x, ey), rx, ry)
            p.setBrush(_c("#3b2a1e"))
            pr = 1.5 if pose.eyes == "wide" else 1.8
            p.drawEllipse(QPointF(x + lx, ey + ly), pr, pr)
            p.setBrush(_c("#ffffff", 0.9))
            p.drawEllipse(QPointF(x + lx + 0.6, ey + ly - 0.6), 0.5, 0.5)
            if pose.eyes == "half":
                p.setBrush(_c(SKIN))
                p.drawRect(QRectF(x - 3.8, ey - 3.4, 7.6, 3.4))
                p.setPen(_pen(_c("#3a2a20"), 1.1))
                p.drawLine(QPointF(x - 3.3, ey), QPointF(x + 3.3, ey))
    # очки
    gy = ey + pose.glasses_slip * 4.0
    p.save()
    if pose.glasses_tilt:
        p.translate(fx, gy)
        p.rotate(pose.glasses_tilt)
        p.translate(-fx, -gy)
    p.setBrush(_c("#bfe9ff", 0.12 + 0.18 * pose.glow))
    p.setPen(_pen(_c(GLASSES), 1.5))
    for x in ex:
        p.drawRoundedRect(QRectF(x - 6.3, gy - 4.6, 12.6, 9.2), 2.6, 2.6)
    p.drawLine(QPointF(ex[0] + 6.3, gy - 1), QPointF(ex[1] - 6.3, gy - 1))
    p.setPen(_pen(_c(GLASSES), 1.1))
    p.drawLine(QPointF(ex[0] - 6.3, gy - 2), QPointF(fx - 17, gy - 3.5))
    p.drawLine(QPointF(ex[1] + 6.3, gy - 2), QPointF(fx + 17, gy - 3.5))
    glint = 0.55 + 0.35 * pose.glow * (0.5 + 0.5 * math.sin(pose.t * 9))
    p.setPen(_pen(_c("#ffffff", glint), 1.0))
    for x in ex:
        p.drawLine(QPointF(x - 4, gy - 2.4), QPointF(x - 2, gy - 3.4))
    p.restore()
    # брови
    by = -116.5
    shapes = {
        "neutral": (0.0, 0.0), "raised": (-2.6, -2.6), "worried": (-2.8, 0.6),
        "angry": (1.6, -1.6), "relaxed": (0.8, 0.8), "focus": (1.0, -0.4),
    }
    inner, outer = shapes.get(pose.brows, (0.0, 0.0))
    p.setPen(_pen(_c(HAIR), 2.0))
    for side, x in ((-1, ex[0]), (1, ex[1])):
        ix, ox = x - side * 4.2, x + side * 4.2
        p.drawLine(QPointF(ix, by + inner), QPointF(ox, by + outer))
    if pose.brows == "worried":
        p.setPen(_pen(_c(SKIN_SH), 0.8))
        p.drawLine(QPointF(fx - 3, -121), QPointF(fx + 3, -121))
        p.drawLine(QPointF(fx - 2, -123), QPointF(fx + 2, -123))
    # нос
    p.setPen(_pen(_c(SKIN_SH), 1.2))
    nose = QPainterPath(QPointF(fx + f * 0.8, -106))
    nose.quadTo(fx + f * 3.2, -101, fx + f * 0.2, -100.2)
    p.strokePath(nose, _pen(_c(SKIN_SH), 1.2))
    # румянец
    if pose.blush > 0:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#ff7a8a", 0.35 * pose.blush))
        for x in ex:
            p.drawEllipse(QPointF(x + (x - fx) * 0.25, -101), 3.2, 1.8)
    # усы и рот
    my = -95.5
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(BEARD))
    must = QPainterPath(QPointF(fx - 6.5, my - 2))
    must.quadTo(fx, my - 5.2, fx + 6.5, my - 2)
    must.quadTo(fx, my - 3, fx - 6.5, my - 2)
    p.drawPath(must)
    if pose.cup < 0.6:
        m = pose.mouth
        if m in ("grin", "o", "yawn"):
            r = {"grin": QRectF(fx - 4.5, my - 1.5, 9, 5), "o": QRectF(fx - 2, my - 1.5, 4, 4.5),
                 "yawn": QRectF(fx - 3.2, my - 2.5, 6.4, 7.5)}[m]
            p.setBrush(_c("#6e2a2a"))
            if m == "grin":
                path = QPainterPath(QPointF(r.left(), r.top()))
                path.lineTo(r.right(), r.top())
                path.quadTo(r.center().x(), r.bottom() + 2, r.left(), r.top())
                p.drawPath(path)
                p.setBrush(_c("#ffffff"))
                p.drawRect(QRectF(r.left() + 1.5, r.top(), r.width() - 3, 1.4))
            else:
                p.drawEllipse(r)
        else:
            p.setPen(_pen(_c("#e0907e"), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if m == "smile":
                p.drawArc(QRectF(fx - 4, my - 3, 8, 5), 200 * 16, 140 * 16)
            elif m == "frown":
                p.drawArc(QRectF(fx - 4, my - 0.5, 8, 5), 20 * 16, 140 * 16)
            else:
                p.drawLine(QPointF(fx - 3, my), QPointF(fx + 3, my))


def _draw_sweat(p: QPainter, pose: Pose, fx: float) -> None:
    if pose.sweat > 0:
        for k, (sx, sy) in enumerate(((fx + 15, -118), (fx - 15.5, -112))):
            ph = (pose.t * 0.8 + k * 0.5) % 1.0
            yy = sy + ph * 9
            a = pose.sweat * (1 - ph)
            drop = QPainterPath(QPointF(sx, yy - 3.2))
            drop.quadTo(sx + 2.4, yy + 0.5, sx, yy + 1.4)
            drop.quadTo(sx - 2.4, yy + 0.5, sx, yy - 3.2)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#8fd3ff", a))
            p.drawPath(drop)


HEAD_A, HEAD_B, HEAD_YC, HEAD_RY = 17.5, 16.5, -107.0, 20.0     # голова: ширина, глубина, центр, высота
GLANCE_YAW = math.radians(5.5)            # «смотрит вбок» анфас (лицо сдвинуто на 1.6) — тот же поворот головы


def _draw_head_yaw(p: QPainter, pose: Pose) -> None:
    """Голова в повороте (между анфас и профилем): лицо уезжает по кругу к краю, ближнее ухо
    выходит на щёку, дальнее прячется, сзади открывается затылок с волосами."""
    th = pose.yaw + GLANCE_YAW * (pose.turn if pose.turn is not None else pose.facing)
    c, s = math.cos(th), math.sin(th)
    sg = 1.0 if th >= 0 else -1.0
    p.save()
    p.translate(0, -88)
    p.rotate(pose.head_tilt)
    p.translate(0, 88)
    p.setPen(Qt.PenStyle.NoPen)                          # шея
    p.setBrush(_c(SKIN_SH))
    p.drawRoundedRect(QRectF(-5, -93, 10, 9), 2, 2)
    p.translate(sg * 1.25 * s * s, 0)                    # в профиль череп чуть впереди шеи
    bend = _Bend(p, th, HEAD_A, HEAD_B, HEAD_YC, HEAD_RY)
    sil = math.hypot(HEAD_A * c, HEAD_B * s)
    if c > 0.2:                                          # дальнее ухо — за головой, выглядывает с края
        p.setBrush(_c(SKIN_SH))
        p.drawEllipse(QPointF(sg * 17.6 * c, -107), 3.6, 5.2)
    head = QPainterPath()
    head.addEllipse(QRectF(-sil, -127, 2 * sil, 40))
    p.setPen(_pen(_c(SKIN_SH), 0.8))
    p.setBrush(_c(SKIN))
    p.drawPath(head)
    p.save()
    p.setClipPath(head, Qt.ClipOperation.IntersectClip)
    if pose.glow > 0:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(P_CYAN, 0.10 * pose.glow))
        bend.drawEllipse(QRectF(-15.5, -117, 31, 30))
    # борода: бакенбарды доходят до ушей — сбоку её видно и за краем лица «анфас»
    beard = QPainterPath(QPointF(-19.2, -104))
    beard.cubicTo(-17, -94, -9, -86.2, 0, -86.2)
    beard.cubicTo(9, -86.2, 17, -94, 19.2, -104)
    beard.cubicTo(14, -100, 10, -99, 7, -98.6)
    beard.cubicTo(3, -100.5, -3, -100.5, -7, -98.6)
    beard.cubicTo(-10, -99, -14, -100, -19.2, -104)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(BEARD, 0.86))
    bend.drawPath(beard)
    p.setBrush(_c(HAIR_GREY, 0.45))
    bend.drawEllipse(QPointF(0, -88.8), 4.5, 2.2)
    # волосы: всё выше линии роста волос (она уезжает вместе с лицом) и затылок за ухом
    line = QPainterPath(QPointF(19.6, -106.5))
    line.lineTo(17.8, -108)
    line.lineTo(16.2, -112)
    line.cubicTo(12, -119, 2, -120.5, -6, -119.5)
    line.lineTo(-7.5, -122.5)
    line.lineTo(-9, -119)
    line.cubicTo(-13, -118, -15.5, -115, -16.2, -112)
    line.lineTo(-17.8, -108)
    line.lineTo(-19.6, -106.5)
    top = bend.warp(line).toFillPolygon()
    if top.size() > 1:
        first, last = top.at(0), top.at(top.size() - 1)
        top.append(QPointF(last.x() - sg * 3.0, -150))
        top.append(QPointF(first.x() + sg * 3.0, -150))
    back = QPolygonF()
    for j in range(11):                                  # от темени вниз по линии уха…
        y = -127.5 + (-101.0 + 127.5) * j / 10
        d = (y - HEAD_YC) / HEAD_RY
        k = math.sqrt(max(0.0, 1.0 - d * d))
        back.append(QPointF(-sg * HEAD_A * k * c, y))
    for j in range(11):                                  # …и обратно вверх по краю затылка
        y = -97.5 + (-127.5 + 97.5) * j / 10
        d = (y - HEAD_YC) / HEAD_RY
        k = math.sqrt(max(0.0, 1.0 - d * d))
        back.append(QPointF(-sg * (sil * k + 1.5), y))
    p.save()
    p.setTransform(bend.base)
    p.setBrush(_c(HAIR))
    p.drawPolygon(top)
    if abs(s) > 0.02:
        p.drawPolygon(back)
    p.restore()
    p.setBrush(_c(HAIR_GREY, 0.85))
    for side in (-1, 1):                                 # седые виски
        temple = QPainterPath(QPointF(side * 17.8, -108))
        temple.lineTo(side * 16.2, -112)
        temple.lineTo(side * 17.4, -115)
        temple.quadTo(side * 19.2, -112, side * 17.8, -108)
        bend.drawPath(temple)
    p.setPen(_pen(_c("#ffffff", 0.18), 1.2))
    bend.drawArc(QRectF(-9, -126.5, 13, 7), 40 * 16, 90 * 16)
    if abs(s) > 0.05:                                    # нос выступает над лицом — в повороте видно горбинку
        x0, x1, xb = bend.x(0.4 * sg, -110.0), bend.x(0.4 * sg, -103.5), bend.x(0.3 * sg, -101.2)
        nose = QPainterPath(QPointF(x0, -110))
        nose.quadTo(x1 + 6.6 * s, -103.5, xb, -101.2)
        nose.closeSubpath()
        p.save()
        p.setTransform(bend.base)
        p.setPen(_pen(_c(SKIN_SH), 0.8))
        p.setBrush(_c(SKIN))
        p.drawPath(nose)
        p.restore()
    _draw_face(bend, pose, 0.0, sg)
    _draw_sweat(bend, pose, 0.0)
    p.restore()                                          # без обрезки по силуэту
    ec = -sg * 17.6 * c                                  # ближнее ухо: выходит из-за щеки на сторону головы
    reveal = 3.8 * min(1.0, abs(th) / math.radians(25.0))
    p.save()
    if sg > 0:
        p.setClipRect(QRectF(ec - 40, -140, 40 + reveal, 60), Qt.ClipOperation.IntersectClip)
    else:
        p.setClipRect(QRectF(ec - reveal, -140, 40 + reveal, 60), Qt.ClipOperation.IntersectClip)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(SKIN_SH))
    p.drawEllipse(QPointF(ec, -107), 3.6, 5.2)
    p.restore()
    _draw_hat(p, pose, 0.0, side=abs(s) > 0.75)
    p.restore()


def _draw_npcore_logo(p: QPainter, cx: float, cy: float, width: float, mirror: bool = False,
                      alpha: float = 1.0, mark: bool = True) -> None:
    """Белый логотип NPCore: значок «>_» в скруглённой рамке и надпись под ним.
    width — ширина надписи в координатах рисунка; mirror — отменить зеркальность вида сбоку."""
    p.save()
    p.translate(cx, cy)
    k = width / 24.0
    p.scale(-k if mirror else k, k)
    white = _c("#ffffff", 0.94 * alpha)
    if mark:
        p.setPen(_pen(white, 1.15))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(QRectF(-4.6, -10.2, 9.2, 9.2), 2.3, 2.3)
        chev = QPainterPath(QPointF(-2.5, -7.9))
        chev.lineTo(-0.3, -5.6)
        chev.lineTo(-2.5, -3.3)
        p.strokePath(chev, _pen(white, 1.15))
        p.drawLine(QPointF(0.7, -3.2), QPointF(3.0, -3.2))
    f = QFont("Segoe UI")
    f.setBold(True)
    f.setPixelSize(7)
    p.setFont(f)
    p.setPen(white)
    p.drawText(QRectF(-14, -0.2 if mark else -4.0, 28, 8), Qt.AlignmentFlag.AlignCenter, "NPCore")
    p.restore()


def _draw_laptop_closed(p: QPainter, w: float = 25.0, h: float = 17.0, logo: float = 13.0,
                        mirror: bool = False) -> QRectF:
    """Закрытый чёрный ноутбук крышкой к зрителю; (0,0) — середина верхнего края. Возвращает крышку."""
    base = QRectF(-w / 2 + 0.6, h - 1.4, w - 1.2, 2.8)
    p.setPen(_pen(_c(LAPTOP_RIM), 0.9))
    p.setBrush(_c(LAPTOP_D))
    p.drawRoundedRect(base, 1.2, 1.2)
    lid = QRectF(-w / 2, 0.0, w, h)
    p.setPen(_pen(_c(LAPTOP_RIM), 1.1))
    p.setBrush(_c(LAPTOP))
    p.drawRoundedRect(lid, 2.2, 2.2)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff", 0.10))                   # блик
    p.drawRoundedRect(QRectF(lid.left() + 2.2, lid.top() + 2.0, w * 0.35, 1.2), 0.6, 0.6)
    _draw_npcore_logo(p, 0.0, h / 2 + 2.6, logo, mirror=mirror)
    return lid


def _draw_laptop_hang(p: QPainter, hand: QPointF, side: int, pose: Pose) -> None:
    """Ноутбук в свободной руке: опущенная — висит за верхний край, поднятая (падает!) — держит над собой."""
    up = hand.y() < -85
    p.save()
    p.translate(hand.x() + side * 1.2, hand.y() + (2.0 if up else -1.2))
    p.rotate(side * 3.0 + math.sin(pose.t * 1.7 + side) * 1.5 + pose.laptop_sway)
    if up:                                          # над собой — чуть в сторону, чтобы не закрыть лицо
        p.translate(side * 9.0, -17.0)
    _draw_laptop_closed(p)
    p.restore()
    p.setPen(_pen(_c(SKIN_SH), 0.8))                  # пальцы поверх кромки
    p.setBrush(_c(SKIN))
    p.drawRoundedRect(QRectF(hand.x() - 3.8, hand.y() - (1.0 if up else 2.4), 7.6, 4.4), 2.0, 2.0)


def _draw_laptop_box(p: QPainter, x: float, y: float, lay: float, rot: float = 0.0,
                     w: float = LAP_W, h: float = LAP_H, t: float = LAP_T) -> None:
    """Закрытый ноутбук, который опрокидывается назад вокруг нижнего заднего ребра (x, y):
    lay=0 — стоит крышкой к зрителю, lay=1 — лежит плашмя крышкой вверх (камера чуть сверху)."""
    th = max(0.0, min(1.0, lay)) * math.pi / 2
    bs, cs = -math.cos(th - _CAM_ELEV), -math.sin(th - _CAM_ELEV)   # экранный y осей «вдоль» и «толщина»
    narrow = 0.06 * math.sin(th)                                     # дальний край лёжа чуть уже

    def pt(u: float, b: float, c: float) -> QPointF:
        return QPointF(u * (w / 2) * (1.0 - narrow * b / h), b * bs + c * cs)

    p.save()
    p.translate(x, y)
    p.rotate(rot)
    edge_b = h if th < _CAM_ELEV else 0.0                            # видимый торец: верхний стоя, передний лёжа
    edge = QPainterPath(pt(-1, edge_b, 0.0))
    for u, b, c in ((1, edge_b, 0.0), (1, edge_b, t), (-1, edge_b, t)):
        edge.lineTo(pt(u, b, c))
    edge.closeSubpath()
    p.setPen(_pen(_c(LAPTOP_RIM), 0.9))
    p.setBrush(_c(LAPTOP_D))
    p.drawPath(edge)
    if abs(cs) * t > 1.2:                                            # щель между крышкой и корпусом
        p.setPen(_pen(_c(LAPTOP_L), 0.6))
        p.drawLine(pt(-0.86, edge_b, t * 0.55), pt(0.86, edge_b, t * 0.55))
    lid = QPainterPath(pt(-1, 0.0, t))
    for u, b in ((1, 0.0), (1, h), (-1, h)):
        lid.lineTo(pt(u, b, t))
    lid.closeSubpath()
    p.setPen(_pen(_c(LAPTOP_RIM), 1.1))
    p.setBrush(_c(LAPTOP))
    p.drawPath(lid)
    p.setPen(Qt.PenStyle.NoPen)                                      # блик вдоль дальнего края крышки
    p.setBrush(_c("#ffffff", 0.10))
    a, b2 = pt(-0.78, h * 0.86, t), pt(-0.15, h * 0.86, t)
    p.drawRoundedRect(QRectF(a.x(), a.y() - 0.6, b2.x() - a.x(), 1.2), 0.6, 0.6)
    k = abs(bs) / math.cos(_CAM_ELEV)                                # насколько сплющена крышка
    c0 = pt(0, h / 2, t)
    p.translate(c0)
    p.scale(1.0 - narrow * 0.5, k)
    _draw_npcore_logo(p, 0.0, 2.6, 13.0, mark=True, alpha=0.55 + 0.45 * k)
    p.restore()


def _draw_laptop_ground(p: QPainter, pose: Pose, x: float | None = None) -> None:
    """Отложил ноутбук: лежит плашмя крышкой вверх рядом с ним (на полу или на кромке окна)."""
    if x is None:
        x = 24.0 * (1 if pose.facing >= 0 else -1) if pose.side else GROUND_X
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#000000", 0.22))
    p.drawEllipse(QRectF(x - 15.0, -2.4, 30.0, 4.8))
    _draw_laptop_box(p, x, 0.0, 1.0)


def _draw_laptop_under(p: QPainter, side: int) -> None:
    """Зажат под мышкой: виден торцом (узкая чёрная планка между рукой и боком), чуть с крышки."""
    x = side * 24.5
    p.save()
    p.translate(x, -66.0)
    p.rotate(side * 6.0)
    r = QRectF(-3.0, -12.5, 6.0, 25.0)
    p.setPen(_pen(_c(LAPTOP_RIM), 0.9))
    p.setBrush(_c(LAPTOP))
    p.drawRoundedRect(r, 1.8, 1.8)
    p.setPen(_pen(_c(LAPTOP_L), 0.7))                  # щель между крышкой и корпусом
    p.drawLine(QPointF(0.2, r.top() + 1.6), QPointF(0.2, r.bottom() - 1.6))
    p.restore()


def _draw_laptop_hug(p: QPainter) -> None:
    """Прижал закрытый ноутбук к груди, руки скрещены поверх."""
    p.save()
    p.translate(0.0, -80.0)
    p.rotate(-4.0)
    _draw_laptop_closed(p, 26.0, 21.0, 14.0)
    p.restore()


def laptop_open_y(pose: Pose) -> float:
    """Нижний край крышки открытого ноутбука (координаты корпуса): сидя — на коленях, стоя — у пояса."""
    seat = 1.0 if pose.sit else min(1.0, pose.seat_drop / (SIT_DROP * 0.85)) if pose.seat_drop else 0.0
    return -57.0 + 7.0 * seat


def _draw_laptop_open(p: QPainter, pose: Pose, y: float) -> None:
    """Открыт перед ним экраном к нему: зрителю видна чёрная крышка с логотипом NPCore, а клавиатура
    и кисти — за крышкой, «внутри» ноутбука. Снизу видна задняя кромка корпуса с шарнирами."""
    lid = QRectF(-20, y - 27, 40, 27)
    glow = 0.5 + 0.5 * math.sin(pose.t * 2.2)
    p.setPen(Qt.PenStyle.NoPen)                     # свет экрана выбивается из-за крышки
    p.setBrush(_c(P_CYAN, 0.10 + 0.06 * glow))
    p.drawRoundedRect(lid.adjusted(-1.6, -1.8, 1.6, 0), 3.4, 3.4)
    base = QRectF(-22.0, y - 0.8, 44.0, 3.4)        # корпус уходит от нас к нему: видна только кромка
    p.setPen(_pen(_c(LAPTOP_RIM), 0.9))
    p.setBrush(_c(LAPTOP_D))
    p.drawRoundedRect(base, 1.4, 1.4)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#000000"))
    for fx_ in (-18.0, 15.0):                        # резиновые ножки
        p.drawRoundedRect(QRectF(fx_, base.bottom() - 0.2, 3.0, 1.1), 0.5, 0.5)
    p.setPen(_pen(_c(LAPTOP_RIM), 1))
    p.setBrush(_c(LAPTOP))
    p.drawRoundedRect(lid, 2.5, 2.5)
    p.setPen(Qt.PenStyle.NoPen)                     # шарниры у нижнего края крышки
    p.setBrush(_c(LAPTOP_L))
    for hx_ in (-15.0, 11.0):
        p.drawRoundedRect(QRectF(hx_, y - 1.6, 4.0, 1.6), 0.6, 0.6)
    p.setPen(_pen(_c(LAPTOP_L), 1))
    p.drawLine(QPointF(lid.left() + 3, lid.top() + 2), QPointF(lid.right() - 3, lid.top() + 2))
    _draw_npcore_logo(p, lid.center().x(), lid.center().y() + 2.5, 22.0)


MATRIX_GLYPHS = "0123456789ABCDEFZ=+*<>:¦ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿﾀﾁﾂﾃﾄﾅﾆﾇﾈﾊﾋﾌﾍﾎﾏﾐﾑﾒﾓﾔﾕﾖﾗﾘﾜ"
_MATRIX_SAFE: str | None = None


def _matrix_glyphs() -> str:
    """Полуширинная катакана, если в системе есть шрифт с ней; иначе только цифры и латиница."""
    global _MATRIX_SAFE
    if _MATRIX_SAFE is None:
        fm = QFontMetricsF(QFont("MS Gothic"))
        _MATRIX_SAFE = "".join(ch for ch in MATRIX_GLYPHS if ch.isascii() or ch == "¦" or fm.inFont(ch))
    return _MATRIX_SAFE


@lru_cache(maxsize=32)
def _matrix_drop_layout(cols: int, rows: int) -> tuple[tuple[int, int, float, int, int, float], ...]:
    """Постоянные параметры колонок. Время и текущие символы не кэшируются."""
    drops = []
    for c in range(cols):
        seed = (c * 2654435761) & 0xFFFF
        for d in (0, 1):
            sd = (seed * (d + 3)) & 0xFFFF
            speed = 6.0 + (sd % 10)
            length = 6 + (sd >> 4) % 8
            period = rows + length + (sd >> 8) % 5
            drops.append((c, sd, speed, length, period, (sd % 97) + d * period / 2))
    return tuple(drops)


def _draw_matrix(p: QPainter, rect: QRectF, t: float) -> None:
    """Зелёный «цифровой дождь»: колонки зеркальных символов падают с разной скоростью,
    голова колонки светлее, хвост гаснет, символы в хвосте иногда меняются."""
    glyphs = _matrix_glyphs()
    p.save()
    p.setClipRect(rect)
    p.fillRect(rect, _c("#010805"))
    cw, rh = 3.4, 3.9
    cols = max(1, int(rect.width() / cw))
    f = QFont("MS Gothic")
    f.setStyleHint(QFont.StyleHint.Monospace)
    f.setPixelSize(4)
    f.setBold(True)
    p.setFont(f)
    rows = int(rect.height() / rh) + 1
    for c, seed, speed, length, period, off in _matrix_drop_layout(cols, rows):
        head = (t * speed + off) % period
        x = rect.left() + c * cw + cw / 2
        for k in range(length):
            row = int(head) - k
            if row < 0 or row >= rows:
                continue
            flick = int(t * (3 + k)) if k else int(t * 12)
            ch = glyphs[(c * 31 + row * 17 + flick * 7 + seed) % len(glyphs)]
            a = 1.0 - k / length
            col = _c("#d9ffe4", 0.95) if k == 0 else _c("#22c55e", 0.15 + 0.75 * a)
            y = rect.top() + row * rh
            p.save()
            p.translate(x, y + rh / 2)
            p.scale(-1.0, 1.0)                        # символы зеркальные, как в том самом фильме
            p.setPen(col)
            p.drawText(QRectF(-cw / 2, -rh / 2, cw, rh), Qt.AlignmentFlag.AlignCenter, ch)
            p.restore()
    p.setPen(Qt.PenStyle.NoPen)                       # лёгкое свечение и строки развёртки
    p.setBrush(_c("#22c55e", 0.06))
    p.drawRect(rect)
    p.setPen(_pen(_c("#000000", 0.18), 0.5))
    y = rect.top()
    while y < rect.bottom():
        p.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
        y += 1.6
    p.restore()


def _draw_laptop_show(p: QPainter, pose: Pose) -> None:
    """Повернул экраном к зрителю: на экране — матрица; рамка чёрная, на нижней рамке — NPCore."""
    scr = QRectF(-24, -108, 48, 32)
    p.setPen(_pen(_c(LAPTOP_RIM), 1.2))
    p.setBrush(_c(LAPTOP))
    p.drawRoundedRect(scr.adjusted(-2.5, -2.5, 2.5, 4.5), 3, 3)
    p.setBrush(_c("#0b0f14"))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRect(scr)
    p.setPen(_pen(_c(LAPTOP_RIM), 1))
    p.setBrush(_c(LAPTOP_D))
    p.drawRect(QRectF(-27, -71.5, 54, 3.5))
    _draw_matrix(p, scr, pose.t)
    if pose.chart:                                    # в отчёте — маленькая плашка с загрузкой
        cpu = max(0.0, min(1.0, pose.chart[-1])) * 100
        f = QFont("Consolas")
        f.setPixelSize(4)
        f.setBold(True)
        p.setFont(f)
        tag = QRectF(scr.right() - 17.5, scr.bottom() - 6.2, 16.5, 5.2)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#000000", 0.7))
        p.drawRoundedRect(tag, 1.2, 1.2)
        p.setPen(_c("#86efac"))
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, f"CPU {cpu:.0f}%")
    _draw_npcore_logo(p, 0.0, scr.bottom() + 2.4, 9.0, mark=False)


def _draw_cup(p: QPainter, hand: QPointF, pose: Pose) -> None:
    if pose.cup_tilt > 0.01:                       # пьёт: кисть наклоняет чашку к губам
        p.save()
        p.translate(hand)
        p.rotate(-38.0 * pose.cup_tilt)
        p.translate(-hand.x(), -hand.y())
        _draw_cup(p, hand, Pose(cup=pose.cup, t=pose.t))
        p.restore()
        return
    x, y = hand.x(), hand.y()
    p.setPen(_pen(_c("#b9b3aa"), 0.9))
    p.setBrush(_c(MUG))
    p.drawRoundedRect(QRectF(x - 4.5, y - 9, 9, 10), 1.6, 1.6)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(_pen(_c(MUG), 1.8))
    p.drawArc(QRectF(x + 2.5, y - 7, 5, 5), -90 * 16, 180 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(COFFEE))
    p.drawEllipse(QRectF(x - 3.8, y - 9.8, 7.6, 2.2))
    p.setBrush(_c(P_ACCENT, 0.9))
    p.drawRect(QRectF(x - 4.5, y - 4.5, 9, 1.4))          # зелёная полоска np::core
    if pose.cup < 0.7:
        for k in range(2):
            ph = (pose.t * 0.7 + k * 0.5) % 1.0
            path = QPainterPath(QPointF(x - 1.5 + k * 3, y - 11))
            for j in range(1, 5):
                path.lineTo(x - 1.5 + k * 3 + math.sin(pose.t * 4 + j + k) * 1.4, y - 11 - j * 2.2 - ph * 3)
            p.strokePath(path, _pen(_c("#ffffff", 0.45 * (1 - ph)), 0.9))


def _draw_hand(p: QPainter, hand: tuple, elbow: tuple, shape: str, side: int, t: float) -> None:
    """Кисть по направлению предплечья: ладонь с пальцами, кулак, указательный, большой палец вверх."""
    hx, hy = hand
    dx, dy = hx - elbow[0], hy - elbow[1]
    dl = math.hypot(dx, dy) or 1.0
    dx, dy = dx / dl, dy / dl
    outline, fill = _c(SKIN_SH), _c(SKIN)

    def finger(ang: float, length: float, width: float = 1.9, base: float = 2.0, ux=None, uy=None) -> None:
        cs, sn = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        ex, ey = (dx, dy) if ux is None else (ux, uy)
        fx, fy = ex * cs - ey * sn, ex * sn + ey * cs
        path = QPainterPath(QPointF(hx + fx * base, hy + fy * base))
        path.lineTo(hx + fx * (base + length), hy + fy * (base + length))
        p.strokePath(path, _pen(outline, width + 0.9))
        p.strokePath(path, _pen(fill, width))

    def knuckles() -> None:
        p.setPen(_pen(_c(SKIN_SH), 0.6))
        nx, ny = -dy, dx
        for k in (-1.2, 0.0, 1.2):
            cx, cy = hx + dx * 2.3 + nx * k, hy + dy * 2.3 + ny * k
            p.drawLine(QPointF(cx - dx * 0.8, cy - dy * 0.8), QPointF(cx + dx * 0.2, cy + dy * 0.2))

    if shape == "palm":                                            # ладонь к зрителю, пальцы вверх: «дай пять»
        for k, ang in enumerate((-25.0, -8.5, 8.5, 25.0)):
            finger(ang + math.sin(t * 3.0 + k) * 1.5, 5.0 - abs(k - 1.5) * 0.55, 2.0, 2.8, 0.0, -1.0)
        finger(-side * 72.0, 3.2, 2.1, 2.2, 0.0, -1.0)            # большой палец — к голове
        p.setPen(_pen(outline, 0.8))
        p.setBrush(fill)
        p.drawEllipse(QPointF(hx, hy), 4.0, 3.8)
        return
    if shape == "open":
        wig = math.sin(t * 11.0) * 5.0
        for k, ang in enumerate((-33.0, -11.0, 11.0, 33.0)):
            finger(ang + wig * (0.6 + 0.2 * k), 3.3 - abs(k - 1.5) * 0.45)
        finger(side * 78.0, 2.4, 2.0, 1.6)                        # большой палец — к телу
        p.setPen(_pen(outline, 0.8))
        p.setBrush(fill)
        p.drawEllipse(QPointF(hx, hy), 3.4, 3.1)
        return
    if shape in ("fist", "point", "thumb", "gun", "aim") or shape.startswith("count"):
        # поднятая кисть: пальцы смотрят скорее вверх, чем вдоль предплечья — так их легче прочитать
        ux, uy = dx * 0.45, dy * 0.45 - 0.55
        ul = math.hypot(ux, uy) or 1.0
        ux, uy = ux / ul, uy / ul
        up = hy < -85.0
        if shape == "aim":                                        # указывает вдоль руки — на цель
            finger(0.0, 5.0, 1.8, 2.4)
        if shape == "point":
            if up:
                finger(0.0, 4.8, 1.8, 2.4, ux, uy)
            else:
                finger(0.0, 4.4, 1.8, 2.4)
        if shape == "thumb":
            finger(0.0, 3.4, 2.1, 2.2, 0.0, -1.0)                 # большой палец смотрит вверх
        if shape == "gun":                                         # «пистолетик»: указательный вперёд, большой вверх
            finger(0.0, 4.6, 1.8, 2.4)
            finger(0.0, 2.8, 1.9, 1.8, 0.0, -1.0)
        if shape.startswith("count"):                              # счёт: указательный, средний, безымянный…
            n = max(1, min(5, int(shape[5:] or 1)))
            for k, ang in enumerate((-17.0, -5.0, 7.0, 19.0)[:min(n, 4)]):
                finger(ang * side, 5.0 - (0.7 if k == 3 else 0.0), 1.8, 2.3, ux, uy)
            if n == 5:
                finger(side * 80.0, 2.6, 2.0, 1.7)
        p.setPen(_pen(outline, 0.8))
        p.setBrush(fill)
        p.drawEllipse(QPointF(hx, hy), 3.8, 3.5)
        knuckles()
        return
    p.setPen(_pen(outline, 0.8))
    p.setBrush(fill)
    p.drawEllipse(QPointF(hx, hy), 3.6, 3.6)


def _draw_sparks(p: QPainter, hands: list, pose: Pose) -> None:
    for i, k in enumerate(pose.sparks):
        if k < 0.25 or i >= len(hands):
            continue
        c = hands[i]
        p.setPen(_pen(_c("#fff3b0", min(1.0, k)), 1.1))
        for j in range(5):
            a = math.radians(-90 + (j - 2) * 34 + (12 if i else -12))
            r0, r1 = 5.0 + 2.0 * (1 - k), 8.5 + 3.0 * (1 - k)
            p.drawLine(QPointF(c.x() + math.cos(a) * r0, c.y() + math.sin(a) * r0),
                       QPointF(c.x() + math.cos(a) * r1, c.y() + math.sin(a) * r1))


def _draw_arms(p: QPainter, pose: Pose, hands_only: bool = False, only: int | None = None) -> list[QPointF]:
    """Обе руки (или только кисти поверх предмета). only — 0/1: нарисовать одну сторону."""
    out = []
    for side, target in ((-1, pose.hands[0]), (1, pose.hands[1])):
        sh = (side * 20.5, ARM_SH_Y)
        bend = pose.elbows[0 if side < 0 else 1] if pose.elbows else natural_bend(side, target)
        elbow, hand = _ik(sh[0], sh[1], target[0], target[1], ARM_L1, ARM_L2, bend)
        if only is not None and (0 if side < 0 else 1) != only:
            out.append(QPointF(*hand))
            continue
        if not hands_only:
            pal = _palette(pose)
            path = QPainterPath(QPointF(*sh))
            path.lineTo(*elbow)
            if pal["rolled"]:
                upper = QPainterPath(QPointF(*sh))
                upper.lineTo(*elbow)
                fore = QPainterPath(QPointF(*elbow))
                fore.lineTo(*hand)
                p.strokePath(fore, _pen(SKIN_SH, 6.6))
                p.strokePath(fore, _pen(SKIN, 5.2))
                p.strokePath(upper, _pen(pal["sleeve_d"], 9.4))
                p.strokePath(upper, _pen(pal["sleeve"], 7.6))
                p.setPen(_pen(_c(pal["sleeve_d"]), 8.8))
                p.drawPoint(QPointF(*elbow))
                p.setPen(_pen(_c(pal["sleeve"]), 7.4))
                p.drawPoint(QPointF(*elbow))
                _draw_hand(p, hand, elbow, pose.hand_shape[0 if side < 0 else 1], side, pose.t)
                out.append(QPointF(*hand))
                continue
            path.lineTo(*hand)
            p.strokePath(path, _pen(pal["sleeve_d"], 9.4))
            p.strokePath(path, _pen(pal["sleeve"], 7.6))
            # манжета рубашки
            dx, dy = hand[0] - elbow[0], hand[1] - elbow[1]
            dl = math.hypot(dx, dy) or 1
            cx, cy = hand[0] - dx / dl * 2.4, hand[1] - dy / dl * 2.4
            p.setPen(_pen(_c(SHIRT if pal["lapels"] else pal["sleeve_d"]), 2.2))   # манжета / резинка рукава
            p.drawPoint(QPointF(cx, cy))
        _draw_hand(p, hand, elbow, pose.hand_shape[0 if side < 0 else 1], side, pose.t)
        out.append(QPointF(*hand))
    return out


def _draw_fx(p: QPainter, pose: Pose) -> None:
    # Создаём шрифт только для текстовых эффектов. Пыль при приземлении
    # (pose.puff) рисуется независимо от pose.fx и не должна пропадать.
    t = pose.t
    f = (QFont("Segoe UI") if any(kind in ("zzz", "notes", "bang", "knock")
                                 for kind in pose.fx) else None)
    for kind in pose.fx:
        if kind == "zzz":
            for k in range(3):
                ph = (t * 0.45 + k / 3) % 1.0
                f.setPixelSize(int(7 + ph * 7))
                f.setBold(True)
                p.setFont(f)
                p.setPen(_c("#cfe8ff", 1 - ph))
                p.drawText(QPointF(14 + ph * 16 + math.sin(t * 2 + k) * 2, -122 - ph * 26), "z")
        elif kind == "notes":
            for k in range(2):
                ph = (t * 0.5 + k / 2) % 1.0
                f.setPixelSize(11)
                p.setFont(f)
                p.setPen(_c(P_ACCENT, 1 - ph))
                p.drawText(QPointF(16 + k * 6 + math.sin(t * 3 + k) * 3, -110 - ph * 24), "♪" if k else "♫")
        elif kind == "heart":
            ph = (t * 0.9) % 1.0
            s = 4 + ph * 2
            x, y = 0.0, -134 - ph * 14
            path = QPainterPath(QPointF(x, y + s))
            path.cubicTo(x - s * 1.6, y - s * 0.2, x - s * 0.6, y - s * 1.4, x, y - s * 0.4)
            path.cubicTo(x + s * 0.6, y - s * 1.4, x + s * 1.6, y - s * 0.2, x, y + s)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#ff5d7a", 1 - ph * 0.8))
            p.drawPath(path)
        elif kind == "bang":
            f.setPixelSize(20)
            f.setBold(True)
            p.setFont(f)
            p.setPen(_c("#facc15"))
            p.drawText(QRectF(-10, -158, 20, 24), Qt.AlignmentFlag.AlignCenter, "!")
        elif kind == "stars":                   # оглушён: звёздочки кружат над головой
            for k in range(3):
                ang = t * 4.2 + k * 2 * math.pi / 3
                x, y = math.cos(ang) * 19, -131 + math.sin(ang) * 5
                r1, r2 = 3.6, 1.5
                star = QPainterPath()
                for j in range(10):
                    rr = r1 if j % 2 == 0 else r2
                    a2 = -math.pi / 2 + j * math.pi / 5 + t * 3
                    pt = QPointF(x + math.cos(a2) * rr, y + math.sin(a2) * rr)
                    star.lineTo(pt) if j else star.moveTo(pt)
                star.closeSubpath()
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_c("#facc15", 0.75 + 0.25 * math.sin(ang)))
                p.drawPath(star)
        elif kind == "speed":                   # линии скорости при падении
            for k in range(4):
                ph = (t * 3.5 + k * 0.27) % 1.0
                x = -16 + k * 10.5
                y = -142 - ph * 26
                p.setPen(_pen(_c("#ffffff", 0.55 * (1 - ph)), 1.4))
                p.drawLine(QPointF(x, y), QPointF(x, y - 12))
        elif kind == "knock":                   # тук-тук по стеклу
            if int(t * 4) % 2 == 0:
                f.setPixelSize(9)
                f.setBold(True)
                p.setFont(f)
                p.setPen(_c("#e6edf3"))
                p.drawText(QPointF(22, -116), "тук")
                p.setPen(_pen(_c("#e6edf3", 0.7), 1))
                p.drawArc(QRectF(13, -110, 10, 10), 30 * 16, 120 * 16)
        elif kind == "think":
            for k in range(3):
                a = 0.4 + 0.6 * (0.5 + 0.5 * math.sin(t * 4 - k))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_c("#cfd8e3", a))
                p.drawEllipse(QPointF(10 + k * 5, -134 - k * 3), 1.6 + k * 0.4, 1.6 + k * 0.4)
        elif kind == "rain":                    # капли вокруг зонта (под куполом сухо)
            p.setPen(_pen(_c("#9fd3ff", 0.55), 1.0))
            for k in range(16):
                x = -66.0 + (k * 37.3) % 132.0
                ph = (t * 1.7 + k * 0.381) % 1.0
                y = -205.0 + ph * 205.0
                if abs(x - 2.0) < 34.0 and y > -175.0:
                    continue
                p.drawLine(QPointF(x, y), QPointF(x - 1.6, y + 6.5))
        elif kind == "snowfall":                # снежинки кружат вокруг
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(18):
                ph = (t * 0.33 + k * 0.29) % 1.0
                x = -62.0 + (k * 41.7) % 124.0 + math.sin(t * 1.3 + k) * 5.0
                y = -190.0 + ph * 190.0
                p.setBrush(_c("#ffffff", 0.85 * min(1.0, (1.0 - ph) * 4.0)))
                p.drawEllipse(QPointF(x, y), 1.4 + (k % 3) * 0.4, 1.4 + (k % 3) * 0.4)
        elif kind == "drops":                   # брызги с зонта
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(7):
                ph = (t * 2.4 + k / 7.0) % 1.0
                side = 1 if k % 2 else -1
                x = 27.0 + side * (4.0 + 14.0 * ph) + k
                y = -30.0 - 12.0 * math.sin(math.pi * ph) + 22.0 * ph * ph
                p.setBrush(_c("#9fd3ff", 0.8 * (1.0 - ph)))
                p.drawEllipse(QPointF(x, y), 1.2, 1.6)
        elif kind == "flakes":                  # стряхнутый снег сыплется с плеч
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(8):
                ph = (t * 1.6 + k / 8.0) % 1.0
                x = -20.0 + (k * 5.3) % 26.0 + math.sin(t * 5 + k) * 2.0
                y = -82.0 + ph * 70.0
                p.setBrush(_c("#ffffff", 0.9 * (1.0 - ph)))
                p.drawEllipse(QPointF(x, y), 1.3, 1.3)
        elif kind == "breath":                  # пар изо рта на морозе
            p.setPen(Qt.PenStyle.NoPen)
            for k in range(3):
                ph = (t * 1.2 + k / 3.0) % 1.0
                p.setBrush(_c("#ffffff", 0.45 * (1.0 - ph)))
                p.drawEllipse(QPointF(math.sin(t * 2 + k) * 2.0, -94.0 - ph * 16.0), 2.2 + ph * 3.5, 1.6 + ph * 2.5)
        elif kind == "poof":                    # переоделся: облачко вокруг
            for k in range(9):
                a = k / 9.0 * 2 * math.pi + t * 3.0
                r = 22.0 + 6.0 * math.sin(t * 9.0 + k)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_c("#e5e7eb", 0.32))
                p.drawEllipse(QPointF(math.cos(a) * r, -70.0 + math.sin(a) * r * 1.3), 5.0, 4.4)
    if 0 <= pose.puff < 1:                       # пыль при приземлении
        ph = pose.puff
        for k in range(6):
            side = 1 if k % 2 else -1
            r = 16 + 14 * ph + k * 2
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#c8c2b8", 0.5 * (1 - ph)))
            p.drawEllipse(QPointF(side * r, -3 - (k // 2) * 3 * ph), 4 + 3 * ph, 3 + 2 * ph)


def _draw_hat(p: QPainter, pose: Pose, cx: float, side: bool = False) -> None:
    if pose.hat == "beanie":                            # вязаная шапка с отворотом и помпоном
        w = 17.0 if side else 19.5
        dome = QPainterPath(QPointF(cx - w, -117))
        dome.cubicTo(cx - w - 1, -140, cx + w + 1, -140, cx + w, -117)
        dome.closeSubpath()
        p.setPen(_pen(_c(BEANIE_D), 1.0))
        p.setBrush(_c(BEANIE))
        p.drawPath(dome)
        p.setPen(_pen(_c(BEANIE_D, 0.8), 0.7))
        for k in range(-3, 4):
            p.drawLine(QPointF(cx + k * 4.6, -119), QPointF(cx + k * 3.6, -132 + abs(k) * 1.2))
        p.setPen(_pen(_c(BEANIE_D), 0.9))
        p.setBrush(_c("#4a556a"))
        p.drawRoundedRect(QRectF(cx - w - 0.8, -121.5, 2 * w + 1.6, 6.0), 2.6, 2.6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#e9e4da"))
        p.drawEllipse(QPointF(cx - (1.0 if side else 0.0), -136.8), 4.6, 4.4)
        if pose.snow > 0.02:
            p.setBrush(_c("#ffffff", 0.9 * min(1.0, pose.snow)))
            for x, y in ((-7.0, -134.0), (3.0, -136.5), (9.5, -131.5)):
                p.drawEllipse(QPointF(cx + x, y), 1.6, 1.2)
        return
    if pose.hat == "santa":
        cone = QPainterPath(QPointF(cx - 15, -121))
        cone.cubicTo(cx - 10, -141, cx + 8, -150, cx + 22, -142)
        cone.quadTo(cx + 26, -138, cx + 24, -133)
        cone.quadTo(cx + 18, -137, cx + 15, -121)
        cone.closeSubpath()
        p.setPen(_pen(_c("#9e1f28"), 1))
        p.setBrush(_c("#d62f3a"))
        p.drawPath(cone)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#f5f5f5"))
        p.drawRoundedRect(QRectF(cx - (15 if side else 18), -126, 30 if side else 36, 7.5), 3.6, 3.6)
        p.drawEllipse(QPointF(cx + 24.5, -132.5), 4.2, 4.2)
    elif pose.hat == "party":
        p.save()
        p.translate(cx + 2, -124)
        p.rotate(-12)
        cone = QPainterPath(QPointF(-9, 0))
        cone.lineTo(9, 0)
        cone.lineTo(0, -27)
        cone.closeSubpath()
        p.setPen(_pen(_c("#b45309"), 0.8))
        p.setBrush(_c("#facc15"))
        p.drawPath(cone)
        p.setClipPath(cone)
        for k, c in enumerate(("#22d3ee", "#f87171", "#4ade80", "#a78bfa")):
            p.setPen(_pen(_c(c), 2.4))
            p.drawLine(QPointF(-12, -4 - k * 7), QPointF(12, -9 - k * 7))
        p.setClipping(False)
        p.setPen(Qt.PenStyle.NoPen)
        for k, c in enumerate(("#f87171", "#22d3ee", "#facc15")):
            p.setBrush(_c(c))
            p.drawEllipse(QPointF(-1.5 + k * 1.5, -28 + (k % 2) * 1.5), 2.4, 2.4)
        p.restore()


def _draw_scarf(p: QPainter, pose: Pose, side: bool = False) -> None:
    red, stripe = "#c0392b", "#ecf0f1"
    p.setPen(_pen(_c("#8e2a20"), 0.8))
    p.setBrush(_c(red))
    band = QRectF(-7, -91, 16, 7.5) if side else QRectF(-12.5, -91, 25, 7.5)
    p.drawRoundedRect(band, 3.5, 3.5)
    p.save()                                           # конец шарфа качается (инерция)
    pivot = QPointF(8.5 if side else 6.0, -86)
    p.translate(pivot)
    p.rotate(max(-40.0, min(6.0, pose.scarf_swing)) if side else pose.scarf_swing * 0.6)
    p.translate(-pivot.x(), -pivot.y())
    tail = QPainterPath(QPointF(6 if side else 4, -86))
    tail.lineTo(11 if side else 8, -86)
    tail.lineTo(13 if side else 11, -64)
    tail.lineTo(8 if side else 5, -64)
    tail.closeSubpath()
    p.drawPath(tail)
    p.setPen(_pen(_c(stripe), 1.3))
    for y in (-80, -74, -68):
        x0, x1 = (7.2, 12) if side else (5.2, 9.8)
        p.drawLine(QPointF(x0 + (y + 86) * 0.08, y), QPointF(x1 + (y + 86) * 0.1, y))
    p.setPen(_pen(_c(red), 0.9))
    for k in range(4):
        x = (8.4 if side else 5.6) + k * 1.4
        p.drawLine(QPointF(x, -64), QPointF(x + 0.4, -61))
    p.restore()
    p.setPen(_pen(_c(stripe), 1.3))
    p.drawLine(QPointF(band.left() + 3, band.center().y()), QPointF(band.right() - 3, band.center().y()))


def _draw_umbrella_closed(p: QPainter, hand: QPointF, pose: Pose) -> None:
    """Сложенный зонт в руке: крючок в кулаке, купол свёрнут, наконечник книзу; качается от встряхивания."""
    p.save()
    p.translate(hand)
    p.rotate(8.0 + math.sin(pose.t * 19.0) * 9.0 * (1.0 if pose.prop == "umbrella_closed" else 0.0))
    p.setPen(_pen(_c("#3a2a20"), 1.6))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(-4.5, -6.5, 6.0, 7.0), 0 * 16, 180 * 16)                     # крючок над кулаком
    p.drawLine(QPointF(1.5, -3.0), QPointF(1.5, 4.0))
    furl = QPainterPath(QPointF(-2.4, 4.0))
    furl.lineTo(5.4, 4.0)
    furl.quadTo(4.2, 20.0, 1.9, 34.0)
    furl.lineTo(1.1, 34.0)
    furl.quadTo(-1.2, 20.0, -2.4, 4.0)
    furl.closeSubpath()
    p.setPen(_pen(_c("#0f172a"), 0.9))
    p.setBrush(_c("#1e293b"))
    p.drawPath(furl)
    p.setPen(_pen(_c(P_ACCENT, 0.7), 1.0))                                          # зелёная полоса np::core
    p.drawLine(QPointF(-1.4, 12.0), QPointF(4.6, 12.5))
    p.setPen(_pen(_c("#9aa6b4"), 1.1))
    p.drawLine(QPointF(1.5, 34.0), QPointF(1.5, 37.0))                              # наконечник
    p.restore()


def _draw_umbrella(p: QPainter, hand: QPointF, pose: Pose, top_y: float = -184.0, top_x: float = 4.0,
                   shaft: bool = True, canopy: bool = True) -> None:
    sway = math.sin(pose.t * 1.6) * 3
    top = QPointF(top_x + sway, top_y)
    if shaft:
        p.setPen(_pen(_c("#3a2a20"), 1.6))
        p.drawLine(top, QPointF(hand.x(), hand.y() + 5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(hand.x() - 5, hand.y() + 1, 6, 8), 180 * 16, 180 * 16)    # ручка-крючок
    if not canopy:
        return
    dome = QPainterPath(QPointF(top.x() - 32, top.y() + 22))
    dome.cubicTo(top.x() - 30, top.y() - 6, top.x() + 30, top.y() - 6, top.x() + 32, top.y() + 22)
    for k in range(4, 0, -1):                                                        # фестоны снизу
        x0 = top.x() - 32 + k * 16
        dome.quadTo(x0 - 8, top.y() + 15, x0 - 16, top.y() + 22)
    dome.closeSubpath()
    p.setPen(_pen(_c("#0f172a"), 1.2))
    p.setBrush(_c("#1e293b"))
    p.drawPath(dome)
    p.setPen(_pen(_c(P_ACCENT, 0.8), 1.4))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(top.x() - 24, top.y() + 1, 48, 30), 25 * 16, 130 * 16)      # зелёная полоса np::core
    p.setPen(_pen(_c("#0f172a"), 1.0))
    for k in (-16, 0, 16):
        p.drawLine(QPointF(top.x(), top.y() - 1), QPointF(top.x() + k, top.y() + 19))


def _draw_newspaper(p: QPainter, pose: Pose) -> None:
    off = pose.peek * 15
    r = QRectF(-28, -98 + off, 56, 40)
    p.setPen(_pen(_c(PAPER_D), 1))
    p.setBrush(_c(PAPER))
    p.drawRect(r)
    p.setPen(_pen(_c(PAPER_D), 0.8))
    p.drawLine(QPointF(0, r.top() + 1), QPointF(0, r.bottom() - 1))
    header = QRectF(r.left() + 1, r.top() + 1, r.width() - 2, 12.5)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#172332"))
    p.drawRect(header)
    f = QFont("Segoe UI")
    f.setStyleHint(QFont.StyleHint.SansSerif)
    f.setPixelSize(10)
    f.setBold(True)
    p.setFont(f)
    p.setPen(_c("#ffffff"))
    p.drawText(header, Qt.AlignmentFlag.AlignCenter, "NP TIMES")
    p.setPen(_pen(_c("#8a857b"), 0.9))
    for col_x in (r.left() + 3, r.left() + 30):
        for k in range(5):
            y = r.top() + 16 + k * 4.6
            p.drawLine(QPointF(col_x, y), QPointF(col_x + (22 if k % 3 else 15), y))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#9aa6b4"))
    p.drawRect(QRectF(r.left() + 40, r.top() + 24, 12, 9))


def _draw_phone(p: QPainter, hand: QPointF) -> None:
    p.setPen(_pen(_c("#0b0f14"), 0.8))
    p.setBrush(_c("#1f2937"))
    p.drawRoundedRect(QRectF(hand.x() - 2.6, hand.y() - 9.5, 5.4, 11), 1.4, 1.4)
    p.setPen(_pen(_c(P_CYAN, 0.6), 0.6))
    p.drawLine(QPointF(hand.x() - 1.2, hand.y() - 8), QPointF(hand.x() + 1.2, hand.y() - 8))


def _draw_note(p: QPainter, hand: QPointF, t: float) -> None:
    """Жёлтый листок-напоминание в поднятой руке: булавка, строчки «от руки», загнутый уголок."""
    p.save()
    p.translate(hand.x() + 1.5, hand.y() - 13.5)
    p.rotate(-7 + math.sin(t * 2.4) * 2.0)
    w, h, f = 26.0, 24.0, 6.0
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#000000", 0.2))
    p.drawRect(QRectF(-w / 2 + 1.3, -h / 2 + 1.8, w, h))
    body = QPainterPath(QPointF(-w / 2, -h / 2))
    body.lineTo(w / 2, -h / 2)
    body.lineTo(w / 2, h / 2 - f)
    body.lineTo(w / 2 - f, h / 2)
    body.lineTo(-w / 2, h / 2)
    body.closeSubpath()
    p.setPen(_pen(_c("#c9a227"), 0.8))
    p.setBrush(_c("#fde68a"))
    p.drawPath(body)
    fold = QPainterPath(QPointF(w / 2, h / 2 - f))
    fold.lineTo(w / 2 - f, h / 2 - f)
    fold.lineTo(w / 2 - f, h / 2)
    fold.closeSubpath()
    p.setBrush(_c("#eab308"))
    p.drawPath(fold)
    p.setPen(_pen(_c("#6b4f10", 0.85), 1.0))
    p.setBrush(Qt.BrushStyle.NoBrush)
    for k, ln in enumerate((17.0, 12.5, 15.0, 7.5)):
        y = -h / 2 + 7.5 + k * 4.3
        line = QPainterPath(QPointF(-w / 2 + 4, y))
        x0 = -w / 2 + 4
        line.cubicTo(x0 + ln * 0.3, y - 1.1, x0 + ln * 0.6, y + 1.1, x0 + ln, y)
        p.drawPath(line)
    p.setPen(_pen(_c("#7f1d1d"), 0.6))                         # булавка
    p.setBrush(_c("#ef4444"))
    p.drawEllipse(QPointF(0, -h / 2 + 1.2), 2.3, 2.3)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#ffffff", 0.7))
    p.drawEllipse(QPointF(-0.7, -h / 2 + 0.5), 0.7, 0.7)
    p.restore()


def _draw_head_side(p: QPainter, pose: Pose) -> None:
    p.save()
    p.translate(0, pose.head_drop)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(SKIN_SH))
    p.drawRoundedRect(QRectF(-4.5, -93, 9, 9), 2, 2)
    p.setPen(_pen(_c(SKIN_SH), 0.8))
    p.setBrush(_c(SKIN))
    p.drawEllipse(QRectF(-14.5, -127, 31.5, 40))
    nose = QPainterPath(QPointF(15.2, -110))
    nose.quadTo(21.8, -103.5, 15.8, -101.2)
    nose.closeSubpath()
    p.drawPath(nose)
    p.setBrush(_c(SKIN_SH))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawEllipse(QPointF(-3.2, -107), 3.6, 5.4)
    if pose.glow > 0:
        p.setBrush(_c(P_CYAN, 0.10 * pose.glow))
        p.drawEllipse(QRectF(0, -117, 17, 28))
    beard = QPainterPath(QPointF(-6.5, -103))
    beard.cubicTo(-7.5, -93, 0, -86.5, 7, -86.5)
    beard.cubicTo(13, -86.5, 16.6, -91, 16.9, -96)
    beard.lineTo(14.2, -97.8)
    beard.cubicTo(10, -99.5, 3, -99.5, -6.5, -103)
    p.setBrush(_c(BEARD, 0.86))
    p.drawPath(beard)
    p.setBrush(_c(HAIR_GREY, 0.45))
    p.drawEllipse(QPointF(8, -88.6), 3.5, 1.8)
    p.setBrush(_c(BEARD))
    p.drawEllipse(QPointF(13.6, -98.4), 3.6, 1.5)
    if pose.mouth in ("grin", "o", "yawn"):
        p.setBrush(_c("#6e2a2a"))
        p.drawEllipse(QPointF(14.6, -95), 1.8 if pose.mouth == "o" else 2.4, 1.6 if pose.mouth != "yawn" else 2.6)
    else:
        p.setPen(_pen(_c("#e0907e"), 1.3))
        y2 = -96.2 if pose.mouth in ("smile",) else -95 if pose.mouth != "frown" else -94.2
        p.drawLine(QPointF(12, -95), QPointF(15.6, y2))
    hair = QPainterPath(QPointF(14.8, -117))
    hair.cubicTo(12, -132, -13, -133.5, -15.4, -113)
    hair.cubicTo(-15.8, -105, -13.5, -99.5, -10.6, -97.5)
    hair.lineTo(-7.6, -101)
    hair.cubicTo(-9, -106, -7, -112.5, -1, -117)
    hair.cubicTo(5, -119.8, 10, -119.2, 14.8, -117)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(HAIR))
    p.drawPath(hair)
    p.setBrush(_c(HAIR_GREY, 0.85))
    p.drawEllipse(QPointF(-5.5, -112.5), 2.6, 3.8)
    ex, ey = 9.6, -108.5
    if pose.eyes in ("closed", "happy"):
        p.setPen(_pen(_c("#3a2a20"), 1.3))
        if pose.eyes == "closed":
            p.drawArc(QRectF(ex - 2.6, ey - 2, 5.2, 4), 200 * 16, 140 * 16)
        else:
            p.drawArc(QRectF(ex - 2.6, ey - 1, 5.2, 4.5), 20 * 16, 140 * 16)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#ffffff"))
        r = 2.9 if pose.eyes == "wide" else 2.5
        p.drawEllipse(QPointF(ex, ey), r * 0.9, r)
        p.setBrush(_c("#3b2a1e"))
        p.drawEllipse(QPointF(ex + 1.1, ey + max(-1.0, min(1.0, pose.look[1])) * 0.8), 1.5, 1.5)
    gy = ey + pose.glasses_slip * 4
    p.setPen(_pen(_c(GLASSES), 1.5))
    p.setBrush(_c("#bfe9ff", 0.12 + 0.18 * pose.glow))
    p.drawRoundedRect(QRectF(5.6, gy - 4.6, 10, 9.2), 2.4, 2.4)
    p.setPen(_pen(_c(GLASSES), 1.1))
    p.drawLine(QPointF(5.6, gy - 2), QPointF(-2.6, gy - 3))
    p.setPen(_pen(_c("#ffffff", 0.6), 1.0))
    p.drawLine(QPointF(7.4, gy - 2.4), QPointF(9.2, gy - 3.4))
    shapes = {"raised": -2.4, "worried": -1.6, "angry": 1.4, "relaxed": 0.8, "focus": 0.8}
    dy = shapes.get(pose.brows, 0.0)
    p.setPen(_pen(_c(HAIR), 2.0))
    p.drawLine(QPointF(6, -116.4 + dy), QPointF(13.6, -116.4 + dy * (0.3 if pose.brows == "worried" else 1)))
    _draw_hat(p, pose, 1.0, side=True)
    p.restore()


def _draw_laptop_carry(p: QPainter, pose: Pose, hand: tuple, sw: float) -> None:
    """Закрытый чёрный ноутбук висит в руке за верхнюю кромку: крышка с белым логотипом NPCore."""
    p.save()
    p.translate(hand[0], hand[1])
    p.rotate(-max(-8.0, min(8.0, sw * 0.27)) + pose.laptop_sway)
    lid = QRectF(-0.6, 1.7, 21.0, 30.0)
    base = lid.translated(3.0, 2.0)
    p.setPen(_pen(_c(LAPTOP_RIM), 1.1))
    p.setBrush(_c(LAPTOP_D))
    p.drawRoundedRect(base, 2.6, 2.6)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c("#000000"))
    for dx in (3.0, base.width() - 6.0):            # ножки
        p.drawRoundedRect(QRectF(base.left() + dx, base.bottom() + 0.1, 2.7, 1.5), 0.7, 0.7)
    p.setPen(_pen(_c(LAPTOP_RIM), 1.3))
    p.setBrush(_c(LAPTOP))
    p.drawRoundedRect(lid, 2.4, 2.4)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(LAPTOP_L))                        # шарниры вдоль кромки
    for y in (lid.top() + 4.0, lid.bottom() - 9.0):
        p.drawRoundedRect(QRectF(lid.right() - 0.6, y, 2.2, 4.5), 0.8, 0.8)
    p.setBrush(_c("#ffffff", 0.12))                 # блик
    p.drawRoundedRect(QRectF(lid.left() + 2.5, lid.top() + 3.0, 1.4, 16.0), 0.7, 0.7)
    _draw_npcore_logo(p, lid.center().x(), lid.center().y() + 3.0, 15.0, mirror=pose.facing < 0)
    p.restore()


def _draw_laptop_open_side(p: QPainter, pose: Pose, center: tuple[float, float], sw: float) -> None:
    """Открытый ноутбук в руках перед грудью, экраном к себе. Повёрнут к зрителю на три четверти:
    видна клавиатурная часть и обратная сторона крышки — чёрная, с белым логотипом NPCore."""
    p.save()
    p.translate(*center)                         # center — передний край корпуса у живота
    p.rotate(-2.0 + sw * 0.06 + pose.laptop_sway * 0.15)
    depth, th = 24.0, 2.6                         # корпус от живота вперёд; толщина
    # корпус: верх (клавиатура видна сверху) и торец
    top = QPainterPath(QPointF(0.0, 0.0))
    top.lineTo(depth, -1.6)
    top.lineTo(depth + 3.2, -4.4)
    top.lineTo(3.2, -2.8)
    top.closeSubpath()
    p.setPen(_pen(_c(LAPTOP_RIM), 0.9))
    p.setBrush(_c(LAPTOP_L))
    p.drawPath(top)
    side_ = QPainterPath(QPointF(0.0, 0.0))
    side_.lineTo(depth, -1.6)
    side_.lineTo(depth, -1.6 + th)
    side_.lineTo(0.0, th)
    side_.closeSubpath()
    p.setBrush(_c(LAPTOP))
    p.drawPath(side_)
    p.setPen(_pen(_c("#000000", 0.55), 0.6))     # клавиши — пара штрихов
    for k in range(3):
        y0 = -0.9 - k * 0.75
        p.drawLine(QPointF(4.0 + k * 0.8, y0), QPointF(depth - 6.0 + k * 0.8, y0 - 1.1))
    # крышка: от дальнего края корпуса вверх, чуть откинута от себя; к зрителю — её спинка
    hinge = QPointF(depth + 1.6, -3.0)
    p.save()
    p.translate(hinge)
    p.rotate(9.0)
    lid = QRectF(-14.0, -23.0, 24.0, 23.0)
    p.setPen(Qt.PenStyle.NoPen)                  # свет экрана с его стороны
    glow = 0.5 + 0.5 * math.sin(pose.t * 2.2)
    p.setBrush(_c(P_CYAN, 0.18 + 0.08 * glow))
    p.drawRoundedRect(lid.adjusted(-2.2, -1.2, -lid.width() + 3.0, 0), 1.6, 1.6)
    p.setPen(_pen(_c(LAPTOP_RIM), 1.1))
    p.setBrush(_c(LAPTOP))
    p.drawRoundedRect(lid, 2.2, 2.2)
    p.setPen(_pen(_c(LAPTOP_L), 0.9))
    p.drawLine(QPointF(lid.left() + 2.5, lid.top() + 1.6), QPointF(lid.right() - 2.5, lid.top() + 1.6))
    _draw_npcore_logo(p, lid.center().x(), lid.center().y() + 2.6, 15.0, mirror=pose.facing < 0)
    p.restore()
    p.restore()


def _draw_side(p: QPainter, pose: Pose) -> None:
    """Профиль, лицом вправо (влево — зеркально): ходьба, бег, прыжок."""
    PANTS, PANTS_D, PANTS_RIM, SHOE = _legwear(pose)          # noqa: N806 — ночью треники и тапочки
    p.save()
    if pose.facing < 0:
        p.scale(-1, 1)
    pal = _palette(pose)
    ph = pose.walk or 0.0
    amp = 1.35 if pose.run else 1.0
    body = pose.bob
    hip = (-2.0, -43.0 + body) if pose.lean else (0.0, -43.0 + body)
    legs = []
    for k, phase in enumerate((ph + math.pi, ph)):          # дальняя, ближняя
        if pose.lean:   # опорная нога чуть впереди, вторая согнута, подошва — на окне за спиной
            tgt = (6.0, -4.0) if k == 0 else (-9.5, -27.0)
        elif pose.leap:
            tgt = (-3.0, -19.0 + body) if k == 0 else (8.0, -23.0 + body)
        else:
            tgt = (11 * amp * math.sin(phase), -4 - max(0.0, math.cos(phase)) * (9 if pose.run else 6))
        knee, foot = _ik(hip[0], hip[1], tgt[0], tgt[1], 21.0, 21.0, -1)
        legs.append((knee, foot))
    for k, (knee, foot) in enumerate(legs):
        path = QPainterPath(QPointF(*hip))
        path.lineTo(*knee)
        path.lineTo(*foot)
        p.strokePath(path, _pen(PANTS_D if k == 0 else PANTS, 11.5))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(("#0b0b0b" if SHOE != SLIPPER else "#4a2c22") if k == 0 else SHOE))
        if pose.lean and k == 1:
            p.save()                       # носок вниз, подошва прижата к окну
            p.translate(*foot)
            p.rotate(80)
            p.drawRoundedRect(QRectF(-5, -3.5, 15, 7), 3.5, 3.5)
            p.restore()
        else:
            p.drawRoundedRect(QRectF(foot[0] - 5, foot[1] - 3.5, 15, 7), 3.5, 3.5)

    p.save()
    p.translate(0, body)
    if pose.lean:                          # корпус откинут назад, лопатками в окно
        p.translate(-2, -43)
        p.rotate(-7)
        p.translate(2, 43)
    sh = (0.0, -80.0)
    sw = (14 if pose.run else 10) * math.sin(ph)
    hy = -62.0 if pose.run else -50.0
    far_h, near_h = (1 + sw * 0.75, hy), (2 - sw, hy)
    laptop_center = None
    if pose.leap:
        far_h, near_h = (20.0, -100.0), (25.0, -103.0)
    if pose.laptop == "under":             # старый вариант переноски в руке
        near_h = (14.5 - sw * 0.17, -49.0)
    elif pose.laptop == "open_walk":       # открытый ноутбук перед собой, обе руки снизу держат корпус
        k = 0.35 if pose.run else 0.12
        laptop_center = (8.0 + sw * 0.05, -60.5 + math.sin(ph * 2.0) * k * 3)
        far_h = (laptop_center[0] + 6.0, laptop_center[1] + 2.4)
        near_h = (laptop_center[0] + 13.0, laptop_center[1] + 2.0)
    if pose.lean:                          # руки скрещены на груди
        far_h, near_h = (11.0, -66.0), (13.0, -64.0)
        if pose.prop == "phone":
            near_h = (15.0, -96.0)
    if pose.umbrella:                      # под зонтом: дальняя рука держит ручку у груди
        far_h = (1.0 + math.sin(ph) * 0.8, -92.0)

    def arm(hand, col_, col_d, front: bool):
        bend = 1
        elbow, h = _ik(sh[0], sh[1], hand[0], hand[1], 18.0, 17.0, bend)
        path = QPainterPath(QPointF(*sh))
        path.lineTo(*elbow)
        if pal["rolled"]:
            fore = QPainterPath(QPointF(*elbow))
            fore.lineTo(*h)
            p.strokePath(fore, _pen(SKIN_SH, 6.4))
            p.strokePath(fore, _pen(SKIN if front else SKIN_SH, 5.0))
        else:
            path.lineTo(*h)
        p.strokePath(path, _pen(col_d, 9.4))
        p.strokePath(path, _pen(col_, 7.6))
        p.setPen(_pen(_c(SKIN_SH), 0.8))
        p.setBrush(_c(SKIN if front else SKIN_SH))
        p.drawEllipse(QPointF(*h), 3.5, 3.5)

    arm(far_h, pal["sleeve_d"], "#151b28" if pose.outfit == "suit" else pal["sleeve_d"], False)
    if pose.umbrella:                      # трость зонта — за головой
        _draw_umbrella(p, QPointF(*far_h), pose, top_y=-158.0, top_x=-1.0, canopy=False)
    torso = QPainterPath(QPointF(-9, -86))
    torso.lineTo(7, -86)
    torso.quadTo(12.5, -78, 12, -64)
    torso.lineTo(10.8, -41)
    torso.quadTo(0, -38.5, -10.8, -41)
    torso.lineTo(-11.2, -70)
    torso.quadTo(-12, -82, -9, -86)
    torso.closeSubpath()
    p.setPen(_pen(pal["body_d"], 1.2))
    p.setBrush(_c(pal["body"]))
    p.drawPath(torso)
    if pose.outfit == "suit" and pose.coat_lift > 0.05:
        flap = QPainterPath(QPointF(-9, -52))
        flap.lineTo(-16 - 3.0 * pose.coat_lift, -42 - 6.0 * pose.coat_lift)
        flap.lineTo(-8, -43)
        flap.closeSubpath()
        p.setPen(_pen(_c(SUIT_D), 0.8))
        p.setBrush(_c(SUIT_L))
        p.drawPath(flap)
    if pose.outfit == "home":                         # худи в профиль: капюшон на спине, шнурок спереди
        p.setPen(_pen(_c(HOOD_D), 0.9))
        for k in range(5):
            x = -9 + k * 4.5
            p.drawLine(QPointF(x, -45.5), QPointF(x, -41.5))
        p.setBrush(_c(HOOD_L))
        hood = QPainterPath(QPointF(-10.5, -78))
        hood.cubicTo(-14.5, -86, -8, -92, -2, -88)
        hood.lineTo(-6, -84)
        hood.closeSubpath()
        p.drawPath(hood)
        p.setPen(_pen(_c("#e8e1d3"), 0.9))
        p.drawLine(QPointF(9.2, -84.5), QPointF(10.6 + pose.tie_swing * 0.04, -73.5))
    elif pose.outfit == "sweater":
        p.setPen(_pen(_c(SWEATER_D), 0.9))
        for k in range(5):
            x = -9 + k * 4.5
            p.drawLine(QPointF(x, -45.5), QPointF(x, -41.5))
        p.setPen(_pen(_c("#c9ced6"), 0.8))
        p.setBrush(_c(SHIRT))
        col_ = QPainterPath(QPointF(4, -87))
        col_.lineTo(9, -86)
        col_.lineTo(6.5, -81.5)
        col_.closeSubpath()
        p.drawPath(col_)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(SHIRT))
        col_ = QPainterPath(QPointF(4.5, -87))
        col_.lineTo(9.5, -86)
        col_.lineTo(8.5, -80)
        col_.closeSubpath()
        p.drawPath(col_)
        tie_c, tie_d = _tie_colors(pose)
        tie = QPainterPath(QPointF(8.2, -84.5))
        tie.lineTo(10.6, -84)
        tie.lineTo(13.4, -61)
        tie.lineTo(11.6, -58.5)
        tie.lineTo(10.4, -61)
        tie.closeSubpath()
        lift = max(0.0, min(1.0, pose.tie_lift))       # назад его не пускает грудь, вперёд — отлетает
        ang = max(-40.0, min(4.0, pose.tie_swing)) * (1.0 - lift) \
            + lift * (165.0 + math.sin(pose.t * 23.0) * 10.0)
        p.save()
        p.translate(9.3, -84)
        p.rotate(ang)
        p.translate(-9.3, 84)
        p.setBrush(_c(tie_c))
        p.drawPath(tie)
        p.restore()
        p.setBrush(_c(tie_d))
        p.drawEllipse(QPointF(9.3, -84), 1.7, 1.7)
        if pose.outfit == "suit":
            lap = QPainterPath(QPointF(5.5, -86))
            lap.lineTo(9.6, -75)
            lap.lineTo(11, -62)
            p.strokePath(lap, _pen(SUIT_L, 2.2))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#151a24"))
            for by in (-53, -46):
                p.drawEllipse(QPointF(10.6, by), 1.2, 1.2)
            p.setBrush(_c(SHIRT))
            sq = QPainterPath(QPointF(-1, -70))
            sq.lineTo(5, -70)
            sq.lineTo(2.5, -73.5)
            sq.closeSubpath()
            p.drawPath(sq)
        else:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_c("#3a2a20"))
            p.drawRect(QRectF(-10.6, -45, 21.6, 4))
    if pose.scarf:
        _draw_scarf(p, pose, side=True)
    _draw_head_side(p, pose)
    if pose.laptop == "under":
        _draw_laptop_carry(p, pose, near_h, sw)
    elif pose.laptop == "open_walk" and laptop_center is not None:
        _draw_laptop_open_side(p, pose, laptop_center, sw)
    arm(near_h, pal["sleeve"], pal["sleeve_d"], True)
    if pose.laptop == "open_walk" and laptop_center is not None:   # большой палец на краю корпуса
        p.setPen(_pen(_c(SKIN_SH), 0.7))
        p.setBrush(_c(SKIN))
        p.drawEllipse(QPointF(near_h[0] + 0.6, near_h[1] - 2.6), 1.6, 1.3)
    if pose.lean and pose.prop == "phone":
        _draw_phone(p, QPointF(*near_h))
    if pose.umbrella:                      # купол — над головой, поверх всего
        _draw_umbrella(p, QPointF(*far_h), pose, top_y=-158.0, top_x=-1.0, shaft=False)
    p.restore()
    p.restore()


def draw_nicholas(p: QPainter, pose: Pose) -> None:
    p.save()
    if pose.squeeze != 1.0:
        p.scale(max(0.2, pose.squeeze), 1.0)
    if pose.dangle is None and not pose.air and not pose.leap and not pose.sit_edge:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c("#000000", 0.22))
        p.drawEllipse(QRectF(-36, -5, 72, 10) if pose.sit else QRectF(-26, -4.5, 52, 9))
    if pose.laptop == "ground" and pose.lap_fly is None:
        _draw_laptop_ground(p, pose)
    if pose.side:
        _draw_side(p, pose)
        p.save()
        p.translate(0, pose.bob)
        _draw_fx(p, pose)
        p.restore()
        p.restore()
        return
    if pose.squash > 0:
        p.scale(1 + 0.14 * pose.squash, 1 - 0.14 * pose.squash)
    if pose.dangle is not None:
        p.translate(0, -88)
        p.rotate(pose.dangle)
        p.translate(0, 88)

    body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
    _draw_legs(p, pose, -43 + body)
    p.save()
    p.translate(pose.hip_x, body)
    if pose.body_tilt:
        p.translate(0, -43)
        p.rotate(pose.body_tilt)
        p.translate(0, 43)
    _draw_torso(p, pose)
    _draw_snow_shoulders(p, pose)
    if pose.scarf:
        _draw_scarf(p, pose)
    p.save()
    p.translate(0, pose.head_drop)
    _draw_head(p, pose)
    p.restore()
    if pose.laptop in ("under", "tuck"):
        _draw_laptop_under(p, -1)                  # под левой рукой — той же, что носит его
    elif pose.laptop == "hug":
        _draw_laptop_hug(p)
    elif pose.laptop == "flying" and pose.lap_fly is not None and pose.lap_fly[3] in ("tuck", "hug"):
        x, y, rot, mode, k = pose.lap_fly          # под мышку и к груди — за руками, а не поверх них
        p.save()
        p.translate(x - pose.hip_x, y - body)
        p.rotate(rot)
        if mode == "tuck":
            p.scale(max(0.05, k), 1.0)
        _draw_laptop_closed(p)
        p.restore()
    if pose.prop == "newspaper":
        _draw_arms(p, pose)
        p.save()
        if pose.prop_k < 1.0:                      # разворачивает газету
            p.translate(0, -78)
            p.scale(max(0.05, pose.prop_k), 0.55 + 0.45 * pose.prop_k)
            p.translate(0, 78)
        _draw_newspaper(p, pose)
        p.restore()
        _draw_arms(p, pose, hands_only=True)
    elif pose.laptop == "show":
        _draw_arms(p, pose)
        _draw_laptop_show(p, pose)
        _draw_arms(p, pose, hands_only=True)
    elif pose.prop == "note":
        hands = _draw_arms(p, pose)
        _draw_note(p, hands[1], pose.t)
        _draw_arms(p, pose, hands_only=True)
        if pose.laptop == "hand_l":
            _draw_laptop_hang(p, hands[0], -1, pose)
    else:
        hands = _draw_arms(p, pose)
        if pose.laptop == "open":                  # руки — за крышкой, на клавиатуре; крышка поверх
            _draw_laptop_open(p, pose, laptop_open_y(pose))         # сидя — стоит на коленях
            for i in (0, 1):
                if pose.grip[i]:                   # придерживает снаружи за край — кисть видна
                    _draw_arms(p, pose, hands_only=True, only=i)
        _draw_sparks(p, hands, pose)
        if pose.laptop in ("hand_l", "hand_r"):
            i = 0 if pose.laptop == "hand_l" else 1
            _draw_laptop_hang(p, hands[i], -1 if i == 0 else 1, pose)
        if pose.cup >= 0:
            _draw_cup(p, hands[1], pose)
        if pose.prop == "phone":
            _draw_phone(p, hands[1])
        elif pose.prop == "umbrella_closed":
            _draw_umbrella_closed(p, hands[1], pose)
            _draw_arms(p, pose, hands_only=True, only=1)     # кулак — поверх ручки
        if pose.umbrella:
            _draw_umbrella(p, hands[1], pose)
    _draw_fx(p, pose)
    p.restore()
    if (pose.laptop == "flying" and pose.lap_fly is not None
            and pose.lap_fly[3] not in ("tuck", "hug")):          # кладёт, поднимает, открывает
        x, y, rot, mode, k = pose.lap_fly
        k = max(0.04, min(1.0, k))
        p.save()
        if mode == "lay":                              # (x, y) — нижнее заднее ребро; k — насколько лёг
            if y > -6.0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_c("#000000", 0.22 * max(0.0, min(1.0, (y + 6.0) / 6.0))))
                p.drawEllipse(QRectF(x - 15.0, -2.4, 30.0, 4.8))
            _draw_laptop_box(p, x, y, k, rot)
        elif mode == "closed":
            p.translate(x, y)
            p.rotate(rot)
            p.translate(0, 8.5)                        # переворачивается вокруг середины
            p.scale(1.0, k)
            p.translate(0, -8.5)
            _draw_laptop_closed(p)
        elif mode == "open":                           # крышка складывается к основанию
            p.translate(x, y)
            p.scale(1.0, k)
            _draw_laptop_open(p, pose, 0.0)
        else:                                          # «show»: экран к зрителю складывается вниз
            p.translate(x, y)
            p.scale(1.0, k)
            p.translate(0, 70.0)
            _draw_laptop_show(p, pose)
        p.restore()
    p.restore()

# ═══════════════════════════════════════════════════════════════════════════
#  Реплики
# ═══════════════════════════════════════════════════════════════════════════
PHRASES: dict[str, list[str]] = {
    "hello_morning": ["Доброе утро, {name}! Кофе уже на подходе.", "Утро. Почты много, багов мало — надеюсь.",
                      "Доброе утро! Я на месте, ноутбук заряжен."],
    "hello_day": ["Добрый день, {name}! Николас на связи.", "Привет, {name}! Чем займёмся?",
                  "О, {name}! Я как раз допил кофе."],
    "hello_evening": ["Добрый вечер, {name}. Ещё немного поработаем?", "Вечер — лучшее время для рефакторинга.",
                      "Привет! День был длинный?"],
    "hello_night": ["{name}, уже ночь… Ну ладно, я с тобой.", "Ночная смена? Беру ноутбук.",
                    "Не спится? Мне тоже."],
    "pet": ["Ой, это щекотно было!", "Спасибо, мне приятно.", "Да ладно, я просто хорошо выгляжу.", "Аккуратнее, у меня тут важные мысли.", "Это за вчерашний коммит?", "Хе-хе, щекотно.", "Чем могу помочь?", "Да-да, я тут.", "Осторожно, костюм итальянский.",
            "Не трогай очки — только протёр.", "Я на созвоне… ладно, уже нет.", "Николас, к вашим услугам.",
            "Приятно, когда тебя замечают.", "Ещё раз — и попрошу прибавку."],
    "annoyed": ["Так, хватит, я работаю!", "{name}, у меня дедлайн!", "Сейчас уйду в отпуск. В /tmp."],
    "pet_sleep": ["М-м? Я не спал. Я думал.", "А? Что? Я просто моргнул."],
    "dragged": ["Я не чемодан!", "Опустите, пожалуйста, я на работе.", "Вид отсюда, конечно, отличный…", "Эй-эй-эй!", "Поставь меня!", "Я боюсь высоты!", "Аккуратнее, тут ноутбук!",
                "Куда мы летим?!"],
    "landed": ["Посадка выполнена.", "Гравитация работает. Проверено.", "Уф. Мягкая посадка.", "Хорошо, что не на клавиатуру.", "Галстук цел. Очки целы. Я цел.",
               "Можно было и лифтом…"],
    "work": ["Так-с, где мы остановились?", "Рефакторинг — моя медитация.", "Ещё пять минут кода — и кофе.", "Так, открываю ноутбук.", "Пара строчек кода — и всё.", "Работаем.",
             "Сейчас закоммичу… через часик.", "Пишу код. Не отвлекай… шучу, отвлекай."],
    "coffee": ["Кофе! Ты читаешь мои мысли.", "Вот это сервис!", "Ммм, вот теперь можно жить.", "Кофе — быстрый билд для мозга.", "Спасибо! Ты лучший.",
               "Чёрный, без сахара. Как мой юмор."],
    "too_much_coffee": ["Ещё кофе? У меня уже клавиатура дрожит.", "Я… вижу… звуки…",
                        "Сердце стучит в 140 BPM. Отличный темп для техно."],
    "chatter": ["Знаешь, что общего у меня и у твоего кода? Мы оба держимся на честном слове.", "Иногда думаю: а не написать ли свой фреймворк? Потом пью кофе, и проходит.", "У меня есть план. Он в бэклоге.", "Ещё одна вкладка — и браузер попросит убежища.", "Как говорил мой тимлид: «Это займёт пять минут».", "Обожаю звук закрывающегося тикета.", "Наблюдаю за твоей работой. Внимательно. Профессионально.", "Если не трогать прод, он не падает. Гениально.", "Сегодня хороший день, чтобы закрыть хотя бы одну задачу.", "Кажется, я забыл закоммитить…", "Python — это не змея, это образ жизни.",
                "Работает — не трогай.", "Где-то прямо сейчас падает прод. Не у нас.",
                "Этот созвон мог быть письмом.", "Табы или пробелы? Пробелы. Без обсуждений.",
                "print() — лучший отладчик, и мне не стыдно.", "Сегодня без багов. Ну, почти.",
                "Я Николас. Senior Desktop Inhabitant.", "У меня 99 проблем, и 98 из них — кэш.",
                "Документацию прочитаю потом. Обязательно.", "Если долго смотреть в логи, логи смотрят в тебя.",
                "Надо бы разобрать рабочий стол… А, я на нём живу.", "Хорошо стою. Высоко, все окна видно.",
                "Мечтаю об отпуске. Где-нибудь в /tmp.", "Ctrl+S — нажал на всякий случай.",
                "Однажды я отрефакторю этот мир.", "Мой костюм прошёл код-ревью.",
                "Кофе заканчивается, а задачи — нет.", "Говорят, в облаке тепло. Не верю.",
                "Интересно, а у курсора есть выходные?", "Я не ленюсь. Я в режиме энергосбережения."],
    "whistle": ["♪ Ту-ру-ру…", "♪ Насвистываю что-то из девяностых."],
    "hot": ["Ноутбук греется — значит, работает.", "На процессоре уже можно жарить яичницу.", "Жарковато… Кто-то компилирует?", "Процессор {cpu}%! Ослабляю галстук.",
            "Фух, вентиляторы на пределе.", "Тут жарче, чем на ретроспективе."],
    "cooled": ["Фух, отпустило.", "Остыли. Можно жить."],
    "ram": ["Память занята на {mem}%. Может, закрыть пару вкладок?", "Оперативка почти кончилась. Браузер опять?",
            "{mem}% памяти… Мне уже тесно."],
    "battery_low": ["Батарея {bat}%. Поищем зарядку?", "Заряд {bat}%. Я начинаю нервничать.",
                    "{bat}%… Где-то тут была розетка."],
    "battery_critical": ["{bat}%! Срочно к розетке!", "Батарея {bat}%! Сохраняй всё!"],
    "charger": ["О, питание! Спасибо.", "Заряжаемся ⚡", "Розетка найдена. Выдыхаю."],
    "unplugged": ["Отключили от сети — экономим.", "Работаем от батареи. Без резких движений."],
    "sleep": ["Пять минут… просто прикрою глаза.", "Никого нет? Тогда я вздремну.", "Режим энергосбережения…"],
    "tired_sleep": ["Сил нет… посплю немного.", "Энергия на нуле. Ухожу в спящий режим."],
    "back": ["Я уже начал скучать.", "Привет снова! Я всё сторожил.", "С возвращением, {name}!", "О, {name}! А я тут… работал. Честно.", "Вернулся! Я почти не скучал.",
             "Наконец-то! Без тебя скучно."],
    "wake": ["Я проснулся! Что я пропустил?", "Бодр и готов к работе."],
    "stretch": ["Ты за компьютером уже {mins} минут. Давай разомнёмся!", "{mins} минут без перерыва. Встань, потянись!",
                "Перерыв! Спина скажет спасибо."],
    "late": ["Уже {time}. Может, спать?", "{time}… Завтра тоже будет день, {name}.", "Ночь на дворе. Код подождёт."],
    "lunch": ["Обед! Не забудь поесть.", "Время обеда. Кофе — не еда, я проверял."],
    "friday": ["Пятница! В пятницу не деплоим.", "Пятница, вечер. Закрывай задачи — и отдыхать!"],
    "tired": ["Энергии маловато… кофе бы.", "Зеваю. Это не намёк. Хотя намёк."],
    "already": ["Я уже здесь!", "Звал? Я тут."],
    "status": ["{report}"],
    "think": ["Хм…", "Так-так-так…", "А если через рекурсию?.."],
    "bye": ["До встречи, {name}!", "Ушёл на перерыв. Пока!", "Всё, я домой. Не скучай!",
            "Побежал. Если что — зови!"],
    "climb": ["Хоп!", "Залезу повыше — оттуда лучше видно.", "Вид сверху — что надо.", "Паркур в костюме. Смотри!"],
    "on_window": ["Красивое окно. Посижу.", "Обожаю панорамный вид.", "Удобное окошко.", "Отсюда всё видно.", "Тёплый заголовок. Посижу тут."],
    "fell_off": ["Ой…", "Э-э… а где окно?", "Кажется, подо мной ничего нет…", "О-оу."],
    "scream": ["А-а-а-а!", "Ма-а-амочки!", "Ловите-е-е!", "Не так я представлял себе обе-е-ед!"],
    "recover": ["Я в порядке!", "Ничего. Так и задумывалось.", "Галстук цел — значит, жив.",
                "Запишите: это был плановый спуск.", "Очки на месте? На месте. Работаем.",
                "Окно, я тебе это припомню."],
    "knock": ["Тук-тук. {name}, ты тут?", "Эй, там, за экраном! Ты где?", "Тук-тук… Кофе остывает."],
    "dance": ["Музыку погромче!", "Танцуют все!", "Это мой фирменный деплой-данс.",
              "Раз-два, раз-два… главное — попадать в долю.", "Сборка зелёная — можно и потанцевать!",
              "Только никому не показывай, ладно?", "Диско не умерло, оно в легаси."],
    "sneeze": ["А… а… апчхи!", "Апчхи! Пыль в системнике, не иначе."],
    "bless": ["Будь здоров, Николас. — Спасибо, Николас.", "Извините. Аллергия на легаси-код."],
    "tip": ["Совет: Win+V — история буфера обмена. Включается один раз и спасает постоянно.",
            "Совет: Ctrl+Shift+T в браузере вернёт случайно закрытую вкладку.",
            "Совет: Win+. — эмодзи и спецсимволы в любом поле ввода.",
            "Совет: Win+стрелки раскладывают окна по половинкам экрана.",
            "Совет: в Python f'{x=}' печатает и имя, и значение. Для отладки — то что надо.",
            "Совет: python -m http.server — файловый сервер за секунду.",
            "Совет: pathlib удобнее os.path. Path('a') / 'b' — и никаких слэшей.",
            "Совет: breakpoint() в коде сразу открывает отладчик.",
            "Совет: enumerate(items, 1) — нумерация с единицы без лишних счётчиков.",
            "Совет: python -X importtime покажет, какой импорт тормозит запуск.",
            "Совет: Ctrl+Shift+Esc открывает Диспетчер задач напрямую.",
            "Совет: Win+L — заблокировать компьютер, уходя. Я посторожу.",
            "Совет: в проводнике Alt+↑ — на папку выше.",
            "Совет: git stash спрячет незаконченные правки, git stash pop вернёт.",
            "Совет: git commit --amend поправит последний коммит, пока он не запушен.",
            "Совет: functools.lru_cache — кэш одной строчкой.",
            "Совет: в PowerShell переменные окружения — это $env:ИМЯ, а не %ИМЯ%.",
            "Совет: Ctrl+Backspace удаляет слово целиком."],
    "joke": ["Почему программисты путают Хэллоуин и Рождество? Потому что Oct 31 == Dec 25.",
             "— Сколько программистов нужно, чтобы вкрутить лампочку? — Ни одного, это аппаратная проблема.",
             "Оптимист видит стакан наполовину полным, пессимист — пустым, программист — в два раза больше нужного.",
             "Код работает, и я не знаю почему. Код не работает, и я не знаю почему. Стабильность!",
             "Есть 10 типов людей: те, кто понимает двоичную систему, и те, кто нет.",
             "Говорят, хороший код документирует себя сам. Мой пока только жалуется.",
             "Тестировщик заходит в бар, заказывает 1 пиво, 0 пив, -1 пиво и ящерицу. Первый посетитель "
             "спрашивает, где туалет, — бар сгорает.",
             "— У меня всё работает! — Отлично, тогда отправим в прод твой компьютер.",
             "Я не прокрастинирую. Я выполняю ленивые вычисления.",
             "Нет ничего более постоянного, чем временное решение.",
             "Две самые сложные вещи в программировании: инвалидация кэша, именование и ошибки на единицу.",
             "Утром: «только поправлю одну строчку». Вечером: рефакторинг половины проекта.",
             "Мой любимый паттерн проектирования — «давай перезагрузим».",
             "Программиста попросили купить батон, а если будут яйца — взять десяток. Он принёс десять батонов.",
             "Кофе — это способ, которым программист превращает сон в код.",
             "Ставлю на тумбочку два стакана: с водой — если захочу пить, и пустой — если не захочу."],
    "monday": ["Понедельник. Держимся, {name}.", "Новая неделя — новые баги. Шучу, новые фичи."],
    "wednesday": ["Среда — экватор недели. Половина позади!", "Среда. До пятницы рукой подать."],
    "weekend": ["Выходной, а мы за компьютером? Ну ладно, я тоже тут.", "Выходные — лучшее время для своих проектов."],
    "milestone": ["Мы знакомы уже {span}! Спасибо, что ты есть, {name}.", "Уже {span} вместе. Отличная команда!"],
    "feb23": ["С 23 февраля, {name}! Защищаем прод от багов!"],
    "mar8": ["С 8 марта! Поздравь сегодня всех важных женщин в своей жизни."],
    "apr1": ["С 1 апреля! Кстати, у тебя Caps Lock включён. Шучу.", "Сегодня я не верю ни одному сообщению об ошибке."],
    "progday": ["С Днём программиста, {name}! 256-й день года — для своих.", "Сегодня наш день! С Днём программиста!"],
    "fri13": ["Пятница, 13-е. Сегодня точно не деплоим.", "Пятница 13-е… бэкапы на месте? Проверь."],
    "app_code": ["О, кодим! Я тоже открою ноутбук.", "Пишешь код? Я буду ревьюером.",
                 "Если что — я резиновая уточка. Объясняй мне.", "Не забудь про тесты. Шучу. Но не забудь."],
    "app_1c": ["1С… Держись, {name}.", "Конфигуратор? Уважаю смелых.", "Запросы в 1С — тоже искусство."],
    "app_chat": ["Кому пишешь? Передавай привет.", "Мессенджер — главный враг дедлайна.",
                 "Ответь и возвращайся к работе."],
    "app_excel": ["Таблички… Уважаю.", "ВПР или ИНДЕКС+ПОИСКПОЗ? Вот в чём вопрос.", "Только не объединяй ячейки, прошу."],
    "app_word": ["Пишешь документ? Не забудь сохранить.", "Ctrl+S, просто на всякий случай."],
    "app_terminal": ["Терминал — моё любимое окно.", "Аккуратнее с rm -rf.", "Чёрный экран — признак серьёзных намерений."],
    "app_browser": ["Ищешь что-то? Я бы начал с документации.", "Только не открывай сто вкладок, ладно?"],
    "app_youtube": ["Видео? Я тоже посмотрю краем глаза.", "Перерыв — это правильно.", "Один ролик. Ну ладно, два."],
    "app_github": ["GitHub! Не забудь закоммитить.", "Звёздочки ставишь? Себе тоже поставь."],
    "app_breach": ["Опять взламываешь? Удачи!", "Breach! Покажи класс.", "Я болею за тебя. Тихо-тихо."],
    "app_laptopcare": ["Проверяешь ноутбук? Я и так скажу: живой.", "LaptopCare — мой коллега по цеху."],
    "app_taskmgr": ["Диспетчер задач? Что-то тормозит?", "Ищешь, кто ест память? Это не я."],
    "app_games": ["Играем? Я посторожу.", "Steam открыт — работа закрыта."],
    "ride": ["Поехали!", "Держусь!", "Плавнее, пожалуйста!"],
    "jump_down": ["Спускаюсь.", "Оп!", "Пойду пройдусь внизу."],
    "newspaper": ["Так, что пишут…", "«Python снова на первом месте». Ну конечно.",
                  "Курс биткоина… не, не интересно.", "О, статья про табы и пробелы. Сейчас поругаемся."],
    "phone": ["Да… да… давайте созвонимся.", "Алло? Нет, это не служба поддержки.",
              "Да, я на совещании. Да, прямо сейчас.", "Нет, мы не будем переписывать всё на Rust."],
    "nap_desk": ["Хр-р… (уснул прямо за ноутбуком)", "Пять минут… прямо на клавиатуре…"],
    "caught": ["Поймал!", "Попался, курсор!", "Ха! Мой!", "Есть! Реакция — как на пятничный деплой."],
    "chase": ["Стой! Куда?!", "Сейчас поймаю!", "Иди сюда, курсор!"],
    "birthday": ["С днём рождения, {name}! 🎉", "{name}, с днём рождения! Сегодня без багов — это мой подарок."],
    "newyear": ["С наступающим, {name}! 🎄", "С Новым годом! Пусть всё компилируется с первого раза."],
    "halloween": ["Сладость или гадость? Гадость — это легаси-код.", "С Хэллоуином! Самое страшное — прод без бэкапа."],
    "friday_outfit": ["Пятница — свитер вместо костюма.", "Пятничный дресс-код: свитер и хорошее настроение."],
    "jacket_off": ["Жарко. Сниму-ка пиджак.", "Всё, пиджак долой — процессор греет."],
    "lean": ["Хорошо стоим.", "Подпираю окно, чтобы не упало.", "Окно высокое — залезать не буду, обопрусь.", "Хорошая стенка. Надёжная.",
             "Постою тут, пока ты работаешь.", "Опёрся. Стою красиво."],
    "lost_wall": ["Ой! Стенку убрали!", "Эй, я же опирался!", "Предупреждать надо, когда окна двигаешь!"],
    "calm_rain": ["Включаю дождик. Под него хорошо думается.", "Дождь за окном, чай в кружке — красота.",
                  "Шшш… дождь. Можно никуда не спешить."],
    "calm_waves": ["Прибой. Вдох — волна, выдох — волна.", "Море на рабочем столе. Отпуск, почти.",
                   "Слушаем волны. Дедлайны подождут минутку."],
    "calm_fire": ["Камин разожжён. Погреем руки?", "Потрескивает… уютно, как в хижине.",
                  "Камин включил. Плед, к сожалению, не входит в комплект."],
    "calm_forest": ["Лес. Ветер, птицы — и ни одного митинга.", "Пойдём в лес. Мысленно.",
                    "Птички поют — значит, всё нормально."],
    "calm_brown": ["Мягкий шум — для фокуса. Отвлекаться не дам.", "Шум включил. Отличный фон для работы.",
                   "Ровный шум — и мир стал тише."],
    "calm_off": ["Тишина. Тоже хорошо.", "Выключил звуки. Отдохнули?", "Всё, тихо."],
    "calm_timer": ["Время вышло — выключаю звуки. Как ты?", "Звуки отыграли. Надеюсь, стало спокойнее.",
                   "Таймер: звуки выключены. Можно потянуться."],
    "matrix": ["Видишь? Это код. Я в нём живу.", "Следуй за белым курсором…",
               "Красная таблетка — кофе, синяя — тоже кофе. Выбор за тобой.", "Это не баг. Это дежавю.",
               "Ложки не существует. А дедлайн — существует.", "Иногда мне кажется, что я — просто скрипт. Странное чувство.",
               "Я уже не вижу символы. Вижу логику. Ну, почти."],
    "calm_nosound": ["Не получается включить звук: нет QtMultimedia или звукового устройства."],
    "startle": ["Ой!", "Фух, напугал!", "Воу, полегче!", "Чуть очки не сбил!"],
    "high_five": ["Есть контакт!", "Йес! Пять!", "Вот это я понимаю — командная работа!", "Хлоп! Отличный удар."],
    "five_offer": ["Дай пять!", "Ну-ка, пять!", "Пятюню?", "Отличная работа — дай пять!"],
    "five_missed": ["Ну ладно…", "Оставил меня без пятюни.", "Эх. В следующий раз.", "Не пять, так не пять."],
    "handshake_offer": ["О, привет! Пожмём руки?", "Здравствуй, курсор!", "Рад видеть. Руку?"],
    "handshake": ["Рад пожать руку!", "Договорились!", "Приятно иметь дело.", "Крепкое рукопожатие — залог деплоя."],
    "point_cursor": ["Вон он, курсор!", "Поймал взглядом!", "Куда это он помчался?", "Вижу-вижу, где ты."],
    # погода (по данным NPCore или города)
    "weather_rain": ["На улице дождь, {temp}. Зонт я на всякий случай взял.",
                     "Дождик… Хорошо, что мы под крышей.", "Льёт. Самое время для чая и кода."],
    "weather_snow": ["Снег идёт! {temp}. Шарф на месте.", "Снегопад за окном. Красота — и никуда не надо.",
                     "Белым-бело. Я в шарфе, не волнуйся."],
    "weather_frost": ["{temp} на улице. Достал шапку и шарф.", "Мороз {temp}! Даже ноутбук дрожит.",
                      "Холодрыга. Одевайся теплее, если выйдешь."],
    "weather_cold": ["Похолодало: {temp}. Шарф — наше всё.", "На улице {temp}. Надел шарф, на всякий случай."],
    "weather_hot": ["{temp} — жарко! Пиджак долой.", "Жара {temp}. Работаем в рубашке.",
                    "На улице {temp}. Пей воду, я прослежу."],
    "weather_mild": ["На улице {temp}, вполне прилично.", "Погода {temp} — ни жарко ни холодно. Костюм в самый раз."],
    "rain_arrive": ["Ну и льёт сегодня! Сейчас стряхну зонт.", "Фух, промок чуть-чуть. Зонт спас.",
                    "Дождь как из ведра. Зонт — сушиться!"],
    "snow_arrive": ["Брр, метёт! Сейчас отряхнусь.", "Снега-то навалило! Минутку, стряхну.",
                    "Пришёл как снеговик. Отряхиваюсь."],
    "frost_arrive": ["{temp}! Пальцы не гнутся… Сейчас отогрею.", "Ух, мороз. Подышу на руки — и за работу."],
    "heat_arrive": ["Фух, жара {temp}! Дайте отдышаться.", "На улице пекло. Обмахнусь — и начнём."],
    # ночной режим
    "night_start": ["Всё, рабочий день закончен — переоделся в домашнее.",
                    "Ночь. Худи, тапочки — красота. Говорю тише.", "Перехожу в ночной режим. Шёпотом."],
    "morning_dress": ["Доброе утро! Снова в костюме.", "Утро. Костюм выглажен, галстук на месте."],
    "bedtime_1": ["{name}, уже {time}. Может, закругляемся?", "{time}… Давай допишем — и спать?",
                  "Уже {time}. Хороший момент сохраниться и выключить свет."],
    "bedtime_2": ["{time}. Сохраняй, коммить — и в кровать.", "{time}. Завтра голова скажет спасибо за сон.",
                  "{name}, {time}. Код никуда не убежит, честно."],
    "bedtime_3": ["{time}. Я серьёзно: утром всё получится быстрее.", "{name}, {time}. Даже сервера ночью отдыхают.",
                  "Уже {time}… Я зеваю за двоих. Спать?"],
    "night_coffee": ["Кофе в {time}? Давай лучше ромашковый чай.", "Ночью кофе не наливаю. Только чай.",
                     "Чай с мятой — и спать. Договорились?"],
}
# 0 — важное (говорит даже «молчун»), 1 — события, 2 — болтовня
PRIORITY = {"battery_critical": 0, "already": 0, "status": 0, "bye": 0, "birthday": 0, "newyear": 0,
            "calm_rain": 0, "calm_waves": 0, "calm_fire": 0, "calm_forest": 0, "calm_brown": 0, "calm_off": 0,
            "calm_timer": 0, "calm_nosound": 0,
            "point_cursor": 2, "five_missed": 2, "startle": 2, "climb": 2, "on_window": 2, "lean": 2, "tip": 2, "joke": 2, "dance": 2, "sneeze": 2, "bless": 2,
            "app_code": 2, "app_1c": 2, "app_chat": 2, "app_excel": 2, "app_word": 2, "app_terminal": 2,
            "app_browser": 2, "app_youtube": 2, "app_github": 2, "app_breach": 2, "app_laptopcare": 2,
            "app_taskmgr": 2, "app_games": 2, "monday": 2, "wednesday": 2, "weekend": 2, "jump_down": 2, "newspaper": 2, "phone": 2, "nap_desk": 2, "chase": 2,
            "chatter": 2, "whistle": 2, "work": 2, "tired": 2, "think": 2}
COOLDOWN = {"pet": 4, "dragged": 6, "landed": 8, "hot": 300, "ram": 900, "battery_low": 600,
            "battery_critical": 180, "charger": 30, "unplugged": 120, "sleep": 60, "back": 60,
            "stretch": 1500, "late": 3600, "work": 180, "tired": 900, "think": 120, "cooled": 120,
            "climb": 120, "on_window": 120, "fell_off": 10, "ride": 90, "jump_down": 60, "newspaper": 300,
            "high_five": 3, "handshake": 20, "point_cursor": 300, "five_offer": 20, "five_missed": 60,
            "handshake_offer": 60, "phone": 300, "nap_desk": 300, "caught": 5, "chase": 60, "jacket_off": 1800, "lean": 180, "lost_wall": 10}
CHATTER_INTERVAL = {0: None, 1: (9 * 60, 16 * 60), 2: (3 * 60, 6 * 60)}
SIZES = {"S": 0.8, "M": 1.0, "L": 1.3}
SLEEP_IDLE = 5 * 60          # столько секунд без мыши и клавиатуры — и он засыпает


DEFAULT_STATE = {
    "night_mode": True, "weather_on": True, "weather_src": "auto", "weather_city": "", "social_gestures": True, "resource_saver": True,
    "weather_last": None, "hotkey": True, "wake_by_name": True, "voice_control_enabled": True, "mic_sensitivity": "normal", "capture_queue": [],
    "allowed_programs": [], "voice_aliases": {}, "voice_macros": {},
    "tts_on": False, "tts_rate": 0.0, "tts_volume": 0.8,
    "opacity": 1.0, "hover_solid": False, "click_through": True, "transparency_mode": False, "always_on_top": True,  # изначально полностью непрозрачный
    "inertia": True, "sound_effects": True,
    "user_name": "Никита", "chattiness": 1, "size": "M", "hide_fullscreen": True, "hidden": False,
    "x_frac": 0.82, "first_seen": "", "energy": 80.0, "mood": 65.0, "saved_at": 0.0,
    "wardrobe": "auto", "seasonal": True, "birthday": "", "app_comments": True, "entrance": "walk",
    "coffee_times": [], "flags": {},
    "lc_hints": True, "lc_seen_ts": 0.0, "lc_seen_events": [],
    "rem_shown": [],                            # какие напоминания из бота уже показаны: "id:ts"
    "calm": {"volume": "mid", "timer": 30, "duck": True, "last": ""},   # звуки для спокойствия
    "speech": "normal",                         # как долго держать реплику: short | normal | long
    "stats": {"coffee": 0, "pets": 0, "lines": 0, "sleeps": 0, "overheats": 0, "drops": 0,
              "talks": 0, "minutes": 0, "caught": 0, "climbs": 0, "leans": 0},
}


def load_state() -> dict:
    st = json.loads(json.dumps(DEFAULT_STATE))
    try:
        data = json.loads((DATA_DIR / "nicholas.json").read_text("utf-8"))
        if isinstance(data, dict):
            stats = {**st["stats"], **(data.get("stats") or {})}
            st.update(data)
            st["stats"] = stats
    except (OSError, ValueError):
        pass
    st["user_name"] = "Никита"
    if not st["first_seen"]:
        st["first_seen"] = dt.date.today().isoformat()
    st["transparency_mode"] = bool(st.get("transparency_mode", False))
    st["opacity"] = 0.5 if st["transparency_mode"] else 1.0
    st["hover_solid"] = st["transparency_mode"]
    # пока программа была закрыта, он отдыхал
    away_h = max(0.0, (time.time() - float(st.get("saved_at") or time.time())) / 3600)
    st["energy"] = min(100.0, st["energy"] + away_h * 12)
    return st


def save_state(st: dict) -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        st["saved_at"] = time.time()
        path = DATA_DIR / "nicholas.json"
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(st, ensure_ascii=False, indent=1), "utf-8")
        os.replace(tmp, path)
    except OSError:
        log.exception("save")


def fmt_num(v: float) -> str:
    return f"{int(v):,}".replace(",", " ")


def make_icon(size: int = 64) -> QIcon:
    """Портрет Николаса для трея и exe."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#10161d"))
    p.drawRoundedRect(QRectF(1, 1, size - 2, size - 2), size * 0.22, size * 0.22)
    k = size / 50.0
    p.translate(size / 2, size / 2)
    p.scale(k, k)
    p.translate(0, 104)
    draw_nicholas(p, Pose(mouth="smile", t=1.0, look=(0.0, 0.2)))
    p.end()
    return QIcon(pm)




# ═══════════════════════════════════════════════════════════════════════════
#  Звуки для спокойствия: синтезируются на чистом Python (без numpy и без файлов
#  из интернета) один раз и кладутся в Data\Nicholas\sounds\*.wav; петля бесшовная
# ═══════════════════════════════════════════════════════════════════════════
CALM_SR = 16000                    # Гц — для фоновых звуков достаточно
CALM_LEN = 24                      # секунд в петле (делится на периоды волн)
CALM_SOUNDS = {"rain": "Дождь", "waves": "Прибой", "fire": "Камин", "forest": "Лес", "brown": "Мягкий шум"}
CALM_VOLUMES = {"low": ("Тихо", 0.18), "mid": ("Средне", 0.32), "high": ("Громче", 0.5)}
CALM_SYNTH_VER = 1


def _calm_noise(n: int, rng: random.Random, kind: str) -> list:
    """Белый → розовый (фильтр Келлета) или коричневый (интегратор с утечкой) шум."""
    g = rng.gauss
    out = [0.0] * n
    if kind == "brown":
        b = 0.0
        for i in range(n):
            b = b * 0.996 + g(0.0, 1.0) * 0.06
            out[i] = b
        return out
    b0 = b1 = b2 = 0.0
    for i in range(n):
        w = g(0.0, 1.0)
        b0 = 0.99765 * b0 + w * 0.0990460
        b1 = 0.96300 * b1 + w * 0.2965164
        b2 = 0.57000 * b2 + w * 1.0526913
        out[i] = (b0 + b1 + b2 + w * 0.1848) * 0.18
    return out


def _calm_lowpass(x: list, a: float) -> list:
    y, out = 0.0, [0.0] * len(x)
    for i, v in enumerate(x):
        y += a * (v - y)
        out[i] = y
    return out


def _calm_highpass(x: list, a: float) -> list:
    lp, out = 0.0, [0.0] * len(x)
    for i, v in enumerate(x):
        lp += a * (v - lp)
        out[i] = v - lp
    return out


def _calm_add_burst(buf: list, at: int, length: int, amp: float, rng: random.Random, decay: float,
                    tone: float = 0.0) -> None:
    """Короткий всплеск: шум (и/или тон) с экспоненциальным затуханием — капля, треск, щелчок."""
    n = len(buf)
    g = rng.gauss
    hp = 0.0
    w = 2 * math.pi * tone / CALM_SR
    for j in range(length):
        i = at + j
        if i >= n:
            break
        env = math.exp(-j * decay)
        s = g(0.0, 1.0)
        hp += 0.35 * (s - hp)
        v = (s - hp) * (1.0 - min(1.0, tone)) if tone < 1 else math.sin(w * j)
        buf[i] += v * env * amp


def _calm_chirp(buf: list, at: int, f1: float, f2: float, length: int, amp: float) -> None:
    ph = 0.0
    for j in range(length):
        i = at + j
        if i >= len(buf):
            break
        u = j / length
        f = f1 + (f2 - f1) * u
        ph += 2 * math.pi * f / CALM_SR
        env = math.sin(math.pi * u) ** 2
        buf[i] += math.sin(ph) * env * amp


def calm_synth(kind: str, seed: int = 7) -> list:
    """Петля CALM_LEN секунд, значения −1…1."""
    rng = random.Random(f"{kind}-{seed}")
    L = CALM_SR * CALM_LEN
    F = CALM_SR * 2                                     # хвост для бесшовного перехода
    n = L + F
    if kind == "brown":
        x = _calm_lowpass(_calm_noise(n, rng, "brown"), 0.25)
    elif kind == "rain":
        # мягкий «шелест» дождя: розовый шум, верха приглушены двумя фильтрами, низ — от коричневого
        hiss = _calm_highpass(_calm_lowpass(_calm_lowpass(_calm_noise(n, rng, "pink"), 0.42), 0.5), 0.03)
        body = _calm_lowpass(_calm_noise(n, rng, "brown"), 0.08)
        x = [h * 0.6 + b * 0.4 for h, b in zip(hiss, body)]
        drops = [0.0] * n
        for _ in range(int(CALM_LEN * 1.25 * 22)):            # мелкие капли
            _calm_add_burst(drops, rng.randrange(n), rng.randint(60, 240), rng.uniform(0.02, 0.1), rng, 0.035)
        drops = _calm_lowpass(drops, 0.5)                       # капли — без резкого звона
        x = [a + b for a, b in zip(x, drops)]
        for _ in range(int(CALM_LEN * 1.25 * 0.8)):           # редкие капли с водостока
            _calm_add_burst(x, rng.randrange(n), 900, rng.uniform(0.03, 0.07), rng, 0.006,
                            tone=rng.uniform(1300.0, 2600.0))
    elif kind == "waves":
        base = _calm_lowpass(_calm_noise(n, rng, "brown"), 0.18)
        foam = _calm_highpass(_calm_noise(n, rng, "pink"), 0.08)
        x = [0.0] * n
        for i in range(n):
            t = (i % L) / CALM_SR                              # периоды 8 и 12 с укладываются в петлю
            sw = 0.55 + 0.45 * math.sin(2 * math.pi * t / 12.0) * 0.6 + 0.4 * math.sin(2 * math.pi * t / 8.0 + 1.3) * 0.5
            brk = max(0.0, math.sin(2 * math.pi * t / 8.0 + 1.3 - 0.6)) ** 6     # пена — когда волна разбивается
            x[i] = base[i] * (0.35 + 0.65 * sw) + foam[i] * 0.22 * brk
    elif kind == "fire":
        rumble = _calm_lowpass(_calm_noise(n, rng, "brown"), 0.05)
        hiss = _calm_highpass(_calm_noise(n, rng, "pink"), 0.2)
        x = [r * 0.6 + h * 0.05 for r, h in zip(rumble, hiss)]
        t = 0
        while t < n:                                           # потрескивание — пачками
            t += int(rng.expovariate(3.0) * CALM_SR)
            for _ in range(rng.randint(1, 3)):
                _calm_add_burst(x, t + rng.randint(0, 900), rng.randint(20, 90), rng.uniform(0.08, 0.45), rng, 0.12)
        for _ in range(int(CALM_LEN * 1.25 * 0.35)):          # редкие хлопки полена
            _calm_add_burst(x, rng.randrange(n), 500, rng.uniform(0.25, 0.5), rng, 0.02)
    elif kind == "forest":
        wind = _calm_lowpass(_calm_noise(n, rng, "pink"), 0.03)
        leaves = _calm_highpass(_calm_noise(n, rng, "pink"), 0.15)
        x = [0.0] * n
        for i in range(n):
            t = (i % L) / CALM_SR
            gust = 0.5 + 0.5 * math.sin(2 * math.pi * t / 12.0 + 0.4) * math.sin(2 * math.pi * t / 24.0)
            x[i] = wind[i] * (0.6 + 0.6 * gust) + leaves[i] * 0.05 * gust
        for _ in range(9):                                     # птицы
            at = rng.randrange(n - CALM_SR)
            f = rng.uniform(2600.0, 4200.0)
            for k in range(rng.randint(2, 6)):
                ln = int(CALM_SR * rng.uniform(0.06, 0.14))
                _calm_chirp(x, at, f, f * rng.uniform(1.15, 1.5), ln, rng.uniform(0.05, 0.11))
                at += ln + int(CALM_SR * rng.uniform(0.03, 0.09))
    else:
        raise ValueError(kind)
    # бесшовная петля: хвост плавно накладываем на начало
    out = x[:L]
    for i in range(F):
        a = i / F
        out[i] = x[i] * a + x[L + i] * (1 - a)
    # убрать постоянную составляющую и нормировать
    mean = sum(out) / L
    peak = max(abs(v - mean) for v in out) or 1.0
    k = 0.85 / peak
    return [(v - mean) * k for v in out]


def calm_wav_bytes(samples: list, volume: float = 1.0) -> bytes:
    import struct
    vol = max(0.0, min(1.0, volume))
    pcm = array_mod.array("h", (int(max(-1.0, min(1.0, v * vol)) * 32000) for v in samples))
    if sys.byteorder != "little":
        pcm.byteswap()
    data = pcm.tobytes()
    head = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt " + struct.pack(
        "<IHHIIHH", 16, 1, 1, CALM_SR, CALM_SR * 2, 2, 16) + b"data" + struct.pack("<I", len(data))
    return head + data


# ═══════════════════════════════════════════════════════════════════════════
#  Окна как платформы: Николас стоит на верхней кромке окна, едет вместе с ним,
#  падает, если окно закрыли, свернули или перекрыли
# ═══════════════════════════════════════════════════════════════════════════
class _RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


_SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Shell_SecondaryTrayWnd", "NotifyIconOverflowWindow",
                 "Windows.UI.Core.CoreWindow", "TopLevelWindowForOverflowXamlIsland",
                 "XamlExplorerHostIslandWindow", "MultitaskingViewFrame", "ForegroundStaging",
                 "ApplicationManager_ImmersiveShellWindow", "Xaml_WindowedPopupClass"}


def native_to_logical(x: float, y: float) -> QPointF:
    """Физические пиксели WinAPI → логические координаты Qt (учёт масштаба каждого монитора)."""
    for scr in QGuiApplication.screens():
        g, d = scr.geometry(), (scr.devicePixelRatio() or 1.0)
        ox, oy = g.left(), g.top()
        if ox <= x < ox + g.width() * d and oy <= y < oy + g.height() * d:
            return QPointF(ox + (x - ox) / d, oy + (y - oy) / d)
    d = QGuiApplication.primaryScreen().devicePixelRatio() or 1.0
    return QPointF(x / d, y / d)


class WindowWorld:
    """Окна верхнего уровня в порядке z (сверху вниз). fake — подмена для тестов."""

    def __init__(self):
        self.fake: list[tuple[int, QRectF]] | None = None
        self.fake_fg: int | None = None
        self.fake_app: tuple[str, str] = ("", "")
        self._cache: list[tuple[int, QRectF]] = []
        self._cache_t = -1.0
        self._pid = os.getpid()
        self.ok = False
        if not IS_WIN:
            return
        try:
            u = ctypes.WinDLL("user32", use_last_error=True)
            vp = ctypes.c_void_p
            for fn in ("IsWindow", "IsWindowVisible", "IsIconic", "IsZoomed", "GetWindowTextLengthW"):
                getattr(u, fn).argtypes = [vp]
            u.GetClassNameW.argtypes = [vp, ctypes.c_wchar_p, ctypes.c_int]
            u.GetWindowLongW.argtypes = [vp, ctypes.c_int]
            u.GetWindowLongW.restype = ctypes.c_long
            u.GetWindowThreadProcessId.argtypes = [vp, ctypes.POINTER(ctypes.c_uint32)]
            u.GetForegroundWindow.restype = vp
            u.GetWindowRect.argtypes = [vp, ctypes.POINTER(_RECT)]
            u.GetWindowTextW.argtypes = [vp, ctypes.c_wchar_p, ctypes.c_int]
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
            k.OpenProcess.restype = vp
            k.CloseHandle.argtypes = [vp]
            k.QueryFullProcessImageNameW.argtypes = [vp, ctypes.c_uint32, ctypes.c_wchar_p,
                                                     ctypes.POINTER(ctypes.c_uint32)]
            self.k = k
            self._proc_t = ctypes.WINFUNCTYPE(ctypes.c_bool, vp, vp)
            u.EnumWindows.argtypes = [self._proc_t, vp]
            dwm = ctypes.WinDLL("dwmapi")
            dwm.DwmGetWindowAttribute.argtypes = [vp, ctypes.c_uint32, vp, ctypes.c_uint32]
            self.u, self.dwm, self.ok = u, dwm, True
        except Exception:
            log.exception("WindowWorld")

    @property
    def active(self) -> bool:
        return self.ok or self.fake is not None

    def _rect(self, hwnd) -> QRectF | None:
        """Видимая рамка окна (без невидимых краёв DWM) в логических пикселях; None — не платформа."""
        u = self.u
        if not (u.IsWindow(hwnd) and u.IsWindowVisible(hwnd)) or u.IsIconic(hwnd) or u.IsZoomed(hwnd):
            return None
        if u.GetWindowTextLengthW(hwnd) <= 0:
            return None
        ex = u.GetWindowLongW(hwnd, -20)
        if ex & 0x80 or ex & 0x08000000:                 # WS_EX_TOOLWINDOW, WS_EX_NOACTIVATE
            return None
        pid = ctypes.c_uint32()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value == self._pid:
            return None
        buf = ctypes.create_unicode_buffer(128)
        u.GetClassNameW(hwnd, buf, 128)
        if buf.value in _SKIP_CLASSES:
            return None
        cloaked = ctypes.c_int(0)
        if self.dwm.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4) == 0 and cloaked.value:
            return None                                   # окно на другом рабочем столе / спрятано системой
        r = _RECT()
        if self.dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) != 0:
            if not u.GetWindowRect(hwnd, ctypes.byref(r)):
                return None
        rect = QRectF(native_to_logical(r.left, r.top), native_to_logical(r.right, r.bottom))
        if rect.width() < 240 or rect.height() < 120:
            return None
        scr = QGuiApplication.screenAt(QPoint(int(rect.center().x()), int(rect.top()) + 5))
        if scr is not None:
            g = scr.geometry()
            if rect.top() <= g.top() + 2 and rect.width() >= g.width() - 4:
                return None                               # развёрнуто на весь экран
        return rect

    def windows(self) -> list[tuple[int, QRectF]]:
        if self.fake is not None:
            return list(self.fake)
        if not self.ok:
            return []
        now = time.monotonic()
        if now - self._cache_t < 0.15:
            return self._cache
        out: list[tuple[int, QRectF]] = []

        def cb(h, _lp):
            try:
                r = self._rect(h)
                if r is not None:
                    out.append((int(h), r))
            except Exception:
                pass
            return True

        try:
            self.u.EnumWindows(self._proc_t(cb), None)
        except Exception:
            log.exception("EnumWindows")
        self._cache, self._cache_t = out, now
        return out

    def rect_of(self, hwnd: int) -> QRectF | None:
        if self.fake is not None:
            return next((QRectF(r) for h, r in self.fake if h == hwnd), None)
        if not self.ok:
            return None
        try:
            return self._rect(hwnd)
        except Exception:
            return None

    def foreground(self) -> tuple[int, QRectF] | None:
        if self.fake is not None:
            return next(((h, QRectF(r)) for h, r in self.fake if h == self.fake_fg), None)
        if not self.ok:
            return None
        h = self.u.GetForegroundWindow()
        r = self.rect_of(h) if h else None
        return (int(h), r) if r is not None else None

    def foreground_app(self) -> tuple[str, str]:
        """(имя exe в нижнем регистре, заголовок) активного окна. Никуда не сохраняется."""
        if self.fake is not None:
            return self.fake_app
        if not self.ok:
            return "", ""
        try:
            h = self.u.GetForegroundWindow()
            if not h:
                return "", ""
            n = self.u.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(max(1, n + 1))
            self.u.GetWindowTextW(h, buf, n + 1)
            pid = ctypes.c_uint32()
            self.u.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value == self._pid:
                return "", ""
            exe = ""
            hp = self.k.OpenProcess(0x1000, 0, pid.value)
            if hp:
                try:
                    size = ctypes.c_uint32(1024)
                    pb = ctypes.create_unicode_buffer(1024)
                    if self.k.QueryFullProcessImageNameW(hp, 0, pb, ctypes.byref(size)):
                        exe = os.path.basename(pb.value).lower()
                finally:
                    self.k.CloseHandle(hp)
            return exe, buf.value
        except Exception:
            return "", ""

    def covered(self, hwnd: int, x: float, y: float) -> bool:
        """Точку (x, y) на окне hwnd закрывает окно, лежащее выше по z-порядку."""
        for h, r in self.windows():
            if h == hwnd:
                return False
            if r.contains(QPointF(x, y)):
                return True
        return False

    def landing(self, x: float, y0: float, y1: float, margin: float) -> tuple[int, QRectF] | None:
        """Окно, на кромку которого попадаем, падая в точке x с высоты y0 до y1."""
        best = None
        for h, r in self.windows():
            top = r.top()
            if y0 - 1 <= top <= y1 and r.left() + margin <= x <= r.right() - margin:
                if not self.covered(h, x, top + 3) and (best is None or top < best[1].top()):
                    best = (h, QRectF(r))
        return best


# ═══════════════════════════════════════════════════════════════════════════
#  Сам Николас: окно, физика, поведение
# ═══════════════════════════════════════════════════════════════════════════
ACT_DUR = {
    "idle": (2.5, 6.0), "walk": (99, 99), "work_sit": (25, 70), "work_stand": (8, 16), "coffee": (4.6, 4.6),
    "glasses": (1.8, 1.8), "watch": (2.2, 2.2), "think": (3.0, 5.0), "present": (6.0, 6.0),
    "stretch": (3.5, 3.5), "yawn": (2.2, 2.2), "whistle": (4.0, 6.0), "wave": (2.4, 2.4), "wake_ack": (2.4, 2.4),
    "hot": (7.0, 7.0), "worried": (4.0, 4.0), "jump": (1.6, 1.6), "shrug": (2.2, 2.2),
    "angry": (2.2, 2.2), "land": (1.3, 1.3), "wake": (2.6, 2.6), "happy": (2.0, 2.0),
    "newspaper": (10.0, 16.0), "phone": (8.0, 12.0), "nap_desk": (25.0, 45.0), "sit_edge": (10.0, 25.0),
    "caught": (2.2, 2.2), "chase": (10.0, 10.0), "crouch": (0.32, 0.32),
    "lean": (15.0, 40.0), "stumble": (1.3, 1.3),
    "oops": (0.75, 0.75), "crash": (0.45, 0.45), "dizzy": (2.0, 2.0), "recover": (2.3, 2.3),
    "knock": (2.6, 2.6), "dance": (6.0, 9.0), "sneeze": (2.0, 2.0),
    "tie": (2.4, 3.0), "scratch": (1.8, 2.6), "rub": (1.4, 2.0),
    "beard": (2.6, 4.0), "drum": (2.4, 3.6), "cross": (4.0, 7.0), "knuckles": (1.6, 1.6), "cuff": (1.8, 2.2),
    "report": (3.0, 3.0), "breathe": (5.0, 8.0), "umbrella": (4.0, 4.0), "matrix": (6.0, 7.0),
    "high_five_offer": (6.0, 6.0), "high_five": (1.3, 1.3), "handshake": (1.6, 1.6), "point_cursor": (2.0, 2.0),
    "handshake_offer": (6.0, 6.0), "point_cursor_l": (2.0, 2.0), "umbrella_shake": (2.3, 2.3),
    "brush": (2.2, 2.2), "warm_hands": (2.6, 3.6), "fan": (2.4, 3.4), "startle": (0.6, 0.6),
}
# что естественно сделать следом: (занятие, доля от общего веса) — «цепочки» вместо случайных скачков
FOLLOW_UPS = {
    "coffee": (("work_sit", 0.35), ("happy", 0.08)),
    "wake": (("stretch", 0.45), ("yawn", 0.2)),
    "stretch": (("yawn", 0.15), ("rub", 0.15)),
    "work_sit": (("stretch", 0.3), ("coffee", 0.12), ("knuckles", 0.1)),
    "work_stand": (("work_sit", 0.2), ("glasses", 0.12)),
    "newspaper": (("think", 0.2), ("shrug", 0.12)),
    "think": (("beard", 0.2), ("work_stand", 0.15), ("scratch", 0.12)),
    "phone": (("shrug", 0.2), ("work_sit", 0.15)),
    "dance": (("breathe", 0.25), ("happy", 0.2)),
    "walk": (("glasses", 0.08), ("think", 0.08)),
    "yawn": (("stretch", 0.2), ("coffee", 0.15)),
    "matrix": (("work_sit", 0.3),),
}
# жест к реплике: по смыслу категории (вопрос — по знаку «?»)
TALK_GESTURE = {
    "ram": "attention", "hot": "attention", "battery_low": "attention", "battery_critical": "attention",
    "tip": "attention", "late": "attention", "too_much_coffee": "attention", "tired": "attention",
    "lunch": "attention", "fri13": "attention", "joke": "gun", "hello_morning": "hello", "hello_day": "hello",
    "hello_evening": "hello", "hello_night": "hello", "back": "hello", "already": "hello", "bye": "hello",
}
# занятия, при которых взгляд свободен: оглядывается, косится на новое окно
STARTLE_ACTS = {"idle", "whistle", "think", "watch", "glasses", "beard", "cross", "drum", "breathe", "work_stand"}
GAZE_FREE_ACTS = {"idle", "whistle", "think", "cross", "drum", "beard", "sit_edge", "lean", "watch", "breathe"}
URGENT_ACTS = {"fall", "oops", "dangle", "land", "crash", "dance", "jump", "caught", "stumble", "parachute",
               "wake", "knuckles", "wake_ack"}
SEAT_TIME = 0.5            # сесть / встать, с
TURN_TIME = 0.24           # повернуться из профиля в анфас и обратно, с
LAP_SPOTS = {"hand_l", "hand_r", "ground", "open", "show", "tuck", "hug"}
# формы кистей по занятиям (None — обычная); рука с ноутбуком всегда его держит
HAND_SHAPES = {
    "wave": (None, "palm"), "happy": (None, "thumb"), "angry": ("fist", "fist"), "think": (None, "point"),
    "glasses": (None, "point"), "recover": (None, "point"), "watch": ("fist", None), "worried": ("open", "open"),
    "shrug": ("open", "open"), "jump": ("open", "open"), "caught": ("fist", "fist"), "stretch": ("fist", "fist"),
    "hot": (None, "open"), "knock": (None, "fist"), "yawn": (None, "open"), "land": ("open", "open"),
    "oops": ("open", "open"), "fall": ("open", "open"), "dangle": ("open", "open"), "crash": ("open", "open"),
    "stumble": ("open", "open"), "chase": ("open", "open"), "scratch": (None, "open"), "rub": ("open", "open"),
    "sneeze": (None, "open"), "drum": (None, "open"), "knuckles": ("fist", "fist"), "breathe": ("open", "open"),
    "high_five_offer": (None, "palm"), "high_five": (None, "palm"), "handshake_offer": (None, "open"),
    "handshake": (None, "fist"), "point_cursor": (None, "aim"), "point_cursor_l": ("aim", None),
    "warm_hands": ("open", "open"), "fan": (None, "open"), "brush": (None, "open"),
    "umbrella_shake": (None, "fist"), "startle": ("open", "open"),
}
# жёсткость «пружины» кистей: чем больше, тем резче успевают за целью (рад/с)
HAND_STIFF = {"dance": 48.0, "fall": 34.0, "dangle": 26.0, "wave": 30.0, "hot": 32.0, "knock": 42.0,
              "work_sit": 40.0, "work_stand": 40.0, "rub": 46.0, "tie": 34.0, "scratch": 36.0, "angry": 30.0,
              "caught": 30.0, "jump": 28.0, "snap": 40.0, "high_five": 44.0, "high_five_offer": 22.0,
              "handshake": 34.0, "handshake_offer": 18.0, "point_cursor": 22.0, "point_cursor_l": 22.0,
              "startle": 40.0, "umbrella_shake": 36.0, "brush": 32.0, "fan": 30.0, "wake_ack": 25.0}
HAND_RELAXED = {"idle", "whistle", "happy", "think", "watch", "phone", "coffee", "remind", "sit_edge", "sleep",
                "lean", "tie", "scratch", "beard", "cross"}
SPEECH_MULT = {"short": 0.7, "normal": 1.0, "long": 1.6}


def nicholas_wake_gesture_stale(started: float, last_progress: float, now: float) -> bool:
    if now < started:
        return False
    return now - started >= 12.0 or (
        now - started >= 3.0 and now - max(started, last_progress) >= 2.5
    )


def nicholas_listening_strength(elapsed: float, release_elapsed: float | None = None) -> float:
    if elapsed < 0:
        return 0.0
    rise = _smooth(min(1.0, elapsed / 0.32))
    lower = (1.0 if release_elapsed is None else
             1.0 - _smooth(max(0.0, min(1.0, release_elapsed / 0.42))))
    return rise * lower


def nicholas_wake_overlay_strength(started: float | None, released: float | None,
                                   now: float) -> float:
    """Сила поднятой руки «слушаю» поверх любого занятия.

    Пока обращения «Николас» ещё не было (started is None), рука опущена.
    """
    if started is None:
        return 0.0
    return nicholas_listening_strength(
        now - started, None if released is None else now - released
    )


def nicholas_listening_pose(pose: Pose, elapsed: float, duration: float,
                           release_elapsed: float | None = None) -> None:
    strength = nicholas_listening_strength(elapsed, release_elapsed)
    pose.hands = ((-23.5, -49.0),
                  (23.5 + 12.5 * strength, -49.0 - 73.0 * strength))
    pose.hand_shape = ("rest", "palm" if strength > 0.25 else "open")
    pose.laptop = "hand_l"
    pose.look = (0.0, -0.15)
    pose.eyes = "open"
    pose.brows = "raised"
    pose.mouth = "smile"
    pose.head_tilt = -2.5 * strength


def speech_duration(text: str, how: str = "normal") -> float:
    """Сколько секунд держать реплику: успеть спокойно прочитать (≈11 знаков в секунду) плюс запас."""
    return max(4.0, min(30.0, (3.5 + 0.09 * len(text)) * SPEECH_MULT.get(how, 1.0)))


TALK_ACTS = {"idle", "happy", "whistle", "angry", "beard"}     # со скрещёнными руками говорит, не размахивая
# пружины для всего тела: (жёсткость, затухание). Взгляд — быстрее всех, голова — следом
BODY_SPRINGS = {"look_x": (26.0, 0.85), "look_y": (26.0, 0.85), "head_tilt": (9.0, 0.7), "body_tilt": (10.0, 0.7),
                "hip_x": (12.0, 0.75), "bob": (22.0, 0.6), "head_drop": (7.0, 0.8), "glasses_tilt": (10.0, 0.6),
                "glasses_slip": (16.0, 0.55), "cup_tilt": (14.0, 0.8), "turn": (7.0, 0.9)}
APP_TITLES = (("youtube", "app_youtube"), ("github", "app_github"), ("breach · np::core", "app_breach"),
              ("laptopcare", "app_laptopcare"))
APP_EXES = {
    "app_code": ("code.exe", "pycharm64.exe", "pycharm.exe", "idea64.exe", "sublime_text.exe", "notepad++.exe",
                 "cursor.exe", "zed.exe"),
    "app_1c": ("1cv8.exe", "1cv8c.exe", "1cv8s.exe"),
    "app_chat": ("telegram.exe", "ayugram.exe", "whatsapp.exe", "discord.exe", "slack.exe"),
    "app_excel": ("excel.exe",),
    "app_word": ("winword.exe",),
    "app_terminal": ("windowsterminal.exe", "cmd.exe", "powershell.exe", "pwsh.exe", "wt.exe"),
    "app_browser": ("chrome.exe", "msedge.exe", "browser.exe", "firefox.exe", "opera.exe", "brave.exe"),
    "app_games": ("steam.exe", "epicgameslauncher.exe"),
    "app_taskmgr": ("taskmgr.exe",),
}


def app_category(exe: str, title: str) -> str | None:
    t = title.lower()
    for needle, cat in APP_TITLES:
        if needle in t:
            return cat
    for cat, exes in APP_EXES.items():
        if exe in exes:
            return cat
    return None


def bubble_content_width(text_width: float, footer_width: float, scale: float,
                         screen_width: float) -> float:
    """Ширина содержимого облачка с ограничением по экрану и запасом под текст."""
    wanted = max(text_width, footer_width, 30.0 * scale) + 8.0
    return max(16.0, min(wanted, 230.0 * scale, screen_width - 48.0))


def bubble_position_outside_menu(
    x: float, y: float, side: str, hx: float, head_mid: float,
    width: float, height: float, tail: float, scale: float,
    screen: tuple[float, float, float, float],
    menu: tuple[float, float, float, float],
) -> tuple[float, float, str] | None:
    """Переставляет облачко на свободную сторону меню, не выходя за края экрана."""
    sl, st, sr, sb = screen
    ml, mt, mr, mb = menu
    margin, gap = 4.0, 8.0

    def window_box(candidate: tuple[float, float, str]):
        bx, by, direction = candidate
        if direction == "down":
            return bx, by, bx + width + 2, by + height + tail + 2
        if direction == "left":
            return bx - tail, by, bx + width + 2, by + height + 2
        return bx, by, bx + width + tail + 2, by + height + 2

    def valid(candidate: tuple[float, float, str]) -> bool:
        left, top, right, bottom = window_box(candidate)
        if left < sl + margin or top < st + margin:
            return False
        if right > sr - margin or bottom > sb - margin:
            return False
        return right <= ml - gap or left >= mr + gap or bottom <= mt - gap or top >= mb + gap

    original = (x, y, side)
    if valid(original):
        return original

    win_w, win_h = width + tail + 2, height + 2
    if win_w > sr - sl - 2 * margin or win_h > sb - st - 2 * margin:
        return None

    preferred = ("right", "left") if (ml + mr) / 2 >= hx else ("left", "right")
    centered_y = max(st + margin, min(sb - margin - win_h, head_mid - height / 2))
    candidates = []

    for direction in preferred:
        if direction == "right":
            natural_x = hx - 26 * scale - tail - width
        else:
            natural_x = hx + 26 * scale + tail
        win_left = natural_x if direction == "right" else natural_x - tail
        win_left = max(sl + margin, min(sr - margin - win_w, win_left))
        body_x = win_left if direction == "right" else win_left + tail
        candidates.append((body_x, centered_y, direction))

    # Если меню широкое, свободное место может быть только за его дальним краем.
    for direction in preferred:
        win_left = ml - gap - win_w if direction == "right" else mr + gap
        body_x = win_left if direction == "right" else win_left + tail
        candidates.append((body_x, centered_y, direction))

    # Над/под меню пробуем только после горизонтальных вариантов.
    for direction in preferred:
        bx = candidates[preferred.index(direction)][0]
        for by in (mt - gap - win_h, mb + gap):
            candidates.append((bx, by, direction))

    for candidate in candidates:
        if valid(candidate):
            return candidate
    return None


NICHOLAS_BUBBLE_BORDER_COLOR = "#A84CFF"


class BubbleWin(QWidget):
    """Облачко с репликой — отдельное окошко: держится в пределах экрана,
    а если над головой нет места — встаёт сбоку."""
    TAIL = 11.0

    def __init__(self, pet: "Pet"):
        #НП: Окно реплики остаётся отдельным Qt.Tool, но его нативный owner — Николас.
        #НП: Без owner Windows может держать независимый HWND над чужим foreground.
        super().__init__(pet, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.NoDropShadowWindowHint
                         | (Qt.WindowType.WindowStaysOnTopHint if pet.st.get("always_on_top", True)
                            else Qt.WindowType(0)))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.pet = pet
        self._last_layer_check_at = 0.0
        self.text, self.alpha, self.side = "", 0.0, "down"
        self.body = QRectF()
        self.tip = QPointF()
        self.base = 0.0
        self.font_ = QFont("Segoe UI")
        self.foot_font = QFont("Segoe UI")
        self.flags_ = int(Qt.AlignmentFlag.AlignCenter.value) | int(Qt.TextFlag.TextWordWrap.value)
        self.footer, self.text_h, self.accent = "", 0.0, "#4ade80"
        self._layout_cache_key = None
        self._layout_cache_size = None

    def sync(self, text: str, alpha: float, hx: float, head_top: float, head_mid: float, s: float,
             footer: str = "", accent: str = "#4ade80", quiet: bool = False,
             avoid_rect: QRectF | None = None) -> None:
        if not text or alpha <= 0.01:
            if self.isVisible():
                self.hide()
            return
        quiet = bool(quiet)
        font_px = max(11, int((12 if quiet else 13) * s))
        footer_px = max(11, int(11 * s))
        self.quiet = quiet                             # ночью «говорит тише»: мельче, курсивом, приглушённо
        scr = QGuiApplication.screenAt(QPoint(int(hx), int(head_mid))) or QGuiApplication.primaryScreen()
        geo = scr.availableGeometry()
        content_limit = max(16.0, min(230.0 * s, geo.width() - 48.0 - 24.0 * s))
        # Облачко может жить 90 секунд. Замеры QFontMetricsF зависят от текста,
        # шрифта, масштаба и DPI, но не от перемещения персонажа на экране.
        layout_key = (text, footer, quiet, font_px, footer_px, s, content_limit,
                      geo.width(), scr.logicalDotsPerInch(), scr.devicePixelRatio())
        if layout_key != self._layout_cache_key:
            self.font_.setItalic(quiet)
            self.font_.setPixelSize(font_px)
            self.foot_font.setPixelSize(footer_px)
            fm = QFontMetricsF(self.font_)
            # Замеряем весь текст, включая принудительные переносы строк.
            br = fm.boundingRect(QRectF(0, 0, content_limit, 10000), self.flags_, text)
            tw = min(content_limit, max(0.0, br.width()))
            text_h = max(fm.height(), br.height(), fm.lineSpacing() * (text.count("\n") + 1)) + 2 * s
            fh = fw = 0.0
            if footer:
                ffm = QFontMetricsF(self.foot_font)
                footer_width = ffm.horizontalAdvance(footer)
                fb = ffm.boundingRect(QRectF(0, 0, content_limit, 10000), self.flags_, footer)
                fh = max(ffm.height(), fb.height(), ffm.lineSpacing() * (footer.count("\n") + 1)) + 9 * s
                fw = min(content_limit, max(footer_width if "\n" not in footer else 0.0, fb.width()))
            w = bubble_content_width(tw, fw, s, geo.width()) + 24 * s
            h = text_h + fh + 16 * s
            self._layout_cache_key = layout_key
            self._layout_cache_size = (w, h, text_h)
            self.setCursor(Qt.CursorShape.PointingHandCursor if footer else Qt.CursorShape.ArrowCursor)
        else:
            w, h, text_h = self._layout_cache_size
        self.footer, self.text_h, self.accent = footer, text_h, accent
        T, m = self.TAIL * s, 4.0
        x, y, side = hx - w / 2, head_top - 6 * s - T - h, "down"
        if y < geo.top() + m:                          # сверху не помещается — сбоку от головы
            if hx + 26 * s + T + w <= geo.right() - m:
                side, x = "left", hx + 26 * s + T
            else:
                side, x = "right", hx - 26 * s - T - w
            y = max(geo.top() + m, min(geo.bottom() - m - h, head_mid - h / 2))
        x = max(geo.left() + m, min(geo.right() - m - w, x))
        if avoid_rect is not None and not avoid_rect.isEmpty():
            placement = bubble_position_outside_menu(
                x, y, side, hx, head_mid, w, h, T, s,
                (geo.left(), geo.top(), geo.right(), geo.bottom()),
                (avoid_rect.left(), avoid_rect.top(), avoid_rect.right(), avoid_rect.bottom()),
            )
            if placement is None:
                self.hide()
                return
            x, y, side = placement
        if side == "down":
            win = QRectF(x, y, w + 2, h + T + 2)
            self.body = QRectF(1, 1, w, h)
            self.base = max(12 * s, min(w - 12 * s, hx - x))
            self.tip = QPointF(max(4.0, min(w - 4, hx - x)), h + T)
        elif side == "left":
            win = QRectF(x - T, y, w + T + 2, h + 2)
            self.body = QRectF(T + 1, 1, w, h)
            self.base = max(10 * s, min(h - 10 * s, head_mid - y))
            self.tip = QPointF(0.0, self.base)
        else:
            win = QRectF(x, y, w + T + 2, h + 2)
            self.body = QRectF(1, 1, w, h)
            self.base = max(10 * s, min(h - 10 * s, head_mid - y))
            self.tip = QPointF(w + T, self.base)
        self.text, self.alpha, self.side, self.s = text, alpha, side, s
        r = win.toAlignedRect()
        g = self.geometry()
        # дыхание сдвигает облачко на доли пикселя — не дёргаем окно туда-сюда на 1 px
        if g.size() != r.size() or abs(g.x() - r.x()) > 1 or abs(g.y() - r.y()) > 1:
            self.setGeometry(r)
        if not self.isVisible():
            self.show()
            self._keep_behind_foreground()
        elif IS_WIN and not self.pet.st.get("always_on_top", True):
            # Независимое окно-реплика может снова оказаться впереди при
            # пересоздании HWND или переключении пользователя между программами.
            # При выключенном topmost синхронизируем Z-порядок и после показа.
            now = time.monotonic()
            if now - self._last_layer_check_at >= 0.4:
                self._keep_behind_foreground()
        self.update()

    def _keep_behind_foreground(self) -> None:
        self._last_layer_check_at = time.monotonic()
        if not IS_WIN:
            return
        try:
            user32 = ctypes.windll.user32
            set_pos = user32.SetWindowPos
            set_pos.argtypes = (
                ctypes.c_void_p, ctypes.c_void_p,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
            )
            set_pos.restype = ctypes.wintypes.BOOL
            hwnd = int(self.winId())
            flags = 0x0001 | 0x0002 | 0x0010
            if self.pet.st.get("always_on_top", True):
                set_pos(hwnd, -1, 0, 0, 0, 0, flags | 0x0200)
                return

            #НП: Реплика — owned tool window. Нельзя оставлять владельца
            #НП: выше активной программы: Windows удержит реплику над ним.
            #НП: SWP_NOOWNERZORDER здесь запрещён — опускаем всю пару окон.
            pet_hwnd = int(self.pet.winId())
            set_pos(pet_hwnd, -2, 0, 0, 0, 0, flags)
            set_pos(hwnd, -2, 0, 0, 0, 0, flags)

            user32.GetForegroundWindow.restype = ctypes.c_void_p
            foreground = user32.GetForegroundWindow()
            if not foreground or foreground in (pet_hwnd, hwnd):
                return

            #НП: Собственные диалоги и меню не должны отправлять Николаса
            #НП: вниз; чужое активное приложение должно оставаться впереди.
            user32.GetWindowThreadProcessId.argtypes = (
                ctypes.c_void_p, ctypes.POINTER(ctypes.wintypes.DWORD),
            )
            user32.GetWindowThreadProcessId.restype = ctypes.wintypes.DWORD
            pid = ctypes.wintypes.DWORD()
            user32.GetWindowThreadProcessId(foreground, ctypes.byref(pid))
            if pid.value == os.getpid():
                return

            user32.GetWindowLongW.argtypes = (ctypes.c_void_p, ctypes.c_int)
            user32.GetWindowLongW.restype = ctypes.c_long
            if user32.GetWindowLongW(foreground, -20) & 0x00000008:
                return

            set_pos(pet_hwnd, foreground, 0, 0, 0, 0, flags)
            set_pos(hwnd, foreground, 0, 0, 0, 0, flags)
        except (OSError, ValueError, AttributeError, TypeError, RuntimeError):
            log.warning("Не удалось синхронизировать порядок окон Николаса и реплики", exc_info=True)

    def paintEvent(self, _e) -> None:
        if not self.text:
            return
        paint_with_opacity(self, self.pet.bubble_opacity(), self._paint)

    def _paint(self, p: QPainter) -> None:
        s, b = self.s, self.body
        path = QPainterPath()
        path.addRoundedRect(b, 9 * s, 9 * s)
        tail = QPainterPath()
        if self.side == "down":
            tail.moveTo(self.base - 7 * s, b.bottom() - 1)
            tail.lineTo(self.tip)
            tail.lineTo(self.base + 7 * s, b.bottom() - 1)
        elif self.side == "left":
            tail.moveTo(b.left() + 1, self.base - 7 * s)
            tail.lineTo(self.tip)
            tail.lineTo(b.left() + 1, self.base + 7 * s)
        else:
            tail.moveTo(b.right() - 1, self.base - 7 * s)
            tail.lineTo(self.tip)
            tail.lineTo(b.right() - 1, self.base + 7 * s)
        tail.closeSubpath()
        path = path.united(tail)
        quiet = getattr(self, "quiet", False)
        bg = QColor("#10161d")
        border = QColor(NICHOLAS_BUBBLE_BORDER_COLOR)
        tc = QColor("#b9c4d0" if quiet else "#e6edf3")
        bg.setAlphaF(self.alpha)
        border.setAlphaF(self.alpha)
        tc.setAlphaF(self.alpha)
        p.setPen(QPen(border, 1.4 * s))
        p.setBrush(bg)
        p.drawPath(path)
        p.setFont(self.font_)
        p.setPen(tc)
        inner = b.adjusted(12 * s, 8 * s, -12 * s, -8 * s)
        if not self.footer:
            p.drawText(inner, self.flags_, self.text)
        else:
            p.drawText(QRectF(inner.left(), inner.top(), inner.width(), self.text_h), self.flags_, self.text)
            y = inner.top() + self.text_h + 4 * s
            line = QColor("#30363d")
            line.setAlphaF(self.alpha)
            p.setPen(QPen(line, 1))
            p.drawLine(QPointF(inner.left(), y), QPointF(inner.right(), y))
            acc = QColor(self.accent)
            acc.setAlphaF(self.alpha)
            p.setPen(acc)
            p.setFont(self.foot_font)
            p.drawText(QRectF(inner.left(), y + 3 * s, inner.width(), inner.bottom() - y - 3 * s),
                       self.flags_, self.footer)

    def cursor_over_content(self, cur: QPoint | None = None) -> bool:
        # Внутри графического кадра используем один общий снимок курсора.
        # В обработчиках событий и при отдельных вызовах читаем актуальную позицию.
        return self.isVisible() and self.geometry().contains(
            cur if cur is not None else QCursor.pos())

    def enterEvent(self, _e) -> None:
        self.pet.bubble_hover = True                    # навёл курсор — облачко не исчезнет, пока читаешь

    def leaveEvent(self, _e) -> None:
        self.pet.bubble_hover = False

    def mousePressEvent(self, e) -> None:
        self.pet.bubble_hover = False
        # левая — действие объявления (открыть вкладку, «Готово»), правая — просто убрать
        self.pet.bubble_clicked(e.button() == Qt.MouseButton.LeftButton)
        self.hide()

    def closeEvent(self, e) -> None:
        self.pet.parent_app.quit()       # WM_CLOSE от Choice приходит всем окнам процесса
        e.accept()
MOVING = ("walk", "climb", "jump_down", "chase", "lean_go", "enter", "leave")
# ноутбук всегда при нём. Надолго или когда нужны обе руки целиком — кладёт плашмя на пол рядом;
# на короткий жест двумя руками — зажимает под мышкой; скрестив руки — прижимает к груди;
# иначе держит в свободной руке
LAPTOP_DOWN_ACTS = {"dance", "newspaper", "stretch", "caught", "chase", "crash", "recover", "land",
                    "stumble", "lean", "sleep", "dizzy", "sit_edge", "breathe"}
LAPTOP_TUCK_ACTS = {"shrug", "worried", "rub", "knuckles", "cuff", "warm_hands"}
LAPTOP_HUG_ACTS = {"cross"}
LAPTOP_RIGHT_ACTS = {"watch", "point_cursor_l"}
# реакции и физика не ждут, пока он уложит ноутбук; сидячие занятия кладут его уже сидя
LAP_WAIT_EXEMPT = {"crash", "recover", "land", "stumble", "lean", "dizzy", "caught", "chase", "fall", "oops",
                   "dangle", "parachute", "leap", "crouch", "wake", "jump", "wake_ack"}
SIT_ACTS = {"sleep", "dizzy", "sit_edge", "nap_desk", "work_sit"}
LAP_DROP_ACTS = {"crash", "land", "stumble", "dizzy", "fall", "oops", "caught"}


def laptop_spot(activity: str, pose: "Pose") -> str:
    if pose.laptop != "none":
        return pose.laptop
    if pose.sit or pose.sit_edge or pose.side or activity in LAPTOP_DOWN_ACTS:
        return "ground"
    if activity in LAPTOP_HUG_ACTS:
        return "hug"
    if activity in LAPTOP_TUCK_ACTS:
        return "tuck"
    return "hand_r" if activity in LAPTOP_RIGHT_ACTS else "hand_l"


# кладёт на пол / поднимает: q = 0 — в руке, 1 — лежит. Приседает, наклоняется к ноутбуку,
# кисть несёт его до пола (ноутбук «приклеен» к кисти), отпускает и выпрямляется
LAP_GROUND_TIME = 1.25
LAP_SQUAT = 32.0
LAP_PIVOT_DY = LAP_H * math.cos(_CAM_ELEV)      # от верхнего края стоящего ноутбука до нижнего ребра


def _lap_profile(q: float) -> tuple[float, float, float]:
    """(присед 0…1, тянется к полу 0…1, насколько ноутбук лёг 0…1) в момент q."""
    q = max(0.0, min(1.0, q))
    squat = _smooth(q / 0.38) if q < 0.5 else _smooth((1.0 - q) / 0.38)
    reach = _smooth(q / 0.45) if q < 0.5 else 1.0 - _smooth((q - 0.55) / 0.35)
    lay = _smooth((q - 0.15) / 0.28)
    return squat, reach, lay


def _lap_grip(lay: float, side: int = -1) -> tuple[float, float]:
    """Где кисть держит ноутбук относительно его нижнего заднего ребра: стоя — за верх по центру
    (как носит), лёжа — за ближний к нему край сверху."""
    a = (-side * 1.2, -(LAP_PIVOT_DY - 1.2))
    b = (8.5, -9.0)
    return a[0] + (b[0] - a[0]) * lay, a[1] + (b[1] - a[1]) * lay


def _torso_to_fig(pose: "Pose", x: float, y: float, body: float) -> tuple[float, float]:
    """Точка корпуса (кисть) → координаты фигуры: наклон вокруг таза и сдвиг таза."""
    a = math.radians(pose.body_tilt)
    dx, dy = x, y + 43.0
    rx, ry = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
    return rx + pose.hip_x, ry - 43.0 + body


def _fig_to_torso(tilt: float, hip_x: float, body: float, x: float, y: float) -> tuple[float, float]:
    a = -math.radians(tilt)
    dx, dy = x - hip_x, y - body + 43.0
    return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a) - 43.0


def _lean_to_reach(body: float, target: tuple[float, float], side: int = -1, reach: float = 33.5) -> float:
    """Насколько наклониться вбок (градусы), чтобы плечо дотянулось кистью до точки на полу."""
    probe = Pose()
    for k in range(0, 14):
        probe.body_tilt = side * 2.0 * k              # к левой стороне — отрицательный угол
        sx, sy = _torso_to_fig(probe, side * 20.5, ARM_SH_Y, body)
        if math.hypot(target[0] - sx, target[1] - sy) <= reach:
            return probe.body_tilt
    return side * 26.0


# ── Танец: связки по долям такта, с переносом веса, пружинящими коленями и плавными переходами ──
DANCE_BPM = 112
DANCE_MOVES = ("step", "disco", "snap", "roof", "sway")
_REST_FEET = ((-8.0, -5.0), (8.0, -5.0))


def _smooth(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _snappy(x: float, k: float = 2.2) -> float:
    """-1..1 с «щелчком» на сильной доле: быстро пролетает середину, задерживается в крайних точках."""
    return math.tanh(k * x) / math.tanh(k)


def _dance_move(name: str, b: float, amp: float) -> dict:
    """Поза одной связки в момент b (в долях). Координаты — как у Pose: x вправо, y вверх отрицательный."""
    k = b % 1.0
    dip = 0.5 + 0.5 * math.cos(2 * math.pi * b)          # 1 — на долю (колени пружинят вниз)
    S = _snappy(math.cos(math.pi * b))                     # вес: +1 вправо на чётных долях, −1 влево на нечётных
    lag = _snappy(math.cos(math.pi * (b - 0.2)), 1.6)      # голова чуть запаздывает за корпусом
    m = {"bob": (1.2 + 3.0 * dip) * amp, "head": 0.0, "look": (0.0, 0.0),
         "eyes": "happy", "mouth": "grin", "feet": _REST_FEET, "hip": 0.0, "tilt": 0.0,
         "shape": ("fist", "fist")}
    if name == "step":                                     # шаг-приставка: вес из стороны в сторону
        nxt = 1 if int(b) % 2 else -1                      # куда переносим вес на этой доле
        lift = math.sin(math.pi * k) * 3.2 * amp           # приставляемая нога отрывается посередине
        m["feet"] = ((-9 + 3.5 * S - (lift * 0.4 if nxt > 0 else 0), -5 - (lift if nxt > 0 else 0)),
                     (9 + 3.5 * S + (lift * 0.4 if nxt < 0 else 0), -5 - (lift if nxt < 0 else 0)))
        m["hip"], m["tilt"] = 5.0 * S * amp, -2.6 * S * amp
        m["hands"] = ((-13 + 4 * S, -51 - 7 * (1 - S) / 2), (13 + 4 * S, -51 - 7 * (1 + S) / 2))
        m["head"], m["look"] = 5.0 * lag * amp, (0.5 * S, 0.0)
        m["mouth"] = "smile" if int(b / 4) % 2 else "grin"
    elif name == "disco":                                  # «Лихорадка субботнего вечера»: вверх-вправо — вниз-влево
        P = _snappy(math.cos(math.pi * b), 1.7)
        up = (P + 1) / 2
        m["hands"] = ((-16.0, -47.0),                                       # левая — на поясе
                      (-6 + 40 * up, -50 - 74 * up))                        # правая — палец в небо
        m["shape"] = ("fist", "point")
        m["hip"], m["tilt"] = -3.2 * P * amp, 5.0 * P * amp
        m["feet"] = ((-9.0, -5.0), (9 + 4 * up, -5 - 1.8 * up * amp))
        m["head"], m["look"] = 6.0 * P * amp, (0.8 * P, -0.8 * up)
        m["eyes"], m["mouth"] = "open", ("o" if up > 0.75 else "grin")
        m["bob"] = (1.0 + 2.2 * dip) * amp
    elif name == "snap":                                   # щелчки пальцами на уровне плеч, глаза закрыты
        pulse = math.exp(-k * 7)
        left = int(b) % 2 == 0
        pl, pr = (pulse, 0.0) if left else (0.0, pulse)
        m["hands"] = ((-11 - 2 * pl, -73 - 5 * pl), (11 + 2 * pr, -73 - 5 * pr))   # локти вниз
        m["sparks"] = (pl, pr)
        S2 = _snappy(math.cos(math.pi * b), 1.4)
        m["hip"], m["tilt"] = 3.0 * S2 * amp, -1.6 * S2 * amp
        m["head"] = 4.0 * lag * amp
        m["eyes"], m["mouth"] = "closed", "smile"
        m["feet"] = ((-9.0, -5.0 - 1.5 * pl * amp), (9.0, -5.0 - 1.5 * pr * amp))
    elif name == "roof":                                   # «поднять крышу»: ладони вверх толчками на долю
        pump = math.exp(-k * 5)
        S4 = math.sin(math.pi * b / 2)
        m["hands"] = ((-31.0, -108 - 8 * pump), (31.0, -108 - 8 * pump))    # локти в стороны, ладони над плечами
        m["shape"] = ("open", "open")
        m["hip"], m["tilt"] = 4.0 * S4 * amp, -2.2 * S4 * amp
        m["bob"] = (1.0 + 4.2 * dip) * amp
        m["head"] = -3.0 * S4 * amp
        m["feet"] = ((-10.0, -5.0), (10.0, -5.0))
    else:                                                  # sway: руки над головой качаются, как на концерте
        S4 = math.sin(math.pi * b / 2)
        m["hands"] = ((-29 + 8 * S4, -107 + 4 * max(0.0, S4)), (29 + 8 * S4, -107 + 4 * max(0.0, -S4)))
        m["shape"] = ("open", "open")
        m["hip"], m["tilt"] = -3.0 * S4 * amp, 6.0 * S4 * amp
        m["head"] = 7.0 * S4 * amp
        m["eyes"] = "closed"
        m["mouth"] = "o" if (b % 2) < 1 else "smile"                     # подпевает
        m["feet"] = ((-9.0, -5.0 - 1.4 * max(0.0, S4) * amp), (9.0, -5.0 - 1.4 * max(0.0, -S4) * amp))
        m["bob"] = (1.0 + 1.8 * dip) * amp
    return m


def _mirror_move(m: dict) -> dict:
    out = dict(m)
    (lx, ly), (rx, ry) = m["hands"]
    out["hands"] = ((-rx, ry), (-lx, ly))
    (fl, fly), (fr, fry) = m["feet"]
    out["feet"] = ((-fr, fry), (-fl, fly))
    out["hip"], out["tilt"], out["head"] = -m["hip"], -m["tilt"], -m["head"]
    out["look"] = (-m["look"][0], m["look"][1])
    out["shape"] = (m["shape"][1], m["shape"][0])
    if "sparks" in m:
        out["sparks"] = (m["sparks"][1], m["sparks"][0])
    return out


def _lerp_move(a: dict, b: dict, w: float) -> dict:
    def L(x, y):
        return x + (y - x) * w

    def P(p1, p2):
        return (L(p1[0], p2[0]), L(p1[1], p2[1]))
    out = dict(b if w >= 0.5 else a)
    for key in ("bob", "head", "hip", "tilt"):
        out[key] = L(a[key], b[key])
    out["look"] = P(a["look"], b["look"])
    out["hands"] = (P(a["hands"][0], b["hands"][0]), P(a["hands"][1], b["hands"][1]))
    out["feet"] = (P(a["feet"][0], b["feet"][0]), P(a["feet"][1], b["feet"][1]))
    return out


def dance_frame(t: float, dur: float, moves: list, amp: float = 1.0) -> dict:
    """Кадр танца: связки по 4 доли, переход между ними за ~0.6 доли,
    в начале — «вход в ритм», в конце — «та-дам» и возврат в стойку."""
    rest = {"bob": 0.0, "head": 0.0, "look": (0.0, 0.0), "eyes": "open", "mouth": "smile",
            "feet": _REST_FEET, "hip": 0.0, "tilt": 0.0, "hands": ((-23.5, -49.0), (23.5, -49.0)),
            "shape": ("rest", "rest")}
    tada = {"bob": 0.5, "head": -4.0, "look": (0.0, -0.4), "eyes": "happy", "mouth": "grin",
            "feet": ((-9.0, -5.0), (9.0, -5.0)), "hip": 0.0, "tilt": 0.0,
            "hands": ((-37.0, -104.0), (37.0, -104.0)), "shape": ("open", "open")}
    bps = DANCE_BPM / 60.0
    b = t * bps
    seg = int(b // 4)

    def at(i: int) -> dict:
        name, mirror = moves[i % len(moves)]
        m = _dance_move(name, b, amp)
        return _mirror_move(m) if mirror else m
    cur = at(seg)
    into = b - seg * 4
    if seg > 0 and into < 0.6:
        cur = _lerp_move(at(seg - 1), cur, _smooth(into / 0.6))
    if t < 0.45:
        cur = _lerp_move(rest, cur, _smooth(t / 0.45))
    out_t = dur - t
    if out_t < 1.15:
        if out_t > 0.35:
            cur = _lerp_move(cur, tada, _smooth((1.15 - out_t) / 0.3))
        else:
            cur = _lerp_move(rest, tada, _smooth(out_t / 0.35))
    return cur


def current_look(st: dict, hot: bool, weather: dict | None = None) -> dict:
    """Наряд по календарю: пятница — свитер, вечер и жара — без пиджака, зимой шарф,
    в праздники шапка, в день рождения — колпак, на Хэллоуин — оранжевый галстук."""
    now = dt.datetime.now()
    md = (now.month, now.day)
    wardrobe = st.get("wardrobe", "auto")
    night = is_night(st, now)
    feels = weather_feels(weather)
    cold = feels is not None and feels <= 3
    frost = feels is not None and feels <= -10
    warm = feels is not None and feels >= 25
    rain = isinstance(weather, dict) and bool(weather.get("rain"))
    snow = isinstance(weather, dict) and bool(weather.get("snow"))
    if wardrobe != "auto":
        outfit = wardrobe
    elif night:
        outfit = "home"
    elif warm:
        outfit = "shirt"
    elif cold:
        outfit = "suit"
    elif now.weekday() == 4:
        outfit = "sweater"
    elif hot or now.hour >= 19 or now.hour < 6:
        outfit = "shirt"
    else:
        outfit = "suit"
    hat, scarf, tie = "", False, "classic"
    if st.get("seasonal", True):
        if st.get("birthday") and st["birthday"] == now.strftime("%m-%d"):
            hat = "party"
        elif md >= (12, 24) or md <= (1, 8):
            hat = "santa"
        scarf = (cold or (weather is None and now.month in (12, 1, 2))) and outfit != "home"
        if md == (10, 31):
            tie = "halloween"
    if not hat and frost and outfit != "home":          # в мороз — вязаная шапка
        hat = "beanie"
    return {"outfit": outfit, "hat": hat, "scarf": scarf, "tie": tie, "rain": rain, "snow": snow,
            "night": night, "cold": cold, "warm": warm, "feels": feels}


def is_night(st: dict, now: dt.datetime | None = None) -> bool:
    """Ночной режим: с 23:00 до 6:00, если не выключен в меню."""
    now = now or dt.datetime.now()
    return bool(st.get("night_mode", True)) and (now.hour >= 23 or now.hour < 6)


def weather_feels(weather: dict | None) -> float | None:
    """«Ощущается как» (если есть), иначе температура."""
    if not isinstance(weather, dict):
        return None
    for key in ("feels", "temperature"):
        v = weather.get(key)
        if isinstance(v, (int, float)) and -100 <= v <= 70:
            return float(v)
    return None


WET_CODES = set(range(51, 68)) | set(range(80, 83)) | set(range(95, 100))
SNOW_CODES = set(range(71, 78)) | {85, 86}


def weather_kind(code, desc: str = "") -> tuple[bool, bool]:
    """(дождь, снег) по коду WMO, а если кода нет — по русскому описанию."""
    if isinstance(code, int) and not isinstance(code, bool):
        return code in WET_CODES, code in SNOW_CODES
    d = (desc or "").lower()
    return any(w in d for w in ("дожд", "ливен", "ливн", "морос", "гроз")), "снег" in d


def weather_from_desk(data: dict) -> dict:
    """Ответ /api/desk/weather (сервер NPCore) → то, по чему он одевается."""
    if not isinstance(data, dict) or not data.get("ok"):
        raise ValueError(str((data or {}).get("error") or "погода недоступна") if isinstance(data, dict)
                         else "погода недоступна")
    temp = data.get("temp")
    if not isinstance(temp, (int, float)) or not -100 <= temp <= 70:
        raise ValueError("некорректная температура")
    feels = data.get("feels")
    code = data.get("code") if isinstance(data.get("code"), int) else None
    desc = str(data.get("desc") or "")[:60]
    rain, snow = weather_kind(code, desc)
    return {"temperature": float(temp), "feels": float(feels) if isinstance(feels, (int, float)) else None,
            "rain": rain, "snow": snow, "code": code, "desc": desc, "src": "npcore"}


_RU_UNIT = (("мин", 60), ("м", 60), ("час", 3600), ("ч", 3600), ("сут", 86400), ("д", 86400), ("недел", 604800))
_RU_DAYS = {"понедельник": 0, "вторник": 1, "среду": 2, "среда": 2, "четверг": 3, "пятницу": 4, "пятница": 4,
            "субботу": 5, "суббота": 5, "воскресенье": 6}
_RU_NUM = {"одну": 1, "один": 1, "две": 2, "два": 2, "три": 3, "пять": 5, "десять": 10, "пятнадцать": 15,
           "двадцать": 20, "тридцать": 30, "сорок": 40}
_WHEN_IN = (r"через\s+(?:(?P<word>полчаса|полтора\s+часа|час|сутки|неделю)|(?P<num>\d+(?:[.,]\d+)?|одну|один|"
            r"две|два|три|пять|десять|пятнадцать|двадцать|тридцать|сорок)\s*(?P<unit>минут[уы]?|мин\.?|м|"
            r"час(?:а|ов)?|ч\.?|сут(?:ки|ок)|д(?:ень|ня|ней)|недел[июь]))")
_WHEN_AT = (r"(?:(?P<day>сегодня|завтра|послезавтра)\s+|(?:в|во)\s+(?P<wd>понедельник|вторник|среду|среда|четверг|"
            r"пятницу|пятница|субботу|суббота|воскресенье)\s+)?(?:в|к)\s+(?P<hh>\d{1,2})(?:[:.](?P<mm>\d{2}))?"
            r"(?:\s*(?P<part>утра|дня|вечера|ночи))?")


def _ru_when(g: dict, now: dt.datetime) -> dt.datetime:
    """Группы совпадения _WHEN_IN / _WHEN_AT (в нижнем регистре) → момент (локальная зона ОС)."""
    if g.get("word") is not None or g.get("num") is not None:
        if g.get("word"):
            delay = {"полчаса": 1800, "час": 3600, "сутки": 86400, "неделю": 604800}.get(g["word"], 5400)
        else:
            n = _RU_NUM.get(g["num"]) or float(g["num"].replace(",", "."))
            delay = n * next(v for k, v in _RU_UNIT if g["unit"].startswith(k))
        if not 60 <= delay <= 60 * 86400:
            raise ValueError("Интервал должен быть от 1 минуты до 60 дней.")
        return now + dt.timedelta(seconds=round(delay))
    hh, mm = int(g["hh"]), int(g.get("mm") or 0)
    part = g.get("part")
    if part in ("дня", "вечера") and hh < 12:
        hh += 12
    elif part == "ночи" and hh == 12:
        hh = 0
    if hh > 23 or mm > 59:
        raise ValueError("Некорректное время.")
    due = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    day, wd = g.get("day"), g.get("wd")
    if day == "завтра":
        due += dt.timedelta(days=1)
    elif day == "послезавтра":
        due += dt.timedelta(days=2)
    elif wd:
        ahead = (_RU_DAYS[wd] - now.weekday()) % 7
        due += dt.timedelta(days=ahead or (7 if due <= now else 0))
    elif due <= now:
        if day == "сегодня":
            raise ValueError("Это время сегодня уже прошло.")
        due += dt.timedelta(days=1)                    # «в 9» в 10 утра — значит, завтра в 9
    return due


def parse_quick_reminder(text: str, reference: dt.datetime | None = None) -> tuple[str, int]:
    """Разбор без сервера (для подсказки в окне и на случай, если бот не разобрал):
    «через 20 минут позвонить», «через полчаса …», «завтра в 9 …», «в пятницу в 10:30 …»,
    «… в 15.30», «позвонить маме завтра в 18 вечера». Возвращает (текст, unix-время)."""
    import re
    source = " ".join((text or "").strip().split())
    if not source:
        raise ValueError("Текст напоминания пуст.")
    now = reference if reference is not None else dt.datetime.now()  # локальная зона ОС, с переходами времени
    source = re.sub(r"^(?:напомни(?:ть)?(?:\s+мне)?|напоминание)[:,]?\s+", "", source, flags=re.I)
    for pat in (_WHEN_IN, _WHEN_AT):
        m = re.match(pat + r"[,:]?\s+(?P<msg>.+)$", source, re.I)               # время — в начале
        if not m:
            m = re.match(r"(?P<msg>.+?),?\s+" + pat + r"[.!]?$", source, re.I)   # …или в конце
        if m:
            g = {k: (v.lower() if isinstance(v, str) else v) for k, v in m.groupdict().items()}
            due = _ru_when(g, now)
            message = m.group("msg").strip(" ,.:")
            if message:
                return message[:300], int(due.timestamp())
    raise ValueError("Не нашёл время. Например: «через 20 минут позвонить в цех» или «завтра в 9 планёрка».")


def weather_from_current(current: dict) -> dict:
    """Минимальный набор условий одежды. Не переодеваем по отсутствующим данным."""
    temp = float(current["temperature_2m"])
    if not -100 <= temp <= 65:
        raise ValueError("Некорректная температура")
    code = int(current.get("weather_code", 0))
    rain, snow = weather_kind(code)
    is_wet = rain or float(current.get("rain", 0) or 0) > 0 or float(current.get("showers", 0) or 0) > 0
    feels = current.get("apparent_temperature")
    return {"temperature": temp, "feels": float(feels) if isinstance(feels, (int, float)) else None,
            "rain": is_wet, "snow": snow or float(current.get("snowfall", 0) or 0) > 0, "code": code,
            "desc": "", "src": "city"}


def fmt_temp(v) -> str:
    """+5 °C / −3 °C (настоящий минус); пусто, если температуры нет."""
    if not isinstance(v, (int, float)):
        return ""
    r = int(round(v))
    return ("+" if r > 0 else "−" if r < 0 else "") + f"{abs(r)} °C"


def weather_category(w: dict | None) -> str:
    """Вид погоды для реплик и реакций: rain | snow | frost | cold | hot | mild."""
    if not isinstance(w, dict):
        return ""
    if w.get("snow"):
        return "snow"
    if w.get("rain"):
        return "rain"
    f = weather_feels(w)
    if f is None:
        return ""
    return "frost" if f <= -10 else "cold" if f <= 3 else "hot" if f >= 25 else "mild"


def _seg_dist(px: float, py: float, x0: float, y0: float, x1: float, y1: float) -> float:
    """Расстояние от точки до отрезка — пролетел ли курсор сквозь ладонь между кадрами."""
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 <= 1e-9 else max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
    return math.hypot(px - (x0 + dx * u), py - (y0 + dy * u))


def play_clap() -> None:
    """Короткий тихий хлопок из PCM, без сторонних звуковых файлов."""
    if not IS_WIN:
        return
    try:
        import winsound
        rng = random.Random(733)
        samples = [(rng.random() * 2 - 1) * math.exp(-i / 260) * 0.35 for i in range(1600)]
        def emit_sound():
            try:
                winsound.PlaySound(calm_wav_bytes(samples), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
            except Exception:
                log.debug("звуковой эффект недоступен", exc_info=True)
        threading.Thread(target=emit_sound, name="nicholas-clap", daemon=True).start()
    except Exception:
        log.debug("хлопок недоступен", exc_info=True)


def nicholas_frame_interval(activity: str, *, visible: bool = True,
                            resource_saver: bool = True, moving: bool = False,
                            airborne: bool = False, dragging: bool = False,
                            bubble: bool = False, transition: bool = False,
                            hovering: bool = False) -> int:
    """Плавное движение до 60 FPS; в покое сохраняем редкую перерисовку."""
    if not visible:
        return 250
    if moving or airborne or dragging or transition or not resource_saver:
        return 16  # около 60 FPS: меньше скачок целочисленных координат окна
    if bubble or hovering:
        return 33
    if activity in ("sleep", "nap_desk"):
        return 100
    if activity in ("idle", "watch", "think", "work_sit", "work_stand", "whistle"):
        return 66
    return 33


class NicholasCpuMeter:
    """Нагрузка текущего процесса в процентах суммарной мощности логических процессоров."""

    def __init__(self):
        self.percent: float | None = None
        self._wall = time.monotonic()
        self._cpu = time.process_time()
        self._cores = max(1, os.cpu_count() or 1)

    def sample(self, *, wall: float | None = None, cpu: float | None = None) -> float | None:
        wall = time.monotonic() if wall is None else wall
        cpu = time.process_time() if cpu is None else cpu
        elapsed = wall - self._wall
        if elapsed < 0.5:
            return self.percent
        used = max(0.0, cpu - self._cpu)
        self.percent = round(min(100.0, 100.0 * used / elapsed / self._cores), 1)
        self._wall, self._cpu = wall, cpu
        return self.percent


class Pet(QWidget):
    BASE_W, BASE_H, FEET = 280, 380, 48     # FEET — запас под ступнями (ноги свисают с окна)

    def __init__(self, state: dict, probe: SysProbe):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | (Qt.WindowType.WindowStaysOnTopHint if state.get("always_on_top", True)
                            else Qt.WindowType(0))
                         | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.NoDropShadowWindowHint
                         | (Qt.WindowType.WindowTransparentForInput if state.get("click_through", True) else Qt.WindowType(0)))
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        # Прозрачность для ввода задаётся флагом WindowTransparentForInput у окна персонажа.
        # WA_TransparentForMouseEvents отключает события также у дочернего BubbleWin,
        # поэтому при «Пропускать клики» ЛКМ по облачку перестаёт работать.
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAcceptDrops(True)                      # брось на него текст — запишет в NPCore
        self._drag_text_t = 0.0
        self.opacity: float | None = 1.0             # начальное состояние без мерцания
        self.setWindowTitle("Николас")
        self.st = state
        self.probe = probe
        self.world = WindowWorld()
        self.bubble_win = BubbleWin(self)
        self._last_pose: Pose | None = None
        self.weather_current: dict | None = None
        self._weather_rain_played = 0.0
        self._hover_palm_at: float | None = None
        self._cur_hist: deque = deque(maxlen=4)       # курсор: последние положения (время, x, y)
        self._last_look_cur = cursor_pos()            # взгляд: курсор стоит — оглядывается
        self._cur_moved_t = 0.0
        self._gaze: tuple | None = None               # ((x, y), до когда) — куда смотрит помимо курсора
        self._gaze_next = 0.0
        self._fg_hwnd = None                          # активное окно — мельком глянуть на новое
        self._startle_until, self._startle_cd, self._startle_dir = 0.0, 0.0, 1
        self._recent_acts: deque = deque(maxlen=4)    # что он делал недавно — чтобы не повторяться
        self.snow_amount = 0.0                        # снег на плечах (пришёл с мороза)
        self._poof_until = 0.0                        # облачко переодевания
        self._cursor_social_cd = 0.0
        self._hover_paused = False
        self._ctrl_drag_offset = None
        self._ctrl_drag_left_down = False
        self._sec = {"t": 0.0, "x": None, "v": 0.0, "a": 0.0, "hx": None, "hv": 0.0, "ha": 0.0,
                     "tie": 0.0, "tie_v": 0.0, "lift": 0.0, "lift_v": 0.0, "flare": 0.0, "flare_v": 0.0,
                     "lap": 0.0, "lap_v": 0.0, "scarf": 0.0, "scarf_v": 0.0}   # инерция вещей
        self._lap_hold = None
        self.s = SIZES.get(state["size"], 1.0)
        self.resize(int(self.BASE_W * self.s), int(self.BASE_H * self.s))

        now = time.monotonic()
        geo = QGuiApplication.primaryScreen().availableGeometry()
        home = geo.left() + geo.width() * float(state.get("x_frac", 0.8))
        walk_in = state.get("entrance", "walk") == "walk"
        if walk_in:
            # выходит из-за правого края монитора, но не дальше трети экрана — чтобы не идти вечность
            home = max(home, geo.right() - geo.width() * 0.3)
            self.px, self.py = float(geo.right() + 45 * self.s), float(geo.bottom() + 1)
        else:
            self.px, self.py = home, float(geo.top() - 40)     # спускается сверху на зонтике
        self.vx = self.vy = 0.0
        self.airborne = not walk_in
        self.platform: int | None = None           # окно, на котором стоит (None — панель задач)
        self.plat_rect: QRectF | None = None
        self._cover_t = 0.0
        self._wall_t = 0.0
        self._ignore: tuple[int | None, float] = (None, 0.0)
        self.facing = -1
        self.activity, self.act_t0, self.act_dur, self.act = "parachute", now, 1e9, {}
        self.walk_target = 0.0
        if walk_in:
            self.activity, self.act = "enter", {"laptop": True}
            self.walk_target = min(home, geo.right() - 70 * self.s)
        self.walk_phase = 0.0
        self.moving = False
        self.dragging = False
        self._pressed_palm = False
        self.press_pos: QPointF | None = None
        self.drag_hist: deque = deque(maxlen=6)
        self.swing = self.swing_v = 0.0
        self.bubble: tuple[str, float, float] | None = None
        self.notices: deque = deque(maxlen=30)    # напоминания и подсказки ждут своей очереди
        self.said: deque = deque(maxlen=10)       # последние реплики — «Что он говорил»
        self.bubble_hover = False                 # курсор над облачком — не убирать
        self._hcur: list | None = None            # кисти: где сейчас, скорость (пружина), время кадра
        self._hvel = [[0.0, 0.0], [0.0, 0.0]]
        self._ht = 0.0
        self._bend: list = [None, None]           # сгиб локтей с «залипанием» против дрожи
        self._bendv: list = [None, None]          # он же, плавно (−1…1)
        self.talk: tuple = ("talk", 0.0, 0.0)     # жест к текущей реплике
        self._sp: dict = {}                       # пружины тела: имя → [значение, скорость]
        self._last_tgt = None                     # цели кистей прошлого кадра и момент смены занятия
        self._hold_tgt = None
        self._tr_t = 0.0                          # переходы: время прошлого кадра
        self._seat_kind: str | None = None        # что сейчас показано: stand | sit | edge
        self._seat_k = 0.0
        self._lap_shown: str | None = None        # где ноутбук показан и анимация перекладывания
        self._lap_anim: dict | None = None
        self._view_side: bool | None = None       # поворот профиль ↔ анфас
        self._turn: dict | None = None
        self._shown_pose: Pose | None = None
        self._prop_shown, self._prop_k = "", 1.0
        self._face_t = 0.0                        # когда последний раз поворачивался к курсору
        self._act_seen, self._act_switch = "", 0.0
        self.notice: dict | None = None           # объявление, которое сейчас в облачке
        self.last_lines: dict[str, str] = {}
        self.cooldowns: dict[str, float] = {}
        self.next_chatter = now + random.uniform(120, 300)
        self.blink_until = 0.0
        self.next_blink = now + 2
        self.look = (0.0, 0.0)
        self.pet_times: deque = deque(maxlen=6)
        self.heart_until = 0.0
        self.tie_loose_until = 0.0
        self.jitter_until = 0.0
        self.sleep_reason = ""
        self.hot_announced = False
        self.prev_on_ac: bool | None = None
        self.active_secs = 0
        self.away_since: float | None = None
        self.greeted = False
        self.hidden_by_fullscreen = False
        self.active_menu: QMenu | None = None
        self.menu_open = False
        self.cursor_near_since: float | None = None
        self._last_cursor = cursor_pos()
        self._chase_cd = now + 15
        self.plat_since = now
        self.fall_y0 = self.py
        self.knocked = False
        self._app: tuple[str | None, float] = (None, now)
        self._app_cd: dict[str, float] = {}
        self._app_t = now
        self.look_cfg = current_look(state, False)
        self._last = now
        self._pose_t0 = now
        self._secs = 0
        self._frame_timings = FrameTimings()

        self.frame = QTimer(self)
        self.frame.setTimerType(Qt.TimerType.PreciseTimer)   # ровный шаг — без «подёргиваний»
        self.frame.timeout.connect(self._frame)
        self.frame.start(33)
        self.slow = QTimer(self)
        self.slow.timeout.connect(self._second)
        self.slow.start(1000)
        self.saver = QTimer(self)
        self.saver.timeout.connect(self.save)
        self.saver.start(60_000)
        self.topmost = QTimer(self)
        self.topmost.timeout.connect(self._keep_on_top)
        self.topmost.start(4000)

    # ── геометрия ────────────────────────────────────────────────────────
    def _geo(self):
        scr = None
        if hasattr(self, "px"):
            scr = QGuiApplication.screenAt(QPoint(int(self.px), int(min(self.py, 10_000)) - 30))
        scr = scr or QGuiApplication.primaryScreen()
        return scr.availableGeometry()

    def _bounds(self, edges: bool = False) -> tuple[float, float]:
        """Где можно ходить: по панели задач или по кромке окна (не заслоняя его кнопки)."""
        geo = self._geo()
        if self.platform is not None and self.plat_rect is not None:
            r = self.plat_rect
            lo = r.left() + (12 if edges else 28) * self.s
            hi = r.right() - (12 if edges else 150) * self.s
            lo, hi = max(lo, geo.left() + 20.0), min(hi, geo.right() - 20.0)
            if hi < lo:
                lo = hi = (r.left() + r.right()) / 2
            return lo, hi
        return geo.left() + 60 * self.s, geo.right() - 60 * self.s

    def _place(self) -> None:
        x = int(self.px - self.width() / 2)
        y = int(self.py - self.height() + self.FEET * self.s)
        if self.x() != x or self.y() != y:
            self.move(x, y)

    def set_size(self, key: str) -> None:
        self.st["size"] = key
        self.s = SIZES.get(key, 1.0)
        self.resize(int(self.BASE_W * self.s), int(self.BASE_H * self.s))
        self._place()

    def _keep_on_top(self) -> None:
        if not self.st.get("always_on_top", True):
            return
        tray_menu = getattr(getattr(self, "parent_app", None), "tray_menu", None)
        if (self.menu_open or (self.active_menu is not None and self.active_menu.isVisible())
                or (tray_menu is not None and tray_menu.isVisible())):
            return
        if IS_WIN and self.isVisible():
            for w in (self, self.bubble_win):
                if w.isVisible():
                    try:   # HWND_TOPMOST, без активации и перемещения
                        ctypes.windll.user32.SetWindowPos(int(w.winId()), -1, 0, 0, 0, 0,
                                                          0x0001 | 0x0002 | 0x0010 | 0x0200)
                    except Exception:
                        pass

    # ── потребности ──────────────────────────────────────────────────────
    @property
    def energy(self) -> float:
        return float(self.st["energy"])

    @property
    def mood(self) -> float:
        return float(self.st["mood"])

    def _add(self, key: str, v: float) -> None:
        self.st[key] = max(0.0, min(100.0, float(self.st[key]) + v))

    def _stat(self, key: str, v: float = 1) -> None:
        self.st["stats"][key] = self.st["stats"].get(key, 0) + v

    # ── гардероб, погода, ночь ───────────────────────────────────────────
    def _refresh_look(self) -> None:
        """Пересобрать наряд; если он поменялся у тебя на глазах — «переодевается» облачком."""
        old = getattr(self, "look_cfg", None)
        self.look_cfg = current_look(self.st, time.monotonic() < self.tie_loose_until, self.weather_current)
        new = self.look_cfg
        if old and self.isVisible() and any(old.get(k) != new.get(k) for k in ("outfit", "hat", "scarf")):
            self._poof_until = time.monotonic() + 0.6

    def weather_changed(self, old: dict | None, new: dict) -> None:
        """Погода сменилась (или стала известна): реплика раз в день на каждый вид погоды и реакция."""
        cat = weather_category(new)
        if not cat or cat == weather_category(old) or not self.isVisible():
            return
        if self._flag_once("weather_" + cat):
            self.say("weather_" + cat, temp=fmt_temp(weather_feels(new)), desc=(new.get("desc") or "").lower())
        if (self.activity in ("idle", "whistle", "think", "watch") and not self.airborne and not self.dragging
                and self.platform is None):
            act = {"rain": "umbrella", "snow": "warm_hands", "frost": "warm_hands", "cold": "warm_hands",
                   "hot": "fan"}.get(cat)
            if act:
                self.start(act)

    def _arrival_act(self) -> tuple[str, float, str] | None:
        """Пришёл с улицы: что сделать сначала, по погоде."""
        lk = self.look_cfg
        feels = lk.get("feels")
        if lk.get("rain"):
            return "umbrella_shake", 2.3, "rain_arrive"
        if lk.get("snow"):
            self.snow_amount = 1.0
            return "brush", 2.2, "snow_arrive"
        if feels is not None and feels <= -10:
            return "warm_hands", 2.6, "frost_arrive"
        if feels is not None and feels >= 27:
            return "fan", 2.4, "heat_arrive"
        return None

    def _night_nudge(self, pr: "SysProbe") -> None:
        """Ночью, если ты всё ещё за компьютером, — раз в час мягко отправляет спать."""
        now = dt.datetime.now()
        if not self.look_cfg.get("night") or pr.idle > 90 or self.activity in MOVING:
            return
        if self.activity in ("sleep", "nap_desk") or self.airborne or self.dragging or self._notice_live():
            return
        minutes = (now.hour - 23) * 60 + now.minute if now.hour >= 23 else (now.hour + 1) * 60 + now.minute
        if minutes < 30:
            return                                     # первые полчаса после 23:00 — только переодевание
        slot = (minutes - 30) // 60                    # 23:30, 0:30, 1:30…
        if not self._flag_once(f"bedtime_{slot}"):
            return
        key = "bedtime_1" if slot == 0 else "bedtime_2" if slot == 1 else "bedtime_3"
        if self.say(key, force=True, time=now.strftime("%H:%M")):
            self.start("watch" if slot == 0 else "yawn", 2.6)

    def _coffees_last_hour(self) -> int:
        now = time.time()
        self.st["coffee_times"] = [t for t in self.st["coffee_times"] if now - t < 3600]
        return len(self.st["coffee_times"])

    # ── реплики ──────────────────────────────────────────────────────────
    def say(self, key: str, force: bool = False, **kw) -> bool:
        if not self.isVisible():
            return False
        if self._notice_live() and key != "bye":
            return False                          # напоминание не перебиваем болтовнёй
        now = time.monotonic()
        prio = PRIORITY.get(key, 1)
        chat = int(self.st["chattiness"])
        if self.bubble and self.bubble_win.cursor_over_content():
            return False                               # новую реплику не ставим поверх читаемой
        if not force:
            if self.st.get("night_mode", True) and (dt.datetime.now().hour >= 23 or dt.datetime.now().hour < 6) and prio >= 2:
                return False
            if chat == 0 and prio > 0:
                return False
            if now - self.cooldowns.get(key, -1e9) < COOLDOWN.get(key, 0):
                return False
            if self.bubble and prio > 0 and now - self.bubble[1] < 1.2:
                return False
        pool = PHRASES[key]
        choices = [x for x in pool if x != self.last_lines.get(key)] or pool
        line = random.choice(choices)
        self.last_lines[key] = line
        try:
            text = line.format(name=self.st["user_name"], **kw)
        except (KeyError, IndexError):
            text = line
        self.bubble = (text, now, speech_duration(text, self.st.get("speech", "normal")))
        self.said.append((dt.datetime.now().strftime("%H:%M"), text))
        kind = TALK_GESTURE.get(key) or ("question" if text.rstrip().endswith("?") else "talk")
        self.talk = (kind, now, self.bubble[2])
        self.cooldowns[key] = now
        self._stat("talks")
        return True

    # ── объявления: напоминания из бота, подсказки LaptopCare ────────────
    def _notice_live(self) -> bool:
        n = self.notice
        return n is not None and bool(self.bubble) and self.bubble[1] == n.get("t0")

    def notify(self, kind: str, text: str, footer: str = "", action=None, dur: float = 25.0,
               key: str = "") -> None:
        """Поставить объявление в очередь. Показывается, когда Николас виден и стоит на ногах;
        в облачке — строка действия, левый щелчок выполняет action, правый — просто закрывает."""
        key = key or f"{kind}:{text}"
        if (self.notice and self.notice["key"] == key and self._notice_live()) or any(
                n["key"] == key for n in self.notices):
            return
        self.notices.append({"kind": kind, "text": text, "footer": footer, "action": action,
                             "dur": float(dur), "key": key})

    def _pump_notices(self, now: float) -> None:
        if self.notice is not None and not self._notice_live():
            self.notice = None
        if self.notice is not None or not self.notices or not self.isVisible():
            return
        if self.bubble and self.bubble_win.cursor_over_content():
            return                                     # объявления ждут, пока реплику дочитают
        if self.dragging or self.airborne or self.activity in (
                "enter", "leave", "parachute", "fall", "oops", "crash", "dizzy", "climb", "crouch", "leap",
                "jump_down", "lean_go"):
            return
        n = self.notices.popleft()
        n["t0"] = now
        self.notice = n
        self.bubble = (n["text"], now, n["dur"])
        self.said.append((dt.datetime.now().strftime("%H:%M"), n["text"].replace("\n", " ")))
        self._stat("talks")
        if self.activity in ("sleep", "nap_desk"):
            self.sleep_reason = ""
        if n["kind"] == "reminder":
            self.start("remind", min(n["dur"], 12.0))
        elif n["kind"] == "hint":
            self.start("present", 7.0)
        elif self.activity in ("sleep", "nap_desk"):
            self.start("wake")

    def _needs_pickup(self) -> bool:
        """Перед тем как идти: ноутбук лежит, открыт или как раз перекладывается."""
        return self._lap_anim is not None or self._lap_shown in ("ground", "open", "show", "tuck", "hug")

    def _calm_on(self) -> bool:
        calm = getattr(getattr(self, "parent_app", None), "calm", None)
        return bool(calm and calm.kind)

    def repeat_line(self, text: str) -> None:
        """Показать реплику ещё раз (из «Что он говорил»)."""
        if self._notice_live() or not self.isVisible():
            return
        now = time.monotonic()
        self.bubble = (text, now, speech_duration(text, self.st.get("speech", "normal")))
        self.talk = ("talk", now, self.bubble[2])

    def bubble_clicked(self, primary: bool) -> None:
        n = self.notice if self._notice_live() else None
        self.bubble = None
        self.notice = None
        if n is not None and primary and n.get("action"):
            try:
                n["action"]()
            except Exception:
                log.exception("действие объявления")

    # ── активности ───────────────────────────────────────────────────────
    def start(self, name: str, dur: float | None = None, **data) -> None:
        now = time.monotonic()
        self.activity, self.act_t0, self.act = name, now, data
        if name == "wake_ack":
            self._wake_ack_t0 = now
            self._wake_ack_duration = float(dur if dur is not None else ACT_DUR["wake_ack"][0])
            self._wake_ack_released_at = None
            log.info("Nicholas wake name acknowledged: right-hand gesture started")
        lo, hi = ACT_DUR.get(name, (3, 3))
        self.act_dur = dur if dur is not None else random.uniform(lo, hi)
        self.moving = False
        if name == "walk":
            lo_x, hi_x = self._bounds()
            tgt = data.get("target")
            if tgt is None:
                tgt = random.uniform(lo_x, hi_x)
                if abs(tgt - self.px) < 80 * self.s and hi_x - lo_x > 200 * self.s:
                    tgt = lo_x if self.px > (lo_x + hi_x) / 2 else hi_x
            self.walk_target = max(lo_x, min(hi_x, tgt))
        elif name in ("climb", "lean_go"):
            self.walk_target = data["x"]
        elif name == "leave":
            geo = self._geo()
            self.walk_target = geo.right() + 60 * self.s
        elif name == "jump_down":
            # спрыгивать можно только с края, который виден на экране
            geo, r = self._geo(), self.plat_rect
            edges = []
            if r is not None:
                if r.left() + 12 * self.s >= geo.left() + 20:
                    edges.append((r.left() + 12 * self.s, -1))
                if r.right() - 12 * self.s <= geo.right() - 20:
                    edges.append((r.right() - 12 * self.s, 1))
            if not edges:
                self.start("idle")
                return
            x, out = min(edges, key=lambda e: abs(e[0] - self.px))
            self.walk_target, self.act["out"] = x, out
        elif name in ("work_sit", "work_stand") and random.random() < 0.35:
            self.say("work")
        elif name == "whistle":
            self.say("whistle")
        elif name == "think" and random.random() < 0.5:
            self.say("think")
        elif name == "yawn" and self.energy < 30:
            self.say("tired")
        elif name in ("newspaper", "phone", "nap_desk"):
            self.say(name)
        elif name == "lean":
            self.facing = data.get("facing", self.facing)      # спиной к окну
            self.act.setdefault("phone", random.random() < 0.3)
            self._wall_t = now
            self._stat("leans")
            self.say("lean")
        elif name in ("dance", "sneeze", "knock"):
            self.say(name, force=name == "knock" and int(self.st["chattiness"]) > 0)
        if name in MOVING:
            self.act["laptop"] = True
            self.facing = 1 if self.walk_target > self.px else -1
        if name in ("fall", "leap", "oops", "parachute"):
            self.fall_y0 = self.py

    def _climb_candidate(self) -> tuple[int, QRectF, float] | None:
        """Активное окно, на которое можно запрыгнуть с панели задач."""
        if self.platform is not None or not self.world.active:
            return None
        fg = self.world.foreground()
        if not fg:
            return None
        h, r = fg
        geo = self._geo()
        height = self.py - r.top()
        # запрыгивает только на окна, чей верх в нижней половине экрана; на высокие — опирается
        if height < 80 * self.s or r.top() < geo.top() + geo.height() / 2:
            return None
        lo, hi = r.left() + 40 * self.s, r.right() - 170 * self.s
        if hi < lo:
            return None
        x = max(lo, min(hi, self.px))
        if self.world.covered(h, x, r.top() + 3):
            return None
        return h, r, x

    def _lean_candidate(self) -> tuple[int, float, int] | None:
        """Высокое активное окно (верх выше середины экрана): встать у его края спиной."""
        if self.platform is not None or not self.world.active:
            return None
        fg = self.world.foreground()
        if not fg:
            return None
        h, r = fg
        geo = self._geo()
        ground = geo.bottom() + 1
        if r.top() > geo.top() + geo.height() / 2:
            return None                      # невысокое — на него проще запрыгнуть
        if r.bottom() < ground - 60 * self.s:
            return None                      # окно висит выше головы — не на что опереться
        y = ground - 70 * self.s
        opts = []
        xl, xr = r.left() - 13 * self.s, r.right() + 13 * self.s
        if xl >= geo.left() + 25 * self.s and not self.world.covered(h, r.left() + 3, y):
            opts.append((xl, -1))            # у левого края: смотрит влево, спиной к окну
        if xr <= geo.right() - 25 * self.s and not self.world.covered(h, r.right() - 3, y):
            opts.append((xr, 1))
        if not opts:
            return None
        x, facing = min(opts, key=lambda o: abs(o[0] - self.px))
        return h, x, facing

    def _check_wall(self, now: float) -> bool:
        """Окно, на которое опирается, на месте? Иначе — потерял опору."""
        if now - self._wall_t < 0.3:
            return True
        self._wall_t = now
        h, edge = self.act.get("hwnd"), self.act.get("edge")
        r = self.world.rect_of(h)
        ok = r is not None
        if ok:
            cur = r.left() if self.act.get("facing") == -1 else r.right()
            ground = self._geo().bottom() + 1
            ok = abs(cur - edge) < 3 and r.bottom() >= ground - 60 * self.s and \
                not self.world.covered(h, cur + (3 if self.act.get("facing") == -1 else -3), ground - 70 * self.s)
        if not ok:
            self.start("stumble")
            self.say("lost_wall", force=True)
        return ok

    def choose_next(self) -> None:
        if self.energy < 10:
            self.go_sleep("tired")
            return
        hour = dt.datetime.now().hour
        tired = self.energy < 35
        on_window = self.platform is not None
        w = {
            "idle": 28, "walk": (16 if on_window else 22) if not tired else 8, "work_sit": 13, "work_stand": 5,
            "coffee": (12 if self.energy < 45 else 2) if self._coffees_last_hour() < 3 else 0,
            "glasses": 5, "watch": 4, "think": 5, "present": 2, "stretch": 2, "matrix": 1,
            "yawn": 9 if tired or hour < 6 else 1, "whistle": 5 if self.mood > 70 else 0,
            "shrug": 1, "newspaper": 5, "phone": 3 if 9 <= hour < 19 else 0,
            "dance": 3 if self.mood > 80 else 0, "sneeze": 1,
            "tie": 3 if self.look_cfg["outfit"] not in ("sweater", "home") else 0, "scratch": 3,
            "rub": 2 if self.energy > 40 else 0, "knuckles": 2 if self.energy > 40 else 0,
            "beard": 4, "drum": 3, "cross": 3 if self.mood < 70 else 1,
            "cuff": 2 if self.look_cfg["outfit"] == "suit" else 0,
        }
        if self._calm_on():                       # под звуки — спокойнее: меньше прыти, больше дыхания
            for k in ("dance", "whistle", "knuckles", "rub", "drum", "shrug", "sneeze"):
                if k in w:
                    w[k] *= 0.2
            w["walk"] = w.get("walk", 0) * 0.6
            w["breathe"] = 10
            w["newspaper"] = w.get("newspaper", 0) * 1.4
        climb = None
        if on_window:
            mins = (time.monotonic() - self.plat_since) / 60
            w["sit_edge"] = 14
            w["jump_down"] = 7 + mins * 4
        else:
            climb = self._climb_candidate()
            if climb:
                w["climb"] = 8
            lean = self._lean_candidate()
            if lean:
                w["lean"] = 9
        lk = self.look_cfg
        if lk.get("night"):                        # ночью: тише, ленивее, чаще зевает, без кофе и танцев
            for k, f in (("dance", 0), ("whistle", 0.3), ("phone", 0), ("coffee", 0), ("knuckles", 0),
                         ("drum", 0.4), ("walk", 0.5), ("climb", 0.3), ("tie", 0), ("cuff", 0)):
                if k in w:
                    w[k] *= f
            w["yawn"] = max(w.get("yawn", 0), 6)
            w["breathe"] = max(w.get("breathe", 0), 3)
            w["work_sit"] = w.get("work_sit", 0) + 6           # сидит с тобой за ноутбуком
        cat = weather_category(self.weather_current)
        if cat == "rain" and not on_window:
            w["umbrella"] = 3                      # послушать дождь под зонтом
        elif cat in ("frost", "cold", "snow"):
            w["warm_hands"] = 3                    # дует на руки, потирает их
        elif cat == "hot":
            w["fan"] = 3                           # обмахивается
        base = sum(w.values())
        for k, f in FOLLOW_UPS.get(self.activity, ()):   # цепочки: после кофе — за работу, после сна — потянуться
            if (k in w and w[k] <= 0) or (k not in w and k not in ACT_DUR):
                continue                           # выключено (ночь, третий кофе) — не навязываем
            if k == "coffee" and (self.energy >= 60 or self._coffees_last_hour() >= 2):
                continue                           # бодрый — за кофе не тянется
            w[k] = w.get(k, 0) + f * base
        for prev in list(self._recent_acts)[-2:]:  # не повторяться: два последних занятия — реже
            if prev in w and prev not in ("idle", "walk", "work_sit"):
                w[prev] *= 0.15
        if self.activity in w and self.activity not in ("idle", "walk"):
            w[self.activity] = 0
        names, weights = zip(*w.items())
        nxt = random.choices(names, weights)[0]
        self._recent_acts.append(nxt)
        if nxt == "coffee":
            self.coffee(self_made=True)
        elif nxt == "climb" and climb:
            self.start("climb", 1e9, hwnd=climb[0], x=climb[2])
        elif nxt == "lean":
            h, x, facing = lean
            r = self.world.rect_of(h)
            if r is not None:
                edge = r.left() if facing == -1 else r.right()
                self.start("lean_go", 1e9, hwnd=h, x=x, facing=facing, edge=edge)
        elif nxt in ("jump_down", "sit_edge"):
            self.start(nxt, 1e9 if nxt == "jump_down" else None)
        elif nxt == "matrix":
            self.start("matrix")
            self.say("matrix")
        else:
            self.start(nxt)

    def go_sleep(self, reason: str) -> None:
        if self.activity == "sleep":
            return
        self.sleep_reason = reason
        self.start("sleep", 1e9)
        self._stat("sleeps")
        self.say("tired_sleep" if reason == "tired" else "sleep")

    def wake(self, greet: bool) -> None:
        if self.activity not in ("sleep", "nap_desk"):
            return
        self.start("wake")
        if greet:
            self.say("back")
        elif random.random() < 0.5:
            self.say("wake")

    # ── физика: прыжки, падение, приземление ─────────────────────────────
    def _fall_off(self, vx: float = 0.0, vy: float = 0.0) -> None:
        """Опора исчезла. Если окно убрали из-под ног — как в мультике: сначала зависает,
        смотрит вниз и на тебя, и только потом падает. Если окно дёрнули — слетает сразу."""
        self.platform, self.plat_rect = None, None
        self.vx, self.vy = vx, vy
        if abs(vx) < 1 and abs(vy) < 1:
            self.airborne = False
            self.start("oops")
            self.say("fell_off", force=True)
        else:
            self.airborne = True
            self.start("fall", 1e9)
            self.say("scream", force=True)

    def _leap_to_window(self) -> None:
        r = self.world.rect_of(self.act.get("hwnd", 0))
        if r is None or not (r.left() + 15 <= self.px <= r.right() - 15):
            self.start("shrug")
            return
        g = 2600 * self.s
        h = (self.py - r.top()) + 34 * self.s
        if h <= 0:
            self.start("idle")
            return
        self.vy = -math.sqrt(2 * g * h)
        self.vx = self.facing * 25 * self.s
        self.airborne = True
        self.start("leap", 1e9)
        self._stat("climbs")
        if random.random() < 0.6:
            self.say("climb")

    def _jump_off(self) -> None:
        out = self.act.get("out", self.facing)
        self.facing = out
        self._ignore = (self.platform, time.monotonic() + 0.8)   # не приземлиться обратно на то же окно
        self.platform, self.plat_rect = None, None
        self.vx, self.vy = out * 170 * self.s, -360 * self.s
        self.airborne = True
        self.start("leap", 1e9)
        if random.random() < 0.5:
            self.say("jump_down")

    def _fall(self, dt_: float) -> None:
        geo = self._geo()
        y0 = self.py
        self.vy += 2600 * self.s * dt_
        if self.activity == "parachute":            # на зонтике — медленно и покачиваясь
            self.vy = min(self.vy, 260 * self.s)
            self.vx = math.sin((time.monotonic() - self.act_t0) * 1.3) * 40 * self.s
        self.vx *= max(0.0, 1 - 0.8 * dt_)
        self.px += self.vx * dt_
        self.py += self.vy * dt_
        left, right = geo.left() + 30 * self.s, geo.right() - 30 * self.s
        if self.px < left or self.px > right:
            self.px = max(left, min(right, self.px))
            self.vx = -self.vx * 0.45
        ground = geo.bottom() + 1
        if self.vy > 0 and self.world.active:
            hit = self.world.landing(self.px, y0, min(self.py, ground), 18 * self.s)
            ign_h, ign_t = self._ignore
            if hit and hit[0] == ign_h and time.monotonic() < ign_t:
                hit = None
            if hit and hit[1].top() < ground - 4:
                self._land(hit[1].top(), hit)
                return
        if self.py >= ground:
            self._land(ground, None)

    def _land(self, y: float, hit: tuple[int, QRectF] | None) -> None:
        impact = self.vy
        self.py, self.vy, self.vx = float(y), 0.0, 0.0
        self.airborne = False
        if hit:
            self.platform, self.plat_rect = hit
            self.plat_since = self._cover_t = time.monotonic()
        else:
            self.platform = self.plat_rect = None
        dist = y - self.fall_y0
        was = self.activity
        if was == "parachute":
            self.start("idle", 0.6)
        elif impact > 1100 * self.s and dist > 260 * self.s:
            self.start("crash")                      # больно: удар → звёздочки → «я в порядке»
            self._stat("drops")
            self._add("mood", -2)
        elif impact > 1100 * self.s:
            self.start("land")
            self._stat("drops")
            self._add("mood", -1)
            if random.random() < 0.7:
                self.say("landed")
        else:
            self.start("idle", 1.0)
            if hit and random.random() < 0.5:
                self.say("on_window")
        if hit:
            lo, hi = self._bounds()
            if not lo - 1 <= self.px <= hi + 1:    # приземлился на кнопки окна — отойти
                self.start("walk", target=max(lo, min(hi, self.px)))
        if not self.greeted:
            self.greeted = True
            QTimer.singleShot(5200 if self.activity == "crash" else 900, self.greet)

    def _stand(self, dt_: float, now: float) -> bool:
        """Держится на опоре: едет вместе с окном или стоит на панели задач. False — упал."""
        if self.platform is not None:
            r = self.world.rect_of(self.platform)
            if r is not None and now - self._cover_t > 0.5:
                self._cover_t = now
                if self.world.covered(self.platform, self.px, r.top() + 3):
                    r = None
            if r is None:
                self._fall_off()
                return False
            old = self.plat_rect or r
            dx, dy = r.left() - old.left(), r.top() - old.top()
            self.plat_rect = r
            if dx or dy:
                self.px += dx
                v = math.hypot(dx, dy) / max(dt_, 1e-3)
                if v > 2600 * self.s:                  # окно дёрнули — слетел
                    self._fall_off(vx=dx / max(dt_, 1e-3) * 0.5, vy=min(0.0, dy / max(dt_, 1e-3)) * 0.5)
                    return False
                if v > 150 * self.s:
                    self.say("ride")
            if not (r.left() + 4 <= self.px <= r.right() - 4):
                self._fall_off()
                return False
            self.py = float(r.top())
            return True
        ground = self._geo().bottom() + 1
        if self.py < ground - 2:                       # экран сменился / панель задач переехала
            self.airborne = True
            self.start("fall", 1e9)
            return False
        self.py = float(ground)
        return True

    # ── действия из меню ─────────────────────────────────────────────────
    def coffee(self, self_made: bool = False) -> None:
        if self.activity in ("sleep", "nap_desk"):
            self.start("wake", 1.2)
        if self.look_cfg.get("night") and not self_made:      # ночью — ромашковый чай, а не кофе
            self.start("coffee")
            self._add("energy", 8)
            self._add("mood", 3)
            self.say("night_coffee", force=True, time=dt.datetime.now().strftime("%H:%M"))
            return
        self.start("coffee")
        self._add("energy", 28)
        self._add("mood", 3)
        self.st["coffee_times"].append(time.time())
        self._stat("coffee")
        if self._coffees_last_hour() >= 3 and not self_made:   # ты перекормил кофе: минуту трясутся руки
            self.jitter_until = time.monotonic() + 60
            self.say("too_much_coffee", force=True)
        elif not self_made:
            self.say("coffee", force=True)

    def work(self) -> None:
        if self.activity in ("sleep", "nap_desk"):
            self.start("wake", 1.0)
        self.start("work_sit", 75)

    def climb_down(self) -> None:
        if self.platform is not None and not self.airborne:
            self.start("jump_down", 1e9)

    def status_report(self) -> None:
        if self._notice_live():                   # сначала пусть дочитают записку
            return
        pr = self.probe
        parts = [f"Процессор {pr.cpu:.0f}%, память {pr.mem:.0f}%"]
        if pr.has_batt and pr.batt is not None:
            parts.append(f"батарея {pr.batt}%" + (" (заряжается)" if pr.on_ac else ""))
        avg = pr.cpu_avg(30)
        if avg > 80 or pr.mem > 90:
            verdict = "Тяжеловато, но держимся."
        elif pr.has_batt and pr.batt is not None and pr.batt < 20 and not pr.on_ac:
            verdict = "Зарядку бы."
        else:
            verdict = "Всё спокойно."
        items = len(parts[0].split(",")) + len(parts) - 1      # процессор, память, (батарея)
        self.start("report", 0.95 * items + 1.0, n=items)
        self.say("status", force=True, report=", ".join(parts) + ". " + verdict)

    def leave(self) -> bool:
        """Прощается и убегает за правый край. False — уйти «ногами» нельзя (летит, несут, спрятан)."""
        if not self.isVisible() or self.airborne or self.dragging or self.activity == "leave":
            return False
        if self.platform is not None:          # с окна — сразу спрыгнуть и убежать не выйдет: просто уходим
            return False
        self.say("bye", force=True)
        self.start("leave", 1e9)
        return True

    def dance(self) -> None:
        if self.activity in ("sleep", "nap_desk"):
            self.start("wake", 1.0)
        if not self.airborne and self.activity not in MOVING:
            self.start("dance", 8)

    def tell_joke(self) -> None:
        if self.activity in ("sleep", "nap_desk"):
            self.start("wake", 1.0)
        if not self.airborne and self.activity not in MOVING:
            self.start("happy", 3)
        self.say("joke", force=True)

    def call_here(self) -> None:
        cur = cursor_pos()
        scr = QGuiApplication.screenAt(cur) or QGuiApplication.primaryScreen()
        geo = scr.availableGeometry()
        self.px = float(max(geo.left() + 40, min(geo.right() - 40, cur.x())))
        self.py = float(geo.top() - 30)
        self.vx = self.vy = 0.0
        self.platform = self.plat_rect = None
        self.airborne = True
        self.start("parachute", 1e9)
        if not self.isVisible():
            self.show_pet()

    def toggle_sleep(self) -> None:
        if self.activity in ("sleep", "nap_desk"):
            self.wake(greet=False)
        else:
            self.go_sleep("menu")

    def show_pet(self) -> None:
        self.st["hidden"] = False
        self.show()
        self._keep_on_top()

    def hide_pet(self) -> None:
        self.st["hidden"] = True
        self.hide()
        self.bubble_win.hide()

    def on_pet(self) -> None:
        now = time.monotonic()
        if self.activity in ("sleep", "nap_desk"):
            self.wake(greet=False)
            self.say("pet_sleep", force=True)
            return
        self.pet_times.append(now)
        recent = [t for t in self.pet_times if now - t < 6]
        self._stat("pets")
        if len(recent) >= 5:
            self.start("angry")
            self.say("annoyed", force=True)
            self._add("mood", -2)
            self.pet_times.clear()
            return
        self.heart_until = now + 1.3
        self._add("mood", max(0.5, 4 - len(recent)))
        if (self.st.get("social_gestures", True) and self.mood > 70 and len(recent) == 1
                and self.activity in ("idle", "whistle") and random.random() < 0.2):
            self.offer_five(spontaneous=True)          # в хорошем настроении — «дай пять!»
            return
        if self.activity in ("idle", "walk", "whistle"):
            self.start("happy")
        self.say("pet")

    # ── мышь ─────────────────────────────────────────────────────────────
    def mousePressEvent(self, e) -> None:
        log.info('Nicholas mousePressEvent: button=%s click_through=%s', int(e.button().value), self.st.get('click_through', True))
        if e.button() == Qt.MouseButton.LeftButton:
            self.press_pos = e.globalPosition()
            px, py = self._palm_on_screen()
            self._pressed_palm = (self.activity in ("high_five_offer", "wave", "handshake_offer")
                                  and math.hypot(self.press_pos.x() - px, self.press_pos.y() - py) <= 26 * self.s)
            self.drag_hist.clear()
        elif e.button() == Qt.MouseButton.RightButton:
            self.window_menu(e.globalPosition().toPoint())

    def mouseMoveEvent(self, e) -> None:
        if self.press_pos is None:
            return
        g = e.globalPosition()
        if self._pressed_palm and (g - self.press_pos).manhattanLength() <= 40 * self.s:
            return
        self._pressed_palm = False
        if not self.dragging and (g - self.press_pos).manhattanLength() > 6:
            self.dragging = True
            self.airborne = False
            self.platform = self.plat_rect = None
            self._ignore = (None, 0.0)
            self.swing = self.swing_v = 0.0
            self.start("dangle", 1e9)
            if random.random() < 0.6:
                self.say("dragged")
        if self.dragging:
            self.px, self.py = g.x(), g.y() + 84 * self.s      # держим за воротник
            self.drag_hist.append((time.monotonic(), g.x(), g.y()))
            self._place()

    def mouseReleaseEvent(self, e) -> None:
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if self.dragging:
            self.dragging = False
            vx = vy = 0.0
            if len(self.drag_hist) >= 2:
                (t0, x0, y0), (t1, x1, y1) = self.drag_hist[0], self.drag_hist[-1]
                # мышь остановили перед тем, как отпустить — аккуратно ставим, а не бросаем
                if t1 - t0 > 0.005 and time.monotonic() - t1 < 0.1:
                    vx, vy = (x1 - x0) / (t1 - t0), (y1 - y0) / (t1 - t0)
            self.vx = max(-1600.0, min(1600.0, vx))
            self.vy = max(-1600.0, min(1600.0, vy))
            self.airborne = True
            self.start("fall", 1e9)
        elif self.press_pos is not None:
            pos = e.globalPosition()
            px, py = self._palm_on_screen()
            on_palm = math.hypot(pos.x() - px, pos.y() - py) <= 26 * self.s
            if self.activity == "high_five_offer" and (on_palm or self._pressed_palm):
                self.give_five()
            elif self.st.get("social_gestures", True) and on_palm and self.activity == "wave":
                self.give_five()
            elif self.st.get("social_gestures", True) and (on_palm or self._pressed_palm) and self.activity == "handshake_offer":
                self.shake_hands()
            else:
                self.on_pet()
        self._pressed_palm = False
        self.press_pos = None

    def dragEnterEvent(self, e) -> None:
        if e.mimeData().hasText() and not e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._drag_text_t = time.monotonic()          # подставляет ладони: «давай сюда»
        else:
            e.ignore()

    def dragMoveEvent(self, e) -> None:
        if e.mimeData().hasText() and not e.mimeData().hasUrls():
            e.acceptProposedAction()
            self._drag_text_t = time.monotonic()

    def dragLeaveEvent(self, _e) -> None:
        self._drag_text_t = 0.0

    def dropEvent(self, e) -> None:
        self._drag_text_t = 0.0
        if e.mimeData().hasText() and not e.mimeData().hasUrls():
            content = e.mimeData().text().strip()[:1000]
            if content:
                e.acceptProposedAction()
                QTimer.singleShot(0, lambda v=content: self.parent_app.open_capture(v))
                return
        e.ignore()

    def mouseDoubleClickEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.status_report()

    def window_menu(self, pos: QPoint) -> None:
        menu = self.parent_app.build_menu()
        self.menu_open = True
        self.active_menu = menu
        try:
            menu.exec(pos)
        finally:
            self.active_menu = None
            self.menu_open = False

    def _hover_body(self, cur: QPoint | None = None) -> bool:
        cur = cur if cur is not None else cursor_pos()
        dx = (cur.x() - self.px) / self.s
        dy = (cur.y() - self.py) / self.s
        return -64 <= dx <= 64 and -195 <= dy <= -20

    def _poll_ctrl_drag(self, cur: QPoint | None = None) -> None:
        if not IS_WIN:
            return
        user32 = ctypes.windll.user32
        left_down = bool(user32.GetAsyncKeyState(0x01) & 0x8000)
        ctrl_down = bool(user32.GetAsyncKeyState(0x11) & 0x8000)
        cur = cur if cur is not None else cursor_pos()
        if self._ctrl_drag_offset is not None:
            if left_down and ctrl_down:
                dx, dy = self._ctrl_drag_offset
                self.px, self.py = cur.x() + dx, cur.y() + dy
                self.vx = self.vy = 0.0
                self.airborne = False
                self.platform = self.plat_rect = None
                self.moving = False
            else:
                self._ctrl_drag_offset = None
                self.dragging = False
                self.airborne = True
                self.vx = self.vy = 0.0
                self.start('fall', 1e9)
        elif left_down and not self._ctrl_drag_left_down and ctrl_down and self._hover_body(cur):
            self._ctrl_drag_offset = (self.px - cur.x(), self.py - cur.y())
            self.dragging = True
            self.airborne = False
            self.platform = self.plat_rect = None
            self.vx = self.vy = 0.0
            self.start('dangle', 1e9)
        self._ctrl_drag_left_down = left_down

    # ── кадры ────────────────────────────────────────────────────────────
    def _frame(self) -> None:
        measuring = self._frame_timings.remaining > 0
        started_at = time.perf_counter() if measuring else 0.0
        now = time.monotonic()
        dt_ = min(0.1, now - self._last)
        self._last = now
        if not self.isVisible():
            if self.bubble_win.isVisible():
                self.bubble_win.hide()
            if self.frame.interval() != 250:
                self.frame.setInterval(250)
            return
        # Одна выборка положения курсора на кадр; все реакции используют одно
        # положение, включая Ctrl+ЛКМ, жесты и слежение взглядом.
        cur = cursor_pos()
        self.bubble_hover = self.bubble_win.cursor_over_content(cur)
        self._poll_ctrl_drag(cur)
        self._hover_paused = self._hover_body(cur)
        if (self._hover_paused and not self.airborne and not self.dragging
                and self.activity in ('walk', 'chase', 'lean_go')):
            self.vx = self.vy = 0.0
            self.start('idle', 2.0)
        if self.dragging:
            self._swing(dt_)
        elif self.airborne:
            self._fall(dt_)
        else:
            self._act(dt_, now, cur)
            if not self._hover_paused:
                self._check_chase(now, cur)
                self._check_cursor_social(now, cur)
        self._face(now, cur)
        self._fade(dt_, cur)
        self._place()
        self.update()
        self._sync_bubble(now)
        # На спокойных кадрах рисуем реже; движения, речь и переходы остаются плавными.
        want = nicholas_frame_interval(
            self.activity, resource_saver=self.st.get("resource_saver", True),
            moving=self.moving, airborne=self.airborne, dragging=self.dragging,
            bubble=bool(self.bubble),
            transition=(self._turn is not None or self._lap_anim is not None
                        or self._seat_k not in (0.0, 1.0)),
            hovering=self._hover_paused,
        )
        if self.frame.interval() != want:
            self.frame.setInterval(want)
        if measuring:
            self._frame_timings.record("tick", started_at)

    def _sync_bubble(self, now: float) -> None:
        if not self.bubble:
            self.bubble_win.sync("", 0, 0, 0, 0, self.s)
            return
        text, t0, dur = self.bubble
        age = now - t0
        if self.bubble_hover:                          # пока читает, время показа не истекает
            dur = max(dur, age + 1.0)
            self.bubble = (text, t0, dur)
            self._hovered = True
        elif getattr(self, "_hovered", False):         # после ухода — не менее 3 секунд
            self._hovered = False
            dur = max(dur, age + 3.0)
            self.bubble = (text, t0, dur)
        if age > dur + 0.35:
            self.bubble = None
            self.notice = None
            self.bubble_win.sync("", 0, 0, 0, 0, self.s)
            return
        alpha = min(1.0, age / 0.18, max(0.0, (dur + 0.35 - age) / 0.35))
        pose = self._last_pose or Pose()
        s = self.s
        lift = (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0) + pose.head_drop * 0.5 + pose.bob \
            + pose.seat_drop
        top = self.py + (-136 + lift) * s
        if pose.hat:
            top -= 16 * s
        if pose.umbrella:
            top -= 50 * s
        if set(pose.fx) & {"zzz", "bang", "heart", "notes", "think", "stars", "speed"}:
            top -= 16 * s
        live = self._notice_live()
        footer = self.notice.get("footer", "") if live else ""
        accent = "#fbbf24" if live and self.notice["kind"] == "reminder" else "#4ade80"   # записка — жёлтая
        turn = pose.turn if pose.turn is not None else pose.facing
        menu = self.active_menu if self.menu_open else None
        if menu is None and getattr(self.parent_app, "tray_menu", None) is not None:
            menu = self.parent_app.tray_menu
        avoid_rect = QRectF(menu.geometry()) if menu is not None and menu.isVisible() else None
        self.bubble_win.sync(text, alpha, self.px + turn * 4 * s, top, self.py + (-108 + lift) * s, s,
                             footer, accent, quiet=bool(self.look_cfg.get("night")) and not live,
                             avoid_rect=avoid_rect)

    def _swing(self, dt_: float) -> None:
        vx = 0.0
        if len(self.drag_hist) >= 2:
            (t0, x0, _), (t1, x1, _) = self.drag_hist[0], self.drag_hist[-1]
            if t1 - t0 > 0.005 and time.monotonic() - t1 < 0.15:
                vx = (x1 - x0) / (t1 - t0)
        target = max(-38.0, min(38.0, vx * 0.04))
        self.swing_v += (-(self.swing - target) * 55 - self.swing_v * 4.5) * dt_
        self.swing += self.swing_v * dt_

    def _act(self, dt_: float, now: float, cur: QPoint | None = None) -> None:
        a = self.activity
        if a == "oops":                              # завис в воздухе, опоры уже нет
            if now - self.act_t0 >= self.act_dur:
                self.airborne = True
                self.start("fall", 1e9)
                self.say("scream", force=True)
            return
        if not self._stand(dt_, now):
            return
        if a in MOVING:
            self._move(dt_, now, cur)
            return
        if a in ("work_sit", "work_stand"):
            self._stat("lines", dt_ * 0.7)
        if a == "lean" and not self._check_wall(now):
            return
        if a == "stumble" and now - self.act_t0 < 0.45:      # качнулся вперёд, от окна
            self.px += self.facing * 70 * self.s * dt_
        if a == "sleep":
            if self.sleep_reason == "tired" and self.energy > 85:
                self.wake(greet=False)
            return
        if self._lap_busy():                         # кладёт/поднимает ноутбук — занятие ждёт
            self.act_t0 += dt_
            return
        if a == "wake_ack" and getattr(self, "_wake_ack_released_at", None) is None:
            return
        if now - self.act_t0 >= self.act_dur:
            if self.act.get("then") == "greet":          # пришёл с улицы — теперь поздороваться
                if a == "brush":
                    self.snow_amount = 0.0
                self.greet()
                return
            if a == "crouch":
                self._leap_to_window()
            elif a == "wake":
                self.start("happy")
            elif a == "nap_desk":
                self.start("wake", 1.6)
            elif a == "crash":
                self.start("dizzy")
            elif a == "dizzy":
                self.start("recover")
                self.say("recover", force=True)
            elif a == "sneeze":
                self.start("idle", 1.5)
                self.say("bless")
            elif a in ("rub", "knuckles") and self.act.get("warm"):   # грел руки у «камина»
                self.start("idle", 2.0)
            elif a in ("rub", "knuckles"):               # потёр руки / размял пальцы — и за работу
                self.start("work_sit" if random.random() < 0.6 else "work_stand")
                self.say("work")
            elif a == "report":                          # досчитал на пальцах — показывает график
                self.start("present", 4.5)
            elif a == "high_five_offer":                 # так и не дали пять
                self.start("shrug", 1.4)
                self.say("five_missed")
            elif a in ("high_five", "handshake"):
                self.start("happy", 1.2)
            else:
                self.choose_next()

    def release_wake_ack(self) -> None:
        started = getattr(self, "_wake_ack_t0", None)
        if started is None or getattr(self, "_wake_ack_released_at", None) is not None:
            return
        now = time.monotonic()
        self._wake_ack_released_at = now
        if self.activity == "wake_ack":
            self.act_dur = min(self.act_dur, now - self.act_t0 + 0.45)
        self.update()

    def _move(self, dt_: float, now: float, cur: QPoint | None = None) -> None:
        a = self.activity
        if (self._seat_k > 0.0 or self._needs_pickup()) and not self.airborne:
            self.moving = False                    # сидел — встанет; ноутбук не в руке — заберёт; потом пойдёт
            return
        if "go_at" not in self.act:                # сначала глянуть, куда идти, — потом шагнуть
            self.act["go_at"] = now + (0.0 if a in ("chase", "leave", "enter", "climb", "jump_down") or
                                       self.moving else 0.35)
        if now < self.act["go_at"]:
            self.moving = False
            return
        lo, hi = self._bounds(edges=(a == "jump_down"))
        if a == "chase":
            cur = cur if cur is not None else cursor_pos()
            head_y = self.py - 105 * self.s
            if abs(cur.x() - self.px) < 18 * self.s and abs(cur.y() - head_y) < 60 * self.s:
                self.start("caught")
                self.say("caught", force=True)
                self._stat("caught")
                self._add("mood", 3)
                return
            if (abs(cur.x() - self.px) > 450 * self.s or not self.py - 320 * self.s < cur.y() < self.py + 40
                    or now - self.act_t0 > self.act_dur):
                self.start("idle")
                return
            target = max(lo, min(hi, float(cur.x())))
            speed, rate = 125 * self.s, 14.0
        elif a == "leave":
            target = self.walk_target
            speed = max(170 * self.s, abs(target - self.px) / max(0.5, 3.0 - (now - self.act_t0)))
            rate = 15.0
        else:
            target = self.walk_target
            speed = (34 if self.energy < 35 else 52) * self.s
            rate = 7.5 if self.energy < 35 else 9.5
            if a == "enter":
                speed, rate = 85 * self.s, 11.0
        if abs(target - self.px) <= 1.5:
            self.moving = False
            if a == "walk":
                self.start("idle")
            elif a == "enter":                       # пришёл: повернулся к тебе, помахал, поздоровался
                self.facing = -1
                self.greeted = True
                arrival = self._arrival_act()        # с улицы: стряхнуть зонт, снег, согреть руки
                if arrival:
                    act, dur, key = arrival
                    self.start(act, dur, then="greet")
                    self.say(key, force=True, temp=fmt_temp(self.look_cfg.get("feels")))
                else:
                    self.start("idle", 0.1)
                    self.greet()
            elif a == "leave":
                self.parent_app.quit()
            elif a == "climb":
                self.start("crouch", hwnd=self.act.get("hwnd"))
            elif a == "jump_down":
                self._jump_off()
            elif a == "lean_go":
                d = self.act
                self.start("lean", hwnd=d["hwnd"], edge=d["edge"], facing=d["facing"])
            return
        self.moving = True
        self.facing = 1 if target > self.px else -1
        step = speed * dt_
        self.px += max(-step, min(step, target - self.px))
        self.walk_phase += dt_ * rate

    def _check_chase(self, now: float, cur: QPoint | None = None) -> None:
        """Курсор долго крутится рядом — Николас пытается его поймать."""
        if self.activity not in ("idle", "whistle", "walk", "sit_edge") or now < self._chase_cd:
            self.cursor_near_since = None
            return
        cur = cur if cur is not None else cursor_pos()
        near = abs(cur.x() - self.px) < 300 * self.s and self.py - 200 * self.s < cur.y() < self.py + 10
        moved = (cur - self._last_cursor).manhattanLength() > 2
        self._last_cursor = cur
        if not near:
            self.cursor_near_since = None
        elif moved:
            if self.cursor_near_since is None:
                self.cursor_near_since = now
            elif now - self.cursor_near_since > 1.0:
                self._chase_cd = now + 12
                self.cursor_near_since = None
                self.start("chase")
                self.say("chase")

    # ── игра с курсором: «дай пять», рукопожатие, «вон он!» ────────────────
    def _fig_hand(self, pose: Pose, i: int) -> tuple[float, float]:
        """Кисть i (0 — левая, 1 — правая) в координатах фигуры — там, где она реально нарисована."""
        tx, ty = pose.hands[i]
        side = -1 if i == 0 else 1
        bend = pose.elbows[i] if pose.elbows else natural_bend(side, (tx, ty))
        _e, hand = _ik(side * 20.5, ARM_SH_Y, tx, ty, ARM_L1, ARM_L2, bend)
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        return _torso_to_fig(pose, hand[0], hand[1], body)

    def _hand_on_screen(self, i: int = 1) -> tuple[float, float]:
        pose = self._last_pose
        if pose is not None and not pose.side:
            fx, fy = self._fig_hand(pose, i)
            return self.px + fx * self.s, self.py + fy * self.s
        return self.px + (30 if i else -30) * self.s, self.py - 101 * self.s

    def _palm_on_screen(self) -> tuple[float, float]:
        """Ладонь правой руки в координатах экрана; пригодно и до первого paintEvent."""
        return self._hand_on_screen(1)

    def _cursor_fig(self, cur: QPoint | None = None) -> tuple[float, float]:
        cur = cur if cur is not None else cursor_pos()
        return (cur.x() - self.px) / self.s, (cur.y() - self.py) / self.s

    def _cursor_speed(self) -> tuple[float, tuple | None]:
        """Скорость курсора (пикс/с) и последний отрезок его пути — для «шлепка» по ладони."""
        h = self._cur_hist
        if len(h) < 2:
            return 0.0, None
        (t0, x0, y0), (t1, x1, y1) = h[-2], h[-1]
        if t1 - t0 <= 1e-4:
            return 0.0, None
        return math.hypot(x1 - x0, y1 - y0) / (t1 - t0), (x0, y0, x1, y1)

    def _check_cursor_social(self, now: float, cur: QPoint | None = None) -> None:
        cur = cur if cur is not None else cursor_pos()
        self._cur_hist.append((now, float(cur.x()), float(cur.y())))
        if now > self._startle_cd and self.activity in STARTLE_ACTS and not self.dragging and not self.airborne:
            speed, seg = self._cursor_speed()           # курсор пронёсся у самого лица — вздрогнул
            if seg and speed > 1700 * self.s and _seg_dist(self.px, self.py - 100 * self.s, *seg) < 50 * self.s:
                self._startle_until, self._startle_cd = now + 0.55, now + 25.0
                self._startle_dir = 1 if cur.x() > self.px else -1
                if random.random() < 0.35:
                    self.say("startle")
        if not self.st.get("social_gestures", True) and self.activity != "high_five_offer":
            self._hover_palm_at = None
            return
        if self.dragging or self.airborne or self.activity in MOVING or self.activity in ("sleep", "nap_desk"):
            self._hover_palm_at = None
            return
        s, a = self.s, self.activity
        if a in ("high_five_offer", "wave"):            # ладонь поднята: можно щёлкнуть или «шлёпнуть» курсором
            speed, seg = self._cursor_speed()
            if seg and speed > 650 * s and now - self.act_t0 > 0.3:
                hx, hy = self._hand_on_screen(1)
                if _seg_dist(hx, hy, *seg) < 15 * s:
                    self.give_five()
            return
        if a == "handshake_offer":                      # курсор ушёл — опускает руку
            hx, hy = self._hand_on_screen(1)
            if math.hypot(cur.x() - hx, cur.y() - hy) > 95 * s and now - self.act_t0 > 0.8:
                self.start("idle", 1.2)
            return
        if a != "idle" or now < self._cursor_social_cd:
            self._hover_palm_at = None
            return
        hx, hy = self._hand_on_screen(1)
        if math.hypot(cur.x() - hx, cur.y() - hy) < 22 * s:     # курсор задержался у кисти — протягивает руку
            if self._hover_palm_at is None:
                self._hover_palm_at = now
            elif now - self._hover_palm_at > 1.1:
                self._hover_palm_at = None
                self._cursor_social_cd = now + 45
                self.start("handshake_offer", 6.0)
                self.say("handshake_offer")
            return
        self._hover_palm_at = None
        speed, _seg = self._cursor_speed()
        cx, cy = self._cursor_fig(cur)
        far = math.hypot(cx, cy + 100) > 170
        if far and speed > 900 * s and self.probe.idle < 5 and random.random() < 0.012:
            self._cursor_social_cd = now + 240                   # курсор носится по экрану — «вон он!»
            self.start("point_cursor" if cx >= 0 else "point_cursor_l", 2.0)
            self.say("point_cursor")

    def offer_five(self, spontaneous: bool = False) -> None:
        if self.dragging or self.airborne:
            return
        if self.activity in ("sleep", "nap_desk"):
            self.start("wake", 1.0)
        self.start("high_five_offer", 6.0)
        if spontaneous:
            self.say("five_offer", force=True)
        else:
            self.say("status", force=True, report="Дай пять! Щёлкни по ладони — или шлёпни по ней курсором.")

    def give_five(self) -> None:
        if self.dragging or self.airborne or self.activity in MOVING:
            return
        self.start("high_five", 1.3)
        self.say("high_five", force=True)
        self._add("mood", 4)
        self._stat("fives")
        self._cursor_social_cd = time.monotonic() + 20
        if self.st.get("sound_effects", True):
            calm = getattr(getattr(self, "parent_app", None), "calm", None)
            if not (calm and calm.kind and calm.backend == "winsound"):    # не обрывать фоновый звук
                play_clap()

    def shake_hands(self) -> None:
        pose = self._last_pose
        at = pose.hands[1] if pose is not None else (31.0, -70.0)
        self.start("handshake", 1.6, at=(float(at[0]), float(at[1])))
        self.say("handshake", force=True)
        self._add("mood", 3)
        self._cursor_social_cd = time.monotonic() + 60

    def _face(self, now: float, cur: QPoint | None = None) -> None:
        if now > self.next_blink:
            self.blink_until = now + 0.13
            self.next_blink = now + random.uniform(2.0, 5.5)
        cur = cur if cur is not None else cursor_pos()
        if (cur - self._last_look_cur).manhattanLength() > 3:
            self._last_look_cur, self._cur_moved_t = cur, now
        hx, hy = self.px, self.py - 108 * self.s
        dx, dy = cur.x() - hx, cur.y() - hy
        d = math.hypot(dx, dy)
        free = self.activity in GAZE_FREE_ACTS and not self._hover_paused
        # курсор давно стоит — оглядывается по сторонам, иногда смотрит прямо на тебя
        if free and now - self._cur_moved_t > 4.0 and now > self._gaze_next:
            self._gaze_next = now + random.uniform(2.5, 6.5)
            self._gaze = (random.choice(((-0.9, 0.15), (0.9, 0.1), (0.5, -0.8), (-0.4, 0.7), (0.0, 0.0),
                                         (0.0, 0.0))), now + random.uniform(1.0, 1.9))
        if self._gaze is not None and (now > self._gaze[1] or now - self._cur_moved_t < 0.4 or not free):
            self._gaze = None
        if self._hover_paused:
            self._gaze = None
            tgt = (0.0, -0.1)
        elif self._gaze is not None:
            tgt = self._gaze[0]
        elif d < 1100 and self.activity not in ("sleep", "work_sit", "work_stand", "nap_desk", "newspaper"):
            k = min(1.0, d / (140 * self.s)) / max(d, 1)
            tgt = (dx * k, dy * k)
            want = 1 if dx > 0 else -1
            if (self.activity in ("idle", "think", "glasses", "happy", "whistle", "sit_edge", "phone")
                    and want != self.facing and abs(dx) > 70 * self.s and now - self._face_t > 1.5):
                self.facing, self._face_t = want, now
        else:
            tgt = (math.sin(now * 0.4) * 0.4, 0.2)
        self.look = (self.look[0] + (tgt[0] - self.look[0]) * 0.25, self.look[1] + (tgt[1] - self.look[1]) * 0.25)

    def glance_at(self, x: float, y: float, secs: float = 1.3) -> None:
        """Мельком глянуть в точку экрана (новое активное окно и т. п.)."""
        if self.activity not in GAZE_FREE_ACTS or time.monotonic() - self._cur_moved_t < 0.6:
            return
        hx, hy = self.px, self.py - 108 * self.s
        dx, dy = x - hx, y - hy
        d = math.hypot(dx, dy) or 1.0
        k = min(1.0, d / (140 * self.s)) / d
        self._gaze = ((dx * k, dy * k), time.monotonic() + secs)
        want = 1 if dx > 0 else -1
        if self.activity in ("idle", "whistle") and want != self.facing and abs(dx) > 120 * self.s:
            self.facing, self._face_t = want, time.monotonic()

    # ── раз в секунду: компьютер, потребности, события ───────────────────
    def _second(self) -> None:
        pr = self.probe
        pr.poll()
        now = time.monotonic()
        hour = dt.datetime.now().hour
        working = self.activity in ("work_sit", "work_stand")
        if self.activity in ("sleep", "nap_desk"):
            self._add("energy", 1 / 10)
        else:
            self._add("energy", -(1 / 150) * (1.5 if hour < 6 or hour >= 23 else 1.0) - (1 / 200 if working else 0))
        self._add("mood", (60 - self.mood) / 900)
        self._secs += 1
        if self._secs % 60 == 0:
            self._stat("minutes")
        # гардероб
        old = self.look_cfg
        self._refresh_look()
        new = self.look_cfg
        if old["outfit"] == "suit" and new["outfit"] == "shirt" and now < self.tie_loose_until:
            self.say("jacket_off")
        if not old.get("night") and new.get("night") and self.isVisible():
            self.say("night_start", force=True)        # 23:00 — переоделся в домашнее
        elif old.get("night") and not new.get("night") and self.isVisible():
            self.say("morning_dress")
        if self.snow_amount > 0 and self.activity != "brush":
            self.snow_amount = max(0.0, self.snow_amount - 1 / 90)    # снег на плечах тает

        calm = getattr(getattr(self, "parent_app", None), "calm", None)
        if calm is not None:
            calm.duck(bool(pr.busy) and bool(self.st.get("calm", {}).get("duck", True)))
        # полноэкранные приложения
        if self.st["hide_fullscreen"] and not self.st["hidden"]:
            if pr.busy and self.isVisible() and not self.dragging:
                self.hidden_by_fullscreen = True
                self.hide()
            elif not pr.busy and self.hidden_by_fullscreen:
                self.hidden_by_fullscreen = False
                self.show()
                self._keep_on_top()
        if not self.isVisible() or self.dragging or self.airborne:
            return
        self._pump_notices(now)
        fg = self.world.foreground()                       # переключился на другое окно — мельком глянуть
        h = fg[0] if fg else None
        if h != self._fg_hwnd:
            if self._fg_hwnd is not None and fg is not None:
                self.glance_at(fg[1].center().x(), fg[1].top() + min(120.0, fg[1].height() / 2))
            self._fg_hwnd = h

        # перегрев
        avg = pr.cpu_avg(15)
        if avg > 85 and len(pr.cpu_hist) >= 15:
            self.tie_loose_until = now + 600
            if not self.hot_announced and self.activity not in ("sleep", "nap_desk", "enter", "leave"):
                self.hot_announced = True
                self._stat("overheats")
                self._add("mood", -3)
                self.start("hot")
                self.say("hot", cpu=f"{pr.cpu:.0f}")
        elif avg < 45 and self.hot_announced:
            self.hot_announced = False
            self.tie_loose_until = now + 20
            if self.activity not in ("sleep", "nap_desk"):
                self.say("cooled")
        # память
        if pr.mem >= 92 and self.activity not in ("sleep", "hot", "nap_desk") and self.activity not in MOVING:
            if self.say("ram", mem=f"{pr.mem:.0f}"):
                self.start("shrug")
        # питание
        if pr.has_batt and pr.batt is not None:
            if self.prev_on_ac is not None and pr.on_ac != self.prev_on_ac and pr.on_ac is not None:
                if pr.on_ac:
                    if self.activity not in ("sleep", "nap_desk") and self.activity not in MOVING:
                        self.start("jump")
                    self.say("charger")
                else:
                    self.say("unplugged")
            if pr.on_ac is False and pr.batt <= 10:
                if self.say("battery_critical", bat=pr.batt) and self.activity not in MOVING:
                    self.start("worried")
            elif pr.on_ac is False and pr.batt <= 20:
                if self.say("battery_low", bat=pr.batt) and self.activity not in MOVING:
                    self.start("worried")
        self.prev_on_ac = pr.on_ac

        # уснул за ноутбуком
        if working and self.energy < 22 and random.random() < 0.03:
            self.start("nap_desk")
        # тебя нет пару минут — стучит по стеклу
        if pr.idle < 5:
            self.knocked = False
        elif (150 < pr.idle < SLEEP_IDLE - 20 and not self.knocked and self.activity not in MOVING
              and self.activity not in ("sleep", "nap_desk", "lean") and not self.look_cfg.get("night")):
            self.knocked = True
            self.start("knock")
        # что у тебя открыто
        if self._secs % 3 == 0 and self.st.get("app_comments", True):
            self._app_watch(now)
        # ты отошёл / вернулся
        if pr.idle > SLEEP_IDLE and self.activity not in ("sleep", "enter", "leave"):
            self.away_since = now - pr.idle
            self.go_sleep("idle")
        elif self.activity == "sleep" and self.sleep_reason == "idle" and pr.idle < 2:
            away = now - (self.away_since or now)
            self.wake(greet=away > 8 * 60)
            self.away_since = None
        elif self.activity == "sleep" and self.sleep_reason == "menu" and pr.idle < 1 and self.energy > 95:
            self.wake(greet=False)
        # долго без перерыва
        self.active_secs = self.active_secs + 1 if pr.idle < 120 else 0
        if self.active_secs > 55 * 60 and self.activity not in ("sleep", "nap_desk") and self.activity not in MOVING:
            if self.say("stretch", mins=self.active_secs // 60):
                self.start("stretch", 4.0)
                self.active_secs = 0
        self._time_events(pr)
        self._night_nudge(pr)
        if self.st.get("night_mode", True) and (hour >= 23 or hour < 6):
            if working and self._secs % 1800 == 0 and self.activity not in MOVING:
                self.start("yawn", 3.0)
            self.next_chatter = max(self.next_chatter, now + 900)
        rng = CHATTER_INTERVAL.get(int(self.st["chattiness"]))
        if rng and now > self.next_chatter and self._calm_on():      # под звуки болтает вдвое реже
            if random.random() < 0.5:
                self.next_chatter = now + random.uniform(*rng)
        if rng and now > self.next_chatter and self.activity in ("idle", "walk", "work_sit", "work_stand",
                                                                   "whistle", "sit_edge"):
            self.next_chatter = now + random.uniform(*rng)
            kinds = ["chatter"] * 5 + ["tip"] * 2 + (["joke"] if int(self.st["chattiness"]) == 2 else [])
            self.say(random.choice(kinds))

    def _app_watch(self, now: float) -> None:
        """Комментирует программу, в которой ты сидишь (не чаще раза в 4 минуты, про одну — раз в 30)."""
        exe, title = self.world.foreground_app()
        cat = app_category(exe, title)
        if cat != self._app[0]:
            self._app = (cat, now)
            return
        if (cat and now - self._app[1] > 15 and now - self._app_t > 240
                and now - self._app_cd.get(cat, -1e9) > 1800
                and self.activity not in ("sleep", "nap_desk") and self.activity not in MOVING):
            self._app_cd[cat] = now
            self._app_t = now
            if cat == "app_terminal" and random.random() < 0.5:   # терминал → показывает «матрицу»
                self.start("matrix")
                self.say("matrix")
            elif random.random() < 0.65:
                self.say(cat)

    def _flag_once(self, key: str) -> bool:
        today = dt.date.today().isoformat()
        flags = self.st["flags"]
        if flags.get(key) == today:
            return False
        flags[key] = today
        return True

    def _time_events(self, pr: SysProbe) -> None:
        now = dt.datetime.now()
        if self.activity in ("sleep", "nap_desk") or pr.idle > 60 or self.activity in MOVING:
            return
        if now.hour == 13 and now.minute < 30 and self._flag_once("lunch"):
            self.say("lunch")
        elif now.weekday() == 4 and now.hour >= 17 and self._flag_once("friday"):
            self.say("friday")
            self.start("jump")

    def greet(self) -> None:
        h = dt.datetime.now().hour
        key = ("hello_night" if h < 5 else "hello_morning" if h < 12 else
               "hello_day" if h < 18 else "hello_evening")
        if self.activity not in MOVING:
            self.start("happy")
        self.say(key, force=True)
        QTimer.singleShot(5000, self._occasion)

    def _occasion(self) -> None:
        """Повод: день рождения, Новый год, Хэллоуин, пятничный свитер."""
        now = dt.datetime.now()
        md = (now.month, now.day)
        bd = self.st.get("birthday") or ""
        if bd and bd == now.strftime("%m-%d") and self._flag_once("birthday"):
            self.start("jump")
            self.say("birthday", force=True)
        elif md in ((12, 31), (1, 1)) and self._flag_once("newyear"):
            self.start("jump")
            self.say("newyear", force=True)
        elif md == (10, 31) and self._flag_once("halloween"):
            self.say("halloween")
        elif md == (2, 23) and self._flag_once("feb23"):
            self.say("feb23", force=True)
        elif md == (3, 8) and self._flag_once("mar8"):
            self.say("mar8", force=True)
        elif md == (4, 1) and self._flag_once("apr1"):
            self.say("apr1", force=True)
        elif now.timetuple().tm_yday == 256 and self._flag_once("progday"):
            self.start("dance", 6)
            self.say("progday", force=True)
        elif now.day == 13 and now.weekday() == 4 and self._flag_once("fri13"):
            self.say("fri13", force=True)
        elif self._milestone():
            pass
        elif self.look_cfg["outfit"] == "sweater" and self.st.get("wardrobe", "auto") == "auto" \
                and self._flag_once("friday_outfit"):
            self.say("friday_outfit")
        elif self._flag_once("weekday"):
            key = {0: "monday", 2: "wednesday", 5: "weekend", 6: "weekend"}.get(now.weekday())
            if key:
                self.say(key)

    def _milestone(self) -> bool:
        try:
            days = (dt.date.today() - dt.date.fromisoformat(self.st["first_seen"])).days
        except ValueError:
            return False
        for d, text in ((7, "неделю"), (30, "месяц"), (100, "100 дней"), (365, "целый год")):
            if days == d and self._flag_once(f"milestone_{d}"):
                self.start("jump")
                self.say("milestone", force=True, span=text)
                return True
        return False

    # ── поза для текущего кадра ──────────────────────────────────────────
    def _lap_busy(self) -> bool:
        """Сначала положить (или поднять) ноутбук, потом заниматься делом: пока руки заняты им,
        занятие стоит на паузе и он просто стоит."""
        a = self.activity
        if a in MOVING or a in LAP_WAIT_EXEMPT or a in SIT_ACTS or self.airborne or self.dragging:
            return False
        an = self._lap_anim
        if an is not None and ("ground" in (an["src"], an["dst"]) or "tuck" in (an["src"], an["dst"])):
            return True
        if a in LAPTOP_DOWN_ACTS:
            return self._lap_shown not in ("ground", None)
        if a in LAPTOP_TUCK_ACTS:
            return self._lap_shown not in ("tuck", None)
        return False

    def build_pose(self, now: float) -> Pose:
        act_real = self.activity
        a, t = act_real, now - self.act_t0
        if self._lap_busy():
            a = "idle"
        lk = self.look_cfg
        pose = Pose(facing=self.facing, t=now - self._pose_t0, look=self.look,
                    outfit=lk["outfit"], hat=lk["hat"], scarf=lk["scarf"], tie=lk["tie"])
        tired = self.energy < 30
        pose.bob = math.sin(now * 2.2) * 0.6
        pose.mouth = "smile" if self.mood >= 55 else "neutral" if self.mood >= 30 else "frown"
        pose.eyes = "half" if tired else "open"
        pose.brows = "relaxed" if tired else "neutral"
        pose.tie_loose = now < self.tie_loose_until
        pose.shake = 0.7 if now < self.jitter_until else 0.0
        fx = []
        L, R = (-23.5, -49.0), (23.5, -49.0)
        if a in MOVING and (self._seat_k > 0.0 or self._needs_pickup() or now < self.act.get("go_at", 1e18)
                            ) and not self.airborne:
            pose.hands = (L, R)                         # встаёт / забирает ноутбук — поза спереди
            if self._seat_k <= 0.0 and not self._needs_pickup():   # уже собрался: смотрит, куда пойдёт
                d = 1 if self.walk_target > self.px else -1
                pose.look, pose.head_tilt, pose.body_tilt = (0.95 * d, 0.15), 2.5 * d, 1.5 * d
        elif a in MOVING:
            ph = self.walk_phase
            pose.side = True
            pose.walk = ph
            pose.run = a == "chase"
            pose.bob = -abs(math.sin(ph)) * (2.6 if pose.run else 2.0)
            pose.laptop = "open_walk"
            pose.look = (0.0, 0.85)                     # смотрит в экран
            pose.glow = 0.55
            if a == "leave":
                pose.run = True
            if pose.run:
                pose.mouth, pose.eyes = "grin", "open"
            if a in ("enter", "leave") and (lk.get("rain") or lk.get("snow")):
                # с улицы / на улицу: в дождь — под зонтом, ноутбук закрыт и в руке; в снег — снежинки
                pose.laptop, pose.look, pose.glow = "under", (0.3, -0.2), 0.0
                if lk.get("rain"):
                    pose.umbrella = True
                    fx.append("rain")
                else:
                    fx.append("snowfall")
                    if a == "enter":
                        self.snow_amount = 1.0
        elif a == "parachute":
            pose.umbrella, pose.air = True, True
            pose.hands = ((-23.5, -52.0), (18.0, -114.0))
            pose.eyes, pose.mouth = "happy", "smile"
            pose.bob = math.sin(now * 2.4) * 1.2
            if self.greeted is False and t > 0.4:
                fx.append("notes")
        elif a == "oops":                               # повис в воздухе: вниз… на тебя… ой
            pose.air = True
            pose.hands = ((-24.0, -58.0), (24.0, -58.0))
            if t < 0.32:
                pose.look, pose.brows, pose.mouth = (0.0, 1.0), "raised", "neutral"
            else:
                pose.look, pose.eyes, pose.brows, pose.mouth = (0.0, 0.0), "wide", "worried", "o"
                pose.sweat = 0.8
        elif a == "fall":                               # кувыркается: машет руками и ногами, кричит
            w = 13.0
            pose.air = True
            pose.hands = ((-27 + 9 * math.cos(t * w), -104 + 14 * math.sin(t * w)),
                          (27 + 9 * math.cos(t * w + math.pi), -104 + 14 * math.sin(t * w + math.pi)))
            pose.walk = t * 17
            pose.dangle = math.sin(t * 8) * 11
            pose.eyes, pose.mouth, pose.brows = "wide", "yawn", "raised"
            if self.vy > 380 * self.s:
                fx.append("speed")
        elif a == "crash":
            pose.squash = 1.7 * max(0.0, 1 - t / 0.45)
            pose.puff = min(1.0, t / 0.8)
            pose.eyes, pose.mouth = "closed", "frown"
            pose.hands = ((-31.0, -58.0), (31.0, -58.0))
            pose.glasses_tilt, pose.glasses_slip = 18.0, 0.6
        elif a == "dizzy":
            pose.sit = True
            pose.eyes, pose.mouth, pose.brows = "dizzy", "o", "worried"
            pose.head_tilt = math.sin(t * 3.2) * 9
            pose.glasses_tilt, pose.glasses_slip = 18.0, 0.6
            pose.hands = ((-20.0, -44.0), (20.0, -44.0))
            fx.append("stars")
        elif a == "recover":                            # отряхивается и поправляет очки
            if t < 1.25:
                k = math.sin(t * 14)
                pose.hands = ((-14 + 3 * k, -60 + 6 * k), (14 - 3 * k, -54 - 6 * k))
                pose.look, pose.brows, pose.mouth = (0.0, 1.0), "neutral", "neutral"
                pose.glasses_tilt, pose.glasses_slip = 18.0, 0.6
            else:
                k = min(1.0, (t - 1.25) / 0.6)
                pose.hands = (L, (8.0, -106.0)) if k < 1 else (L, R)
                pose.glasses_tilt, pose.glasses_slip = 18.0 * (1 - k), 0.6 * (1 - k)
                pose.mouth = "smile" if k >= 1 else "neutral"
        elif a == "knock":                              # тук-тук изнутри по экрану
            pose.hands = (L, (25.0 + math.sin(now * 22) * 1.5, -104.0))
            pose.look, pose.brows, pose.mouth = (0.0, 0.0), "raised", "neutral"
            fx.append("knock")
        elif a == "dance":
            moves = self.act.get("moves")
            if not moves:
                first = "step"
                rest_m = random.sample(DANCE_MOVES[1:], len(DANCE_MOVES) - 1)
                moves = self.act["moves"] = [(first, False)] + [(m, random.random() < 0.5) for m in rest_m]
            amp = 0.75 if tired else 1.0
            d = dance_frame(t, self.act_dur, moves, amp)
            pose.hands, pose.feet = d["hands"], d["feet"]
            pose.bob, pose.hip_x, pose.body_tilt = d["bob"], d["hip"], d["tilt"]
            pose.head_tilt, pose.look = d["head"], d["look"]
            pose.eyes, pose.mouth = d["eyes"], d["mouth"]
            pose.hand_shape = d.get("shape", ("rest", "rest"))
            pose.sparks = d.get("sparks", (0.0, 0.0))
            if 0.5 < t < self.act_dur - 1.2:
                fx.append("notes")
        elif a == "sneeze":
            if t < 0.75:                                # а… а…
                pose.head_tilt, pose.eyes, pose.mouth, pose.brows = -7.0, "half", "o", "raised"
            elif t < 1.0:                               # …пчхи!
                pose.head_tilt, pose.eyes, pose.mouth = 14.0, "closed", "grin"
                pose.bob = 3.0
                pose.glasses_slip = 0.8
            else:
                pose.eyes, pose.mouth = "open", "smile"
        elif a == "lean":
            pose.side, pose.lean = True, True
            pose.brows = "relaxed"
            pose.look = (0.0, max(-1.0, min(1.0, self.look[1])))
            if self.act.get("phone"):
                pose.prop = "phone"
                talking = (now % 3.2) < 2.0
                pose.mouth = ("o" if int(now * 6) % 2 else "neutral") if talking else "smile"
            elif (now % 11) < 2.5:
                pose.mouth = "o"
                fx.append("notes")
            elif (now % 7) < 0.9:
                pose.eyes = "half"
        elif a == "stumble":
            pose.eyes, pose.mouth, pose.brows = "wide", "o", "raised"
            k = max(0.0, 1 - t / 0.5)
            pose.hands = ((-31.0, -84.0 - 10 * k), (31.0, -88.0 + 6 * k))
            pose.bob = -2 * k
            if t < 0.6:
                fx.append("bang")
        elif a == "chase":                              # курсор рядом, стоит и прицеливается
            pose.eyes, pose.mouth, pose.brows = "wide", "grin", "raised"
            pose.hands = ((-20.0, -70.0), (20.0, -70.0))
        elif a == "crouch":
            pose.side = True
            pose.laptop = "under"
            pose.walk = 0.0
            pose.bob = 7.0 * min(1.0, t / 0.15)
            pose.hands = (L, R)
        elif a == "leap":
            pose.side, pose.leap, pose.air = True, True, True
            pose.laptop = "under"
            pose.eyes, pose.mouth = ("wide", "o") if self.vy > 0 else ("open", "grin")
        elif a in ("work_sit", "work_stand"):
            pose.sit = a == "work_sit"
            pose.laptop = "open"
            pose.glow = 1.0
            pose.brows = "focus"
            pose.mouth = "neutral" if self.mood < 75 else "smile"
            pose.look = (0.0, 0.9)
            # экран смотрит на него: клавиатура — за крышкой, кисти на ней «внутри» ноутбука, нам не видны;
            # видно, как предплечья уходят за крышку и двигаются в такт набору
            ly = -50.0 if pose.sit else -57.0             # нижний край крышки (laptop_open_y)
            hy = ly - 6.5
            slot = int(now * 7.0)
            r = ((slot * 2654435761) % 1000) / 1000.0     # неровный ритм набора
            cyc = now % 11.0
            hold = None
            if not pose.sit:                            # стоя: левая придерживает ноутбук за угол снизу
                hold = (-12.5, ly + 4.6)                # ладонью снизу, большой палец — на кромке
                pose.grip = (True, False)
            tl = max(0.0, math.sin(now * 17.0 + r * 3.0)) * 1.6 if r > 0.3 else 0.0
            tr = max(0.0, math.sin(now * 19.0 + 1.3)) * 1.6 if r < 0.8 else 0.0
            left = hold or (-9.5 + r * 3.0 - 1.5 + (2.0 if r > 0.92 else 0.0), hy - tl)
            if cyc < 1.4:                               # оторвался от экрана, задумался
                pose.look = (0.5 * self.facing, -0.6)
                pose.brows = "raised"
                pose.hands = (hold or (-9.0, hy + 1.0), (9.0, hy + 1.0))
            elif cyc < 2.8:                             # правая — на тачпад, водит курсором
                pose.hands = (hold or (-9.0, hy), (2.5 + math.sin(now * 3.1) * 2.0,
                                                   hy + 2.5 + math.cos(now * 2.3) * 0.5))
            elif 9.5 <= cyc < 10.4 and int(now / 11.0) % 3 == 1:   # эффектный Enter: кисть над крышкой — и вниз
                u = (cyc - 9.5) / 0.9
                up = _smooth(u / 0.5) if u < 0.5 else 1.0 - _smooth((u - 0.5) / 0.14)
                pose.hands = (left, (10.0 + 3.0 * up, hy + (ly - 34.0 - hy) * up))
                pose.hand_shape = ("rest", "point" if up > 0.6 else "rest")
                if u > 0.62:
                    pose.mouth, pose.eyes = "grin", "happy"
            else:
                pose.hands = (left, (9.5 - r * 2.0 + 1.0, hy - tr))
        elif a == "nap_desk":
            pose.sit, pose.laptop = True, "open"
            pose.head_drop, pose.head_tilt = 11.0, 14 + math.sin(now * 0.9) * 3
            pose.eyes, pose.mouth, pose.glasses_slip = "closed", "o", 0.8
            pose.hands = ((-10.0, -56.0), (10.0, -56.0))             # руки на клавиатуре, за крышкой
            fx.append("zzz")
        elif a == "coffee":
            k = (min(1.0, t / 1.0) if t < 1.0 else 1.0 if t < 2.4 else max(0.0, 1 - (t - 2.4) / 0.9))
            pose.cup = k
            pose.hands = (L, (15 + (5 - 15) * k, -66 + (-95 + 66) * k))
            pose.cup_tilt = (_smooth(min(1.0, (t - 1.0) / 0.3)) * _smooth(min(1.0, (2.4 - t) / 0.3))
                             if 1.0 <= t < 2.4 else 0.0)
            pose.head_tilt = -5.0 * pose.cup_tilt
            if 1.0 <= t < 2.4:
                pose.eyes = "closed"
            elif t >= 3.3:
                pose.eyes, pose.mouth = "happy", "smile"
        elif a == "newspaper":
            peek = max(0.0, math.sin((t % 5.0) / 5.0 * math.pi * 2 - 1.2))
            pose.prop, pose.peek = "newspaper", min(1.0, peek * 1.6)
            pose.hands = ((-27.0, -78 + 15 * pose.peek), (27.0, -78 + 15 * pose.peek))
            pose.brows = "raised" if pose.peek > 0.5 else "focus"
        elif a == "phone":
            pose.prop = "phone"
            pose.hands = (L, (16.0, -104.0))
            talking = (now % 3.0) < 1.8
            pose.mouth = ("o" if int(now * 6) % 2 else "neutral") if talking else "smile"
            pose.look = (-0.8 * self.facing, -0.3)
            pose.brows = "raised" if talking else "neutral"
        elif a == "sit_edge":
            pose.sit_edge = True
            pose.hands = ((-20.0, -45.0), (20.0, -45.0))
            if (now % 12) < 2.5:
                pose.mouth, pose.eyes = "o", "happy"
                fx.append("notes")
        elif a == "glasses":
            k = math.sin(min(1.0, t / self.act_dur) * math.pi)
            pose.hands = (L, (23.5 + (8 - 23.5) * k, -49 + (-106 + 49) * k))
            tc = self.act_dur * 0.45                       # палец коснулся оправы
            pose.glasses_slip = 0.6 if t < tc else 0.6 * max(0.0, 1 - (t - tc) / 0.12)
            pose.look = (0.0, 0.3) if t < tc else pose.look
            pose.mouth = "neutral"
        elif a == "watch":
            pose.hands = ((-5.0, -72.0), R)
            pose.look = (-0.8, 1.0)
            pose.brows, pose.mouth = "raised", "neutral"
        elif a == "think":
            pose.hands = (L, (6.0, -91.0))
            pose.look = (0.6 * self.facing, -1.0)
            pose.brows, pose.mouth = "raised", "neutral"
            fx.append("think")
        elif a == "remind":
            k = _smooth(min(1.0, t / 0.5))
            pose.hands = (L, (23.5 + 0.5 * k, -49.0 - 31.0 * k))
            pose.prop = "note" if k > 0.35 else ""
            pose.look = (0.15 * self.facing, -0.1)
            pose.brows, pose.mouth = "raised", ("o" if (t % 3.0) < 0.5 else "smile")
            pose.bob = -1.2 * math.sin(t * 2.0)
        elif a in ("present", "matrix"):
            pose.laptop = "show"
            pose.hands = ((-25.0, -92.0), (25.0, -92.0))
            pose.mouth = "grin"
            pose.chart = tuple(list(self.probe.cpu_hist)[-40:])
        elif a == "stretch":
            k = math.sin(min(1.0, t / self.act_dur) * math.pi)
            pose.hands = ((-23.5 + 11 * k, -49 - 93 * k), (23.5 - 11 * k, -49 - 93 * k))
            if k > 0.5:
                pose.eyes, pose.mouth = "closed", "yawn"
            pose.bob -= 2 * k
        elif a == "yawn":
            k = math.sin(min(1.0, t / self.act_dur) * math.pi)
            pose.hands = (L, (6.0 + 4 * (1 - k), -92.0 + 30 * (1 - k)))
            pose.eyes, pose.mouth = ("closed", "yawn") if k > 0.3 else ("half", "neutral")
        elif a == "whistle":
            pose.hands = ((-15.0, -45.0), (15.0, -45.0))
            pose.mouth, pose.eyes = "o", "happy"
            pose.bob += math.sin(now * 6) * 0.8
            fx.append("notes")
        elif a == "wake_ack":
            release_at = getattr(self, "_wake_ack_released_at", None)
            nicholas_listening_pose(
                pose, t, self.act_dur, None if release_at is None else now - release_at
            )
        elif a == "wave":
            w = math.sin(now * 14) * 4
            pose.hands = (L, (33.0 + w * 0.5, -112.0 + abs(w) * 0.4))
            pose.eyes, pose.mouth = "happy", "grin"
        elif a == "happy":
            pose.eyes, pose.mouth = "happy", "grin"
            pose.blush = max(0.0, 1 - t / 2)
            k = _smooth(min(1.0, t / 0.35)) * _smooth(min(1.0, (self.act_dur - t) / 0.35))
            pose.hands = (L, (23.5 - 10.5 * k, -49.0 - 17.0 * k - 1.5 * math.sin(t * 9) * k))   # «класс!»
        elif a == "tie":                                # поправляет галстук
            k = _smooth(min(1.0, t / 0.45)) * _smooth(min(1.0, (self.act_dur - t) / 0.45))
            tug = math.sin(t * 9.0) if (t % 1.3) < 0.75 else 0.0
            pose.hands = (L, (23.5 + (6.0 + tug * 1.3 - 23.5) * k, -49.0 + (-82.0 + tug * 1.6 + 49.0) * k))
            pose.head_tilt, pose.look = -4.0 * k, (0.1, 0.9 * k)
            pose.mouth, pose.brows = "neutral", "raised"
            pose.tie_tug = (0.9 * tug * k, 0.4 * abs(tug) * k, 4.0 * tug * k)
        elif a == "scratch":                            # чешет затылок — «хм…»
            k = _smooth(min(1.0, t / 0.4)) * _smooth(min(1.0, (self.act_dur - t) / 0.4))
            pose.hands = (L, (23.5 + (14.0 + math.sin(t * 13) * 1.6 - 23.5) * k,
                              -49.0 + (-118.0 + math.cos(t * 13) * 1.6 + 49.0) * k))
            pose.look, pose.brows = (0.4 * self.facing, -0.7), "raised"
            pose.mouth, pose.head_tilt = ("o" if (t % 1.6) < 0.5 else "neutral"), 5.0 * k
        elif a == "beard":                              # гладит бороду — думает
            ph = (t % 1.2) / 1.2
            down = _smooth(min(1.0, ph / 0.6)) if ph < 0.6 else 1.0 - _smooth((ph - 0.6) / 0.4)
            k = _smooth(min(1.0, t / 0.4)) * _smooth(min(1.0, (self.act_dur - t) / 0.4))
            hx, hy = 3.0 + 2.0 * down, -97.0 + 10.0 * down
            pose.hands = (L, (23.5 + (hx - 23.5) * k, -49.0 + (hy + 49.0) * k))
            pose.eyes, pose.brows, pose.mouth = "half", "raised", "neutral"
            pose.look = (0.55 * self.facing, -0.7)
            pose.head_tilt = 4.0 * k
            if t > 0.8:
                fx.append("think")
        elif a == "drum":                               # барабанит пальцами по ноутбуку в руке
            k = _smooth(min(1.0, t / 0.35)) * _smooth(min(1.0, (self.act_dur - t) / 0.35))
            tap = abs(math.sin(t * 21.0)) * 1.8 if (t % 1.6) < 1.1 else 0.0
            pose.hands = (L, (23.5 + (-12.0 - 23.5) * k, -49.0 + (-50.0 - tap + 49.0) * k))
            pose.look = (-0.3, 0.2)
            pose.mouth, pose.brows = "neutral", "neutral"
        elif a == "cross":                              # скрестил руки на груди — ждёт
            pose.hands = ((13.0, -64.0 + 0.6 * math.sin(now * 1.5)), (-13.0, -62.0 + 0.6 * math.sin(now * 1.5 + 1)))
            pose.mouth = "neutral" if self.mood >= 45 else "frown"
            pose.eyes = "half" if (t % 5.0) > 3.6 else pose.eyes
            pose.look = (0.6 * math.sin(t * 0.7), -0.2)
            pose.head_tilt = -3.0
        elif a == "knuckles":                           # хрустит пальцами перед работой
            push = _smooth(min(1.0, max(0.0, (t - 0.45) / 0.25)))
            pose.hands = ((-3.5 - 2.0 * push, -67.0 + 5.0 * push), (3.5 + 2.0 * push, -67.0 + 5.0 * push))
            crack = max(math.exp(-max(0.0, t - 0.7) * 9.0) if t >= 0.7 else 0.0,
                        math.exp(-max(0.0, t - 1.05) * 9.0) if t >= 1.05 else 0.0)
            pose.sparks = (crack, crack)
            pose.eyes, pose.mouth, pose.brows = ("closed" if 0.6 < t < 1.25 else "happy"), "grin", "raised"
            pose.bob = 0.8 * crack
        elif a == "cuff":                               # поправляет запонку
            k = _smooth(min(1.0, t / 0.35)) * _smooth(min(1.0, (self.act_dur - t) / 0.35))
            tw = math.sin(t * 12.0) * 1.0
            pose.hands = ((-23.5 + (-11.0 + 23.5) * k, -49.0 + (-60.0 + 49.0) * k),
                          (23.5 + (-7.0 + tw - 23.5) * k, -49.0 + (-61.5 + 49.0) * k))
            pose.look, pose.brows, pose.mouth = (-0.4, 0.9 * k), "focus", "neutral"
            pose.head_tilt = -3.0 * k
        elif a == "report":                             # считает пункты на пальцах
            n = int(self.act.get("n", 3))
            cnt = max(1, min(n, 1 + int(max(0.0, t - 0.35) / 0.95)))
            pop = math.exp(-((max(0.0, t - 0.35)) % 0.95) * 7.0)
            k = _smooth(min(1.0, t / 0.35))
            pose.hands = (L, (23.5 + (30.0 - 23.5) * k, -49.0 + (-95.0 - 2.0 * pop + 49.0) * k))
            pose.hand_shape = ("rest", f"count{cnt}" if k > 0.6 else "rest")
            pose.look = (0.35, -0.25) if pop > 0.5 else (0.0, 0.0)
            pose.brows, pose.mouth = "raised", ("o" if pop > 0.6 else "smile")
        elif a == "breathe":                            # медленно дышит: вдох — плечи вверх, выдох — вниз
            k = 0.5 - 0.5 * math.cos(2 * math.pi * t / 4.4)
            pose.hands = ((-24.0 - 3.0 * k, -52.0 - 7.0 * k), (24.0 + 3.0 * k, -52.0 - 7.0 * k))
            pose.bob = -2.4 * k
            pose.head_tilt = -3.0 * k
            pose.eyes, pose.mouth, pose.brows = "closed", "smile", "relaxed"
        elif a == "umbrella":                           # стоит под зонтом, слушает дождь
            k = _smooth(min(1.0, t / 0.6))
            pose.hands = (L, (23.5 + (15.0 - 23.5) * k, -49.0 + (-102.0 + 49.0) * k))
            pose.umbrella = k > 0.4
            pose.look, pose.eyes, pose.mouth = (0.0, -1.0), "happy", "smile"
            if lk.get("rain") and k > 0.4:
                fx.append("rain")
        elif a == "rub":                                # потирает руки в предвкушении работы
            rr = math.sin(t * 15.0) * 2.8
            pose.hands = ((-3.5 + rr, -63.0 - abs(rr) * 0.3), (3.5 - rr, -64.0 + abs(rr) * 0.3))
            pose.eyes, pose.mouth, pose.brows = "happy", "grin", "raised"
        elif a == "high_five_offer":                    # ладонь поднята и ждёт; чуть «подманивает»
            k = _smooth(min(1.0, t / 0.35))
            beckon = math.sin(now * 3.2) * 1.4
            pose.hands = (L, (23.5 + (30.0 - 23.5) * k, -49.0 + (-104.0 + beckon + 49.0) * k))
            pose.eyes = "happy" if (t % 2.6) > 0.4 else "open"
            pose.mouth, pose.brows = "grin", "raised"
            pose.body_tilt = 2.5 * k
        elif a == "high_five":                          # хлопок: ладонь вперёд-вверх, отдача, звёздочки
            hit = math.exp(-max(0.0, t - 0.06) * 9.0) if t >= 0.06 else 0.0
            pose.hands = (L, (28.0 + 3.0 * hit, -108.0 + 7.0 * hit))
            pose.sparks = (0.0, hit)
            pose.eyes, pose.mouth, pose.brows = "happy", "grin", "raised"
            pose.bob = 1.6 * hit
            pose.blush = 0.5
        elif a == "handshake_offer":                    # протягивает руку туда, где курсор
            cx, cy = self._cursor_fig()
            body = pose.bob
            sx_, sy_ = 20.5, ARM_SH_Y + body
            dx, dy = cx - sx_, cy - sy_
            d = math.hypot(dx, dy) or 1.0
            r = max(18.0, min(31.0, d - 3.0))
            tx, ty = sx_ + dx / d * r, sy_ + dy / d * r - body
            k = _smooth(min(1.0, t / 0.45))
            ox = 31.0 + max(-3.0, min(3.0, (tx - 31.0) * 0.25))     # рука вперёд-в сторону, к курсору
            oy = -68.0 + max(-6.0, min(6.0, (ty + 68.0) * 0.3))
            pose.hands = (L, (23.5 + (ox - 23.5) * k, -49.0 + (oy + 49.0) * k))
            pose.eyes, pose.mouth, pose.brows = "open", "smile", "raised"
            pose.body_tilt = 3.0 * k
        elif a == "handshake":                          # жмёт руку: три качка вверх-вниз, затухая
            bx, by = self.act.get("at") or (31.0, -70.0)
            shake = math.sin(t * 2 * math.pi * 2.6) * 4.5 * math.exp(-t * 1.1) if t < 1.3 else 0.0
            pose.hands = (L, (bx, by + shake))
            pose.eyes, pose.mouth = "happy", "grin"
            pose.bob = 0.25 * shake
            pose.body_tilt = 3.0
        elif a in ("point_cursor", "point_cursor_l"):   # показывает пальцем на курсор — и ведёт за ним
            i = 1 if a == "point_cursor" else 0
            side = 1 if i else -1
            cx, cy = self._cursor_fig()
            sx_, sy_ = side * 20.5, ARM_SH_Y + pose.bob
            dx, dy = cx - sx_, cy - sy_
            d = math.hypot(dx, dy) or 1.0
            k = _smooth(min(1.0, t / 0.3)) * _smooth(min(1.0, (self.act_dur - t) / 0.3))
            tgt = (sx_ + dx / d * 34.6, max(-128.0, min(-45.0, sy_ + dy / d * 34.6 - pose.bob)))
            rest = R if i else L
            aim = (rest[0] + (tgt[0] - rest[0]) * k, rest[1] + (tgt[1] - rest[1]) * k)
            pose.hands = (L, aim) if i else (aim, R)
            pose.eyes, pose.mouth, pose.brows = "wide", "grin", "raised"
            pose.body_tilt = side * 2.0 * k
        elif a == "umbrella_shake":                     # пришёл из-под дождя: складывает зонт и стряхивает
            shake = t < 1.7
            k = _smooth(min(1.0, t / 0.3))
            jig = math.sin(t * 19.0) if shake else 0.0
            pose.hands = (L, (23.5 + (25.0 + 2.5 * jig - 23.5) * k, -49.0 + (-62.0 + 2.0 * jig + 49.0) * k))
            pose.prop = "umbrella_closed"
            pose.look, pose.brows = (0.6, 0.8), "raised"
            pose.mouth = "o" if shake and int(t * 6) % 2 else "smile"
            if shake and t > 0.25:
                fx.append("drops")
        elif a == "brush":                              # отряхивает снег с плеч и груди
            k = _smooth(min(1.0, t / 0.3)) * _smooth(min(1.0, (self.act_dur - t) / 0.3))
            sweep = 0.5 + 0.5 * math.sin(t * 15.0)
            pose.hands = (L, (23.5 + (-13.0 + 9.0 * sweep - 23.5) * k, -49.0 + (-82.0 + 11.0 * sweep + 49.0) * k))
            pose.look, pose.head_tilt = (-0.9, 0.7), -6.0 * k
            pose.mouth, pose.brows = "o", "raised"
            self.snow_amount = max(0.0, 1.0 - t / 1.7)
            pose.snow = self.snow_amount
            if 0.2 < t < 1.8:
                fx.append("flakes")
        elif a == "warm_hands":                         # дует на сложенные ладони и потирает их
            rr = math.sin(t * 13.0) * 2.0 if (t % 1.4) > 0.7 else 0.0
            k = _smooth(min(1.0, t / 0.35)) * _smooth(min(1.0, (self.act_dur - t) / 0.35))
            pose.hands = ((-23.5 + (-3.5 + rr + 23.5) * k, -49.0 + (-89.0 + 49.0) * k),
                          (23.5 + (3.5 - rr - 23.5) * k, -49.0 + (-89.5 + 49.0) * k))
            blowing = (t % 1.4) < 0.7
            pose.mouth = "o" if blowing else "neutral"
            pose.eyes = "closed" if blowing else "half"
            pose.blush, pose.shake = 0.6, 0.25
            pose.brows = "worried"
            if blowing and k > 0.6:
                fx.append("breath")
        elif a == "fan":                                # жарко: обмахивается ладонью, вытирает лоб
            pose.hands = (L, (22.0 + math.sin(now * 15.0) * 4.0, -101.0)) if (t % 3.0) < 2.2 else \
                (L, (9.0 + math.sin(t * 6.0) * 4.0, -118.0))
            pose.sweat, pose.tie_loose = 0.7, True
            pose.mouth, pose.brows = "o", "worried"
        elif a == "caught":
            pose.eyes, pose.mouth, pose.blush = "happy", "grin", 0.6
            pose.hands = ((-10.0, -132.0), (10.0, -132.0))
            pose.bob = -abs(math.sin(t * 7)) * 5
        elif a == "hot":
            pose.tie_loose, pose.sweat = True, 1.0
            pose.brows, pose.mouth = "worried", "o"
            pose.hands = (L, (22.0 + math.sin(now * 16) * 4, -100.0))
        elif a == "worried":
            pose.brows, pose.mouth, pose.sweat = "worried", "frown", 0.6
            pose.hands = ((-30.0, -72.0), (30.0, -72.0))
            pose.look = (0.0, -1.0)
        elif a == "shrug":
            k = math.sin(min(1.0, t / self.act_dur) * math.pi)
            pose.hands = ((-23.5 - 8 * k, -49 - 24 * k), (23.5 + 8 * k, -49 - 24 * k))
            pose.brows, pose.mouth = "raised", "neutral"
        elif a == "angry":
            pose.brows, pose.mouth = "angry", "frown"
            pose.hands = ((-19.0, -47.0), (19.0, -47.0))
        elif a == "jump":
            pose.bob = -abs(math.sin(t * 7.5)) * 11
            pose.hands = ((-24.0, -128.0), (24.0, -128.0))
            pose.eyes, pose.mouth = "happy", "grin"
            fx.append("notes")
        elif a == "sleep":
            pose.sit = True
            pose.eyes, pose.mouth, pose.brows = "closed", "o", "relaxed"
            pose.head_tilt = 10 + math.sin(now * 0.8) * 4
            pose.glasses_slip = 0.7
            pose.hands = ((-19.0, -44.0), (19.0, -44.0))      # кисти лежат на коленях
            pose.bob = math.sin(now * 1.1) * 0.8
            fx.append("zzz")
        elif a == "wake":
            pose.eyes, pose.brows, pose.mouth = "wide", "raised", "o"
            if t < 0.9:
                fx.append("bang")
        elif a == "dangle":
            pose.dangle = self.swing
            pose.eyes, pose.mouth, pose.brows = "wide", "o", "raised"
            sw = math.sin(now * 7) * 3
            pose.hands = ((-30.0, -56 + sw), (30.0, -56 - sw))
        elif a == "land":
            pose.squash = max(0.0, 1 - t / 0.35)
            pose.puff = min(1.0, t / 0.7)
            pose.eyes = "closed" if t < 0.6 else "open"
            pose.mouth = "frown"
            pose.hands = ((-28.0, -62.0), (28.0, -62.0))
        pose.snow = self.snow_amount if a != "brush" else pose.snow
        if now < self._startle_until and a in STARTLE_ACTS:   # вздрогнул: отпрянул, руки к груди
            k = math.sin(math.pi * max(0.0, min(1.0, 1.0 - (self._startle_until - now) / 0.55)))
            pose.body_tilt -= self._startle_dir * 6.0 * k
            pose.bob -= 1.5 * k
            (lx, ly), (rx, ry) = pose.hands
            pose.hands = ((lx + (-15.0 - lx) * 0.7 * k, ly + (-66.0 - ly) * 0.7 * k),
                          (rx + (15.0 - rx) * 0.7 * k, ry + (-66.0 - ry) * 0.7 * k))
            if k > 0.2:
                pose.eyes, pose.brows, pose.mouth = "wide", "raised", "o"
        elif self._drag_text_t and now - self._drag_text_t < 8.0 and a in GAZE_FREE_ACTS | {"happy"} \
                and not pose.side:
            pose.hands = ((-20.0, -60.0), (16.0, -73.0))   # над ним тащат текст — подставляет ладонь
            pose.hand_shape = ("rest", "open")
            pose.eyes, pose.mouth, pose.brows = "wide", "o", "raised"
        elif a == "idle":                                # стоит — переносит вес, чуть покачивается
            pose.body_tilt += 0.9 * math.sin(now * 0.63)
            pose.hip_x += 0.7 * math.sin(now * 0.63 + 0.6)
        if now < self._poof_until:                        # переоделся — облачко, а не мгновенная подмена
            fx.append("poof")
        # на окне сидит на краю, свесив ноги, а не по-турецки
        if self.platform is not None and pose.sit:
            pose.sit, pose.sit_edge = False, True
        pose.laptop = laptop_spot(act_real, pose)
        dt_tr = max(0.0, min(0.1, now - self._tr_t)) if self._tr_t else 0.0
        self._tr_t = now
        self._seat(pose, dt_tr)
        self._laptop_move(pose, now)
        self._prop_unfold(pose, dt_tr)
        self._finish_hands(pose, a, now)
        if pose.shake and not pose.side:                 # кофе / мороз: дрожат только кисти, а не он весь
            k = pose.shake
            (lx, ly), (rx, ry) = pose.hands
            pose.hands = ((lx + k * 0.7 * math.sin(now * 53.0), ly + k * 0.6 * math.sin(now * 61.0 + 1.0)),
                          (rx + k * 0.7 * math.sin(now * 57.0 + 2.0), ry + k * 0.6 * math.sin(now * 49.0 + 3.0)))
            if a != "warm_hands" and pose.eyes == "open":
                pose.eyes = "wide"
        self._lap_attach(pose)
        if (self._hover_paused and not self.dragging and not self.airborne
                and a in ('idle', 'whistle', 'walk', 'chase', 'lean_go')):
            pose.side = False
            pose.walk = None
            pose.run = False
            pose.look = (0.0, -0.1)
        pose = self._turn_view(pose, now)
        self._apply_inertia(pose, now)
        if self.look_cfg.get("rain") and self.activity == "umbrella" and not pose.side:
            pose.umbrella = True
        if now < self.heart_until:
            fx.append("heart")
            pose.blush = max(pose.blush, 0.8)
        pose.fx = tuple(fx)
        if now < self.blink_until and pose.eyes in ("open", "half", "wide"):
            pose.eyes = "closed"
        return pose

    def _apply_inertia(self, pose: Pose, now: float) -> None:
        """Инерция «ведомых» вещей: галстук и конец шарфа — маятники, ноутбук в руке качается,
        полы пиджака разлетаются при приземлении и в падении. Всё считается от реального движения
        груди и кисти (в единицах фигуры), с затуханием, не зависящим от частоты кадров."""
        sec = self._sec
        h = max(0.0, min(0.1, now - sec["t"])) if sec["t"] else 0.0
        sec["t"] = now
        if not self.st.get("inertia", True):
            for key in ("tie", "tie_v", "lift", "lift_v", "flare", "flare_v", "lap", "lap_v", "scarf", "scarf_v"):
                sec[key] = 0.0
            sec["x"] = None
            return
        s = max(0.1, self.s)
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        x = self.px / s + pose.hip_x
        hand = None
        if pose.laptop in ("hand_l", "hand_r") and not pose.side:
            i = 0 if pose.laptop == "hand_l" else 1
            hand = _torso_to_fig(pose, pose.hands[i][0], pose.hands[i][1], body)[0] + self.px / s
        if sec["x"] is None or h <= 0.0:
            sec.update(x=x, v=0.0, a=0.0, hx=hand, hv=0.0, ha=0.0)
        else:
            v = (x - sec["x"]) / h
            sec["x"] = x
            k = 1.0 - math.exp(-h * 22.0)                  # сглаживаем рывки кадров
            v_f = sec["v"] + (max(-900.0, min(900.0, v)) - sec["v"]) * k
            sec["a"] = max(-3000.0, min(3000.0, (v_f - sec["v"]) / h))
            sec["v"] = v_f
            if hand is not None and sec["hx"] is not None:
                hv = sec["hv"] + (max(-900.0, min(900.0, (hand - sec["hx"]) / h)) - sec["hv"]) * k
                sec["ha"] = max(-3000.0, min(3000.0, (hv - sec["hv"]) / h))
                sec["hv"] = hv
            else:
                sec["hv"] = sec["ha"] = 0.0
            sec["hx"] = hand
        loc = (pose.facing if pose.facing else 1) if pose.side else 1   # в профиль — «вперёд» по ходу
        v_loc, a_loc = sec["v"] * loc, sec["a"] * loc
        falling = self.airborne and self.vy > 120 * s and self.activity != "parachute"
        lift_t = max(0.0, min(1.0, (self.vy / s - 120.0) / 650.0)) if falling else 0.0
        if self.activity == "fall":
            lift_t = max(lift_t, 0.85)
        landing = self.activity in ("land", "crash") and now - self.act_t0 < 0.05
        if landing and not sec.get("landed"):
            sec["flare_v"] += 7.0                          # удар о землю — полы взлетают
            sec["tie_v"] += 260.0 * (1 if random.random() < 0.5 else -1)
        sec["landed"] = landing

        def spring(key: str, target: float, omega: float, zeta: float, force: float = 0.0) -> float:
            val, vel = sec[key], sec[key + "_v"]
            steps = max(1, int(h / 0.008) + 1)
            dt_ = h / steps
            for _ in range(steps):
                acc = omega * omega * (target - val) - 2.0 * zeta * omega * vel + force
                vel += acc * dt_
                val += vel * dt_
            sec[key], sec[key + "_v"] = val, vel
            return val

        dangle = pose.dangle or 0.0                        # несут за шиворот: галстук висит отвесно
        tie_eq = max(-25.0, min(25.0, v_loc * 0.07)) - dangle * 0.8
        tie = spring("tie", tie_eq, 8.5, 0.16, 0.9 * a_loc)
        lift = spring("lift", lift_t, 10.0, 0.5)
        flare_t = 0.75 * lift + min(0.35, abs(v_loc) * 0.0012)
        flare = spring("flare", flare_t, 9.0, 0.35)
        scarf = spring("scarf", max(-35.0, min(35.0, v_loc * 0.11)) - dangle * 0.9, 6.5, 0.2, 1.2 * a_loc)
        lap = spring("lap", 0.0, 7.0, 0.2, 1.1 * sec["ha"] + 0.5 * sec["a"]) if hand is not None else \
            spring("lap", 0.0, 9.0, 0.6)
        pose.tie_swing = max(-40.0, min(40.0, tie))
        pose.tie_lift = max(0.0, min(1.0, lift))
        pose.flare = max(0.0, min(1.2, flare))
        pose.coat_lift = max(pose.coat_lift, pose.flare)
        pose.scarf_swing = max(-45.0, min(45.0, scarf))
        pose.laptop_sway = 0.0 if pose.laptop in ("open", "open_walk") else max(-30.0, min(30.0, lap))

    def _finish_hands(self, pose: Pose, a: str, now: float) -> None:
        """Формы кистей, жесты в разговоре, микродвижение и пружинный переход к цели."""
        if a not in ("dance", "report") and pose.hand_shape == ("rest", "rest"):
            sh = HAND_SHAPES.get(a, (None, None))
            pose.hand_shape = (sh[0] or "rest", sh[1] or "rest")
        tgt = [list(pose.hands[0]), list(pose.hands[1])]
        talking = (self.bubble is not None and now - self.talk[1] < min(self.talk[2], 9.0) and a in TALK_ACTS
                   and not self._notice_live())          # жестикулирует, пока говорит, а не всё время показа
        if talking and pose.laptop != "hand_r":       # свободной рукой помогает себе говорить — по смыслу
            kind, t0, dur = self.talk
            if kind == "attention":                  # «внимание!» — поднятый указательный
                tgt[1] = [31.0, -83.0 + 1.4 * math.sin(now * 9.0)]
                pose.hand_shape = (pose.hand_shape[0], "point")
                pose.brows = "raised"
            elif kind == "question":                   # ладонь вверх: «ну как?»
                tgt[1] = [27.0, -61.0 - 4.0 * abs(math.sin(now * 2.2))]
                pose.hand_shape = (pose.hand_shape[0], "open")
                pose.brows, pose.head_tilt = "raised", pose.head_tilt + 6.0
            elif kind == "gun" and now > t0 + min(dur, 9.0) - 1.5:     # шутка — «пистолетик» под конец
                kick = math.exp(-max(0.0, now - (t0 + min(dur, 9.0) - 1.5)) * 6.0)
                tgt[1] = [30.0 + 2.0 * kick, -73.0 - 3.0 * kick]
                pose.hand_shape = (pose.hand_shape[0], "gun")
                pose.eyes, pose.mouth = "happy", "grin"
            elif kind == "hello":                      # приветствие — раскрытая ладонь
                tgt[1] = [30.0 + 2.0 * math.sin(now * 8.0), -79.0]
                pose.hand_shape = (pose.hand_shape[0], "open")
            else:                                      # обычный разговор — ладонь «рисует» фразу
                w1, w2 = math.sin(now * 2.7), abs(math.sin(now * 3.4))
                tgt[1] = [19.0 + 5.0 * w1, -60.0 - 10.0 * w2]
                pose.hand_shape = (pose.hand_shape[0], "open")
        wake_started = getattr(self, "_wake_ack_t0", None)
        wake_released = getattr(self, "_wake_ack_released_at", None)
        wake_listener = getattr(getattr(self, "parent_app", None), "wake", None)
        if wake_released is None and wake_started is not None:
            progress_at = getattr(wake_listener, "last_wake_progress_at", wake_started)
            if (getattr(wake_listener, "paused", False)
                    or nicholas_wake_gesture_stale(wake_started, progress_at, now)):
                self.release_wake_ack()
                wake_released = getattr(self, "_wake_ack_released_at", None)
        strength = nicholas_wake_overlay_strength(wake_started, wake_released, now)
        wake_active = strength > 0.0
        if wake_active:
            tgt[1] = [23.5 + 12.5 * strength, -49.0 - 73.0 * strength]
            pose.hand_shape = (pose.hand_shape[0], "palm" if strength > 0.25 else "open")
            pose.eyes = "open"
            pose.brows = "raised"
            pose.look = (0.0, -0.15)
        # взгляд ведёт: в начале нового занятия руки на мгновение задерживаются
        if a != self._act_seen:
            self._act_seen, self._act_switch = a, now
            self._hold_tgt = [list(x) for x in self._last_tgt] if self._last_tgt else None
        self._last_tgt = [list(tgt[0]), list(tgt[1])]
        if (self._hold_tgt is not None and a not in URGENT_ACTS and not wake_active
                and now - self._act_switch < 0.14 and not pose.side):
            tgt = [list(self._hold_tgt[0]), list(self._hold_tgt[1])]
        if pose.laptop == "hand_l":
            pose.hand_shape = ("rest", pose.hand_shape[1])
        elif pose.laptop == "hand_r" and not wake_active:
            pose.hand_shape = (pose.hand_shape[0], "rest")
        if a != "dance" and not pose.side:            # дыхание и лёгкое «ничегонеделание» кистей
            amp = 1.0 if a in HAND_RELAXED else 0.35
            for i in (0, 1):
                tgt[i][0] += amp * (0.7 * math.sin(now * 1.1 + i * 2.0) + 0.3 * math.sin(now * 2.9 + i))
                tgt[i][1] += amp * (0.6 * math.sin(now * 1.7 + i * 1.3) + 0.25 * math.sin(now * 3.7 + i * 0.7))
        if pose.side:                                  # в профиль руки рисуются сами; к фронту — от груди
            self._hcur = [[-10.0, -62.0], [10.0, -62.0]] if pose.laptop == "open_walk" else tgt
            self._hvel = [[0.0, 0.0], [0.0, 0.0]]
            self._ht = now
            self._body_springs(pose, a, 0.0, snap=True)
            return
        if self._hcur is None:
            self._hcur, self._hvel, self._ht = [list(tgt[0]), list(tgt[1])], [[0.0, 0.0], [0.0, 0.0]], now
        dt_ = max(0.0, min(0.1, now - self._ht))
        self._ht = now
        omega = HAND_STIFF["wake_ack"] if wake_active else HAND_STIFF.get(a, 16.0)
        zeta = 0.68                                    # чуть меньше критического — живой перехлёст
        steps = max(1, int(dt_ / 0.008) + 1)
        h = dt_ / steps
        cur, vel = self._hcur, self._hvel
        for _ in range(steps):
            for i in (0, 1):
                for j in (0, 1):
                    acc = omega * omega * (tgt[i][j] - cur[i][j]) - 2.0 * zeta * omega * vel[i][j]
                    vel[i][j] += acc * h
                    cur[i][j] += vel[i][j] * h
        pose.hands = ((cur[0][0], cur[0][1]), (cur[1][0], cur[1][1]))
        # локоть выбирается «вниз и наружу»; смена стороны — плавно, через почти прямую руку, без щелчка
        self._bend = [natural_bend(-1, pose.hands[0], self._bend[0]), natural_bend(1, pose.hands[1], self._bend[1])]
        kb = min(1.0, dt_ * 12.0)
        for i in (0, 1):
            if self._bendv[i] is None:
                self._bendv[i] = float(self._bend[i])
            self._bendv[i] += (self._bend[i] - self._bendv[i]) * kb
        pose.elbows = (self._bendv[0], self._bendv[1])
        self._body_springs(pose, a, dt_)

    # ── переходы без рывков ───────────────────────────────────────────────
    def _seat(self, pose: Pose, dt_: float) -> None:
        """Сесть/встать не мгновенно: через присед (таз опускается, колени сгибаются)."""
        want = "sit" if pose.sit else "edge" if pose.sit_edge else "stand"
        an = self._lap_anim
        if an is not None and an.get("seated") and want == "stand" and self._seat_kind in ("sit", "edge"):
            want = self._seat_kind                     # поднимает ноутбук сидя — потом встанет
        if pose.side or pose.air or pose.dangle is not None or self._seat_kind is None:
            self._seat_kind, self._seat_k = want, (0.0 if want == "stand" else 1.0)
            return
        step = dt_ / SEAT_TIME
        if want == "stand" or (self._seat_kind not in ("stand", want)):
            self._seat_k = max(0.0, self._seat_k - step)          # встаёт (или пересаживается)
            if self._seat_k <= 0.0:
                self._seat_kind = "stand" if want == "stand" else want
        else:
            self._seat_kind = want
            self._seat_k = min(1.0, self._seat_k + step)
        kind, k = self._seat_kind, self._seat_k
        if kind == "stand" or k <= 0.0:
            pose.sit = pose.sit_edge = False
            return
        if k >= 1.0:
            pose.sit, pose.sit_edge = kind == "sit", kind == "edge"
            return
        full, depth = (SIT_DROP, 0.85) if kind == "sit" else (41.0, 0.55)
        pose.sit = pose.sit_edge = False
        if k < 0.7:                                    # приседает (или поднимается из приседа)
            u = k / 0.7
            e = u * u * (3 - 2 * u)
            pose.seat_drop = full * depth * e
            pose.feet = ((-11.0 - 4.0 * e, -5.0), (11.0 + 4.0 * e, -5.0))
        else:                                          # ноги перетекают в сидячую позу
            m = (k - 0.7) / 0.3
            em = m * m * (3 - 2 * m)
            pose.seat_drop = full * (depth + (1 - depth) * em)
            pose.seat_morph = (kind, m)

    def _spot_xform(self, spot: str, pose: Pose) -> tuple[float, float, float]:
        """Где верх-центр закрытого ноутбука для данного места (координаты фигуры) и его наклон."""
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        cur = self._hcur or [list(pose.hands[0]), list(pose.hands[1])]
        if spot == "hand_l":
            return cur[0][0] + pose.hip_x - 1.2, cur[0][1] + body - 1.2, -3.0
        if spot == "hand_r":
            return cur[1][0] + pose.hip_x + 1.2, cur[1][1] + body - 1.2, 3.0
        if spot == "ground":                      # (только для совместимости: на пол — через _lap_ground)
            return GROUND_X, -LAP_PIVOT_DY, 0.0
        if spot == "tuck":                        # верх ноутбука под мышкой (виден торцом)
            return pose.hip_x - 24.5, body - 78.5, -6.0
        if spot == "hug":
            return pose.hip_x, body - 80.0, -4.0
        if spot == "open":
            return 0.0, -66.0 + body, 0.0
        return 0.0, -100.0 + body, 0.0           # show

    def _laptop_move(self, pose: Pose, now: float) -> None:
        """Ноутбук не телепортируется: приседает и кладёт его плашмя на пол, поднимает, зажимает под
        мышкой, подносит к себе и открывает."""
        self._lap_hold = None
        tgt = pose.laptop
        if pose.side or tgt not in LAP_SPOTS or self._lap_shown not in LAP_SPOTS:
            self._lap_shown, self._lap_anim = tgt, None
            return
        if (self._lap_anim is None and tgt == "ground" and self._seat_kind in ("sit", "edge")
                and self._seat_k < 1.0 and self._lap_shown != "ground"):
            pose.laptop = self._lap_shown              # садится — сначала сесть, потом положить рядом
            return
        if self._lap_anim is None and tgt != self._lap_shown:
            src = self._lap_shown
            via = None
            if (src == "ground") != (tgt == "ground") and "hand_l" not in (src, tgt):
                via = "hand_l"                         # с пола — сначала в левую руку, потом куда нужно
            dst = via or tgt
            ground = "ground" in (src, dst)
            dur = LAP_GROUND_TIME if ground else 0.5 if "tuck" in (src, dst) else 0.42
            drop = dst == "ground" and self.activity in LAP_DROP_ACTS   # грохнулся — ноутбук выпал из рук
            seated = self._seat_kind in ("sit", "edge") and self._seat_k > 0.0
            self._lap_anim = {"src": src, "dst": dst, "t0": now, "dur": 0.55 if drop else dur,
                              "from": self._spot_xform(src, pose), "drop": drop, "seated": seated}
        an = self._lap_anim
        if an is None:
            return
        k = (now - an["t0"]) / an["dur"]
        if k >= 1.0:
            self._lap_shown, self._lap_anim = an["dst"], None
            if an["dst"] != tgt:                       # следующий отрезок маршрута — со следующего кадра
                pose.laptop = an["dst"]
            return
        src, dst = an["src"], an["dst"]
        if an.get("drop"):                             # падает сам: по параболе, ложится плашмя, подскок
            x0, y0, _r = an["from"]
            py0 = y0 + LAP_PIVOT_DY
            tt = k * an["dur"]
            y = py0 + 0.5 * 1500.0 * tt * tt
            lay = _smooth(k / 0.55)
            if y >= 0.0:
                hit = math.sqrt(max(0.0, 2 * -py0 / 1500.0)) if py0 < 0 else 0.0
                after = max(0.0, tt - hit)
                y = -4.0 * abs(math.sin(after * 14.0)) * math.exp(-after * 9.0)
                lay = 1.0
            x = x0 + (GROUND_X - x0) * _smooth(k / 0.7)
            pose.laptop, pose.lap_fly = "flying", (x, min(0.0, y), 18.0 * (1.0 - lay), "lay", lay)
            return
        if "ground" in (src, dst):
            self._lap_ground(pose, k if dst == "ground" else 1.0 - k, not an.get("seated"))
            return
        e = k * k * (3 - 2 * k)
        x0, y0, r0 = an["from"]
        x1, y1, r1 = self._spot_xform(an["dst"], pose)
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        if "tuck" in (src, dst) and "hand_l" in (src, dst):   # кисть заводит его под мышку / достаёт
            self._lap_tuck(pose, k if dst == "tuck" else 1.0 - k)
            return
        if "tuck" in (src, dst) and not ({src, dst} & {"open", "show"}):   # поворачивается торцом под мышку
            x, y, r = x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, r0 + (r1 - r0) * e
            sx = 1.0 - 0.76 * (e if dst == "tuck" else 1.0 - e)
            pose.laptop, pose.lap_fly = "flying", (x, y, r, "tuck", sx)
            return
        if dst == "hug" or src == "hug":                 # к груди — за руками
            x, y, r = x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, r0 + (r1 - r0) * e
            pose.laptop, pose.lap_fly = "flying", (x, y, r, "hug", 1.0)
            return
        opened = {"open", "show"}
        seatf = 1.0 if pose.sit else min(1.0, pose.seat_drop / (SIT_DROP * 0.85)) if pose.seat_drop else 0.0
        if src in opened or dst in opened:             # открыть/закрыть: складывание крышки
            if src in opened:                          # 0…0.35 — складывает, дальше — закрытый летит в руку
                if k < 0.35:
                    u = 1.0 - k / 0.35
                    base = (0.0, -57.0 + 7 * seatf + body) if src == "open" else (0.0, -70.0 + body)
                    pose.laptop, pose.lap_fly = "flying", (base[0], base[1], 0.0, src, u)
                    return
                u = (k - 0.35) / 0.65
                eu = u * u * (3 - 2 * u)
                x, y, r = x0 + (x1 - x0) * eu, y0 + (y1 - y0) * eu, r0 + (r1 - r0) * eu
                pose.laptop, pose.lap_fly = "flying", (x, y, r, "closed", min(1.0, u / 0.35))
                return
            if k < 0.65:                               # закрытый подлетает и ложится плашмя
                u = k / 0.65
                eu = u * u * (3 - 2 * u)
                x, y, r = x0 + (x1 - x0) * eu, y0 + (y1 - y0) * eu, r0 + (r1 - r0) * eu
                pose.laptop, pose.lap_fly = "flying", (x, y, r, "closed", 1.0 - max(0.0, (u - 0.6) / 0.4))
                return
            u = (k - 0.65) / 0.35                      # …и раскрывается
            base = (0.0, -57.0 + 7 * seatf + body) if dst == "open" else (0.0, -70.0 + body)
            pose.laptop, pose.lap_fly = "flying", (base[0], base[1], 0.0, dst, u)
            return
        x, y, r = x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, r0 + (r1 - r0) * e   # из руки к себе и обратно
        pose.laptop, pose.lap_fly = "flying", (x, y, r, "closed", 1.0)

    def _lap_ground(self, pose: Pose, q: float, standing: bool = True) -> None:
        """Кладёт на пол (q растёт) или поднимает (q убывает): стоя — приседает, сидя — только
        наклоняется к ноутбуку; кисть тянется до пола. Где окажется ноутбук, решает _lap_attach —
        по настоящей кисти после пружин."""
        squat, reach, lay = _lap_profile(q)
        standing = standing and not (pose.sit or pose.sit_edge)
        if standing:
            pose.seat_drop += LAP_SQUAT * squat         # приседает (колени в стороны), а не складывается
            if pose.feet is None:
                w = 3.5 * squat
                pose.feet = ((-9.0 - w, -5.0), (9.0 + w, -5.0))
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        grip = _lap_grip(1.0)
        floor = (GROUND_X + grip[0], grip[1])          # куда тянется кисть: ближний край лежащего ноутбука
        full_body = body if not standing else body + LAP_SQUAT * (1.0 - squat)
        lean = _lean_to_reach(full_body, floor)
        pose.body_tilt += lean * squat
        pose.hip_x -= 3.0 * squat
        pose.head_tilt += -5.0 * squat
        pose.look = (-0.8, 0.9)                        # смотрит, куда кладёт
        tx, ty = _fig_to_torso(pose.body_tilt, pose.hip_x, body, *floor)
        hx, hy = pose.hands[0]
        pose.hands = ((hx + (tx - hx) * reach, hy + (ty - hy) * reach), pose.hands[1])
        pose.hand_shape = ("open" if reach > 0.5 else "rest", pose.hand_shape[1])
        self._lap_hold = {"mode": "lay", "attached": q < 0.45, "k": lay}
        pose.laptop = "flying"
        pose.lap_fly = (GROUND_X, 0.0, 0.0, "lay", 1.0)    # уточнится в _lap_attach

    def _lap_tuck(self, pose: Pose, q: float) -> None:
        """Зажать под мышкой (q растёт) или достать (q убывает): левая кисть держит его за верх и
        поднимает к подмышке, поворачивая торцом; потом отпускает и идёт по своим делам."""
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        sx = 1.0 - 0.76 * _smooth((q - 0.25) / 0.35)
        tx, ty, _r = self._spot_xform("tuck", pose)
        grab = _fig_to_torso(0.0, pose.hip_x, body, tx + 1.2, ty + 20.0)  # подталкивает снизу, у пояса
        hx, hy = pose.hands[0]
        w = _smooth(q / 0.6) if q < 0.6 else 1.0 - _smooth((q - 0.6) / 0.4)
        pose.hands = ((hx + (grab[0] - hx) * w, hy + (grab[1] - hy) * w), pose.hands[1])
        self._lap_hold = {"mode": "tuck", "attached": q < 0.6, "k": sx}
        pose.laptop = "flying"
        pose.lap_fly = (tx, ty, -6.0, "tuck", sx)

    def _lap_attach(self, pose: Pose) -> None:
        """Ноутбук в руке при укладывании — там, где реально нарисована кисть (после пружин и IK)."""
        hold = getattr(self, "_lap_hold", None)
        if not hold or pose.laptop != "flying" or pose.lap_fly is None or pose.lap_fly[3] != hold["mode"]:
            return
        if not hold["attached"]:
            return
        bend = pose.elbows[0] if pose.elbows else natural_bend(-1, pose.hands[0])
        _e, hand = _ik(-20.5, ARM_SH_Y, pose.hands[0][0], pose.hands[0][1], ARM_L1, ARM_L2, bend)
        body = pose.bob + pose.seat_drop + (SIT_DROP if pose.sit else 0) + (41 if pose.sit_edge else 0)
        hx, hy = _torso_to_fig(pose, hand[0], hand[1], body)
        if hold["mode"] == "tuck":                      # перехватывает: от верхнего края к нижнему
            u = (1.0 - hold["k"]) / 0.76
            pose.lap_fly = (hx - 1.2, hy - 1.2 - 18.8 * u, -6.0 * u, "tuck", hold["k"])
            return
        lay = hold["k"]
        gx, gy = _lap_grip(lay)
        x, y = hx - gx, min(0.0, hy - gy)               # сквозь пол не проваливается
        pose.lap_fly = (x, y, -pose.body_tilt * 0.4 * (1.0 - lay), "lay", lay)

    def _prop_unfold(self, pose: Pose, dt_: float) -> None:
        """Газету разворачивает и сворачивает, а не достаёт из воздуха."""
        if pose.prop == "newspaper":
            if self._prop_shown != "newspaper":
                self._prop_shown, self._prop_k = "newspaper", 0.0
            self._prop_k = min(1.0, self._prop_k + dt_ / 0.45)
        elif self._prop_shown == "newspaper":
            self._prop_k = max(0.0, self._prop_k - dt_ / 0.3)
            if self._prop_k <= 0.0:
                self._prop_shown = ""
            elif not pose.side and pose.laptop not in ("show",) and not pose.prop:
                pose.prop = "newspaper"                 # досворачивает в руках
        if pose.prop == "newspaper":
            k = self._prop_k
            pose.prop_k = k * k * (3 - 2 * k)

    def _turn_view(self, pose: Pose, now: float) -> Pose:
        """Профиль ↔ анфас: фигура «сжимается» и разворачивается, вместо мгновенной подмены."""
        if self._view_side is None:
            self._view_side = pose.side
        if (pose.side != self._view_side and self._turn is None and not pose.air and not self.dragging
                and self._shown_pose is not None and not self._shown_pose.air):
            self._turn = {"t0": now, "old": self._shown_pose}
        self._view_side = pose.side
        if self._turn is not None:
            k = (now - self._turn["t0"]) / TURN_TIME
            if k >= 1.0:
                self._turn = None
            elif k < 0.5:
                return dc_replace(self._turn["old"], squeeze=1.0 - 0.9 * k)
            else:
                pose.squeeze = 0.55 + 0.9 * (k - 0.5)
        self._shown_pose = pose
        return pose

    def _body_springs(self, pose: Pose, a: str, dt_: float, snap: bool = False) -> None:
        """Голова, корпус, таз, подпрыгивание, взгляд, очки, чашка — не скачут, а перетекают."""
        vals = {"look_x": pose.look[0], "look_y": pose.look[1], "head_tilt": pose.head_tilt,
                "body_tilt": pose.body_tilt, "hip_x": pose.hip_x, "bob": pose.bob, "head_drop": pose.head_drop,
                "glasses_tilt": pose.glasses_tilt, "glasses_slip": pose.glasses_slip, "cup_tilt": pose.cup_tilt,
                "turn": float(pose.facing)}
        boost = 2.6 if a == "dance" else 1.6 if a in URGENT_ACTS else 1.0
        out = {}
        for name, target in vals.items():
            st = self._sp.get(name)
            if st is None or snap:
                self._sp[name] = st = [float(target), 0.0]
            omega, zeta = BODY_SPRINGS[name]
            omega *= boost
            steps = max(1, int(dt_ / 0.008) + 1)
            h = dt_ / steps
            for _ in range(steps):
                acc = omega * omega * (target - st[0]) - 2.0 * zeta * omega * st[1]
                st[1] += acc * h
                st[0] += st[1] * h
            out[name] = st[0]
        pose.look = (out["look_x"], out["look_y"])
        pose.head_tilt, pose.body_tilt, pose.hip_x = out["head_tilt"], out["body_tilt"], out["hip_x"]
        pose.bob, pose.head_drop = out["bob"], max(0.0, out["head_drop"])
        pose.glasses_tilt, pose.glasses_slip = out["glasses_tilt"], max(-0.1, out["glasses_slip"])
        pose.cup_tilt = max(0.0, out["cup_tilt"])
        pose.turn = max(-1.0, min(1.0, out["turn"]))

    # ── отрисовка ────────────────────────────────────────────────────────
    def paintEvent(self, _e) -> None:
        measuring = self._frame_timings.remaining > 0
        started_at = time.perf_counter() if measuring else 0.0
        now = time.monotonic()
        pose = self.build_pose(now)
        self._last_pose = pose

        def draw(p: QPainter) -> None:
            p.translate(self.width() / 2, self.height() - self.FEET * self.s)
            p.scale(self.s, self.s)
            draw_nicholas(p, pose)
        if self.opacity is None:                       # первый кадр приходит раньше первого тика
            try:
                self._fade(0.0)
            except Exception:
                pass
        paint_with_opacity(self, self.opacity, draw)
        if measuring:
            self._frame_timings.record("paint", started_at)

    # ── непрозрачный или полупрозрачный режим, выбранный пользователем ────
    def _opacity_target(self, cur: QPoint | None = None) -> float:
        if not self.st.get("transparency_mode", False):
            return 1.0
        if self.dragging or self.menu_open or self.bubble_hover or self.press_pos is not None:
            return 1.0
        cur = cur if cur is not None else cursor_pos()
        s = self.s
        body = (SIT_DROP if self._seat_kind == "sit" else 0.0) * s
        near = (abs(cur.x() - self.px) < 46 * s and self.py - 150 * s + body < cur.y() < self.py + 12 * s)
        return 1.0 if near else 0.5

    def _fade(self, dt_: float, cur: QPoint | None = None) -> None:
        target = self._opacity_target(cur)
        if self.opacity is None:
            self.opacity = target
        else:
            self.opacity += (target - self.opacity) * min(1.0, dt_ * 9.0)
            if abs(self.opacity - target) < 0.004:
                self.opacity = target

    def bubble_opacity(self) -> float:
        op = self.opacity if self.opacity is not None else 1.0
        if self._notice_live() and self.notice and self.notice.get("kind") == "reminder":
            op = max(op, 0.9)
        return op

    # ── завершение ───────────────────────────────────────────────────────
    def save(self) -> None:
        geo = self._geo()
        if geo.width() > 0:
            self.st["x_frac"] = max(0.0, min(1.0, (self.px - geo.left()) / geo.width()))
        self.st["stats"]["lines"] = float(self.st["stats"].get("lines", 0))
        save_state(self.st)

    def closeEvent(self, e) -> None:
        # Окно без рамки: закрыть его может только Choice (WM_CLOSE) или Windows — выходим
        self.parent_app.quit()
        e.accept()


# ═══════════════════════════════════════════════════════════════════════════
#  Карточка «Николас» со статистикой
# ═══════════════════════════════════════════════════════════════════════════
class StatsDialog(QDialog):
    def __init__(self, pet: Pet):
        super().__init__(None, Qt.WindowType.WindowStaysOnTopHint)
        self.pet = pet
        self.setWindowTitle("Николас")
        self.setWindowIcon(make_icon())
        self.setStyleSheet("""
            QDialog { background: #0d1117; }
            QLabel { color: #e6edf3; font-size: 10pt; }
            QLabel#title { color: #4ade80; font-size: 16pt; font-weight: 600; }
            QLabel#muted { color: #8b949e; font-size: 9pt; }
            QProgressBar { background: #161b22; border: 1px solid #30363d; border-radius: 6px;
                           height: 14px; text-align: center; color: #e6edf3; font-size: 8pt; }
            QProgressBar::chunk { border-radius: 5px; background: #4ade80; }
            QProgressBar#mood::chunk { background: #22d3ee; }
            QPushButton { background: #21262d; color: #e6edf3; border: 1px solid #30363d;
                          border-radius: 6px; padding: 6px 14px; }
            QPushButton:hover { border-color: #4ade80; }
        """)
        portrait = QLabel()
        pm = QPixmap(150, 190)
        pm.fill(Qt.GlobalColor.transparent)
        pp = QPainter(pm)
        pp.setRenderHint(QPainter.RenderHint.Antialiasing)
        pp.translate(75, 178)
        pp.scale(1.25, 1.25)
        draw_nicholas(pp, Pose(eyes="happy", mouth="grin", t=1.0, cup=0.0, hands=((-23.5, -49.0), (15.0, -66.0))))
        pp.end()
        portrait.setPixmap(pm)

        st = pet.st
        s = st["stats"]
        try:
            days = (dt.date.today() - dt.date.fromisoformat(st["first_seen"])).days + 1
            since = dt.date.fromisoformat(st["first_seen"]).strftime("%d.%m.%Y")
        except ValueError:
            days, since = 1, st["first_seen"]
        title = QLabel("Николас", objectName="title")
        sub = QLabel(f"Senior Desktop Inhabitant · {SIGNATURE}", objectName="muted")
        en = QProgressBar(maximum=100, value=int(pet.energy), format=f"Энергия {int(pet.energy)}%")
        mo = QProgressBar(maximum=100, value=int(pet.mood), format=f"Настроение {int(pet.mood)}%",
                          objectName="mood")
        grid = QGridLayout()
        rows = [
            ("Знакомы", f"с {since} · {days} дн."),
            ("Вместе проведено", f"{s['minutes'] // 60} ч {s['minutes'] % 60} мин"),
            ("Выпито кофе", fmt_num(s["coffee"])),
            ("Написано строк кода", fmt_num(s["lines"])),
            ("Погладили", f"{fmt_num(s['pets'])} раз"),
            ("Поспал", f"{fmt_num(s['sleeps'])} раз"),
            ("Пережил перегревов", fmt_num(s["overheats"])),
            ("Уронили", f"{fmt_num(s['drops'])} раз"),
            ("Забирался на окна", f"{fmt_num(s.get('climbs', 0))} раз"),
            ("Опирался на окна", f"{fmt_num(s.get('leans', 0))} раз"),
            ("Поймал курсор", f"{fmt_num(s.get('caught', 0))} раз"),
            ("Дали пять", f"{fmt_num(s.get('fives', 0))} раз"),
            ("Записал в NPCore", fmt_num(s.get("captures", 0))),
            ("Сказал фраз", fmt_num(s["talks"])),
        ]
        for i, (k, v) in enumerate(rows):
            lk = QLabel(k, objectName="muted")
            lv = QLabel(v)
            lv.setAlignment(Qt.AlignmentFlag.AlignRight)
            grid.addWidget(lk, i, 0)
            grid.addWidget(lv, i, 1)
        right = QVBoxLayout()
        right.addWidget(title)
        right.addWidget(sub)
        right.addSpacing(8)
        right.addWidget(en)
        right.addWidget(mo)
        right.addSpacing(8)
        right.addLayout(grid)
        top = QHBoxLayout()
        top.addWidget(portrait)
        top.addLayout(right, 1)
        b = QPushButton("Закрыть")
        b.clicked.connect(self.accept)
        lay = QVBoxLayout(self)
        lay.addLayout(top)
        lay.addWidget(b, alignment=Qt.AlignmentFlag.AlignRight)
        self.setFixedWidth(500)


# ═══════════════════════════════════════════════════════════════════════════
#  Приложение: трей, меню, единственный экземпляр, связь с Choice
# ═══════════════════════════════════════════════════════════════════════════

# ═══════════════════════════════════════════════════════════════════════════
#  Связь с LaptopCare: он пишет находки в Data/LaptopCare/hints.json,
#  Николас их озвучивает, а по щелчку открывает нужную вкладку LaptopCare
# ═══════════════════════════════════════════════════════════════════════════
LC_SERVER = "npcore-laptopcare"
LC_TABS = {"startup": "Автозагрузка", "clean": "Очистка", "power": "Питание",
           "battery": "Батарея и сон", "proc": "Процессы"}
LC_INTRO = {
    "startup": ["Заметил кое-что новенькое.", "Смотри-ка, у нас пополнение.", "LaptopCare шепнул мне:"],
    "junk": ["Пора прибраться!", "Тут мусора накопилось.", "Генеральная уборка, а?"],
    "hog": ["Кто-то тут шумит.", "Вентилятор не просто так гудит.", "Нашёл, кто ест процессор."],
    "battery": ["Про батарею, по-честному.", "Новости с аккумуляторного фронта."],
}
LC_HINT_MAX_AGE = 6 * 3600


def laptopcare_dir() -> Path:
    return Path(os.environ.get("LAPTOPCARE_DATA") or ROOT / "Data" / "LaptopCare")


def find_laptopcare_script() -> Path | None:
    for cand in (ROOT / "laptop_care.py", SCRIPT_PATH.parent / "laptop_care.py"):
        if cand.is_file():
            return cand
    try:
        return next((x for x in sorted(ROOT.glob("*/laptop_care.py"))
                     if x.parent.name.lower() not in ("runtime", "data")), None)
    except OSError:
        return None


class LaptopCareLink(QObject):
    def __init__(self, app: "NicholasApp"):
        super().__init__(app)
        self.app = app
        self.path = laptopcare_dir() / "hints.json"
        self._mtime: int | None = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(4000)
        QTimer.singleShot(8000, self.poll)        # после выхода на сцену

    def poll(self, now: float | None = None) -> int:
        """Новые подсказки → в очередь Николаса. Возвращает, сколько поставлено."""
        st = self.app.state
        if not st.get("lc_hints", True):
            return 0
        try:
            m = self.path.stat().st_mtime_ns
        except OSError:
            return 0
        if m == self._mtime:
            return 0
        try:
            data = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            return 0                               # LaptopCare как раз пишет файл — прочитаем в следующий раз
        self._mtime = m
        now = time.time() if now is None else now
        legacy_seen = float(st.get("lc_seen_ts") or 0)
        saved_events = st.get("lc_seen_events")
        # При обновлении со старой версии не повторяем уже озвученное по timestamp.
        migrated = not isinstance(saved_events, list)
        if not migrated and not saved_events and legacy_seen > 0:
            migrated = True
        seen_events = {str(x) for x in saved_events[-256:]} if isinstance(saved_events, list) else set()
        new_events: list[str] = []
        newest, shown = legacy_seen, 0
        hints = data.get("hints") if isinstance(data, dict) else None
        for h in hints if isinstance(hints, list) else []:
            if not isinstance(h, dict):
                continue
            try:
                ts = float(h.get("ts") or 0)
            except (TypeError, ValueError):
                continue
            if not ts:
                continue
            if ts > now + 60:
                self._mtime = None  # время в файле из будущего: попробуем снова позже
                continue
            identity = f"{h.get('id') or h.get('text') or ''}|{ts:.3f}"
            if identity in seen_events:
                continue
            newest = max(newest, ts)
            seen_events.add(identity)
            new_events.append(identity)
            if migrated and ts <= legacy_seen:
                continue
            if -60 <= now - ts <= LC_HINT_MAX_AGE and self.show_hint(h):
                shown += 1
        if new_events:
            st["lc_seen_events"] = (saved_events[-256:] if isinstance(saved_events, list) else []) + new_events
            st["lc_seen_events"] = list(dict.fromkeys(st["lc_seen_events"]))[-256:]
        if newest > legacy_seen:
            st["lc_seen_ts"] = newest
        if new_events or newest > legacy_seen:
            save_state(st)
        return shown

    def show_hint(self, h: dict) -> bool:
        text, kind, tab = h.get("text"), str(h.get("kind") or ""), str(h.get("tab") or "")
        if not isinstance(text, str) or not text.strip():
            return False
        text = " ".join(text.split())[:300]
        pet = self.app.pet
        if kind == "power":                        # переключение питания — мелочь, без «открыть»
            if int(self.app.state["chattiness"]) == 0:
                return False
            if text.startswith("Переключил"):
                text = "LaptopCare п" + text[1:]
            pet.notify("info", text, dur=6.0, key=f"lc:{h.get('id')}:{h.get('ts')}")
            return True
        intro = random.choice(LC_INTRO.get(kind, ["LaptopCare просил передать:"]))
        footer = f"Щёлкни — открою «{LC_TABS[tab]}»" if tab in LC_TABS else ""
        pet.notify("hint", f"{intro}\n{text}", footer,
                   (lambda t=tab: self.open_tab(t)) if footer else None,
                   dur=22.0, key=f"lc:{h.get('id')}:{h.get('ts')}")
        return True

    def open_tab(self, tab: str = "") -> bool:
        arg = f"--tab={tab}" if tab in LC_TABS else "--show"
        sock = QLocalSocket()
        sock.connectToServer(LC_SERVER)
        if sock.waitForConnected(400):
            sock.write(f"show {arg}".encode("utf-8"))
            sock.flush()
            sock.waitForBytesWritten(400)
            sock.disconnectFromServer()
            return True
        return self.launch(arg)

    def launch(self, arg: str) -> bool:
        script = find_laptopcare_script()
        if script is None:
            self.app.pet.say("status", force=True, report="Не нашёл laptop_care.py в папке Launcher.")
            return False
        own = RUNTIME_DIR / "NP_LaptopCare.exe"
        pyw = RUNTIME_DIR / "pythonw.exe"
        exe = own if own.is_file() else pyw if pyw.is_file() else Path(sys.executable)
        cmd = [str(exe), str(script), arg, *launcher_arg(self.app.watch.spec)]
        flags = 0x01000000 if IS_WIN else 0              # вне Job Object — как при запуске из Choice
        for fl in ((flags, 0) if flags else (0,)):
            try:
                subprocess.Popen(cmd, cwd=str(ROOT), close_fds=True, creationflags=fl)
                self.app.pet.say("status", force=True, report="Открываю LaptopCare…")
                return True
            except OSError:
                continue
        return False


# ═══════════════════════════════════════════════════════════════════════════
#  Напоминания из бота: Mini App выдаёт одноразовый код, Николас меняет его на свой
#  ключ (хранится зашифрованным DPAPI), раз в минуту забирает ближайшие напоминания
#  и в нужную минуту приносит листочек. Щелчок по облачку — «Готово» в боте.
# ═══════════════════════════════════════════════════════════════════════════
LINK_FILE_NAME = "npcore_link.json"
REM_POLL_SEC = 15
REM_LATE_SEC = 10 * 60              # опоздали больше — «пока тебя не было»
REM_STALE_SEC = 3 * 3600            # совсем старые молча пропускаем
REM_INTRO = ["Тук-тук! Ты просил напомнить:", "Записка от бота:", "Напоминаю:", "Не забудь:",
             "Срочная доставка, лично в руки:"]


class _BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_uint32), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, protect: bool) -> bytes:
    """Шифрование ключом текущего пользователя Windows: файл с другого компьютера/учётки бесполезен."""
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    buf = ctypes.create_string_buffer(data, len(data))
    src, out = _BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), _BLOB()
    fn = crypt.CryptProtectData if protect else crypt.CryptUnprotectData
    fn.argtypes = [ctypes.POINTER(_BLOB), ctypes.c_wchar_p if protect else ctypes.c_void_p, ctypes.c_void_p,
                   ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint32, ctypes.POINTER(_BLOB)]
    if not fn(ctypes.byref(src), "Nicholas" if protect else None, None, None, None, 0x1, ctypes.byref(out)):
        raise OSError(ctypes.get_last_error(), "DPAPI")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        k32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def link_path() -> Path:
    return DATA_DIR / LINK_FILE_NAME


def save_link(server: str, token: str) -> None:
    data = {"server": server, "saved": int(time.time())}
    if IS_WIN:
        data["token_dpapi"] = base64.b64encode(_dpapi(token.encode(), True)).decode()
    else:
        data["token"] = token                      # только для проверок вне Windows
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = link_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), "utf-8")
    os.replace(tmp, link_path())


def load_link() -> tuple[str, str] | None:
    try:
        data = json.loads(link_path().read_text("utf-8"))
        server = normalize_server(data["server"])
        if "token_dpapi" in data:
            token = _dpapi(base64.b64decode(data["token_dpapi"]), False).decode() if IS_WIN else ""
        else:
            token = str(data.get("token") or "")
        return (server, token) if server and token else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def normalize_server(value) -> str:
    """https://хост[:порт] — без пути, логина и параметров. http — только для localhost (проверки)."""
    if not isinstance(value, str):
        raise ValueError("нет адреса сервера")
    u = urllib.parse.urlsplit(value.strip())
    local = u.hostname in ("localhost", "127.0.0.1")
    if not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
        raise ValueError("странный адрес сервера")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise ValueError("нужен https")
    return f"{u.scheme}://{u.netloc}"


def parse_pair_config(text: str) -> tuple[str, str]:
    """Строка из Mini App: {"server":"https://…","code":"…"} (можно и «адрес код» через пробел)."""
    text = (text or "").strip()
    try:
        d = json.loads(text)
        server, code = d.get("server"), d.get("code")
    except (ValueError, AttributeError):
        parts = text.split()
        server, code = (parts + ["", ""])[:2] if len(parts) == 2 else ("", "")
    server = normalize_server(server)
    if not isinstance(code, str) or len(code) != 24 or not all(c.isalnum() or c in "-_" for c in code):
        raise ValueError("код не похож на код из Mini App")
    return server, code


def http_json(method: str, url: str, token: str = "", body: dict | None = None, timeout: float = 15) -> dict:
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Accept", "application/json")
    req.add_header("User-Agent", "NPCore-Nicholas/1.0")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


SERVER_OLD = "сервер NPCore ещё старой версии"


def _http_error(e: Exception) -> tuple[str, str]:
    """(вид, текст): auth — ключ отозван/код неверный, old — на сервере ещё нет этого маршрута
    (дашборд не обновлён), net — нет связи, err — прочее."""
    if isinstance(e, urllib.error.HTTPError):
        detail = ""
        try:
            detail = str(json.loads(e.read().decode("utf-8")).get("detail") or "")
        except Exception:
            pass
        # маршруты Николаса проходят мимо общего гейта Mini App; если ответил сам гейт («открой заново
        # из бота») или маршрута нет — значит, на сервере старая версия, а ключ тут ни при чём
        gate = e.code == 403 and ((e.headers or {}).get("X-NPCore-Auth") == "reopen" or "подтвердить вход" in detail)
        if gate or e.code in (404, 405):
            return "old", SERVER_OLD
        return ("auth" if e.code in (401, 403) else "err"), (f"HTTP {e.code}: {detail}" if detail else f"HTTP {e.code}")
    if isinstance(e, (urllib.error.URLError, OSError, TimeoutError)):
        return "net", "нет связи с сервером"
    return "err", str(e)[:120]


class ReminderLink(QObject):
    """Фоновые запросы — в потоках; результаты возвращаются в главный поток сигналом."""
    result = Signal(str, object, object)          # операция, ответ | None, (вид, текст) | None

    def __init__(self, app: "NicholasApp"):
        super().__init__(app)
        self.app = app
        self.link = load_link()
        self.items: dict[str, dict] = {}           # "id:ts" → напоминание
        self.shown = deque((str(x) for x in (app.state.get("rem_shown") or [])), maxlen=300)
        self.offset = 0.0                          # часы сервера − наши
        self.status = "ok" if self.link else "off"
        self.last_ok = 0.0
        self.last_error = ""
        self._busy: set[str] = set()
        self._auth_warned = False
        self._last_quick: tuple | None = None       # что записывали последним (текст, вид, request_id, из очереди)
        self._tray_queue: deque[dict] = deque()
        self._tray_active: dict | None = None
        self._tray_timer = QTimer(self)
        self._tray_timer.setSingleShot(True)
        self._tray_timer.timeout.connect(self._tray_finished)
        self.result.connect(self._on_result)
        self.t_poll = QTimer(self)
        self.t_poll.timeout.connect(self.poll)
        self.t_poll.start(REM_POLL_SEC * 1000)
        self.t_due = QTimer(self)
        self.t_due.timeout.connect(self.check_due)
        self.t_due.start(1000)
        QTimer.singleShot(3000, self.poll)

    @property
    def connected(self) -> bool:
        return self.link is not None

    def _run(self, op: str, fn) -> None:
        if op in self._busy:
            return
        self._busy.add(op)

        def work():
            try:
                self.result.emit(op, fn(), None)
            except Exception as e:                  # noqa: BLE001 — сеть может бросить что угодно
                self.result.emit(op, None, _http_error(e))
        threading.Thread(target=work, name=f"nicholas-{op}", daemon=True).start()

    # ── подключение ──────────────────────────────────────────────────────
    def pair(self, config_text: str) -> str:
        """Пусто — запрос ушёл; иначе — что не так со вставленной строкой."""
        try:
            server, code = parse_pair_config(config_text)
        except ValueError as e:
            return str(e)
        name = (os.environ.get("COMPUTERNAME") or socket.gethostname() or "Компьютер")[:40]
        self._run("pair", lambda: (server, http_json("POST", server + "/api/desk/pair",
                                                     body={"code": code, "name": name})))
        return ""

    def disconnect(self) -> None:
        link = self.link
        self.link, self.items, self.status = None, {}, "off"
        self._tray_active = None
        self._tray_queue.clear()
        self._tray_timer.stop()
        try:
            link_path().unlink()
        except OSError:
            pass
        if link:                                   # отозвать ключ и на сервере (если есть связь)
            self._run("disconnect", lambda: http_json("POST", link[0] + "/api/desk/disconnect", link[1], {}))
        weather = getattr(self.app, "weather", None)
        if weather is not None:
            weather.poll()

    # ── опрос и показ ────────────────────────────────────────────────────
    def poll(self) -> None:
        if self.link:
            server, token = self.link
            self._run("poll", lambda: http_json("GET", server + "/api/desk/reminders", token))

    def quick(self, text: str, mode: str = "auto", base_rid: str = "", queued: bool = False,
              items: list | None = None) -> bool:
        """Записать в NPCore с рабочего стола. auto — сервер разбирает строку тем же разбором, что
        Mini App (напоминание со временем, заметка, задача…); note — сразу заметкой. Если бот время не
        нашёл, а «через 20 минут»/«завтра в 9» в строке есть — время берём из локального разбора."""
        if not self.link:
            return False
        server, token = self.link
        text = " ".join(str(text or "").split())[:1000]
        if not text:
            return False

        # request_id: «основа» записи + номер пункта — повтор той же записи (связь моргнула, ответ
        # потерялся) сервер узнает и не создаст дубликат
        base = base_rid or base64.urlsafe_b64encode(os.urandom(9)).decode().rstrip("=")
        counter = iter(range(100))

        def rid() -> str:
            return f"{base}{next(counter)}"

        preset = items

        def job():
            items, hint, ai = [{"type": "note", "text": text}], "", False
            if preset:                                 # отложенная запись: время уже разобрано тогда
                items = []
                for it in preset:
                    if it.get("type") == "reminder" and isinstance(it.get("at_ts"), int) \
                            and it["at_ts"] <= time.time() + 60:     # пока не было связи — время прошло
                        when = dt.datetime.fromtimestamp(it["at_ts"]).strftime("%d.%m %H:%M")
                        items.append({"type": "note", "text": f"Напоминание на {when} (не было связи): {it['text']}"})
                    else:
                        items.append(it)
            elif mode != "note":
                r = http_json("POST", server + "/api/desk/quick/parse", token, {"text": text}, timeout=45)
                if not r.get("ok"):
                    raise RuntimeError(str(r.get("error") or "не удалось разобрать"))
                items = [it for it in (r.get("items") or []) if isinstance(it, dict)] or items
                hint, ai = str(r.get("hint") or ""), bool(r.get("ai"))
                if not any(it.get("type") == "reminder" and isinstance(it.get("at_ts"), int) for it in items):
                    try:
                        msg, ts = parse_quick_reminder(text)
                    except ValueError:
                        pass
                    else:
                        items = [{"type": "reminder", "text": msg, "at_ts": ts}]
            done = []
            for it in items[:10]:
                kind, body_text = it.get("type"), str(it.get("text") or "").strip()
                if not body_text:
                    continue
                body = {"type": "note", "text": body_text, "request_id": rid()}
                if kind == "reminder" and isinstance(it.get("at_ts"), int):
                    body.update(type="reminder", at_ts=it["at_ts"])
                elif kind == "reminder":                # время так и не нашлось — пусть не пропадёт
                    body["text"] = "Напомнить: " + body_text
                r = http_json("POST", server + "/api/desk/quick/save", token, body, timeout=20)
                done.append({**body, "ok": bool(r.get("ok")), "error": str(r.get("error") or "")})
            return {"items": done, "hint": hint, "ai": ai, "text": text, "mode": mode, "queued": queued}
        self._last_quick = (text, mode, base, queued, preset)
        self._run("quick:" + str(time.monotonic_ns()), job)
        return True

    def _show_next_tray_reminder(self) -> None:
        if self._tray_active is not None or self._tray_timer.isActive() or not self._tray_queue:
            return
        tray = getattr(self.app, "tray", None)
        if tray is None:
            return
        it = self._tray_queue.popleft()
        self._tray_active = it
        tray.showMessage("Николас · напоминание", it["text"],
                         QSystemTrayIcon.MessageIcon.Information, 15000)
        self._tray_timer.start(16000)

    def _tray_finished(self) -> None:
        self._tray_active = None
        self._show_next_tray_reminder()

    def tray_message_clicked(self) -> None:
        it = self._tray_active
        if it is None:
            return
        self._tray_active = None
        self._tray_timer.stop()
        self.mark_done(it)
        self._tray_timer.start(300)

    def suspend_tray_reminder(self, seconds: int = 16) -> None:
        if self._tray_active is None and not self._tray_queue:
            return
        if self._tray_active is not None:
            self._tray_queue.appendleft(self._tray_active)
            self._tray_active = None
        self._tray_timer.stop()
        self._tray_timer.start(max(1000, int(seconds * 1000)))

    def mark_done(self, it: dict) -> None:
        if not self.link:
            self.app.pet.say("status", force=True, report="Нет подключения к NPCore — не отметил «Готово».")
            return
        server, token = self.link
        rid = int(it["id"])
        op = f"done:{rid}"
        if op in self._busy:
            return
        self._run(op, lambda: http_json("POST", f"{server}/api/desk/reminders/{rid}/done", token, {}))

    def _on_result(self, op: str, data, err) -> None:
        self._busy.discard(op)
        pet = self.app.pet
        if op == "pair":
            if err and err[0] == "old":
                pet.say("status", force=True, report="Не подключился: на сервере NPCore ещё нет Николаса — "
                                                      "нужно задеплоить дашборд с PR #3.")
            elif err:
                pet.say("status", force=True, report=f"Не подключился: {err[1]}.")
            if err:
                return
            server, resp = data
            token = str((resp or {}).get("token") or "")
            if not token:
                pet.say("status", force=True, report="Сервер не выдал ключ. Попробуй новый код.")
                return
            try:
                save_link(server, token)
            except OSError:
                log.exception("npcore_link.json")
            self.link, self.status, self._auth_warned = (server, token), "ok", False
            weather = getattr(self.app, "weather", None)
            if weather is not None:
                weather.poll()                         # погода дома — тоже из NPCore
            pet.start("happy")
            pet.say("status", force=True, report="Подключился к твоим напоминаниям! Теперь буду приносить их сам.")
            self.poll()
        elif op == "poll":
            if err:
                self.status, self.last_error = err
                if err[0] == "auth" and not self._auth_warned:
                    self._auth_warned = True
                    pet.notify("info", "Бот больше не пускает меня к напоминаниям — видимо, доступ отозвали. "
                                       "Подключи заново: Mini App → Напоминания → «Николас на компьютере».",
                               dur=12.0, key="rem:auth")
                return
            self.status, self.last_error, self._auth_warned = "ok", "", False
            self.last_ok = time.time()
            self.set_items((data or {}).get("items") or [], (data or {}).get("now"))
            self.app.flush_captures()                  # связь есть — отправить отложенные записи
        elif op.startswith("quick:"):
            self.app.quick_done(data, err)
            if data and any(it.get("type") == "reminder" and it.get("ok") for it in data.get("items") or []):
                self.poll()                            # новое напоминание — сразу в список ближайших
        elif op.startswith("done:"):
            rid = int(op.partition(":")[2])
            if err:
                text = f"Не смог отметить «Готово»: {err[1]}."
            elif (data or {}).get("ok"):
                self.items = {key: item for key, item in self.items.items() if item["id"] != rid}
                self.poll()
                pet.start("happy")
                text = random.choice(
                    ["Отметил: готово ✓", "Готово! Вычеркнул.", "Принято, в боте тоже отметил."])
            else:
                text = "Бот это напоминание уже не ждёт."
            if self.app.state.get("hidden") and self.app.tray is not None:
                self.suspend_tray_reminder(5)
                self.app.tray.showMessage(
                    "Николас · напоминание", text,
                    QSystemTrayIcon.MessageIcon.Information if not err and (data or {}).get("ok")
                    else QSystemTrayIcon.MessageIcon.Warning, 4000)
            else:
                pet.say("status", force=True, report=text)

    def set_items(self, items: list, server_now=None, now: float | None = None) -> None:
        now = time.time() if now is None else now
        if isinstance(server_now, (int, float)):
            self.offset = float(server_now) - now
        fresh: dict[str, dict] = {}
        for it in items:
            try:
                rid, ts, text = int(it["id"]), int(it["ts"]), str(it.get("text") or "").strip()
            except (KeyError, TypeError, ValueError):
                continue
            if text:
                fresh[f"{rid}:{ts}"] = {"id": rid, "ts": ts, "text": " ".join(text.split())[:300]}
        # только что наступившие, но ещё не показанные — не теряем, даже если бот их уже выключил
        t = now + self.offset
        for key, it in self.items.items():
            if key not in fresh and key not in self.shown and 0 <= t - it["ts"] < 120:
                fresh[key] = it
        self.items = fresh

    def check_due(self, now: float | None = None) -> int:
        t = (time.time() if now is None else now) + self.offset
        due = sorted((it["ts"], key) for key, it in self.items.items() if it["ts"] <= t and key not in self.shown)
        for ts, key in due:
            self.shown.append(key)
            if t - ts <= REM_STALE_SEC:
                self.show(self.items[key], late=t - ts > REM_LATE_SEC)
        if due:
            self.app.state["rem_shown"] = list(self.shown)
            save_state(self.app.state)
        return len(due)

    def show(self, it: dict, late: bool = False) -> None:
        when = dt.datetime.fromtimestamp(it["ts"]).strftime("%H:%M")
        intro = f"Пока тебя не было, в {when} было напоминание:" if late else random.choice(REM_INTRO)
        text = f"{intro}\n«{it['text']}»"
        pet, tray = self.app.pet, self.app.tray
        # Fullscreen auto-hide does not set state["hidden"]. In that mode a
        # bubble would stay queued forever while the pet window is invisible.
        # Use a Windows notification instead of silently missing the reminder.
        if tray is not None and (self.app.state.get("hidden")
                                or pet.hidden_by_fullscreen or not pet.isVisible()):
            self._tray_queue.append(dict(it))
            self._show_next_tray_reminder()
            return
        pet.notify("reminder", text, "Щёлкни — «Готово» · правой — скрыть",
                   lambda i=dict(it): self.mark_done(i), dur=90.0, key=f"rem:{it['id']}:{it['ts']}")

    def upcoming(self, n: int = 3) -> list[dict]:
        t = time.time() + self.offset
        return sorted((it for key, it in self.items.items() if it["ts"] > t), key=lambda x: x["ts"])[:n]

    def status_line(self) -> str:
        if not self.link:
            return "Не подключено"
        if self.status == "auth":
            return "Доступ отозван — подключи заново"
        if self.status == "net":
            return "Нет связи с сервером"
        if self.status == "old":
            return "Сервер NPCore не обновлён — нужен деплой"
        if self.status == "err":
            return f"Ошибка: {self.last_error}"[:60]
        nxt = self.upcoming(1)
        when = (" · ближайшее в " + dt.datetime.fromtimestamp(nxt[0]["ts"]).strftime("%H:%M")) if nxt else ""
        return ("Подключено" if self.last_ok else "Подключаюсь…") + when



# ═══════════════════════════════════════════════════════════════════════════
#  Проигрыватель звуков для спокойствия: QSoundEffect (плавная громкость) или,
#  если QtMultimedia нет, winsound (громкость «запекается» в файл)
# ═══════════════════════════════════════════════════════════════════════════
from PySide6.QtCore import QUrl
if IS_WIN:
    QSoundEffect = None
else:
    try:
        from PySide6.QtMultimedia import QSoundEffect
    except Exception:
        QSoundEffect = None
try:
    import winsound
except ImportError:
    winsound = None

CALM_FADE_IN, CALM_FADE_OUT, CALM_TIMER_FADE = 3.0, 2.5, 8.0


def calm_dir() -> Path:
    return DATA_DIR / "sounds"


def calm_path(kind: str) -> Path:
    return calm_dir() / f"{kind}_v{CALM_SYNTH_VER}.wav"


class CalmSounds(QObject):
    built = Signal(str, str)                        # вид, путь ("" — не получилось)

    def __init__(self, app: "NicholasApp"):
        super().__init__(app)
        self.app = app
        self.kind = ""                              # что играет (или готовится)
        self.level = 0.0                            # плавная громкость 0…1 (доля от выбранной)
        self.target = 0.0
        self.duck_level, self.ducked = 1.0, False
        self.fade_time = CALM_FADE_IN
        self.off_at: float | None = None            # когда выключить по таймеру (monotonic)
        self.effect = None
        self.win_file: Path | None = None
        self.backend = (("winsound" if winsound is not None else "") if IS_WIN
                        else ("qt" if QSoundEffect is not None else ""))
        self.built.connect(self._on_built)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._step)
        self.tick.setInterval(50)

    @property
    def cfg(self) -> dict:
        c = self.app.state.get("calm")
        if not isinstance(c, dict):
            c = self.app.state["calm"] = {}
        for k, v in (("volume", "mid"), ("timer", 30), ("duck", True), ("last", "")):
            c.setdefault(k, v)
        return c

    def volume(self) -> float:
        return CALM_VOLUMES.get(self.cfg["volume"], CALM_VOLUMES["mid"])[1]

    # ── управление ───────────────────────────────────────────────────────
    def play(self, kind: str) -> bool:
        if kind not in CALM_SOUNDS:
            return False
        if not self.backend:
            self.app.pet.say("calm_nosound", force=True)
            return False
        if kind == self.kind and self.target > 0:
            return True
        self._halt()
        self.kind, self.cfg["last"] = kind, kind
        mins = int(self.cfg.get("timer") or 0)
        self.off_at = time.monotonic() + mins * 60 if mins > 0 else None
        save_state(self.app.state)
        path = calm_path(kind)
        if path.is_file():
            self._start(path)
        else:                                       # первый раз — синтезируем в фоне и кладём в кэш
            threading.Thread(target=self._build, args=(kind,), name="nicholas-calm", daemon=True).start()
        return True

    def stop(self, fade: bool = True, timer: bool = False) -> None:
        if not self.kind:
            return
        if fade and self.level > 0.01:
            self.target, self.fade_time = 0.0, (CALM_TIMER_FADE if timer else CALM_FADE_OUT)
            self.off_at = None
            self.tick.start()
            self._stopping = True
        else:
            self._halt()

    def set_volume(self, key: str) -> None:
        if key in CALM_VOLUMES:
            self.cfg["volume"] = key
            save_state(self.app.state)
            if self.kind and self.backend == "winsound" and self.win_file:
                self.win_file = None
                self._start(calm_path(self.kind))           # «запечённую» громкость надо пересобрать
            self._apply()

    def set_timer(self, mins: int) -> None:
        self.cfg["timer"] = mins
        save_state(self.app.state)
        if self.kind:
            self.off_at = time.monotonic() + mins * 60 if mins > 0 else None

    def duck(self, on: bool) -> None:
        if on != self.ducked:
            self.ducked = on
            if self.kind:
                self.tick.start()

    def status_line(self) -> str:
        if not self.kind:
            return "Тишина"
        line = "Играет: " + CALM_SOUNDS[self.kind]
        if self.ducked:
            line += " (приглушено)"
        if self.off_at:
            left = max(0, int((self.off_at - time.monotonic()) // 60) + 1)
            line += f" · ещё ~{left} мин"
        return line

    # ── внутреннее ───────────────────────────────────────────────────────
    def _build(self, kind: str) -> None:
        try:
            data = calm_wav_bytes(calm_synth(kind))
            path = calm_path(kind)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(data)
            os.replace(tmp, path)
            self.built.emit(kind, str(path))
        except Exception:
            log.exception("синтез звука %s", kind)
            self.built.emit(kind, "")

    def _on_built(self, kind: str, path: str) -> None:
        if kind != self.kind:
            return                                  # пока готовили — выбрали другое или выключили
        if path:
            self._start(Path(path))
        else:
            self.kind = ""

    def _start(self, path: Path) -> None:
        self._stopping = False
        try:
            if self.backend == "qt":
                if self.effect is None:
                    self.effect = QSoundEffect(self)
                    inf = QSoundEffect.Loop.Infinite
                    self.effect.setLoopCount(int(getattr(inf, "value", inf)))
                    self.effect.statusChanged.connect(self._qt_status)
                self.effect.setVolume(0.0)
                self.effect.setSource(QUrl.fromLocalFile(str(path)))
                self.effect.play()
            elif self.backend == "winsound":
                self.win_file = self._baked(path)
                winsound.PlaySound(str(self.win_file), winsound.SND_FILENAME | winsound.SND_ASYNC
                                   | winsound.SND_LOOP | winsound.SND_NODEFAULT)
                self._win_paused = False
            else:
                raise RuntimeError("Звуковое устройство недоступно")
        except Exception:
            log.exception("Не удалось запустить фоновый звук %s", self.kind)
            self._halt()
            self.app.pet.say("calm_nosound", force=True)
            return
        self.level, self.target, self.fade_time = 0.0, 1.0, CALM_FADE_IN
        self.tick.start()

    def _qt_status(self) -> None:
        """QtMultimedia не смог (нет устройства/кодека) — на Windows переходим на winsound."""
        eff = self.effect
        if eff is None or eff.status() != QSoundEffect.Status.Error or not self.kind:
            return
        log.warning("QSoundEffect: ошибка воспроизведения, переключаюсь на winsound")
        if winsound and IS_WIN:
            self.backend = "winsound"
            self._start(calm_path(self.kind))
        else:
            self._halt()
            self.backend = ""
            self.app.pet.say("calm_nosound", force=True)

    def _baked(self, path: Path) -> Path:
        """Для winsound: копия с уже уменьшенной громкостью (своей громкости у winsound нет)."""
        out = calm_dir() / f"{path.stem}_{self.cfg['volume']}.wav"
        if not out.is_file() or out.stat().st_size != path.stat().st_size:
            raw = path.read_bytes()
            if len(raw) < 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE" or raw[36:40] != b"data":
                raise ValueError("Повреждён WAV-кэш Николаса")
            pcm = array_mod.array("h")
            pcm.frombytes(raw[44:])
            vol = self.volume()
            scaled = array_mod.array("h", (int(v * vol) for v in pcm))
            tmp = out.with_suffix(".tmp")
            tmp.write_bytes(raw[:44] + scaled.tobytes())
            os.replace(tmp, out)
        return out

    def _apply(self) -> None:
        if self.backend == "qt" and self.effect is not None:
            self.effect.setVolume(max(0.0, min(1.0, self.volume() * self.level * self.duck_level)))

    def _step(self) -> None:
        dt_ = self.tick.interval() / 1000.0
        if self.off_at and time.monotonic() >= self.off_at:
            self.app.pet.say("calm_timer", force=True)
            self.stop(fade=True, timer=True)
        rate = dt_ / max(0.1, self.fade_time)
        if self.level < self.target:
            self.level = min(self.target, self.level + rate)
        elif self.level > self.target:
            self.level = max(self.target, self.level - rate)
        want = 0.0 if self.ducked else 1.0
        self.duck_level += max(-dt_ / 1.2, min(dt_ / 1.2, want - self.duck_level))
        self._apply()
        if self.backend == "winsound" and self.kind:
            try:
                if self.ducked and self.duck_level < 0.05 and not getattr(self, "_win_paused", False):
                    winsound.PlaySound(None, 0)
                    self._win_paused = True
                elif not self.ducked and getattr(self, "_win_paused", False) and self.win_file:
                    winsound.PlaySound(str(self.win_file), winsound.SND_FILENAME | winsound.SND_ASYNC
                                       | winsound.SND_LOOP | winsound.SND_NODEFAULT)
                    self._win_paused = False
            except Exception:
                log.exception("Не удалось продолжить фоновый звук")
                self._halt()
                return
        if getattr(self, "_stopping", False) and self.level <= 0.0:
            self._halt()
            return
        settled = (self.level == self.target and abs(self.duck_level - want) < 1e-3)
        if settled and not self.off_at:
            self.tick.stop()

    def _halt(self) -> None:
        self._stopping = False
        if self.effect is not None:
            self.effect.stop()
        if self.backend == "winsound" and winsound:
            try:
                winsound.PlaySound(None, 0)
            except Exception:
                log.warning("Не удалось остановить звуковое устройство", exc_info=True)
        self.kind, self.level, self.target, self.off_at = "", 0.0, 0.0, None
        self.tick.stop()


WEATHER_POLL_MIN = 30
WEATHER_STALE_SEC = 3 * 3600            # дольше без обновлений — старой погоде не верим


class WeatherLink(QObject):
    """Погода для гардероба. Источник: сервер NPCore (та же погода «Дома», что в Mini App; работает
    и там, где Open-Meteo напрямую недоступен) или, если Николас не подключён, город в Open-Meteo.
    Ошибка сети не меняет уже выбранный гардероб, пока погода не устарела."""
    result = Signal(object, object, object)            # (источник, ключ), погода | None, ошибка | None

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.current: dict | None = None
        self.updated_at = 0.0
        self.status = "выключена"
        self.busy = False
        self._npcore_old_until = 0.0                  # сервер NPCore ещё без погоды — пока берём город
        self.result.connect(self._on_result)
        self.timer = QTimer(self)
        self.timer.setInterval(WEATHER_POLL_MIN * 60 * 1000)
        self.timer.timeout.connect(self.poll)
        self.timer.start()
        cached = app.state.get("weather_last")              # прошлая погода — чтобы выйти уже под зонтом
        if (isinstance(cached, dict) and isinstance(cached.get("data"), dict) and self.source()
                and time.time() - float(cached.get("ts") or 0) < WEATHER_STALE_SEC):
            self.current, self.updated_at = cached["data"], float(cached["ts"])
            self.app.pet.weather_current = self.current
            self.app.pet._refresh_look()
        QTimer.singleShot(5000, self.poll)

    def source(self) -> str:
        st = self.app.state
        if not st.get("weather_on", True):
            return ""
        rem = getattr(self.app, "rem", None)
        npcore_ok = time.monotonic() >= self._npcore_old_until or not str(st.get("weather_city", "")).strip()
        if rem is not None and rem.connected and st.get("weather_src", "auto") != "city" and npcore_ok:
            return "npcore"
        if str(st.get("weather_city", "")).strip():
            return "city"
        return ""

    def poll(self) -> None:
        src = self.source()
        if not src:
            self.status = "выключена" if not self.app.state.get("weather_on", True) else \
                "нет источника: подключи NPCore или укажи город"
            self._set(None)
            return
        if self.busy:
            return
        self.busy = True
        self.status = "обновляется…"
        if src == "npcore":
            server, token = self.app.rem.link
            key = (src, server)

            def work():
                try:
                    self.result.emit(key, weather_from_desk(http_json("GET", server + "/api/desk/weather", token,
                                                                      timeout=12)), None)
                except Exception as exc:                # noqa: BLE001 — сеть может бросить что угодно
                    self.result.emit(key, None, _http_error(exc)[1] if not isinstance(exc, ValueError)
                                     else str(exc)[:100])
        else:
            city = str(self.app.state.get("weather_city", "")).strip()
            key = (src, city)

            def work():
                try:
                    u = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
                        {"name": city, "count": 1, "language": "ru", "format": "json"})
                    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Nicholas/2.1"}),
                                                timeout=8) as r:
                        places = json.load(r).get("results") or []
                    if not places:
                        raise ValueError("город не найден")
                    place = places[0]
                    u = "https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
                        "latitude": place["latitude"], "longitude": place["longitude"],
                        "current": "temperature_2m,apparent_temperature,weather_code,rain,showers,snowfall",
                        "timezone": "auto"})
                    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Nicholas/2.1"}),
                                                timeout=8) as r:
                        current = json.load(r).get("current") or {}
                    weather = weather_from_current(current)
                    weather["city"] = str(place.get("name") or city)
                    self.result.emit(key, weather, None)
                except Exception as exc:                # noqa: BLE001
                    self.result.emit(key, None, str(exc)[:100])
        threading.Thread(target=work, name="nicholas-weather", daemon=True).start()

    def _on_result(self, key, data, error) -> None:
        self.busy = False
        src = self.source()
        if not src or key[0] != src:                    # пока ходили — источник поменяли
            return
        if error == SERVER_OLD and key[0] == "npcore":   # дашборд ещё не обновлён: час берём погоду по городу
            self._npcore_old_until = time.monotonic() + 3600
            if str(self.app.state.get("weather_city", "")).strip():
                QTimer.singleShot(0, self.poll)
                return
            self.status = "погода из NPCore — после деплоя PR #3 (или укажи город)"
            return
        if error or not data:
            self.status = "не удалось обновить: " + str(error or "нет данных")
            if self.current and time.time() - self.updated_at > WEATHER_STALE_SEC:
                self._set(None)
            return
        self.updated_at = time.time()
        where = data.get("city") or "дома"
        sign = f"{data['temperature']:+.0f}".replace("-", "−")
        self.status = f"{where}: {sign} °C" + (f", {data['desc'].lower()}" if data.get("desc") else "")
        self._set(data)

    def _set(self, weather: dict | None) -> None:
        old = self.current
        self.current = weather
        self.app.state["weather_last"] = {"data": weather, "ts": self.updated_at} if weather else None
        pet = self.app.pet
        pet.weather_current = weather
        pet._refresh_look()
        if weather is not None:
            pet.weather_changed(old, weather)


# ═══════════════════════════════════════════════════════════════════════════
#  «Записать в NPCore»: окно быстрой записи и горячая клавиша Ctrl+Alt+N
# ═══════════════════════════════════════════════════════════════════════════
HOTKEY_ID = 0x4E50                    # «NP»
MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, WM_HOTKEY = 0x0001, 0x0002, 0x4000, 0x0312
HOTKEY_TEXT = "Ctrl+Alt+N"


def when_text(ts: int, now: dt.datetime | None = None) -> str:
    """«сегодня в 15:30», «завтра в 09:00», «в пт 31.10 в 10:00»."""
    d = dt.datetime.fromtimestamp(ts)
    now = now or dt.datetime.now()
    if d.date() == now.date():
        day = "сегодня"
    elif d.date() == now.date() + dt.timedelta(days=1):
        day = "завтра"
    elif d.date() == now.date() + dt.timedelta(days=2):
        day = "послезавтра"
    else:
        day = ("в пн", "во вт", "в ср", "в чт", "в пт", "в сб", "в вс")[d.weekday()] + d.strftime(" %d.%m")
    return f"{day} в {d:%H:%M}"


class _HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback

    def nativeEventFilter(self, event_type, message):   # noqa: N802 — имя из Qt
        try:
            kind = event_type.data() if hasattr(event_type, "data") else bytes(event_type)
            if kind == b"windows_generic_MSG":
                msg = ctypes.wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    QTimer.singleShot(0, self.callback)
                    return True, 0
        except Exception:                               # noqa: BLE001 — фильтр не должен ронять цикл событий
            log.debug("hotkey filter", exc_info=True)
        return False, 0


class GlobalHotkey(QObject):
    """Ctrl+Alt+N из любой программы открывает «Записать в NPCore» (RegisterHotKey, без хуков клавиатуры)."""

    def __init__(self, app, callback):
        super().__init__(app)
        self.ok, self.filter = False, None
        if not IS_WIN:
            return
        try:
            self.filter = _HotkeyFilter(callback)
            QApplication.instance().installNativeEventFilter(self.filter)
            self.ok = bool(ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT,
                                                               ord("N")))
            if not self.ok:
                log.info("горячая клавиша %s занята другой программой", HOTKEY_TEXT)
        except Exception:                               # noqa: BLE001
            log.exception("горячая клавиша")

    def close(self) -> None:
        if IS_WIN and self.ok:
            try:
                ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
            except Exception:                           # noqa: BLE001
                pass
        if self.filter is not None:
            QApplication.instance().removeNativeEventFilter(self.filter)
            self.filter = None
        self.ok = False


class QuickCaptureDialog(QDialog):
    """Одна строка — и она в боте: «через 20 минут позвонить в цех» станет напоминанием,
    «идея для поста» — заметкой. Внизу видно, как Николас понял строку, ещё до отправки."""

    def __init__(self, app, prefill: str = "", mode: str = "auto"):
        super().__init__(None, Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Dialog)
        self.app, self.mode = app, mode
        self.setWindowTitle("Николас · записать в NPCore")
        self.setWindowIcon(make_icon())
        self.setMinimumWidth(480)
        self.setStyleSheet("""
            QDialog { background: #0d1117; }
            QLabel { color: #e6edf3; font-size: 10pt; }
            QLabel#title { color: #4ade80; font-size: 12pt; font-weight: 600; }
            QLabel#muted { color: #8b949e; font-size: 9pt; }
            QLabel#preview { color: #c9d1d9; font-size: 10pt; padding: 6px 8px; background: #161b22;
                             border: 1px solid #30363d; border-radius: 6px; }
            QPlainTextEdit { background: #161b22; color: #e6edf3; border: 1px solid #30363d; border-radius: 6px;
                             padding: 6px; font-size: 11pt; selection-background-color: #1f6f43; }
            QPlainTextEdit:focus { border-color: #4ade80; }
            QPushButton { background: #21262d; color: #e6edf3; border: 1px solid #30363d; border-radius: 6px;
                          padding: 6px 14px; font-size: 10pt; }
            QPushButton:hover { border-color: #8b949e; }
            QPushButton#primary { background: #1f6f43; border-color: #2ea043; font-weight: 600; }
            QPushButton#primary:hover { background: #238636; }
        """)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 12)
        lay.setSpacing(8)
        title = QLabel("Напоминание или заметка — одной строкой")
        title.setObjectName("title")
        lay.addWidget(title)
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("через 20 минут позвонить в цех · завтра в 9 планёрка · идея: …")
        self.edit.setFixedHeight(72)
        self.edit.setTabChangesFocus(True)
        self.edit.setPlainText(prefill[:1000])
        self.edit.installEventFilter(self)
        self.edit.textChanged.connect(self._preview)
        lay.addWidget(self.edit)
        self.preview = QLabel()
        self.preview.setObjectName("preview")
        self.preview.setWordWrap(True)
        lay.addWidget(self.preview)
        row = QHBoxLayout()
        hint = QLabel(f"Enter — записать · Shift+Enter — новая строка · {HOTKEY_TEXT} — из любой программы")
        hint.setObjectName("muted")
        hint.setWordWrap(True)
        row.addWidget(hint, 1)
        self.as_note = QPushButton("Заметкой")
        self.as_note.clicked.connect(lambda: self._send("note"))
        cancel = QPushButton("Отмена")
        cancel.clicked.connect(self.reject)
        self.ok_btn = QPushButton("Записать")
        self.ok_btn.setObjectName("primary")
        self.ok_btn.clicked.connect(lambda: self._send(self.mode))
        for btn in (self.as_note, cancel, self.ok_btn):
            row.addWidget(btn)
        lay.addLayout(row)
        self._preview()
        cur = self.edit.textCursor()
        cur.movePosition(cur.MoveOperation.End)
        self.edit.setTextCursor(cur)

    def eventFilter(self, obj, e):                      # noqa: N802 — имя из Qt
        if obj is self.edit and e.type() == e.Type.KeyPress and e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) \
                and not e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._send(self.mode)
            return True
        return super().eventFilter(obj, e)

    def text(self) -> str:
        return " ".join(self.edit.toPlainText().split())

    def _preview(self) -> None:
        text = self.text()
        linked = self.app.rem.connected
        self.ok_btn.setText("Записать" if linked else "Подключить…")
        self.as_note.setEnabled(linked and bool(text))
        if not linked:
            self.preview.setText("⚠ Николас не подключён к NPCore. Нажми «Подключить…» и вставь строку "
                                 "из Mini App → Напоминания → «Николас на компьютере».")
            return
        if not text:
            self.preview.setText("Напиши, что и когда. Время пойму: «через полчаса», «в 15:30», «завтра в 9», "
                                 "«в пятницу в 10». Без времени — будет заметка.")
            return
        try:
            msg, ts = parse_quick_reminder(text)
        except ValueError:
            self.preview.setText("📝 Без времени — бот разберёт сам: заметка (или задача, покупка — "
                                 "их пока сохраню заметкой).")
            return
        self.preview.setText(f"⏰ Напомню {when_text(ts)} — «{msg}». Бот уточнит, если понял иначе.")

    def _send(self, mode: str) -> None:
        if not self.app.rem.connected:
            self.close()
            self.app.ask_pair()
            return
        text = self.text()
        if not text:
            self.edit.setFocus()
            return
        self.app.quick_submit(text, mode)
        self.accept()


# ── Задачи NPCore, диалог через ИИ MiniApp и ежедневные отчёты ──

def npcore_report_text(items: list, reminders: list, period: str, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now()
    today = now.date()
    active = [v for v in items if isinstance(v, dict) and not v.get("done")]
    done_today = [v for v in items if isinstance(v, dict) and v.get("done")
                  and str(v.get("done_at") or "")[:10] == today.isoformat()]

    def date_of(it):
        ts = it.get("deadline_at")
        if type(ts) is not int:
            return None
        try:
            return dt.datetime.fromtimestamp(ts).date()
        except (OverflowError, OSError, ValueError):
            return None

    due = [v for v in active if date_of(v) == today]
    late = [v for v in active if (date_of(v) or today) < today]
    shown = sorted(late + due, key=lambda v: (date_of(v) or today, v.get("priority") != "high", v["id"]))[:4]
    if period == "morning":
        parts = [f"☀ Доброе утро! Задач в работе: {len(active)}; на сегодня: {len(due)}; просрочено: {len(late)}."]
        if shown:
            parts.append("Сейчас важно: " + "; ".join(v["text"][:60] for v in shown) + ".")
        future = sorted((v for v in reminders if isinstance(v, dict) and type(v.get("ts")) is int
                         and v["ts"] > now.timestamp()), key=lambda v: v["ts"])
        if future:
            try:
                when = dt.datetime.fromtimestamp(future[0]["ts"]).strftime("%H:%M")
                parts.append(f"Ближайшее напоминание в {when}: {future[0].get('text', '')[:70]}.")
            except (OverflowError, ValueError, OSError):
                pass
    else:
        parts = [f"🌙 Итоги дня: завершено {len(done_today)}; осталось {len(active)}; просрочено {len(late)}."]
        if shown:
            parts.append("Не забыть: " + "; ".join(v["text"][:60] for v in shown) + ".")
        if not active:
            parts.append("Все задачи закрыты. Отличная работа!")
    return "\n".join(parts)


class _NicholasWaveFormat(ctypes.Structure):
    _fields_ = [
        ("wFormatTag", ctypes.c_uint16),
        ("nChannels", ctypes.c_uint16),
        ("nSamplesPerSec", ctypes.c_uint32),
        ("nAvgBytesPerSec", ctypes.c_uint32),
        ("nBlockAlign", ctypes.c_uint16),
        ("wBitsPerSample", ctypes.c_uint16),
        ("cbSize", ctypes.c_uint16),
    ]


class _NicholasWaveHeader(ctypes.Structure):
    _fields_ = [
        ("lpData", ctypes.c_void_p),
        ("dwBufferLength", ctypes.c_uint32),
        ("dwBytesRecorded", ctypes.c_uint32),
        ("dwUser", ctypes.c_size_t),
        ("dwFlags", ctypes.c_uint32),
        ("dwLoops", ctypes.c_uint32),
        ("lpNext", ctypes.c_void_p),
        ("reserved", ctypes.c_size_t),
    ]


def _nicholas_wav_bytes(data: bytes, rate: int) -> bytes:
    import io
    import wave
    memory = io.BytesIO()
    with wave.open(memory, "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(rate)
        recording.writeframes(data)
    return memory.getvalue()


def nicholas_speech_endpoint(begin: float, last_speech: float | None, now: float,
                             *, quick: bool = False) -> bool:
    """Завершаем речь по тишине; короткая пауза — только после подтверждения имени."""
    silence = 0.38 if quick else 0.5
    minimum = 0.75 if quick else 0.9
    return last_speech is not None and now - begin >= minimum and now - last_speech >= silence


def nicholas_voice_threshold(noise_floor: float, sensitivity: str = "normal") -> float:
    """Порог по исходной громкости: слабая речь проходит, постоянный шум отсеивается."""
    multipliers = {"maximum": 1.25, "high": 1.75, "normal": 2.4, "low": 3.5}
    minimums = {"maximum": 45.0, "high": 75.0, "normal": 115.0, "low": 300.0}
    level = sensitivity if sensitivity in multipliers else "normal"
    floor = max(0.0, noise_floor) if math.isfinite(noise_floor) else 65.0
    return max(minimums[level], min(2000.0, floor * multipliers[level]))


def nicholas_boost_quiet_pcm(pcm: bytes, power: float, sensitivity: str = "normal") -> bytes:
    """Ограниченное цифровое усиление только для распознавания Vosk, без системного усиления."""
    maximum = {"maximum": 4.0, "high": 3.0, "normal": 2.0, "low": 1.0}.get(
        sensitivity, 2.0
    )
    if maximum <= 1.0 or not math.isfinite(power) or power < 12.0 or not pcm:
        return pcm
    gain = min(maximum, max(1.0, 650.0 / power))
    if gain <= 1.05:
        return pcm
    values = array_mod.array("h")
    values.frombytes(pcm[:len(pcm) & ~1])
    for i, value in enumerate(values):
        values[i] = max(-32768, min(32767, round(value * gain)))
    return values.tobytes()


def nicholas_has_enough_voiced_audio(seconds: float) -> bool:
    return isinstance(seconds, (int, float)) and math.isfinite(seconds) and seconds >= 0.25


def _nicholas_record_microphone(stop: threading.Event, sensitivity: str = "normal",
                                on_chunk=None) -> bytes:
    """Windows WinMM capture. No QtMultimedia and no third-party audio packages."""
    if not IS_WIN:
        raise OSError("Запись микрофона доступна только в Windows")
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    mm = ctypes.WinDLL("winmm", use_last_error=True)
    kernel.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateEventW.restype = ctypes.c_void_p
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    kernel.CloseHandle.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    kernel.WaitForSingleObject.restype = ctypes.c_uint32
    mm.waveInOpen.argtypes = [ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint32,
                               ctypes.POINTER(_NicholasWaveFormat), ctypes.c_void_p,
                               ctypes.c_size_t, ctypes.c_uint32]
    mm.waveInOpen.restype = ctypes.c_uint32
    mm.waveInPrepareHeader.argtypes = [ctypes.c_void_p, ctypes.POINTER(_NicholasWaveHeader), ctypes.c_uint32]
    mm.waveInPrepareHeader.restype = ctypes.c_uint32
    mm.waveInUnprepareHeader.argtypes = mm.waveInPrepareHeader.argtypes
    mm.waveInUnprepareHeader.restype = ctypes.c_uint32
    mm.waveInAddBuffer.argtypes = mm.waveInPrepareHeader.argtypes
    mm.waveInAddBuffer.restype = ctypes.c_uint32
    mm.waveInStart.argtypes = [ctypes.c_void_p]
    mm.waveInStart.restype = ctypes.c_uint32
    mm.waveInReset.argtypes = [ctypes.c_void_p]
    mm.waveInReset.restype = ctypes.c_uint32
    mm.waveInClose.argtypes = [ctypes.c_void_p]
    mm.waveInClose.restype = ctypes.c_uint32

    event = kernel.CreateEventW(None, False, False, None)
    if not event:
        raise OSError("Не удалось создать событие записи")
    device = ctypes.c_void_p()
    rate = 0
    headers = []
    try:
        for hz in (16000, 44100, 48000):
            fmt = _NicholasWaveFormat(1, 1, hz, hz * 2, 2, 16, 0)
            rc = mm.waveInOpen(ctypes.byref(device), 0xFFFFFFFF, ctypes.byref(fmt),
                               event, 0, 0x00050000)
            if rc == 0:
                rate = hz
                break
        if not rate:
            raise OSError("Микрофон недоступен или доступ запрещён в настройках Windows")
        size = (rate // (10 if on_chunk is not None else 4)) * 2
        for _ in range(6 if on_chunk is not None else 4):
            buffer = ctypes.create_string_buffer(size)
            hdr = _NicholasWaveHeader()
            hdr.lpData = ctypes.addressof(buffer)
            hdr.dwBufferLength = size
            rc = mm.waveInPrepareHeader(device, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if rc != 0:
                raise OSError(f"Подготовка микрофона: код {rc}")
            headers.append((hdr, buffer))
            rc = mm.waveInAddBuffer(device, ctypes.byref(hdr), ctypes.sizeof(hdr))
            if rc != 0:
                raise OSError(f"Буфер микрофона: код {rc}")
        rc = mm.waveInStart(device)
        if rc != 0:
            raise OSError(f"Запуск микрофона: код {rc}")
        chunks = []
        begin = time.monotonic()
        last_speech = None
        audio_seconds = 0.0
        voiced_seconds = 0.0
        fast_wake = False
        noise_floor = 65.0
        while not stop.is_set() and time.monotonic() - begin < 20.0:
            kernel.WaitForSingleObject(event, 50 if on_chunk is not None else 100)
            for hdr, _buffer in headers:
                if not (hdr.dwFlags & 0x00000001):
                    continue
                if hdr.dwBytesRecorded:
                    samples = ctypes.string_at(hdr.lpData, hdr.dwBytesRecorded)
                    chunks.append(samples)
                    audio_seconds += len(samples) / (rate * 2)
                    values = array_mod.array("h")
                    values.frombytes(samples[:len(samples) & ~1])
                    subsample = values[::16]
                    power = (sum(sample * sample for sample in subsample)
                             / max(1, len(subsample))) ** 0.5
                    wake_signal = (on_chunk(nicholas_boost_quiet_pcm(
                        samples, power, sensitivity), rate)
                        if on_chunk is not None else False)
                    verified_audio = False
                    quick_signal = wake_signal
                    if isinstance(wake_signal, tuple) and len(wake_signal) == 2:
                        verified_audio, quick_signal = wake_signal
                    if quick_signal:
                        fast_wake = True
                    threshold = nicholas_voice_threshold(noise_floor, sensitivity)
                    if power > threshold or verified_audio:
                        last_speech = audio_seconds
                        voiced_seconds += len(samples) / (rate * 2)
                    else:
                        noise_floor = 0.96 * noise_floor + 0.04 * power
                rc = mm.waveInAddBuffer(device, ctypes.byref(hdr), ctypes.sizeof(hdr))
                if rc != 0:
                    raise OSError(f"Продолжение записи: код {rc}")
            elapsed = time.monotonic() - begin
            if nicholas_speech_endpoint(0.0, last_speech, audio_seconds, quick=fast_wake):
                break
            if last_speech is None and elapsed > 3.5:
                return b""
        if last_speech is None and not stop.is_set():
            return b""
        if on_chunk is None and not nicholas_has_enough_voiced_audio(voiced_seconds):
            return b""
        raw = b"".join(chunks)
        if len(raw) < rate * 2 * 0.3:
            return b""
        return _nicholas_wav_bytes(raw, rate)
    finally:
        if device.value:
            mm.waveInReset(device)
            for hdr, _buf in headers:
                mm.waveInUnprepareHeader(device, ctypes.byref(hdr), ctypes.sizeof(hdr))
            mm.waveInClose(device)
        kernel.CloseHandle(event)



#НП: Локальный детектор имени; запись передаётся NPCore только после распознавания «Николас».
NICHOLAS_VOICE_DIR = SCRIPT_PATH.parent / "NicholasVoice"
NICHOLAS_VOSK_MODEL = "vosk-model-small-ru-0.22"
NICHOLAS_VOSK_URL = "https://alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip"
NICHOLAS_VOSK_MIRRORS = (
    ("Alpha Cephei", NICHOLAS_VOSK_URL),
    ("Hugging Face / Rhasspy",
     "https://huggingface.co/rhasspy/vosk-models/resolve/e7ac2109d134b5f2404ba95389b2fb51916d4cab/ru/vosk-model-small-ru-0.22.zip"),
)
NICHOLAS_VOSK_SHA256 = "961d5ff98a17f4aa6de69864d0aa71fa5bac682301d2b5d17a3f24c5c99a46d4"


def contains_nicholas_wake(phrase: str) -> bool:
    if not isinstance(phrase, str):
        return False
    normalized = phrase.casefold().replace("ё", "е").strip()
    return bool(re.match(
        r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)(?!\w)",
        normalized,
    ))


def nicholas_repeated_nick_verified(phrase: str, words) -> bool:
    """Повторное «Ник, Ник, команда»: независимая проверка обоих обращений.

    Одиночное «Ник» по-прежнему требует прежнего высокого порога уверенности.
    """
    if not isinstance(words, list) or len(words) < 3:
        return False
    tokens = re.findall(r"[а-яёa-z0-9]+", str(phrase).casefold().replace("ё", "е"))
    if len(tokens) < 3 or tokens[:2] != ["ник", "ник"]:
        return False
    command = remaining_nicholas_command(phrase)
    if not command or re.fullmatch(r"(?:ник|николас)[\s,!.?]*", command.casefold()):
        return False
    recognized = []
    for entry in words[:3]:
        if not isinstance(entry, dict):
            return False
        word = str(entry.get("word") or "").casefold().replace("ё", "е")
        conf = entry.get("conf")
        start, end = entry.get("start"), entry.get("end")
        if (type(conf) not in (int, float) or not math.isfinite(conf)
                or type(start) not in (int, float) or not math.isfinite(start)
                or type(end) not in (int, float) or not math.isfinite(end)
                or not 0.0 <= start < end):
            return False
        recognized.append((word, conf, start, end))
    first, second, action = recognized
    if first[0] != "ник" or second[0] != "ник":
        return False
    if not (0.85 <= first[1] <= 1.0 and 0.85 <= second[1] <= 1.0
            and 0.90 <= action[1] <= 1.0):
        return False
    if not (0.14 <= first[3] - first[2] <= 1.8
            and 0.14 <= second[3] - second[2] <= 1.8
            and 0 <= second[2] - first[3] <= 1.0
            and 0 <= action[2] - second[3] <= 1.8):
        return False
    command_tokens = re.findall(r"[а-яёa-z0-9]+", command.casefold().replace("ё", "е"))
    return bool(command_tokens and action[0] == command_tokens[0]
                and action[0] not in ("ник", "николас"))


def verified_nicholas_wake(phrase: str, words, *, min_confidence: float = 0.86) -> bool:
    if not contains_nicholas_wake(phrase) or not isinstance(words, list):
        return False
    tokens = re.findall(r"[а-яёa-z0-9]+", phrase.casefold().replace("ё", "е"))
    if tokens[:2] == ["ник", "ник"]:
        return nicholas_repeated_nick_verified(phrase, words)
    match = re.match(
        r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(николас|ник)(?!\w)",
        phrase.casefold().replace("ё", "е").strip(),
    )
    if match is None:
        return False
    for index, entry in enumerate(words[:3]):
        if not isinstance(entry, dict):
            return False
        word = str(entry.get("word") or "").casefold().replace("ё", "е").strip(".,!?;:")
        if index == 0 and word in ("эй", "слушай"):
            continue
        if word != match.group(1):
            return False
        confidence = entry.get("conf")
        start = entry.get("start")
        end = entry.get("end")
        return (
            type(confidence) in (int, float)
            and type(start) in (int, float)
            and type(end) in (int, float)
            and math.isfinite(confidence)
            and math.isfinite(start)
            and math.isfinite(end)
            and (max(min_confidence, 0.98 if not remaining_nicholas_command(phrase) else 0.96)
                 if word == "ник" else min_confidence) <= confidence <= 1.0
            and 0.0 <= start < end
            and 0.14 <= end - start <= 1.8
        )
    return False


def nicholas_partial_command_ready(phrase: str, words) -> bool:
    command = remaining_nicholas_command(phrase)
    if not command or not isinstance(words, list):
        return False
    tokens = re.findall(r"[a-zа-яё0-9]+", command.casefold().replace("ё", "е"))
    if not tokens:
        return False
    for index, entry in enumerate(words):
        if not isinstance(entry, dict):
            continue
        normalized = str(entry.get("word") or "").casefold().replace("ё", "е")
        if normalized not in ("николас", "ник"):
            continue
        next_index = index + 1
        if (normalized == "ник" and next_index < len(words)
                and isinstance(words[next_index], dict)
                and str(words[next_index].get("word") or "").casefold() == "ник"):
            next_index += 1
        if next_index >= len(words):
            return False
        next_word = words[next_index]
        if not isinstance(next_word, dict):
            return False
        next_text = str(next_word.get("word") or "").casefold().replace("ё", "е")
        confidence = next_word.get("conf")
        start, end = next_word.get("start"), next_word.get("end")
        wake_end = entry.get("end")
        return (
            type(wake_end) in (int, float)
            and math.isfinite(wake_end)
            and type(start) in (int, float)
            and math.isfinite(start)
            and 0.0 <= start - wake_end <= 1.8
            and next_text == tokens[0]
            and type(confidence) in (int, float)
            and math.isfinite(confidence)
            and confidence >= (0.90 if normalized == "ник" else 0.85)
            and type(start) in (int, float)
            and type(end) in (int, float)
            and math.isfinite(start)
            and math.isfinite(end)
            and 0.0 <= start < end
        )
    return False


class WakeWordEvidence:
    def __init__(self):
        self.hits = 0
        self.first_at = None
        self.confirmed = False

    def observe(self, heard: bool, now: float, *, final: bool = False) -> bool:
        if self.confirmed:
            return False
        if not heard:
            self.hits = 0
            self.first_at = None
            return False
        if self.first_at is None:
            self.first_at = now
        self.hits += 1
        if final or (self.hits >= 3 and now - self.first_at >= 0.18):
            self.confirmed = True
            return True
        return False


def nicholas_wake_stream_result(recognizer, pcm: bytes) -> tuple[dict | None, bool]:
    if recognizer.AcceptWaveform(pcm):
        result = json.loads(recognizer.Result())
        final_phrase = str(result.get("text") or "")
        minimum = 0.95 if not remaining_nicholas_command(final_phrase) else 0.90
        return result, verified_nicholas_wake(
            final_phrase, result.get("result"), min_confidence=minimum
        )
    partial = json.loads(recognizer.PartialResult())
    return None, verified_nicholas_wake(
        str(partial.get("partial") or ""),
        partial.get("partial_result"),
        min_confidence=0.94,
    )


def remaining_nicholas_command(phrase: str) -> str:
    if not isinstance(phrase, str):
        return ""
    match = re.match(
        r"^\s*(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)(?!\w)",
        phrase.casefold().replace("ё", "е"),
    )
    if not match:
        return ""
    command = phrase[match.end():].lstrip(" ,:;.!?-—")
    # Vosk иногда повторяет краткое wake-слово. Не превращаем второй «Ник»
    # в часть команды, но допускаем только одно повторение в начале.
    duplicate = re.match(r"^(?:ник|николас)(?!\w)[\s,!:;.\-—]*", command.casefold().replace("ё", "е"))
    if duplicate:
        command = command[duplicate.end():].lstrip(" ,:;.!?-—")
    return command


def nicholas_quick_local_phrase(phrase: str) -> bool:
    if not contains_nicholas_wake(phrase):
        return False
    command = remaining_nicholas_command(phrase)
    if not command:
        return False
    action = parse_windows_pc_command(command)
    return ((action in WINDOWS_PC_TITLES and action not in WINDOWS_PC_CONFIRM)
            or requested_window_close_target(command) is not None
            or requested_named_window_action(command) is not None)


def trim_nicholas_wake_audio(wav: bytes, words: list[dict]) -> bytes:
    """Возвращает WAV строго после окончания слова активации, без предыстории."""
    import io
    import wave

    if not wav or not isinstance(words, list):
        return b""
    wake_end = None
    for entry in words:
        if not isinstance(entry, dict):
            continue
        word = str(entry.get("word") or "").casefold().replace("ё", "е").strip(".,!?")
        if word not in ("николас", "ник", "никола", "николай"):
            continue
        timestamp = entry.get("end")
        if isinstance(timestamp, (int, float)) and math.isfinite(timestamp) and timestamp >= 0:
            wake_end = float(timestamp)
        break
    if wake_end is None:
        return b""
    try:
        with wave.open(io.BytesIO(wav), "rb") as source:
            if source.getnchannels() != 1 or source.getsampwidth() != 2:
                return b""
            rate = source.getframerate()
            total_frames = source.getnframes()
            start = math.ceil(wake_end * rate)
            if start < 0 or start >= total_frames:
                return b""
            source.setpos(start)
            pcm = source.readframes(total_frames - start)
            if len(pcm) < int(rate * 0.12) * 2:
                return b""
            output = io.BytesIO()
            with wave.open(output, "wb") as target:
                target.setnchannels(1)
                target.setsampwidth(2)
                target.setframerate(rate)
                target.writeframes(pcm)
            return output.getvalue()
    except (OSError, EOFError, ValueError, wave.Error):
        return b""


def wake_assets_present() -> bool:
    root = NICHOLAS_VOICE_DIR
    return ((root / "vendor" / "vosk" / "__init__.py").is_file()
            and (root / NICHOLAS_VOSK_MODEL / "am" / "final.mdl").is_file())


def download_nicholas_wake_model(archive: Path) -> str:
    """Два проверенных источника; повторные попытки и контроль SHA-256 архива."""
    failures = []
    archive = Path(archive)
    for source, url in NICHOLAS_VOSK_MIRRORS:
        for attempt in range(2):
            digest = hashlib.sha256()
            total = 0
            try:
                request = urllib.request.Request(
                    url, headers={"User-Agent": "Nicholas-Voice/1.1", "Accept": "application/zip"})
                with urllib.request.urlopen(request, timeout=40) as reply, archive.open("wb") as output:
                    while True:
                        block = reply.read(1024 * 1024)
                        if not block:
                            break
                        total += len(block)
                        if total > 100 * 1024 * 1024:
                            raise ValueError("Загружаемый архив превышает 100 МБ")
                        output.write(block)
                        digest.update(block)
                if digest.hexdigest() != NICHOLAS_VOSK_SHA256:
                    raise ValueError("Контрольная сумма модели не совпала")
                return source
            except (OSError, ValueError, EOFError) as exc:
                archive.unlink(missing_ok=True)
                failures.append(f"{source} (попытка {attempt + 1}): {type(exc).__name__}: {exc}")
                if attempt == 0:
                    time.sleep(1)
    raise RuntimeError(
        "Не удалось скачать русскую модель распознавания ни из одного источника. "
        "Проверь доступ к alphacephei.com и huggingface.co.\n"
        + "\n".join(failures[-4:]))


def install_nicholas_wake_assets() -> None:
    """Отдельный локальный набор Vosk рядом с Nicholas.py, без прав администратора."""
    import tempfile
    import zipfile

    if not IS_WIN:
        raise RuntimeError("Локальная установка Vosk поддерживается в Windows")
    if wake_assets_present():
        return
    root = NICHOLAS_VOICE_DIR
    if root.exists():
        raise RuntimeError("Папка NicholasVoice уже существует, но неполная. Сохрани её копию и удали вручную.")
    stage = Path(tempfile.mkdtemp(prefix=".NicholasVoice-", dir=str(SCRIPT_PATH.parent)))
    try:
        vendor = stage / "vendor"
        vendor.mkdir(parents=True)
        command = [sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                   "--no-input", "--target", str(vendor), "vosk==0.3.45"]
        done = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, timeout=240,
                              creationflags=CREATE_NO_WINDOW)
        if done.returncode or not (vendor / "vosk" / "__init__.py").is_file():
            raise RuntimeError("Не удалось установить локальный Vosk. Проверь pip в Runtime: "
                               + done.stdout.decode("utf-8", "replace")[-500:])
        archive = stage / "model.zip"
        download_nicholas_wake_model(archive)
        with zipfile.ZipFile(archive) as package:
            files = package.infolist()
            if not files or sum(it.file_size for it in files) > 350 * 1024 * 1024:
                raise ValueError("Некорректный архив модели")
            prefix = NICHOLAS_VOSK_MODEL + "/"
            for item in files:
                entry = item.filename
                if (not entry.startswith(prefix) or ".." in Path(entry).parts or
                        entry.startswith("/") or (item.external_attr >> 16) & 0o170000 == 0o120000):
                    raise ValueError("Небезопасный архив модели")
            package.extractall(stage)
        archive.unlink(missing_ok=True)
        if not (stage / NICHOLAS_VOSK_MODEL / "am" / "final.mdl").is_file():
            raise ValueError("В архиве отсутствуют файлы модели")
        os.replace(stage, root)
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


class NicholasWakeListener(QObject):
    #НП: Qt-сигналы передают результат из отдельного потока только в основной GUI.
    acknowledged = Signal()
    recording_finished = Signal()
    detected = Signal(object, str)
    notice = Signal(str)
    installed = Signal(str)
    healthy = Signal()
    observed = Signal(bool)
    rejected = Signal(str)
    progress = Signal(str)

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.status = "Не запущено"
        self.worker = None
        self._model = None
        self.stop_event = threading.Event()
        self.paused = False
        self.failed = False
        self.installing = False
        self._fails = 0
        self._retry_at = 0.0
        self.capture_count = 0
        self.wake_count = 0
        self.last_capture_at = 0.0
        self.last_wake_at = 0.0
        self.last_recognized_phrase = ""
        self.last_user_phrase = ""
        self.last_voice_feedback = "Голосовых команд ещё не было"
        self.last_voice_feedback_at = 0.0
        self.last_audio_capture_ms = None
        self.last_vosk_finalize_ms = None
        self.last_window_action_ms = None
        self.last_wake_ack_at = 0.0
        self.last_wake_ack_phrase = ""
        self.last_wake_ack_origin = "Нет"
        self.last_wake_progress_at = 0.0
        self._last_wake_command_progress = ""
        self.observed.connect(self._on_observed)
        self.installed.connect(self._installed)
        self.healthy.connect(self._reset_failures)

    def set_status(self, status: str):
        self.status = status

    def _on_observed(self, detected: bool):
        self.capture_count += 1
        self.last_capture_at = time.time()
        if detected:
            self.wake_count += 1
            self.last_wake_at = self.last_capture_at

    def _reset_failures(self):
        self._fails = 0
        self._retry_at = 0.0
        self.failed = False

    def stop(self):
        self.stop_event.set()

    def pause(self):
        self.paused = True
        self.stop()

    def resume(self):
        if not self.app.state.get("voice_control_enabled", True):
            self.pause()
            self.set_status("Голосовое управление выключено")
            return
        self.paused = False
        QTimer.singleShot(50, self.refresh)

    def refresh(self):
        if not self.app.state.get("voice_control_enabled", True):
            self.stop()
            self.set_status("Голосовое управление выключено")
            return
        chat = self.app._npcore_chat
        chat_recording = (chat is not None and chat.isVisible()
                          and (chat._voice_auto or chat._voice_running))
        if (self.app._quitting or self.paused or
                not self.app.state.get("voice_control_enabled", True) or
                not self.app.state.get("wake_by_name", True) or chat_recording):
            self.stop()
            if not self.app.state.get("wake_by_name", True):
                self.set_status("Выключено")
            return
        microphone = getattr(chat, "microphone", None) if chat is not None else None
        microphone_worker = getattr(microphone, "worker", None)
        if microphone_worker is not None and microphone_worker.is_alive():
            self.stop()
            self.set_status("Ожидаю освобождения микрофона")
            QTimer.singleShot(100, self.refresh)
            return
        if self.failed or self.installing or time.monotonic() < self._retry_at:
            return
        if not wake_assets_present():
            self.set_status("Нужна локальная модель")
            return
        if self.worker is not None and self.worker.is_alive():
            QTimer.singleShot(100, self.refresh)
            return
        self.stop_event = threading.Event()
        stop = self.stop_event
        self.worker = threading.Thread(target=self._listen, args=(stop,),
                                       name="nicholas-wake-listener", daemon=True)
        self.set_status("Ожидаю обращения «Николас» или «Ник»")
        self.worker.start()

    def _listen(self, stop):
        if stop.is_set() or not self.app.state.get("voice_control_enabled", True):
            return
        try:
            vendor = str(NICHOLAS_VOICE_DIR / "vendor")
            if vendor not in sys.path:
                sys.path.insert(0, vendor)
            from vosk import KaldiRecognizer, Model, SetLogLevel
            SetLogLevel(-1)
            model = self._model
            if model is None:
                model = Model(str(NICHOLAS_VOICE_DIR / NICHOLAS_VOSK_MODEL))
                self._model = model
            while not stop.is_set() and self.app.state.get("voice_control_enabled", True):
                recognizer = None
                segments = []
                words = []
                early_ack = False
                last_heard_phrase = ""
                evidence = WakeWordEvidence()
                self._last_wake_command_progress = ""
                last_ui_progress_at = 0.0

                def process_audio_chunk(pcm, rate):
                    nonlocal recognizer, early_ack, last_heard_phrase, last_ui_progress_at
                    if recognizer is None:
                        recognizer = KaldiRecognizer(model, rate)
                        recognizer.SetWords(True)
                        recognizer.SetPartialWords(True)
                    result, heard_name = nicholas_wake_stream_result(recognizer, pcm)
                    if result is not None:
                        segments.append(str(result.get("text") or ""))
                        words.extend(result.get("result") or [])
                    partial_info = (None if result is not None
                                    else json.loads(recognizer.PartialResult()))
                    partial = ("" if partial_info is None
                               else str(partial_info.get("partial") or ""))
                    phrase_now = " ".join((*segments, partial)).strip()
                    new_speech = bool(phrase_now and phrase_now != last_heard_phrase)
                    last_heard_phrase = phrase_now
                    partial_ready = (
                        result is not None
                        or nicholas_partial_command_ready(
                            partial, (partial_info or {}).get("partial_result")
                        )
                    )
                    if evidence.observe(
                            heard_name and partial_ready, time.monotonic(),
                            final=result is not None):
                        early_ack = True
                        self.last_wake_ack_phrase = phrase_now[:180]
                        self.last_wake_ack_origin = (
                            "Итоговый результат Vosk" if result is not None
                            else "Имя и подтверждённое слово команды"
                        )
                        self.acknowledged.emit()
                    if not early_ack:
                        return False
                    progress_command = remaining_nicholas_command(phrase_now)
                    if progress_command and progress_command != self._last_wake_command_progress:
                        self._last_wake_command_progress = progress_command
                        self.last_wake_progress_at = time.monotonic()
                        if self.last_wake_progress_at - last_ui_progress_at >= 0.55:
                            last_ui_progress_at = self.last_wake_progress_at
                            self.progress.emit(progress_command[:150])
                    return new_speech, nicholas_quick_local_phrase(phrase_now)

                capture_started = time.perf_counter()
                try:
                    wav = _nicholas_record_microphone(
                        stop, self.app.state.get("mic_sensitivity", "normal"),
                        on_chunk=process_audio_chunk
                    )
                finally:
                    self.last_audio_capture_ms = round(
                        (time.perf_counter() - capture_started) * 1000
                    )
                    if early_ack:
                        self.recording_finished.emit()
                if stop.is_set():
                    break
                if not wav or recognizer is None:
                    if early_ack and not stop.is_set():
                        self.rejected.emit("Речь закончилась, но звуковую команду определить не удалось")
                    continue
                finalize_started = time.perf_counter()
                final = json.loads(recognizer.FinalResult())
                segments.append(str(final.get("text") or ""))
                words.extend(final.get("result") or [])
                phrase = " ".join(segment for segment in segments if segment).strip()
                self.last_vosk_finalize_ms = round(
                    (time.perf_counter() - finalize_started) * 1000
                )
                self.last_recognized_phrase = phrase[:180] if phrase else "(речь не распознана)"
                final_minimum = 0.95 if not remaining_nicholas_command(phrase) else 0.90
                heard_name = verified_nicholas_wake(
                    phrase, words, min_confidence=final_minimum
                )
                self.observed.emit(heard_name)
                if not heard_name:
                    self.healthy.emit()
                    continue
                command_audio = trim_nicholas_wake_audio(wav, words)
                stop.set()
                self.detected.emit(command_audio, phrase)
                break
        except Exception as exc:
            if not stop.is_set():
                self.notice.emit("Ошибка голосовой активации: " + str(exc)[:160])

    def start_install(self):
        if self.installing:
            return
        self.pause()
        self.installing = True
        self.set_status("Устанавливаю локальную модель…")

        def job():
            try:
                install_nicholas_wake_assets()
                self.installed.emit("")
            except Exception as exc:
                self.installed.emit(str(exc))
        threading.Thread(target=job, daemon=True, name="nicholas-wake-install").start()

    def _installed(self, error):
        self.installing = False
        if error:
            self.failed = True
            self.set_status("Ошибка установки модели")
            russian_warning(None, "Николас · активация по имени",
                                "Не удалось завершить установку локальной модели.\n"
                                "Николас и NPCore продолжают работать как обычно.\n\n"
                                + str(error)[:2400] + "\n\n"
                                "Повторить: Настройки Николаса → Поведение → Установить локальную модель…")
        else:
            self._reset_failures()
            self.set_status("Модель установлена")
            if self.app.state.get("voice_control_enabled", True):
                self.resume()
                russian_information(None, "Николас · активация по имени",
                                        "Локальное распознавание готово. Можно сказать «Николас, ...» или «Ник, ...».")



class NicholasMicrophone(QObject):
    finished = Signal(int, object, object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.serial = 0
        self.worker = None
        self.stop_event = None
        self.discard = False

    def start(self) -> bool:
        if self.worker is not None and self.worker.is_alive():
            return False
        self.serial += 1
        serial = self.serial
        self.discard = False
        self.stop_event = threading.Event()
        stop = self.stop_event

        def record():
            try:
                raw = _nicholas_record_microphone(stop)
                problem = None
            except Exception as exc:
                raw, problem = None, str(exc)
            self.finished.emit(serial, raw, problem)

        self.worker = threading.Thread(target=record, name="nicholas-microphone", daemon=True)
        self.worker.start()
        return True

    def stop(self, *, cancel=False):
        if cancel:
            self.discard = True
        if self.stop_event is not None:
            self.stop_event.set()


_RU_UNITS = {
    "один": 1, "одна": 1, "одно": 1, "два": 2, "две": 2, "три": 3,
    "четыре": 4, "пять": 5, "шесть": 6, "семь": 7, "восемь": 8, "девять": 9,
    "десять": 10, "одиннадцать": 11, "двенадцать": 12,
    "тринадцать": 13, "четырнадцать": 14, "пятнадцать": 15,
    "шестнадцать": 16, "семнадцать": 17, "восемнадцать": 18,
    "девятнадцать": 19,
}
_RU_TENS = {"двадцать": 20, "тридцать": 30, "сорок": 40, "пятьдесят": 50,
            "шестьдесят": 60, "семьдесят": 70, "восемьдесят": 80, "девяносто": 90}
_RU_HUNDREDS = {"сто": 100, "двести": 200, "триста": 300, "четыреста": 400,
                "пятьсот": 500, "шестьсот": 600, "семьсот": 700,
                "восемьсот": 800, "девятьсот": 900}


def _spoken_number(tail):
    found = re.match(r"\s*([1-9]\d{0,8})(?!\d)", tail)
    if found:
        return int(found.group(1))
    result, previous_rank, count, previous_value = 0, 4, 0, 0
    for token in re.findall(r"[а-я]+", tail)[:4]:
        if token in _RU_HUNDREDS:
            rank, value = 3, _RU_HUNDREDS[token]
        elif token in _RU_TENS:
            rank, value = 2, _RU_TENS[token]
        elif token in _RU_UNITS:
            rank, value = 1, _RU_UNITS[token]
        else:
            break
        if rank >= previous_rank or (previous_rank == 2 and value >= 10):
            return None
        previous_rank, previous_value = rank, value
        result += value
        count += 1
    return result if count and result > 0 else None


def parse_delete_command(text):
    """Delete only an explicitly named record with a spoken or numeric id."""
    if not isinstance(text, str) or len(text) > 1400:
        return None
    phrase = " ".join(text.casefold().replace("ё", "е").split())
    if not re.search(r"(?<!\w)(?:удали|удалить|удалите|удаляем|сотри|стереть|убери|убрать)(?!\w)", phrase):
        return None
    label = re.search(r"(?<!\w)(?P<kind>напоминани[еяю]|заметк[уаие]|задач[уаие]|пункт[а]?)(?!\w)", phrase)
    if not label:
        return None
    section = ("reminders" if label.group("kind").startswith("напоминан") else
               "notes" if label.group("kind").startswith("замет") else
               "tasks" if label.group("kind").startswith("задач") else "shared")
    tail = phrase[label.end():]
    tail = re.sub(r"^\s*(?:под\s+)?номер(?:ом|а)?\b\s*|^\s*[№#]\s*", "", tail)
    rid = _spoken_number(tail)
    if rid is None:
        return None
    result = {"intent": "record_delete", "section": section, "id": rid}
    if section == "shared":
        marker = re.search(r"(?:в|из)\s+(?:общ(?:ем|его|ий)\s+)?списк[аеу]\b", phrase[label.end():])
        if not marker:
            return None
        tail = phrase[label.end() + marker.end():]
        tail = re.sub(r"^\s*(?:под\s+)?номер(?:ом|а)?\b\s*|^\s*[№#]\s*", "", tail)
        list_id = _spoken_number(tail)
        if list_id is None:
            return None
        result["list_id"] = list_id
    return result

def format_nicholas_chat(text: str) -> str:
    """Представить ответ ИИ как читаемый текст, в том числе Markdown-таблицы."""
    import re as _re

    def plain(value):
        value = _re.sub(r"\*\*(.*?)\*\*", r"\1", value)
        value = _re.sub(r"(?<!\*)`([^`]+)`", r"\1", value)
        return value.strip()

    def cells(line):
        return [plain(p) for p in line.strip().strip("|").split("|")]

    def separator(line):
        return bool(_re.fullmatch(r"\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*", line))

    lines = text.splitlines()
    rendered = []
    i = 0
    while i < len(lines):
        if i + 1 < len(lines) and "|" in lines[i] and separator(lines[i + 1]):
            headers = cells(lines[i])
            i += 2
            while i < len(lines) and "|" in lines[i] and lines[i].strip().startswith("|"):
                values = cells(lines[i])
                if len(values) != len(headers):
                    rendered.append(plain(lines[i]))
                    i += 1
                    continue
                rendered.append("")
                first = values[0].lstrip("#№ ")
                rendered.append(("№" + first) if headers[0].casefold() in ("id", "№", "номер") and first.isdecimal() else (headers[0] + ": " + values[0]))
                for label, value in zip(headers[1:], values[1:]):
                    if value:
                        rendered.append(label + ": " + value)
                i += 1
            continue
        line = lines[i]
        line = _re.sub(r"^\s*#{1,6}\s+", "", line)
        rendered.append(plain(line))
        i += 1
    return "\n".join(rendered).strip()


#НП: Встроенные команды Windows распознаются строго по белому списку фраз.
WINDOWS_PC_PHRASES = {
    "shutdown": (
        "выключи комп", "выключи компьютер", "выключи пк", "выключи ноутбук",
        "выключи ноут", "выключи мой компьютер", "выключи мой пк",
        "выключи мой ноутбук", "выключай компьютер", "выключай пк",
        "выключи виндовс", "выключи windows", "выруби комп",
        "выруби компьютер", "выруби пк", "выруби ноутбук",
        "заверши работу компьютера", "заверши работу пк",
        "заверши работу windows", "заверши работу виндовс",
        "выключить компьютер", "выключить пк", "выключить ноутбук",
        "завершить работу компьютера", "завершить работу пк",
    ),
    "restart": (
        "перезагрузи комп", "перезагрузи компьютер", "перезагрузи пк",
        "перезагрузи ноутбук", "перезагрузи ноут",
        "перезагрузи мой компьютер", "перезагрузи мой пк",
        "перезагрузи windows", "перезагрузи виндовс",
        "перезапусти комп", "перезапусти компьютер", "перезапусти пк",
        "перезапусти ноутбук", "перезапусти windows", "перезапусти виндовс",
        "перезагрузка компьютера", "перезагрузка пк",
        "перезагрузить компьютер", "перезагрузить пк",
    ),
    "lock": (
        "заблокируй комп", "заблокируй компьютер", "заблокируй пк",
        "заблокируй ноутбук", "заблокируй экран",
        "заблокируй виндовс", "заблокируй windows",
        "заблокируй рабочий стол", "блокируй экран",
        "заблокировать экран", "заблокировать компьютер",
        "блокировка экрана",
    ),
    "sleep": (
        "усыпи комп", "усыпи компьютер", "усыпи пк", "усыпи ноутбук",
        "отправь компьютер спать", "отправь пк спать",
        "отправь ноутбук спать", "переведи компьютер в спящий режим",
        "переведи пк в спящий режим", "переведи ноутбук в спящий режим",
        "переведи в спящий режим", "включи спящий режим",
        "спящий режим",
    ),
    "volume_up": (
        "сделай громче", "сделай звук громче", "сделай погромче",
        "прибавь звук", "прибавь громкость", "прибавь громкости",
        "увеличь громкость", "увеличь звук", "звук погромче", "громче",
    ),
    "volume_down": (
        "сделай тише", "сделай звук тише", "сделай потише",
        "убавь звук", "убавь громкость", "убавь громкости",
        "уменьши громкость", "уменьши звук", "звук потише", "тише",
    ),
    "volume_toggle": (
        "переключи звук", "переключи режим без звука",
        "переключи беззвучный режим", "переключи режим тишины",
    ),
    "calculator": (
        "открой калькулятор", "запусти калькулятор",
        "включи калькулятор", "покажи калькулятор",
        "открыть калькулятор", "запустить калькулятор", "включить калькулятор",
    ),
    "notepad": (
        "открой блокнот", "запусти блокнот",
        "включи блокнот", "покажи блокнот", "открыть блокнот",
    ),
    "explorer": (
        "открой проводник", "запусти проводник", "открыть проводник",
        "открой файловый менеджер", "открой папки",
    ),
    "taskmgr": (
        "открой диспетчер задач", "запусти диспетчер задач",
        "покажи диспетчер задач", "открой диспетчер процессов",
    ),
    "terminal": (
        "открой командную строку", "запусти командную строку",
        "открыть командную строку", "запустить командную строку",
        "открой cmd", "запусти cmd", "открой консоль",
        "открой терминал", "запусти терминал",
    ),
    "desktop": (
        "покажи рабочий стол", "сверни все окна",
        "сверни окна", "отобрази рабочий стол",
        "перейди на рабочий стол",
    ),
    "settings": (
        "открой настройки виндовс", "открой настройки windows",
        "покажи настройки windows", "открой параметры windows",
        "открой параметры виндовс", "открой параметры системы",
        "открой настройки компьютера",
    ),
    "window_minimize": (
        "сверни", "сверни же", "скрой", "скрой же", "сокрой",
        "сверни текущее окно", "сверни активное окно", "сверни последнее окно",
        "сверни открытое окно", "сверни окно", "сверни это окно", "убери это окно",
        "минимизируй окно", "убери окно с экрана", "спрячь текущее окно", "сверни программу",
    ),
    "window_close": (
        "закрой активное окно", "закрой текущее окно", "закрой открытое окно",
        "закрой это окно", "закрой окно", "закрыть активное окно",
        "закрыть текущее окно", "закрыть окно", "закрой программу",
    ),
    "window_maximize": (
        "разверни текущее окно", "разверни активное окно",
        "разверни последнее окно", "разверни это окно", "увеличь окно на весь экран", "сделай окно на весь экран",
    ),
    "window_restore": (
        "восстанови окно", "восстанови это окно", "верни обычный размер окна",
        "верни размер окна", "верни обычный вид окна",
    ),
    "focus_browser": (
        "переключись на браузер", "покажи браузер", "верни браузер",
        "перейди в браузер",
    ),
    "focus_code": (
        "переключись на vs code", "переключись в vs code",
        "покажи visual studio code", "переключись на visual studio code",
        "верни окно vs code", "выведи vs code на первый план",
    ),
    "focus_calculator": (
        "выведи калькулятор на первый план", "подними калькулятор на передний план",
        "переключись на калькулятор", "верни окно калькулятора",
    ),
    "focus_notepad": (
        "выведи блокнот на первый план", "подними блокнот на передний план",
        "переключись на блокнот", "верни окно блокнота",
    ),
    "focus_explorer": (
        "выведи проводник на первый план", "подними проводник на передний план",
        "переключись на проводник", "верни окно проводника",
    ),
    "focus_taskmgr": (
        "выведи диспетчер задач на первый план", "подними диспетчер задач на передний план",
        "переключись на диспетчер задач", "верни окно диспетчера задач",
    ),
    "focus_terminal": (
        "переключи на командную строку", "переключись на командную строку",
        "переключись в командную строку", "перейди в командную строку",
        "покажи командную строку", "верни командную строку",
        "переключи на терминал", "переключись на терминал",
        "переключись в терминал", "покажи терминал",
        "переключись на cmd", "переключи на cmd",
        "выведи терминал на первый план", "верни окно командной строки",
    ),
    "media_play_pause": (
        "поставь музыку на паузу", "поставь воспроизведение на паузу",
        "продолжи воспроизведение", "возобнови воспроизведение",
        "пауза", "плей пауза",
    ),
    "media_next": (
        "следующий трек", "следующая песня", "переключи трек",
        "включи следующий трек",
    ),
    "media_previous": (
        "предыдущий трек", "предыдущая песня",
        "включи предыдущий трек",
    ),
}
WINDOWS_PC_CONFIRM = {
    "shutdown": ("Выключение компьютера",
                 "Выключить Windows сейчас? Сначала сохрани документы. "
                 "Николас не будет принудительно закрывать приложения."),
    "restart": ("Перезагрузка компьютера",
                "Перезагрузить Windows сейчас? Сначала сохрани документы. "
                "Николас не будет принудительно закрывать приложения."),
    "sleep": ("Спящий режим", "Перевести компьютер в спящий режим сейчас?"),
    "lock": ("Блокировка Windows", "Заблокировать компьютер сейчас?"),
}
WINDOWS_PC_TITLES = {
    "shutdown": "Выключение Windows запрошено",
    "restart": "Перезагрузка Windows запрошена",
    "sleep": "Перевожу компьютер в спящий режим",
    "lock": "Компьютер заблокирован",
    "volume_up": "Сделал громче",
    "volume_down": "Сделал тише",
    "volume_toggle": "Переключил звук",
    "calculator": "Открыл калькулятор",
    "notepad": "Открыл блокнот",
    "explorer": "Открыл проводник",
    "taskmgr": "Открыл диспетчер задач",
    "terminal": "Открыл командную строку",
    "desktop": "Показал рабочий стол",
    "settings": "Открыл настройки Windows",
    "window_minimize": "Свернул окно приложения",
    "window_close": "Отправил запрос на закрытие окна",
    "window_maximize": "Развернул окно приложения",
    "window_restore": "Восстановил размер окна",
    "focus_browser": "Переключился на окно браузера",
    "focus_code": "Переключился на VS Code",
    "focus_calculator": "Вывел калькулятор на передний план",
    "focus_notepad": "Вывел блокнот на передний план",
    "focus_explorer": "Вывел проводник на передний план",
    "focus_taskmgr": "Вывел диспетчер задач на передний план",
    "focus_terminal": "Переключился на окно терминала",
    "media_play_pause": "Переключил паузу воспроизведения",
    "media_next": "Переключил на следующий трек",
    "media_previous": "Переключил на предыдущий трек",
}


def is_npcore_task_followup(text: str, focus) -> bool:
    """Уточнения о задачах всегда передаём в контекстный чат, а не в общий голосовой intent."""
    if not isinstance(text, str) or not isinstance(focus, dict) or focus.get("kind") != "tasks":
        return False
    phrase = " ".join(text.casefold().replace("ё", "е").split())
    if re.search(r"\bпросроченн\w*\b", phrase):
        return True
    if re.search(r"\b(?:перв\w*|втор\w*|треть\w*|трет\w*|четверт\w*|пят\w*|\d{1,2})\s+задач\w*\b", phrase):
        return True
    if re.search(r"\bнапомни\b.*\b(?:об\s+этом|про\s+это|об\s+этой\s+задаче)\b", phrase):
        return True
    return bool(focus.get("pending_day") and re.fullmatch(
        r"\s*в\s+\d{1,2}(?::[0-5]\d)?(?:\s+(?:утра|дня|вечера|ночи))?[.!?]?\s*",
        phrase,
    ))


def explicit_chrome_request(text: str) -> bool:
    if not parse_browser_open_intent(text):
        return False
    normalized = text.casefold().replace("ё", "е")
    return bool(re.search(r"\b(?:google chrome|гугл хром|кукол хром|хром)\b", normalized))


def open_nicholas_browser(text: str) -> str:
    if explicit_chrome_request(text):
        import winreg
        candidates = []
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, r"Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe") as key:
                    candidates.append(winreg.QueryValueEx(key, None)[0])
            except OSError:
                pass
        for name in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            root = os.environ.get(name)
            if root:
                candidates.append(str(Path(root) / "Google" / "Chrome" / "Application" / "chrome.exe"))
        for raw in candidates:
            path = Path(str(raw).strip('"'))
            if path.is_file() and not path.is_symlink() and path.name.casefold() == "chrome.exe":
                subprocess.Popen([str(path)], shell=False, cwd=str(path.parent),
                                 close_fds=True, creationflags=CREATE_NO_WINDOW)
                return "Открыл Google Chrome."
        return "Google Chrome не найден. Установи Chrome или укажи путь в разрешённых программах."
    import webbrowser
    return ("Открыл браузер по умолчанию." if webbrowser.open("about:blank") else
            "Не удалось открыть браузер по умолчанию.")


def parse_nicholas_web_search(text: str) -> str | None:
    """Строго распознаёт просьбу поиска, не перехватывая обычный разговор."""
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 320:
        return None
    phrase = text.strip()
    phrase = re.sub(
        r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*",
        "", phrase, flags=re.IGNORECASE,
    ).strip()
    phrase = re.sub(r"^пожалуйста\s*[,!:;.\-—]*\s*", "", phrase, flags=re.IGNORECASE)
    # Запрещаем составные команды и фразы с отложенным исполнением.
    if re.search(r"(?:\b(?:завтра|потом|не сейчас|а затем|после этого)\b|[;&\n\r])",
                 phrase.casefold().replace("ё", "е")):
        return None
    match = re.match(
        r"^(?:найди|найти|поищи|поищем|загугли|загуглить|"
        r"поищи\s+в\s+(?:интернете|сети)|найди\s+в\s+(?:интернете|сети)|"
        r"найди\s+информацию|поищи\s+информацию|"
        r"выполни\s+поиск|поиск)\b"
        r"\s*(?:пожалуйста\s+)?"
        r"(?:(?:в\s+интернете|в\s+сети|в\s+браузере|"
        r"информацию\s+про|информацию\s+о|"
        r"про|о|об|по\s+теме|на\s+тему|по\s+запросу)\s+)?"
        r"(.+)$",
        phrase, flags=re.IGNORECASE,
    )
    if match is None:
        return None
    query = match.group(1).strip(" \t.,!?;:«»\"'")
    if (not 2 <= len(query) <= 220 or
            re.fullmatch(r"(?:это|что|там|то|все|что-нибудь)", query, flags=re.IGNORECASE)):
        return None
    return query


def open_nicholas_web_search(query: str, *, opener=None) -> str:
    """Открывает HTTPS-поиск браузером ОС без выполнения команд оболочки."""
    if not isinstance(query, str) or not 2 <= len(query.strip()) <= 220:
        raise ValueError("Некорректный поисковый запрос")
    import urllib.parse
    import webbrowser
    url = "https://www.google.com/search?" + urllib.parse.urlencode({"q": query.strip()})
    if not (webbrowser.open(url, new=2) if opener is None else opener(url)):
        return "Не удалось открыть браузер по умолчанию."
    return "Ищу в интернете: «" + query.strip()[:150] + "»."


def parse_browser_open_intent(text: str) -> bool:
    if not isinstance(text, str) or not 0 < len(text) <= 150:
        return False
    phrase = text.casefold().replace("ё", "е").strip()
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = " ".join(phrase.split())
    return bool(re.fullmatch(
        r"(?:открой|открыть|откроем|запусти|запустить|включи)\s+"
        r"(?:мой\s+)?(?:браузер|google chrome|гугл хром|кукол хром|хром)",
        phrase,
    ))


def looks_like_windows_action_request(text: str) -> bool:
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 300:
        return False
    phrase = " ".join(text.casefold().replace("ё", "е").split())
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"^(?:пожалуйста[, ]*|ты можешь\s+|можешь\s+|будь добр\s+|будь добра\s+)", "", phrase)
    if re.search(r"^(?:как|почему|зачем|что|если|когда|не|можешь ли|умеешь ли)\b", phrase):
        return False
    if re.search(r"(?:\b(?:если|завтра|потом|не сейчас|и потом|а затем)\b|[«»\"]|;|&&)", phrase):
        return False
    return bool(re.match(
        r"^(?:включ\w*|выключ\w*|откр\w*|запуст\w*|закр\w*|"
        r"сверн\w*|разверн\w*|переключ\w*|покаж\w*|вывед\w*|"
        r"сделай|прибав\w*|убав\w*|увелич\w*|уменьш\w*|"
        r"перезагруз\w*|перезапуст\w*|заблокир\w*|убери|спрячь)"
        r"\s+\S+", phrase,
    ))


def looks_like_windows_intent(text: str) -> bool:
    """Предфильтр возможного локального действия, без воздействия на обычный чат."""
    if not isinstance(text, str) or not 0 < len(text.strip()) <= 300:
        return False
    return bool(re.search(
        r"\b(?:пк|комп\w*|ноут\w*|виндовс|windows|экран\w*|"
        r"громк\w*|звук\w*|тиш\w*|калькулятор\w*|блокнот\w*|"
        r"проводник\w*|диспетчер\w*|рабоч\w*\s+стол\w*|"
        r"параметр\w*|настройк\w*|приложени\w*|програм\w*|"
        r"откро\w*|открой|запуст\w*|выключ\w*|выруб\w*|"
        r"перезагруз\w*|перезапуст\w*|заблокир\w*|усып\w*|"
        r"сверн\w*|разверн\w*|восстанов\w*|закры\w*|спряч\w*|убери|прибав\w*|убав\w*|"
        r"(?:следующ\w*|предыдущ\w*)\s+(?:трек\w*|песн\w*)|"
        r"постав\w*\s+(?:на\s+)?пауз\w*|"
        r"(?:покаж\w*|верни\w*|вывед\w*|подним\w*)\s+(?:окно|браузер\w*|калькулятор\w*|блокнот\w*|проводник\w*))\b",
        text.casefold().replace("ё", "е"),
    ))


CUSTOM_VOICE_ACTIONS = {
    "calculator": "Открыть калькулятор",
    "notepad": "Открыть блокнот",
    "explorer": "Открыть проводник",
    "desktop": "Показать рабочий стол",
    "window_minimize": "Свернуть окно",
    "window_close": "Закрыть активное окно",
    "window_maximize": "Развернуть окно",
    "window_restore": "Восстановить окно",
    "taskmgr": "Открыть диспетчер задач",
    "terminal": "Открыть командную строку",
    "focus_terminal": "Переключиться в терминал",
    "settings": "Открыть параметры Windows",
    "volume_up": "Увеличить громкость",
    "volume_down": "Уменьшить громкость",
    "volume_toggle": "Включить или выключить звук",
    "focus_browser": "Переключиться на браузер",
    "focus_code": "Переключиться на VS Code",
    "media_play_pause": "Воспроизведение или пауза",
    "media_next": "Следующий трек",
    "media_previous": "Предыдущий трек",
}


def normalize_voice_aliases(entries) -> dict:
    if not isinstance(entries, dict):
        return {}
    result = {}
    for phrase, action in list(entries.items())[:30]:
        if not isinstance(phrase, str) or not isinstance(action, str):
            continue
        name = " ".join(phrase.casefold().replace("ё", "е").split())
        if (action in CUSTOM_VOICE_ACTIONS and 3 <= len(name) <= 48
                and re.fullmatch(r"[а-яa-z0-9 ]+", name)
                and name not in result):
            result[name] = action
    return result


def normalize_voice_macros(entries) -> dict:
    if not isinstance(entries, dict):
        return {}
    result = {}
    for name, steps in list(entries.items())[:12]:
        if not isinstance(name, str) or not isinstance(steps, list):
            continue
        phrase = " ".join(name.casefold().replace("ё", "е").split())
        if (not 3 <= len(phrase) <= 48 or
                not re.fullmatch(r"[а-яa-z0-9 ]+", phrase) or
                not 1 <= len(steps) <= 5 or
                any(not isinstance(item, str) or item not in CUSTOM_VOICE_ACTIONS for item in steps)):
            continue
        if phrase not in result and parse_windows_pc_command(phrase) is None:
            result[phrase] = steps[:]
    return result


def parse_windows_pc_command(text: str, aliases=None) -> str | None:
    """Распознаёт лишь самостоятельные команды Windows из явного белого списка."""
    if not isinstance(text, str) or len(text) > 130:
        return None
    phrase = text.strip().casefold().replace("ё", "е")
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = re.sub(r"\s+", " ", phrase).strip()
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра|пожалуйста можешь)\s+", "", phrase)
    phrase = re.sub(r"\b(?:пэ\s+ка|пэка|пека)\b", "пк", phrase)
    for action, variants in WINDOWS_PC_PHRASES.items():
        if phrase in variants:
            return action
    if phrase == "открою калькулятор":
        return "calculator"
    return normalize_voice_aliases(aliases).get(phrase) if aliases else None


WINDOWS_FOCUS_APPS = {
    "focus_browser": frozenset(("chrome.exe", "msedge.exe", "firefox.exe",
                                 "brave.exe", "opera.exe", "vivaldi.exe")),
    "focus_code": frozenset(("code.exe", "code - insiders.exe")),
    "focus_terminal": frozenset(("windowsterminal.exe", "cmd.exe", "powershell.exe",
                                  "pwsh.exe", "openconsole.exe", "conhost.exe")),
}


def select_windows_target(candidates, action):
    """Выбор по имени настоящего процесса, не по недоверенному заголовку окна."""
    allowed = WINDOWS_FOCUS_APPS.get(action)
    for candidate in candidates:
        hwnd, executable, title = candidate[:3]
        if type(hwnd) is not int or hwnd <= 0 or not isinstance(title, str) or not title.strip():
            continue
        if allowed is None or (isinstance(executable, str) and executable.casefold() in allowed):
            return hwnd
    return None


def available_windows_targets():
    """Только видимые верхнеуровневые окна других процессов, в системном Z-порядке."""
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    vp = ctypes.c_void_p
    enum_callback = ctypes.WINFUNCTYPE(ctypes.c_bool, vp, vp)
    u.EnumWindows.argtypes = [enum_callback, vp]
    u.EnumWindows.restype = ctypes.c_bool
    u.GetWindowThreadProcessId.argtypes = [vp, ctypes.POINTER(ctypes.c_uint32)]
    u.GetWindowThreadProcessId.restype = ctypes.c_uint32
    u.IsWindowVisible.argtypes = [vp]
    u.IsWindowVisible.restype = ctypes.c_bool
    u.GetWindowLongW.argtypes = [vp, ctypes.c_int]
    u.GetWindowLongW.restype = ctypes.c_long
    u.GetWindowTextLengthW.argtypes = [vp]
    u.GetWindowTextLengthW.restype = ctypes.c_int
    u.GetWindowTextW.argtypes = [vp, ctypes.c_wchar_p, ctypes.c_int]
    u.GetWindowTextW.restype = ctypes.c_int
    u.GetClassNameW.argtypes = [vp, ctypes.c_wchar_p, ctypes.c_int]
    u.GetClassNameW.restype = ctypes.c_int
    k.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    k.OpenProcess.restype = vp
    k.QueryFullProcessImageNameW.argtypes = [vp, ctypes.c_uint32,
                                              ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
    k.QueryFullProcessImageNameW.restype = ctypes.c_bool
    k.CloseHandle.argtypes = [vp]
    candidates = []
    my_pid = os.getpid()

    def collect(hwnd, ignored):
        try:
            if not u.IsWindowVisible(hwnd):
                return True
            ex_style = u.GetWindowLongW(hwnd, -20)
            length = u.GetWindowTextLengthW(hwnd)
            if not 0 < length < 1024:
                return True
            pid = ctypes.c_uint32()
            u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value or pid.value == my_pid:
                return True
            title = ctypes.create_unicode_buffer(length + 1)
            u.GetWindowTextW(hwnd, title, length + 1)
            if not title.value.strip():
                return True
            class_buffer = ctypes.create_unicode_buffer(256)
            window_class = (class_buffer.value if u.GetClassNameW(
                hwnd, class_buffer, len(class_buffer)) else "")
            if ex_style & (0x80 | 0x08000000):
                packaged_calculator = (
                    title.value.strip().casefold() in ("calculator", "калькулятор")
                    and window_class.casefold() in WINDOW_PACKAGED_CLASSES
                )
                if not packaged_calculator:
                    return True
            exe, image_path = "", ""
            process = k.OpenProcess(0x1000, 0, pid.value)
            if process:
                try:
                    path = ctypes.create_unicode_buffer(1024)
                    size = ctypes.c_uint32(len(path))
                    if k.QueryFullProcessImageNameW(process, 0, path, ctypes.byref(size)):
                        image_path = ntpath.normcase(path.value)
                        exe = ntpath.basename(path.value).casefold()
                finally:
                    k.CloseHandle(process)
            if exe in ("explorer.exe", "applicationframehost.exe") and title.value == "Program Manager":
                return True
            candidates.append((int(hwnd), exe, title.value, image_path, window_class))
        except (OSError, ValueError, AttributeError):
            pass
        return True

    if not u.EnumWindows(enum_callback(collect), None):
        raise OSError("Не удалось получить список окон Windows")
    known = {item[0] for item in candidates}
    u.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
    u.FindWindowW.restype = vp
    for window_class in ("WinUIDesktopWin32WindowClass", "ApplicationFrameWindow",
                         "Windows.UI.Core.CoreWindow"):
        for caption in ("Calculator", "Калькулятор"):
            handle = u.FindWindowW(window_class, caption)
            if handle and int(handle) not in known and u.IsWindowVisible(handle):
                candidates.append((int(handle), "", caption, "", window_class))
                known.add(int(handle))
    return candidates



def requested_window_focus_target(text: str):
    if not isinstance(text, str) or not 2 <= len(text.strip()) <= 150:
        return None
    phrase = text.casefold().replace("ё", "е").strip()
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = " ".join(phrase.split())
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра)\s+", "", phrase)
    patterns = (
        (r"(?:переключи|переключись|переключиться|перейди|переключить)\s+(?:на|в)\s+(.+)", True),
        (r"(?:покажи|верни|выведи|подними)\s+(?:окно|приложение|программу)\s+(.+)", True),
        (r"(?:выведи|подними|перемести|верни)\s+(.+?)\s+на\s+(?:первый|передний)\s+план", True),
        (r"(?:покажи|верни)\s+(.+)", False),
    )
    for pattern, explicit in patterns:
        match = re.fullmatch(pattern, phrase)
        if match:
            target = re.sub(r"^(?:окно|приложение|программу)\s+", "", match.group(1)).strip()
            if not 2 <= len(target) <= 65:
                return None
            if re.search(r"\b(?:задач\w*|напоминани\w*|заметк\w*|списк\w*|запис\w*|просроченн\w*)\b", target):
                return None
            return target, explicit
    return None


WINDOW_LOCALIZED_TITLES = {
    "калькулятор": ("calculator", "калькулятор"),
    "калькулятора": ("calculator", "калькулятор"),
    "блокнот": ("notepad", "блокнот"),
    "диспетчер задач": ("task manager", "диспетчер задач"),
}

WINDOW_PACKAGED_CLASSES = frozenset((
    "applicationframewindow", "winuidesktopwin32windowclass",
    "windows.ui.core.corewindow",
))

WINDOW_BROWSER_IMAGES = frozenset((
    "chrome.exe", "msedge.exe", "firefox.exe", "brave.exe",
    "opera.exe", "vivaldi.exe",
))

WINDOW_NAME_ALIASES = {
    "хром": ("chrome.exe",),
    "хрома": ("chrome.exe",),
    "гугл хром": ("chrome.exe",),
    "google chrome": ("chrome.exe",),
    "браузер": ("chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe"),
    "блокнот": ("notepad.exe",),
    "проводник": ("explorer.exe",),
    "диспетчер задач": ("taskmgr.exe",),
    "калькулятор": ("calculatorapp.exe", "calculator.exe", "calc.exe"),
    "vs code": ("code.exe", "code - insiders.exe"),
    "visual studio code": ("code.exe", "code - insiders.exe"),
    "телеграм": ("telegram.exe",),
    "telegram": ("telegram.exe",),
    "терминал": ("windowsterminal.exe", "pwsh.exe", "powershell.exe", "cmd.exe"),
    "командная строка": ("cmd.exe", "openconsole.exe", "windowsterminal.exe"),
    "laptopcare": ("np_laptopcare.exe",),
    "заметки": ("np_notes.exe",),
    "choice": ("choice.exe",),
}


def find_visible_window(target: str, candidates, allowed_programs=()):
    """Возвращает (HWND, заголовок, причина). Ничего не запускает и не выполняет."""
    query = " ".join(target.casefold().replace("ё", "е").split())
    if not 2 <= len(query) <= 65:
        return None, "", "Некорректное название окна"
    image_paths = set()
    for program in normalize_allowed_programs(allowed_programs):
        names = [program["name"], *program.get("aliases", [])]
        if query in {" ".join(str(name).casefold().replace("ё", "е").split()) for name in names}:
            image_paths.add(ntpath.normcase(program["path"]))
    aliases = WINDOW_NAME_ALIASES.get(query, ())
    matches = []
    for candidate in candidates:
        if len(candidate) < 3:
            continue
        hwnd, executable, title = candidate[:3]
        if type(hwnd) is not int or hwnd <= 0 or not isinstance(executable, str) or not isinstance(title, str):
            continue
        if not title.strip():
            continue
        exe = executable.casefold()
        name = exe.removesuffix(".exe").replace("_", " ")
        caption = " ".join(title.casefold().replace("ё", "е").split())
        path = candidate[3] if len(candidate) > 3 else ""
        window_class = candidate[4] if len(candidate) > 4 else ""
        packaged = (
            exe == "applicationframehost.exe" or
            (isinstance(window_class, str)
             and window_class.casefold() in WINDOW_PACKAGED_CLASSES)
        )
        localized_exact_title = caption in WINDOW_LOCALIZED_TITLES.get(query, ())
        if query in WINDOW_LOCALIZED_TITLES and (
                exe in WINDOW_BROWSER_IMAGES or
                (localized_exact_title and not exe and not packaged)):
            continue
        localized_app_title = localized_exact_title and exe not in WINDOW_BROWSER_IMAGES
        score = 0
        if path and isinstance(path, str) and ntpath.normcase(path) in image_paths:
            score = 120
        elif exe in aliases:
            score = 110
        elif localized_exact_title and (packaged or exe in aliases):
            score = 105
        elif query in (name, exe):
            score = 100
        elif caption == query:
            score = 90
        elif localized_app_title:
            score = 85
        elif re.search(r"(?<!\w)" + re.escape(query) + r"(?!\w)", caption):
            score = 60
        if score:
            matches.append((score, hwnd, exe, title))
    if not matches:
        return None, "", "Открытое окно не найдено"
    best = max(match[0] for match in matches)
    top = [match for match in matches if match[0] == best]
    unique_processes = {match[2] for match in top}
    if len(unique_processes) > 1:
        titles = list(dict.fromkeys(match[3] for match in top))
        return None, "", "Найдено несколько приложений: " + "; ".join(titles[:3])
    return top[0][1], top[0][3], ""


WINDOW_CLOSE_NAME_FORMS = {
    "калькулятора": "калькулятор",
    "блокнота": "блокнот",
    "проводника": "проводник",
    "браузера": "браузер",
    "телеграма": "телеграм",
    "терминала": "терминал",
    "диспетчера задач": "диспетчер задач",
    "командной строки": "командная строка",
    "хрома": "хром",
    "гугл хрома": "гугл хром",
    "ноутбукеа": "laptopcare",
    "ноутбук кеа": "laptopcare",
}


def requested_window_close_target(text: str) -> str | None:
    if not isinstance(text, str) or not 2 <= len(text.strip()) <= 150:
        return None
    phrase = text.casefold().replace("ё", "е").strip()
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = " ".join(phrase.split())
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра)\s+", "", phrase)
    match = re.fullmatch(
        r"(?:закрой|закрыть|закрывай|закройте)\s+"
        r"(?:(?:окно|приложение|программу)\s+)?(.+)",
        phrase,
    )
    if not match:
        return None
    name = match.group(1).strip()
    if name in ("окно", "это окно", "текущее окно", "активное окно", "открытое окно"):
        return None
    if name != "заметки" and re.fullmatch(r"(?:(?:мою|мои|всю|все)\s+)?заметк\w*", name):
        return None
    if (not 2 <= len(name) <= 65 or
            re.search(r"\b(?:и|затем|потом)\s+(?:открой|запусти|сверни|закрой|переключи)\b", name) or
            re.search(
                r"\b(?:задач\w*|напоминани\w*|спис(?:ок|к\w*)|запис\w*|"
                r"вкладк\w*|все|всех|всё|всё подряд|процесс\w*|служб\w*)\b",
                name,
            )):
        return None
    return WINDOW_CLOSE_NAME_FORMS.get(name, name)


NAMED_WINDOW_ACTIONS = frozenset((
    "window_minimize", "window_maximize", "window_restore",
    "window_focus", "window_close",
))


def requested_named_window_action(text: str):
    if not isinstance(text, str) or not 2 <= len(text.strip()) <= 150:
        return None
    phrase = text.casefold().replace("ё", "е").strip()
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = " ".join(phrase.split())
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра)\s+", "", phrase)
    patterns = (
        ("window_minimize", r"(?:сверни|свернуть|сворачивай|спрячь|убери)\s+"),
        ("window_maximize", r"(?:разверни|развернуть|раскрой)\s+"),
        ("window_restore", r"(?:восстанови|верни размер|верни обычный размер)\s+"),
        ("window_close", r"(?:закрой|закрыть|закрывай)\s+"),
        ("window_focus", r"(?:переключись\s+на|перейди\s+в|покажи|выведи)\s+"),
    )
    for action, pattern in patterns:
        match = re.fullmatch(pattern + r"(?:(?:окно|приложение|программу)\s+)?(.+)", phrase)
        if not match:
            continue
        target = " ".join(match.group(1).split())
        if (not 2 <= len(target) <= 65 or
                target in ("окно", "все", "все окна", "весь экран", "экран",
                           "активное окно", "текущее окно", "это окно",
                           "открытое окно", "приложение", "программу") or
                re.search(r"\b(?:не|никак|затем|потом|и\s+открой|и\s+закрой|вкладк\w*|задач\w*|напоминани\w*|списк\w*|процесс\w*|служб\w*)\b", target)):
            return None
        return action, WINDOW_CLOSE_NAME_FORMS.get(target, target)
    return None


def verify_window_close_async(hwnd: int, title: str, on_verified) -> None:
    """Подтверждает закрытие любого окна, не блокируя Qt и не завершая процесс принудительно."""
    if not callable(on_verified) or not IS_WIN:
        return
    label = str(title)[:80]
    user32 = ctypes.windll.user32
    user32.IsWindow.argtypes = [ctypes.c_void_p]
    user32.IsWindow.restype = ctypes.c_bool
    user32.PostMessageW.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
    ]
    user32.PostMessageW.restype = ctypes.c_bool
    hwnd = int(hwnd)

    def report(message: str) -> None:
        try:
            on_verified(message)
        except RuntimeError:
            pass

    def still_open() -> bool:
        return bool(user32.IsWindow(hwnd))

    def pending_confirmation() -> bool:
        enabled = getattr(user32, "IsWindowEnabled", None)
        if enabled is not None:
            enabled.argtypes = [ctypes.c_void_p]
            enabled.restype = ctypes.c_bool
            if not enabled(hwnd):
                return True
        popup_getter = getattr(user32, "GetLastActivePopup", None)
        visible = getattr(user32, "IsWindowVisible", None)
        if popup_getter is not None and visible is not None:
            popup_getter.argtypes = [ctypes.c_void_p]
            popup_getter.restype = ctypes.c_void_p
            visible.argtypes = [ctypes.c_void_p]
            visible.restype = ctypes.c_bool
            popup = popup_getter(hwnd)
            if popup and int(popup) != hwnd and visible(popup):
                return True
        return False

    def check(attempt: int = 0) -> None:
        try:
            if not still_open():
                report("Закрыл окно «" + label + "».")
                return
            if pending_confirmation():
                report("Окно «" + label + "» ожидает подтверждения в приложении. "
                       "Проверь несохранённые данные или диалог закрытия.")
                return
            if attempt == 0:
                #НП: Повторяем штатное закрытие для любого приложения, но не принудительно завершаем процесс.
                if not user32.PostMessageW(hwnd, 0x0112, 0xF060, 0):
                    report("Windows отказала в повторном закрытии окна «" + label + "».")
                    return
            if attempt < 4:
                QTimer.singleShot(650, lambda: check(attempt + 1))
                return
            visible = getattr(user32, "IsWindowVisible", None)
            if visible is not None:
                visible.argtypes = [ctypes.c_void_p]
                visible.restype = ctypes.c_bool
                if not visible(hwnd):
                    report("Окно «" + label + "» скрыто. Приложение может продолжать работать в трее.")
                    return
            report("Не удалось закрыть «" + label + "»: окно всё ещё открыто.")
        except (OSError, ValueError, AttributeError, TypeError) as exc:
            report("Не удалось проверить закрытие «" + label + "»: " + str(exc)[:100])

    QTimer.singleShot(650, check)

def execute_named_window_action(action: str, target: str, allowed_programs=(), on_verified=None):
    if action not in NAMED_WINDOW_ACTIONS or not isinstance(target, str):
        return None
    name = " ".join(target.casefold().replace("ё", "е").split())
    if not 2 <= len(name) <= 65 or re.search(r"[\\/:*?\"<>|;\r\n]", name):
        return "Некорректное название приложения"
    if name in ("все", "все окна", "активное окно", "текущее окно", "это окно"):
        return "Для операции требуется одно конкретное приложение"
    name = WINDOW_CLOSE_NAME_FORMS.get(name, name)
    if not IS_WIN:
        return "Управление окнами доступно только в Windows"
    try:
        candidates = available_windows_targets()
        approved_names = {
            n for program in normalize_allowed_programs(allowed_programs)
            for n in (program["name"].casefold().replace("ё", "е"),
                      *program.get("aliases", []))
        }
        if name not in WINDOW_NAME_ALIASES and name not in approved_names:
            candidates = [item for item in candidates
                          if len(item) >= 2 and str(item[1]).casefold()
                          not in WINDOW_BROWSER_IMAGES]
        hwnd, title, problem = find_visible_window(
            name, candidates, allowed_programs
        )
    except (OSError, ValueError) as exc:
        return "Не удалось получить список окон: " + str(exc)[:140]
    if hwnd is None:
        return (f"Не нашёл открытое окно «{name}»."
                if problem == "Открытое окно не найдено" else problem)
    try:
        if action == "window_focus":
            if not bring_window_to_foreground(hwnd):
                return "Windows не разрешила вывести окно на передний план"
        else:
            user32 = ctypes.windll.user32
            if action == "window_close":
                if hasattr(ctypes, "c_void_p"):
                    user32.PostMessageW.argtypes = [
                        ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
                    ]
                    user32.PostMessageW.restype = ctypes.c_bool
                if not user32.PostMessageW(hwnd, 0x0010, 0, 0):
                    return "Windows отказала в закрытии окна"
                if callable(on_verified):
                    verify_window_close_async(hwnd, title, on_verified)
            else:
                user32.ShowWindowAsync(hwnd, {
                    "window_minimize": 6, "window_maximize": 3,
                    "window_restore": 9}[action])
    except (OSError, ValueError) as exc:
        return "Ошибка управления окном: " + str(exc)[:140]
    verb = {
        "window_minimize": "Свернул",
        "window_maximize": "Развернул",
        "window_restore": "Восстановил",
        "window_focus": "Переключился на",
        "window_close": "Отправил запрос на закрытие",
    }[action]
    return f"{verb} «{title[:80]}»."


def close_visible_window_command(text: str, allowed_programs=(), on_verified=None):
    """Отправляет WM_CLOSE одному найденному окну; процессы не завершаются принудительно."""
    target = requested_window_close_target(text)
    if target is None:
        return None
    if not IS_WIN:
        return "Закрытие окон доступно только в Windows"
    try:
        hwnd, title, problem = find_visible_window(
            target, available_windows_targets(), allowed_programs
        )
    except (OSError, ValueError) as exc:
        return "Не удалось получить список окон: " + str(exc)[:140]
    if hwnd is None:
        return ("Не нашёл открытое окно «" + target + "»."
                if problem == "Открытое окно не найдено" else problem)
    try:
        user32 = ctypes.windll.user32
        user32.PostMessageW.argtypes = [
            ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_ssize_t
        ]
        user32.PostMessageW.restype = ctypes.c_bool
        if not user32.PostMessageW(hwnd, 0x0010, 0, 0):
            return "Windows не разрешила закрыть окно «" + title[:80] + "»"
        if callable(on_verified):
            verify_window_close_async(hwnd, title, on_verified)
    except (OSError, ValueError) as exc:
        return "Не удалось отправить запрос закрытия: " + str(exc)[:140]
    return "Отправил запрос на закрытие «" + title[:80] + "»."


def focus_visible_window_command(text: str, allowed_programs=()):
    """Обрабатывает локальный запрос. None — не команда переключения."""
    parsed = requested_window_focus_target(text)
    if parsed is None:
        return None
    target, explicit = parsed
    if not IS_WIN:
        return "Переключение окон доступно только в Windows"
    try:
        hwnd, title, problem = find_visible_window(
            target, available_windows_targets(), allowed_programs
        )
    except (OSError, ValueError) as exc:
        return "Не удалось получить список окон: " + str(exc)[:140]
    if hwnd is None:
        return ("Не нашёл окно «" + target + "»." if problem == "Открытое окно не найдено" else problem) if explicit else None
    try:
        if not bring_window_to_foreground(hwnd):
            return "Windows не разрешила вывести окно «" + title[:80] + "» на передний план"
    except (OSError, ValueError) as exc:
        return "Не удалось переключиться на окно: " + str(exc)[:140]
    return "Переключился на «" + title[:80] + "»."


def bring_window_to_foreground(hwnd: int) -> bool:
    """Восстанавливает и активирует существующее окно без режима always-on-top."""
    if not IS_WIN or type(hwnd) is not int or hwnd <= 0:
        return False
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    vp = ctypes.c_void_p
    u.IsWindow.argtypes = [vp]
    u.IsWindowVisible.argtypes = [vp]
    u.IsIconic.argtypes = [vp]
    u.ShowWindowAsync.argtypes = [vp, ctypes.c_int]
    u.BringWindowToTop.argtypes = [vp]
    u.SetForegroundWindow.argtypes = [vp]
    u.GetForegroundWindow.restype = vp
    u.GetWindowThreadProcessId.argtypes = [vp, ctypes.POINTER(ctypes.c_uint32)]
    u.GetWindowThreadProcessId.restype = ctypes.c_uint32
    u.AttachThreadInput.argtypes = [ctypes.c_uint32, ctypes.c_uint32, ctypes.c_bool]
    if not u.IsWindow(hwnd) or not u.IsWindowVisible(hwnd):
        return False
    if u.IsIconic(hwnd):
        u.ShowWindowAsync(hwnd, 9)
    if u.GetForegroundWindow() == hwnd:
        return True
    u.BringWindowToTop(hwnd)
    u.SetForegroundWindow(hwnd)
    if u.GetForegroundWindow() == hwnd:
        return True
    # Windows может запрещать фокус из другого потока. Используем соединение
    # потоков ввода только на время активации выбранного пользователем окна.
    previous = u.GetForegroundWindow()
    previous_thread = u.GetWindowThreadProcessId(previous, None) if previous else 0
    target_thread = u.GetWindowThreadProcessId(hwnd, None)
    own_thread = k.GetCurrentThreadId()
    attached = []
    try:
        for source in (previous_thread, target_thread):
            if source and source != own_thread and source not in attached:
                if u.AttachThreadInput(own_thread, source, True):
                    attached.append(source)
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
        return u.GetForegroundWindow() == hwnd
    finally:
        for source in reversed(attached):
            u.AttachThreadInput(own_thread, source, False)


def builtin_window_matches(action: str, candidate) -> bool:
    """Ищет окно стандартной Windows-программы по имени процесса."""
    if len(candidate) < 3:
        return False
    hwnd, executable, title = candidate[:3]
    if type(hwnd) is not int or hwnd <= 0 or not isinstance(executable, str) or not title:
        return False
    names = {
        "calculator": ("calculatorapp.exe", "calculator.exe", "calc.exe"),
        "notepad": ("notepad.exe",),
        "explorer": ("explorer.exe",),
        "taskmgr": ("taskmgr.exe",),
    }
    if action == "calculator":
        if executable.casefold() in names["calculator"]:
            return True
        window_class = candidate[4] if len(candidate) > 4 else ""
        return (
            title.strip().casefold() in ("calculator", "калькулятор")
            and executable.casefold() not in WINDOW_BROWSER_IMAGES
            and (executable.casefold() == "applicationframehost.exe"
                 or (isinstance(window_class, str)
                     and window_class.casefold() in WINDOW_PACKAGED_CLASSES))
        )
    return executable.casefold() in names.get(action, ())


def execute_windows_pc_command(action: str) -> str:
    """Только фиксированные WinAPI-команды; произвольный код или shell не выполняются."""
    if action not in WINDOWS_PC_TITLES:
        raise ValueError("Неизвестная локальная команда")
    if not IS_WIN:
        raise RuntimeError("Управление компьютером доступно только в Windows")
    if action in ("shutdown", "restart"):
        command = ["shutdown.exe", "/s" if action == "shutdown" else "/r", "/t", "0"]
        result = subprocess.run(command, shell=False, capture_output=True,
                                timeout=12, creationflags=CREATE_NO_WINDOW)
        if result.returncode:
            msg = (result.stderr or result.stdout).decode("utf-8", "replace").strip()
            raise RuntimeError(msg[:280] or "Windows отклонила команду")
    elif action == "lock":
        if not ctypes.windll.user32.LockWorkStation():
            raise OSError("Windows не удалось заблокировать")
    elif action == "sleep":
        if not ctypes.windll.powrprof.SetSuspendState(False, False, False):
            raise OSError("Windows отклонила переход в спящий режим")
    elif action in ("volume_up", "volume_down", "volume_toggle", "desktop",
                    "media_play_pause", "media_next", "media_previous"):
        user32 = ctypes.windll.user32

        def key(code: int, pressed: bool) -> None:
            user32.keybd_event(code, 0, 0 if pressed else 2, 0)

        if action == "desktop":
            key(0x5B, True)
            key(0x44, True)
            key(0x44, False)
            key(0x5B, False)
        else:
            code = {"volume_up": 0xAF, "volume_down": 0xAE, "volume_toggle": 0xAD,
                    "media_play_pause": 0xB3, "media_next": 0xB0,
                    "media_previous": 0xB1}[action]
            for _ in range(3 if action in ("volume_up", "volume_down") else 1):
                key(code, True)
                key(code, False)
    elif action in ("window_minimize", "window_maximize", "window_restore",
                    "window_close", "focus_browser", "focus_code", "focus_terminal",
                    "focus_calculator", "focus_notepad", "focus_explorer", "focus_taskmgr"):
        candidates = available_windows_targets()
        if action in ("focus_calculator", "focus_notepad", "focus_explorer", "focus_taskmgr"):
            target_name = action.removeprefix("focus_")
            hwnd = next((item[0] for item in candidates
                         if builtin_window_matches(target_name, item)), None)
        else:
            hwnd = select_windows_target(candidates, action)
        if hwnd is None and action == "focus_terminal":
            subprocess.Popen(["cmd.exe"], shell=False, close_fds=True,
                             creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
            return WINDOWS_PC_TITLES["terminal"]
        if hwnd is None:
            raise RuntimeError("Не нашёл подходящее открытое окно")
        u = ctypes.windll.user32
        if action == "window_close":
            if not u.PostMessageW(hwnd, 0x0010, 0, 0):
                raise OSError("Windows не удалось отправить запрос на закрытие окна")
        elif action.startswith("focus_"):
            if not bring_window_to_foreground(hwnd):
                raise OSError("Windows не разрешила вывести окно на передний план")
        else:
            u.ShowWindow(hwnd, {"window_minimize": 6,
                                "window_maximize": 3,
                                "window_restore": 9}[action])
    elif action == "settings":
        os.startfile("ms-settings:")
    elif action == "terminal":
        subprocess.Popen(["cmd.exe"], shell=False, close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    else:
        executable = {"calculator": "calc.exe", "notepad": "notepad.exe",
                      "explorer": "explorer.exe", "taskmgr": "taskmgr.exe"}[action]
        subprocess.Popen([executable], shell=False, close_fds=True,
                         creationflags=CREATE_NO_WINDOW)
    return WINDOWS_PC_TITLES[action]


#НП: Необязательная русская озвучка через локальный движок Windows/Qt; по умолчанию выключена.
def nicholas_piper_assets():
    #НП: Нейросетевой голос не требует установки в систему, файлы остаются рядом со скриптом.
    folder = SCRIPT_PATH.parent / "NicholasVoice" / "Piper"
    exe = folder / "piper.exe"
    model = folder / "voices" / "ru_RU-dmitri-medium.onnx"
    config = Path(str(model) + ".json")
    if not all(path.is_file() for path in (exe, model, config)):
        return None
    return exe, model


class NicholasSpeech(QObject):
    #НП: Системная озвучка изолирована в дочернем процессе: сбой драйвера не закрывает Николаса.
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.engine = None
        self.speech_type = None
        self.process = None
        self.active = False
        self.chat = None
        self.wake_paused = False
        self.problem = ""

    def enable(self, value: bool) -> bool:
        if not value:
            self.app._set("tts_on", False)
            self.stop()
            return True
        if not self._ensure_engine():
            return False
        self.app._set("tts_on", True)
        return True

    def _ensure_engine(self) -> bool:
        if not IS_WIN:
            self.problem = "Озвучивание доступно только в Windows."
            return False
        if not shutil.which("powershell.exe"):
            self.problem = "Windows PowerShell не найден. Озвучивание отключено."
            return False
        self.problem = ""
        return True

    def speak(self, text: str, chat=None) -> bool:
        if not self.app.state.get("tts_on", False) or not isinstance(text, str) or not text.strip():
            return False
        if not self._ensure_engine():
            return False
        spoken = re.sub(r"\\s+", " ", re.sub(r"[*_\\x60#|]+", " ", text)).strip()[:800]
        if not spoken:
            return False
        self.stop()
        self.chat = chat
        if chat is not None and getattr(chat, "_voice_running", False):
            chat.microphone.stop(cancel=True)
            chat._voice_running = False
        wake = getattr(self.app, "wake", None)
        if wake is not None and not wake.paused:
            wake.pause()
            self.wake_paused = True
        encoded_text = base64.b64encode(spoken.encode("utf-8")).decode("ascii")
        volume = int(max(0, min(100, 100 * float(self.app.state.get("tts_volume", 0.8)))))
        rate = int(max(-10, min(10, 10 * float(self.app.state.get("tts_rate", 0.0)))))
        piper = nicholas_piper_assets()
        if piper is not None:
            exe64 = base64.b64encode(str(piper[0]).encode("utf-8")).decode("ascii")
            model64 = base64.b64encode(str(piper[1]).encode("utf-8")).decode("ascii")
            script = (
                "$ErrorActionPreference = 'Stop'; "
                "[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); "
                "$OutputEncoding = [Console]::OutputEncoding; "
                "$decode = { param($v) [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($v)) }; "
                f"$exe = & $decode '{exe64}'; $model = & $decode '{model64}'; "
                f"$text = & $decode '{encoded_text}'; "
                "$wav = Join-Path $env:TEMP ('nicholas-voice-' + [guid]::NewGuid().ToString('N') + '.wav'); "
                "try { "
                "$text | & $exe --model $model --output_file $wav; "
                "if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $wav)) { exit 4 }; "
                "Add-Type -AssemblyName System; "
                "$player = New-Object System.Media.SoundPlayer($wav); "
                "$player.PlaySync(); "
                "} finally { Remove-Item -LiteralPath $wav -Force -ErrorAction SilentlyContinue }"
            )
        else:
            script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            "try { "
            "$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -like 'ru-*' } | Select-Object -First 1; "
            "if ($null -eq $v) { exit 3 }; "
            "$s.SelectVoice($v.VoiceInfo.Name); "
            f"$s.Volume = {volume}; $s.Rate = {rate}; "
            f"$s.Speak([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded_text}'))); "
            "} finally { $s.Dispose() }"
            )
        encoded_script = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            self.process = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded_script],
                shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, creationflags=CREATE_NO_WINDOW)
            self.active = True
            QTimer.singleShot(200, self._check_process)
            return True
        except OSError as exc:
            self.problem = "Не удалось запустить озвучивание: " + str(exc)[:180]
            self._release()
            return False

    def _check_process(self):
        if not self.active or self.process is None:
            return
        rc = self.process.poll()
        if rc is None:
            QTimer.singleShot(200, self._check_process)
            return
        if rc != 0:
            self.problem = "Движок озвучивания завершился с ошибкой (код " + str(rc) + ")."
            log.warning("Nicholas TTS: %s", self.problem)
        self.process = None
        self._release()

    def set_rate(self, value: float) -> None:
        self.app._set("tts_rate", value)

    def set_volume(self, value: float) -> None:
        self.app._set("tts_volume", value)

    def _state_changed(self, state) -> None:
        pass

    def _release(self):
        if not self.active and not self.wake_paused and self.chat is None:
            return
        was_active = self.active
        self.active = False
        chat, self.chat = self.chat, None
        if was_active and chat is not None:
            chat._tts_resume_after = time.monotonic() + 0.6
        if self.wake_paused:
            self.wake_paused = False
            wake = getattr(self.app, "wake", None)
            if (wake is not None and not self.app._quitting
                    and not (chat is not None and getattr(chat, '_conversation_until', 0.0))):
                wake.resume()
        if chat is not None and chat.isVisible() and not self.app._quitting:
            chat._resume_voice()

    def stop(self) -> None:
        process, self.process = self.process, None
        if process is not None and process.poll() is None:
            try:
                process.terminate()
            except OSError:
                pass
        self._release()



def nicholas_voice_session_goodbye(text: str) -> bool:
    """Только самостоятельная благодарность завершает голосовую сессию."""
    if not isinstance(text, str):
        return False
    phrase = " ".join(re.sub(r"[,.!?;:«»]+", " ", text.casefold().replace("ё", "е")).split())
    return phrase in (
        "спасибо", "спасибо ник", "спасибо николас", "спасибо тебе",
        "спасибо тебе ник", "спасибо тебе николас",
        "ник спасибо", "николас спасибо", "все ник", "все николас",
    )


class NPCoreChatDialog(QDialog):
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self.history = []
        self._task_focus = None
        self.microphone = NicholasMicrophone(self)
        self.microphone.finished.connect(self._voice_captured)
        self._voice_running = False
        self._voice_auto = False
        self._voice_request = False
        self._voice_action = False
        self._chat_voice_feedback_pending = False
        self._voice_quick_pending = None
        self._record_pending = None
        self._pc_intent_pending = None
        self._close_clarification_until = 0.0
        self._wake_visible_session = False
        self._conversation_until = 0.0
        self._conversation_generation = 0
        self._tts_resume_after = 0.0
        self._conversation_dimmed = False
        self.setWindowTitle("Разговор с Николасом · NPCore")
        self.setWindowIcon(make_icon())
        self.resize(680, 580)
        self.setStyleSheet("QDialog {background:#10161d;color:#e6edf3;} QPlainTextEdit {background:#161b22;color:#e6edf3;border:1px solid #56606e;padding:10px;font-size:14px;} QPushButton {background:#223a33;color:white;border:1px solid #4ade80;border-radius:5px;padding:8px;} QPushButton:disabled {background:#273039;color:#919ba7;border-color:#56606e;}")
        lay = QVBoxLayout(self)
        self.transcript = QPlainTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setPlainText("Николас: На связи. Команды Windows выполняю локально, с задачами и заметками работаю через NPCore.")
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("Говори в микрофон или напиши вопрос. Например: какие задачи на сегодня?")
        self.edit.setMaximumHeight(95)
        lay.addWidget(self.transcript)
        lay.addWidget(self.edit)
        toolbar = QHBoxLayout()
        toolbar.addStretch(1)
        self.clear_chat_button = QPushButton("Очистить чат")
        self.clear_chat_button.setToolTip("Очистить видимую переписку и контекст диалога. Записи NPCore не удаляются.")
        self.clear_chat_button.clicked.connect(self.clear_chat)
        toolbar.addWidget(self.clear_chat_button)
        lay.addLayout(toolbar)
        footer = QHBoxLayout()
        self.status = QLabel("Нажми «Говорить», чтобы записать команду вручную.")
        self.status.setWordWrap(True)
        self.status.setMinimumWidth(0)
        self.mic_button = QPushButton("🎙 Говорить")
        self.mic_button.clicked.connect(self.toggle_voice)
        self.send = QPushButton("Отправить")
        self.send.clicked.connect(self.submit)
        self.stop_tts_button = QPushButton("🔇 Остановить речь")
        self.stop_tts_button.setEnabled(bool(self.app.state.get("tts_on", False)))
        self.stop_tts_button.clicked.connect(lambda: self.app.speech.stop())
        footer.addWidget(self.status)
        footer.addWidget(self.mic_button)
        footer.addWidget(self.send)
        footer.addWidget(self.stop_tts_button)
        lay.addLayout(footer)
        # Клик по любому элементу окна (включая текстовые поля) возвращает 100%.
        for target in (self, self.transcript, self.transcript.viewport(),
                       self.edit, self.edit.viewport(), self.clear_chat_button,
                       self.mic_button, self.send, self.stop_tts_button, self.status):
            target.installEventFilter(self)

    def _set_conversation_dimmed(self, dimmed: bool) -> None:
        self._conversation_dimmed = bool(dimmed)
        self.setWindowOpacity(0.5 if dimmed else 1.0)

    def eventFilter(self, obj, event):
        if (self._conversation_dimmed and event.type() == QEvent.Type.MouseButtonPress):
            self._set_conversation_dimmed(False)
        return super().eventFilter(obj, event)

    def mousePressEvent(self, event):
        if self._conversation_dimmed:
            self._set_conversation_dimmed(False)
        super().mousePressEvent(event)

    def clear_chat(self):
        if self._pc_intent_pending is not None:
            self.status.setText("Сначала дождись завершения распознавания команды")
            return
        self.transcript.clear()
        self.history.clear()
        self._task_focus = None
        self.status.setText("Чат очищен. Заметки, задачи и сообщения NPCore не удалены.")

    def showEvent(self, event):
        super().showEvent(event)
        self._set_conversation_dimmed(False)
        self._voice_auto = False
        enabled = bool(self.app.state.get("voice_control_enabled", True))
        self.mic_button.setEnabled(enabled)
        self.mic_button.setText("🎙 Говорить")
        self.status.setText(
            "Голосовое управление выключено. Можно печатать." if not enabled
            else "Голосовая запись не запущена. Нажми «Говорить».")

    def begin_continuous_session(self):
        if not self.app.state.get("voice_control_enabled", True):
            return
        self._conversation_generation += 1
        self._conversation_until = time.monotonic() + 30.0
        self._set_conversation_dimmed(False)
        self._wake_visible_session = True
        self.app.wake.pause()
        QTimer.singleShot(0, lambda: self._conversation_tick(self._conversation_generation))

    def _conversation_tick(self, generation):
        if generation != self._conversation_generation or not self._conversation_until:
            return
        if not self.app.state.get("voice_control_enabled", True):
            self.end_continuous_session()
            return
        if not self.isVisible() or not self.app.rem.connected:
            self.end_continuous_session()
            return
        if (self._voice_request or self._voice_action
                or not self.send.isEnabled()):
            # Время выполнения команды/распознавания не считаем молчанием.
            self._conversation_until = time.monotonic() + 30.0
        elif time.monotonic() >= self._conversation_until:
            self.end_continuous_session()
            return
        talker = getattr(self.app, 'speech', None)
        if (not getattr(talker, 'active', False)
                and time.monotonic() >= self._tts_resume_after
                and not self._voice_running and not self._voice_request
                and not self._voice_action and self.send.isEnabled()):
            self._voice_auto = True
            self._start_voice()
        QTimer.singleShot(350, lambda: self._conversation_tick(generation))

    def end_continuous_session(self):
        self._conversation_until = 0.0
        self._conversation_generation += 1
        self._voice_auto = False
        if self._voice_running:
            self.microphone.stop(cancel=True)
            self._voice_running = False
        self._wake_visible_session = False
        self.mic_button.setText("🎙 Говорить")
        if self.isVisible():
            self.status.setText("Голосовая сессия завершена. Скажи «Николас» или «Ник», чтобы начать новую.")
        self.app.wake.resume()

    def _conversation_heard(self, text):
        if not self._conversation_until:
            return False
        if nicholas_voice_session_goodbye(text):
            self.transcript.appendPlainText("\nТы (голос): " + text + "\nНиколас: Обращайся!")
            self.edit.clear()
            self.end_continuous_session()
            self._set_conversation_dimmed(True)
            return True
        if time.monotonic() < self._conversation_until:
            self._conversation_until = time.monotonic() + 30.0
        return False

    def activate_voice_after_wake(self):
        if not self.isVisible() or not self.app.state.get("voice_control_enabled", True):
            return
        self._voice_auto = True
        QTimer.singleShot(0, self._start_voice)

    def hideEvent(self, event):
        self._set_conversation_dimmed(False)
        if self._conversation_until:
            self.end_continuous_session()
        talker = getattr(self.app, "speech", None)
        if talker is not None and talker.chat is self:
            talker.stop()
        self._voice_auto = False
        self.microphone.stop(cancel=True)
        self._voice_running = False
        self.app.wake.resume()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._set_conversation_dimmed(False)
        if self._conversation_until:
            self.end_continuous_session()
        self._voice_auto = False
        self.microphone.stop(cancel=True)
        self._voice_running = False
        super().closeEvent(event)

    def toggle_voice(self):
        if not self.app.state.get("voice_control_enabled", True):
            self._voice_auto = False
            self.mic_button.setEnabled(False)
            self.status.setText("Голосовое управление выключено в настройках Николаса.")
            return
        if self._voice_auto:
            if self._conversation_until:
                self.end_continuous_session()
                return
            self._voice_auto = False
            if self._voice_running:
                self.microphone.stop(cancel=False)
                self.status.setText("Заканчиваю фразу…")
            else:
                self.status.setText("Микрофон выключен. Можно печатать.")
            self.mic_button.setText("🎙 Говорить")
        else:
            if self.app.rem.connected and not self._conversation_until:
                self.begin_continuous_session()
            self._voice_auto = True
            self._start_voice()

    def _start_voice(self):
        if not self.app.state.get("voice_control_enabled", True):
            self._voice_auto = False
            self.mic_button.setEnabled(False)
            self.status.setText("Голосовое управление выключено. Можно печатать.")
            return
        talker = getattr(self.app, "speech", None)
        if (not self.isVisible() or not self._voice_auto
                or getattr(talker, 'active', False)
                or time.monotonic() < getattr(self, '_tts_resume_after', 0.0)):
            return
        if self._voice_running or self._voice_request or self._voice_action or not self.send.isEnabled():
            return
        if not self.app.rem.connected:
            self._voice_auto = False
            self.mic_button.setText("🎙 Говорить")
            self.status.setText("Для голосового разговора подключи Николаса к NPCore")
            self.app._voice_feedback("⚠️ NPCore отключён. Локальную команду произнеси вместе с именем.",
                                     stage="error")
            if self._conversation_until:
                self.end_continuous_session()
            else:
                self.app.wake.resume()
            return
        if not IS_WIN:
            self._voice_auto = False
            self.mic_button.setText("🎙 Говорить")
            self.status.setText("Запись микрофона поддерживается в Windows")
            self.app.wake.resume()
            return
        self.app.wake.pause()
        if not self.microphone.start():
            QTimer.singleShot(300, self._start_voice)
            return
        self._voice_running = True
        self.mic_button.setText("⏹ Закончить фразу")
        self.status.setText("🔴 Микрофон включён. Говори; после паузы запись завершится автоматически.")

    def _voice_captured(self, serial, wav, problem):
        if serial != self.microphone.serial:
            return
        if not self.app.state.get("voice_control_enabled", True):
            self._voice_running = False
            self._voice_auto = False
            self.mic_button.setEnabled(False)
            return
        self._voice_running = False
        self._voice_auto = False
        self.mic_button.setText("🎙 Говорить")
        if self.isVisible() and not self._conversation_until:
            self.app.wake.resume()
        if self.microphone.discard or not self.isVisible():
            return
        if problem:
            self._voice_auto = False
            self.status.setText("Ошибка микрофона: " + str(problem)[:220])
            self.app._voice_feedback("❌ Ошибка микрофона: " + str(problem)[:160], stage="error")
            return
        if not wav:
            self._voice_auto = False
            self.status.setText("Речь не обнаружена. Нажми «Говорить» или введи текст.")
            self.app._voice_feedback("⚠️ Микрофон не обнаружил речь. Повтори фразу.", stage="error")
            return
        self._voice_request = True
        self.status.setText("Распознаю речь через Whisper…")
        self.app._voice_feedback("⏳ Запись получена. Распознаю речь через NPCore…",
                                 stage="processing")
        self.app.companion.voice(wav)

    def _is_voice_transcription_artifact(self, text):
        normalized = " ".join(text.casefold().replace("ё", "е").split())
        return bool(re.search(
            r"^(?:субтитры\s+(?:сделал|сделала|подготовил|подготовила)|"
            r"субтитры\s+от|перевод\s+и\s+субтитры|"
            r"продолжение\s+следует)\b",
            normalized,
        ))

    def voice_result(self, data, err):
        self._voice_request = False
        if not self.app.state.get("voice_control_enabled", True):
            return
        if not self.isVisible():
            return
        if err or not isinstance(data, dict) or not data.get("ok"):
            self._voice_auto = False
            problem = str(err[1]) if err else str((data or {}).get("error") or "нет ответа")
            self.status.setText("Ошибка распознавания: " + problem)
            self.app._voice_feedback("❌ Не удалось распознать речь: " + problem[:160],
                                     stage="error", log_chat=True)
            return
        text = str(data.get("text") or "").strip()
        if not text:
            self._voice_auto = False
            self.status.setText("Речь не распознана. Попробуй ещё раз.")
            self.app._voice_feedback("⚠️ Речь не распознана. Повтори фразу.",
                                     stage="error", log_chat=True)
            return
        if self._is_voice_transcription_artifact(text):
            self._voice_auto = False
            self.status.setText("Распознана посторонняя фраза. Команда не отправлена.")
            self.app._voice_feedback("⚠️ Посторонняя фраза. Команду не выполняю.",
                                     stage="error", log_chat=True)
            return
        self.app.wake.last_user_phrase = text[:180]
        self.app._voice_feedback("📝 Распознано: «" + text[:170] +
                                 "»\n⏳ Определяю действие…", stage="processing", log_chat=True)
        self.edit.setPlainText(text)
        if getattr(self, "_conversation_heard", lambda _: False)(text):
            return
        if getattr(self, "_resolve_close_clarification", lambda *args, **kwargs: False)(text, is_voice=True):
            return
        if self._handle_pc_command(text, is_voice=True):
            return
        if is_npcore_task_followup(text, self._task_focus):
            self._send_chat(text)
            return
        action = data.get("action")
        if not isinstance(action, dict):
            action = {"intent": "chat", "text": text}
        intent = action.get("intent")
        parsed_delete = parse_delete_command(text)
        if parsed_delete is not None:
            self._begin_record_delete(parsed_delete, text, is_voice=True)
        elif intent == "task_create" and isinstance(action.get("text"), str):
            self._voice_confirm("Добавить задачу NPCore", action["text"].strip(), "task_create")
        elif intent == "task_done" and type(action.get("id")) is int:
            self._voice_confirm("Завершить задачу NPCore", f"Задача №{action['id']}", "task_done", action["id"])
        elif intent == "quick_save" and isinstance(action.get("text"), str):
            mode = action.get("mode")
            if mode not in ("note", "auto"):
                self.submit()
            else:
                self._voice_confirm("Записать в NPCore", action["text"].strip(), "quick_save", mode)
        elif intent == "clarify":
            question = str(action.get("question") or "").strip()[:160]
            self._voice_auto = False
            self.status.setText("Уточни голосовую команду: " + question)
            self.transcript.appendPlainText(
                "\nТы (голос): " + text +
                "\nНиколас: " + question +
                "\nПовтори фразу или исправь текст и нажми «Отправить».")
            self.send.setEnabled(True)
        else:
            if (looks_like_windows_intent(text) or looks_like_windows_action_request(text)) and self.app.rem.connected:
                self._request_pc_intent(text, is_voice=True)
            else:
                self.submit()

    def _begin_record_delete(self, operation, text, is_voice=False):
        if self._record_pending is not None:
            self.status.setText("Предыдущая команда ещё выполняется")
            return
        self._record_pending = {"operation": operation, "phrase": text, "voice": is_voice}
        self._voice_action = True
        self.send.setEnabled(False)
        self.transcript.appendPlainText("\nТы" + (" (голос)" if is_voice else "") + ": " + text)
        self.edit.clear()
        self.status.setText("Проверяю запись в NPCore перед удалением…")
        self.app.companion.record_preview(operation)

    def record_preview_result(self, data, err):
        pending = self._record_pending
        if pending is None:
            return
        if not self.isVisible():
            self._finish_record_delete()
            return
        if err or not isinstance(data, dict) or not data.get("ok"):
            message = str(err[1] if err else (data or {}).get("error") or "сервер не подтвердил запись")
            self.transcript.appendPlainText("\nНиколас: Не удалось найти запись: " + message)
            self.status.setText("Удаление не выполнено: " + message)
            self._finish_record_delete()
            return
        operation = pending["operation"]
        if data.get("section") != operation.get("section") or data.get("id") != operation.get("id"):
            self.transcript.appendPlainText("\nНиколас: Сервер вернул другую запись. Удаление отменено.")
            self.status.setText("Удаление отменено: номер или раздел не совпадает")
            self._finish_record_delete()
            return
        if operation.get("section") == "shared" and data.get("list_id") != operation.get("list_id"):
            self.transcript.appendPlainText("\nНиколас: Сервер вернул другой общий список. Удаление отменено.")
            self._finish_record_delete()
            return
        token = data.get("confirm_token")
        if not isinstance(token, str) or not token:
            self.status.setText("Нет серверного подтверждения. Удаление отменено")
            self._finish_record_delete()
            return
        target = str(data.get("title") or "Запись") + " №" + str(data["id"])
        if data.get("list_title"):
            target += " в списке «" + str(data["list_title"])[:100] + "»"
        text = str(data.get("text") or "")[:450]
        due = str(data.get("due") or "")[:90]
        question = "Удалить из NPCore?\n\n" + target + "\n" + text
        if due:
            question += "\nКогда: " + due
        question += "\n\nОперацию можно подтвердить только один раз."
        approved = russian_question(self, "Удаление записи NPCore", question,
                  QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                  QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
        if not approved:
            self.status.setText("Удаление отменено — запись сохранена")
            self.transcript.appendPlainText("\nНиколас: Удаление отменено. Запись не изменена.")
            self._finish_record_delete()
            return
        pending["title"] = target
        self.status.setText("Удаляю подтверждённую запись в NPCore…")
        self.app.companion.record_delete(token)

    def record_delete_result(self, data, err):
        pending = self._record_pending
        if pending is None:
            return
        if not self.isVisible():
            self._finish_record_delete()
            return
        if err or not isinstance(data, dict) or data.get("ok") is not True:
            message = str(err[1] if err else (data or {}).get("error") or "сервер не подтвердил удаление")
            self.status.setText("Удаление не выполнено: " + message)
            self.transcript.appendPlainText("\nНиколас: Не удалось удалить запись: " + message)
        else:
            op = pending["operation"]
            if data.get("id") != op["id"] or data.get("section") != op["section"]:
                self.status.setText("Ошибка: сервер подтвердил другой объект")
                self.transcript.appendPlainText("\nНиколас: Не удалось проверить результат. Проверь записи в NPCore.")
            else:
                target = str(pending.get("title") or "Запись №" + str(op["id"]))
                self.status.setText("Удаление подтверждено сервером NPCore")
                self.transcript.appendPlainText("\nНиколас: Удалено: " + target)
        self._finish_record_delete()

    def _finish_record_delete(self):
        self._record_pending = None
        self._voice_action = False
        self.send.setEnabled(True)
        self._resume_voice()

    def _voice_confirm(self, title, value, kind, extra=None):
        if not value:
            self.submit()
            return
        question = title + ":\n\n" + value[:500] + "\n\nВыполнить?"
        self._voice_action = True
        confirmed = russian_question(self, "Подтверждение голосовой команды", question,
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                         QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes
        self._voice_action = False
        if not confirmed:
            self.status.setText("Команда отменена — записи не изменены")
            self._resume_voice()
            return
        self.transcript.appendPlainText("\nТы (голос): " + self.edit.toPlainText().strip())
        self.edit.clear()
        if kind == "task_create":
            self._voice_action = True
            self.status.setText("Создаю задачу…")
            self.app.companion.voice_create(value)
        elif kind == "task_done":
            self._voice_action = True
            self.status.setText("Завершаю задачу…")
            self.app.companion.voice_done(extra)
        elif kind == "quick_save":
            self._voice_quick_pending = (value, extra)
            self._voice_action = True
            self.send.setEnabled(False)
            self.status.setText("Отправляю запись в NPCore… результат появится в этом окне")
            if not self.app.quick_submit(value, extra):
                self.voice_quick_result(None, ("err", "Не удалось отправить запись"),
                                        (value, extra))

    def voice_quick_result(self, data, err, source):
        pending = self._voice_quick_pending
        if pending is None or not source or (source[0], source[1]) != pending:
            return
        self._voice_quick_pending = None
        self._voice_action = False
        self.send.setEnabled(True)
        if not self.isVisible():
            return
        if err:
            if err[0] in ("net", "old"):
                message = ("Нет связи с NPCore. Запись отложена и будет отправлена "
                           "после восстановления соединения.")
            else:
                message = "Не удалось сохранить запись: " + str(err[1])
            self.status.setText(message)
            self.transcript.appendPlainText("\nНиколас: " + message)
            self.app._voice_feedback("❌ " + message[:210], stage="error")
            return
        rows = (data or {}).get("items") if isinstance(data, dict) else None
        items = [item for item in (rows or []) if isinstance(item, dict)]
        successes = [item for item in items if item.get("ok")]
        errors = [item for item in items if not item.get("ok")]
        if successes:
            lines = []
            for item in successes[:5]:
                content = str(item.get("text") or "")[:350]
                if item.get("type") == "reminder" and type(item.get("at_ts")) is int:
                    lines.append("⏰ " + when_text(item["at_ts"]) + " — " + content)
                elif item.get("type") == "note":
                    lines.append("📝 Заметка: " + content)
                else:
                    lines.append(content)
            message = "Записал в NPCore:\n" + "\n".join(lines)
            if errors:
                message += "\nЧасть записей не создана: " + str(errors[0].get("error") or "ошибка")
            self.status.setText("Запись подтверждена сервером NPCore")
            self.transcript.appendPlainText("\nНиколас: " + message)
            self.app._voice_feedback("✅ " + message[:250], stage="success")
            self._resume_voice()
        else:
            problem = str(errors[0].get("error") or "сервер не подтвердил создание") if errors else "сервер не вернул результат"
            self.status.setText("Не удалось записать: " + problem)
            self.transcript.appendPlainText("\nНиколас: Не удалось записать: " + problem)
            self.app._voice_feedback("❌ Не удалось записать: " + problem[:200], stage="error")

    def voice_action_result(self, data, err):
        self._voice_action = False
        if not self.isVisible():
            return
        if err or not isinstance(data, dict) or not data.get("ok"):
            reason = str(err[1]) if err else str((data or {}).get("error") or "сервер не подтвердил")
            self.status.setText("Команда не выполнена: " + reason)
            self.app._voice_feedback("❌ Команда не выполнена: " + reason[:170],
                                     stage="error", log_chat=True)
            return
        self.status.setText("Команда подтверждена сервером NPCore")
        self.app._voice_feedback("✅ Команда подтверждена NPCore",
                                 stage="success", log_chat=True)
        self._resume_voice()

    def _resume_voice(self):
        self._voice_auto = False
        if (self._conversation_until and self.isVisible()
                and self.app.state.get("voice_control_enabled", True)):
            self._conversation_until = time.monotonic() + 30.0
            self._set_conversation_dimmed(True)
            self.app.wake.pause()
            # Не ждём следующего опроса таймера: начинаем слушать сразу.
            self._voice_auto = True
            QTimer.singleShot(0, self._start_voice)
            return
        if self.isVisible() and not self._voice_running:
            self.app.wake.resume()

    def _report_window_close_result(self, message: str) -> None:
        self.status.setText(message)
        self.transcript.appendPlainText("\nНиколас: " + message)

    def _resolve_close_clarification(self, text: str, *, is_voice: bool = False) -> bool:
        phrase = " ".join(text.casefold().replace("ё", "е").strip(" .,!?").split())
        if phrase in ("закрой", "закройте", "закрыть"):
            self._close_clarification_until = time.monotonic() + 20.0
            self.status.setText("Что именно закрыть?")
            self.transcript.appendPlainText(
                "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                + "\nНиколас: Что именно закрыть?")
            self.edit.clear()
            self._resume_voice()
            return True
        deadline = self._close_clarification_until
        if not deadline:
            return False
        self._close_clarification_until = 0.0
        if time.monotonic() > deadline:
            return False
        corrected = {"кикулятор": "калькулятор", "кекулятор": "калькулятор"}.get(phrase, phrase)
        if corrected in WINDOW_NAME_ALIASES:
            result = execute_named_window_action(
                "window_close", corrected, self.app.state.get("allowed_programs", []),
                on_verified=self._report_window_close_result)
            self.transcript.appendPlainText(
                "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                + "\nНиколас: " + result)
            self.status.setText(result)
            self.edit.clear()
            self._resume_voice()
            return True
        self._close_clarification_until = time.monotonic() + 20.0
        self.status.setText("Не расслышал название приложения. Что именно закрыть?")
        self.transcript.appendPlainText(
            "\nТы" + (" (голос)" if is_voice else "") + ": " + text
            + "\nНиколас: Не расслышал название приложения. Что именно закрыть?")
        self.edit.clear()
        self._resume_voice()
        return True

    def _handle_choice_voice_command(self, text: str, *, is_voice: bool = False) -> bool:
        parsed = parse_choice_voice_command(text)
        if parsed is None:
            parsed = infer_choice_managed_intent(text)
        if parsed is None:
            return False
        action, target = parsed
        if getattr(self, "_voice_running", False):
            self.microphone.stop(cancel=True)
            self._voice_running = False
        try:
            request_id = send_choice_voice_request(action, target)
        except (OSError, ValueError, RuntimeError) as exc:
            result = str(exc)
            self.status.setText(result)
            self.transcript.appendPlainText("\nНиколас: " + result)
            self.app._voice_feedback("❌ Choice: " + result, stage="error")
            self.edit.clear()
            self._resume_voice()
            return True
        self.app._voice_feedback("⏳ Команда для Choice: " + action + " " + target,
                                 stage="processing")
        self.status.setText("Проверяю выполнение в Choice…")
        self.transcript.appendPlainText("\nТы" + (" (голос)" if is_voice else "") +
                                        ": " + text + "\nНиколас: Команда передана Choice.")
        self.edit.clear()

        def poll_reply(attempt=0):
            response = read_choice_voice_result(request_id)
            if response is not None:
                message = str(response.get("message") or "Choice ответил без подробностей")[:500]
                self.status.setText(message)
                self.transcript.appendPlainText("\nНиколас: " + message)
                self.app._voice_feedback(("✅ " if response.get("ok") else "❌ ") + message,
                                         stage="success" if response.get("ok") else "error")
                return
            if attempt < 10:
                QTimer.singleShot(350, lambda: poll_reply(attempt + 1))
            else:
                self.status.setText("Choice не подтвердил выполнение команды")
                self.transcript.appendPlainText(
                    "\nНиколас: Choice не ответил. Проверь приложение и его состояние.")
                self.app._voice_feedback("⚠️ Choice не ответил. Выполнение не подтверждено.",
                                         stage="error")
        QTimer.singleShot(350, poll_reply)
        self._resume_voice()
        return True

    def _handle_pc_command(self, text: str, *, is_voice: bool = False,
                           action_override: str | None = None) -> bool:
        if action_override is None:
            search_query = parse_nicholas_web_search(text)
            if search_query is not None:
                try:
                    message = open_nicholas_web_search(search_query)
                except (OSError, RuntimeError, ValueError) as exc:
                    message = "Не удалось выполнить поиск: " + str(exc)[:160]
                self.status.setText(message)
                self.transcript.appendPlainText(
                    "\nТы" + (" (голос)" if is_voice else "") + ": " + text +
                    "\nНиколас: " + message)
                self.edit.clear()
                self._resume_voice()
                return True
        if action_override is None and self._handle_choice_voice_command(text, is_voice=is_voice):
            return True
        action = parse_windows_pc_command(text, getattr(getattr(self, "app", None), "state", {}).get("voice_aliases", {})) if action_override is None else action_override
        if action not in WINDOWS_PC_TITLES:
            handler = getattr(self.app, "run_allowed_program_command", None)
            if callable(handler) and handler(text, self, is_voice=is_voice) is not None:
                return True
            named = requested_named_window_action(text)
            if named is not None:
                named_result = execute_named_window_action(
                    named[0], named[1], self.app.state.get("allowed_programs", []),
                    on_verified=(self._report_window_close_result
                                 if named[0] == "window_close" else None),
                )
                self._task_focus = None
                if self._voice_running:
                    self.microphone.stop(cancel=True)
                    self._voice_running = False
                self.status.setText(named_result)
                self.transcript.appendPlainText(
                    "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                    + "\nНиколас: " + named_result)
                self.edit.clear()
                self._resume_voice()
                return True
            close_result = close_visible_window_command(
                text, self.app.state.get("allowed_programs", []),
                on_verified=self._report_window_close_result)
            if close_result is not None:
                self._task_focus = None
                if self._voice_running:
                    self.microphone.stop(cancel=True)
                    self._voice_running = False
                self.status.setText(close_result)
                self.transcript.appendPlainText(
                    "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                    + "\nНиколас: " + close_result)
                self.edit.clear()
                self._resume_voice()
                return True
            focus_result = focus_visible_window_command(
                text, self.app.state.get("allowed_programs", []))
            if focus_result is not None:
                self._task_focus = None
                if self._voice_running:
                    self.microphone.stop(cancel=True)
                    self._voice_running = False
                self.status.setText(focus_result)
                self.transcript.appendPlainText(
                    "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                    + "\nНиколас: " + focus_result)
                self.edit.clear()
                if focus_result.startswith("Переключился на «") and not getattr(self, "_wake_visible_session", False):
                    QTimer.singleShot(0, self.hide)
                else:
                    self._resume_voice()
                return True
            if parse_browser_open_intent(text):
                try:
                    message = open_nicholas_browser(text)
                except (OSError, RuntimeError, ValueError) as exc:
                    message = "Не удалось открыть браузер: " + str(exc)[:160]
                self.status.setText(message)
                self.transcript.appendPlainText("\nТы: " + text + "\nНиколас: " + message)
                self.edit.clear()
                self._resume_voice()
                return True
            if program_phrase_needs_configuration(text, self.app.state.get("allowed_programs", [])):
                self.status.setText("Для запуска сначала добавь программу в Настройки Николаса → Разрешённые программы.")
                self.transcript.appendPlainText("\nНиколас: Для запуска этой программы один раз выбери её EXE в меню «Разрешённые программы».")
                return True
            target = unresolved_activation_target(text)
            if target is not None:
                if getattr(getattr(self.app, "rem", None), "connected", False):
                    self._request_pc_intent(text, is_voice=is_voice)
                    return True
                message = (f"Уточни, что нужно включить: «{target}» — это приложение Windows "
                           "или другая функция? Если приложение, добавь его EXE в "
                           "«Настройки Николаса → Разрешённые программы». "
                           "Никакое действие пока не выполнено.")
                self.status.setText("Нужно уточнить объект команды: " + target)
                self.transcript.appendPlainText(
                    "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                    + "\nНиколас: " + message)
                self.edit.clear()
                self._resume_voice()
                return True
            return False
        self._task_focus = None
        if self._voice_running:
            self.microphone.stop(cancel=True)
            self._voice_running = False
        self._voice_action = True
        completed = False
        try:
            question = WINDOWS_PC_CONFIRM.get(action)
            if action_override is not None and not (action == "calculator" and text.strip().casefold() in ("открыть калькулятор", "включить калькулятор")):
                label = WINDOWS_PC_TITLES[action]
                extra = question[1] if question is not None else "Это действие запрошено через понимание свободной речи."
                question = ("Подтверждение команды Николаса",
                            f"Я понял фразу «{text[:200]}» как команду: {label}.\n\n"
                            f"{extra}\n\nВыполнить?")
            if question is not None:
                title, message = question
                approved = russian_question(
                    self, title, message,
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.Yes,
                ) == QMessageBox.StandardButton.Yes
                if not approved:
                    self.status.setText("Локальная команда Windows отменена")
                    self.transcript.appendPlainText("\nНиколас: Команду отменил, компьютер не изменён.")
                    self.edit.clear()
                    return True
            try:
                outcome = execute_windows_pc_command(action)
                focus_builtin = getattr(getattr(self, "app", None), "_focus_builtin_after_launch", None)
                if callable(focus_builtin):
                    focus_builtin(action)
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                self.status.setText("Ошибка локальной команды: " + str(exc)[:220])
                self.transcript.appendPlainText("\nНиколас: Не удалось выполнить: " + str(exc)[:280])
                return True
            self.transcript.appendPlainText(
                "\nТы" + (" (голос)" if is_voice else "") + ": " + text
                + "\nНиколас: " + outcome)
            self.status.setText(outcome)
            self.edit.clear()
            self.history.extend(({"role": "user", "content": text[:500]},
                                 {"role": "assistant", "content": outcome}))
            self.history = self.history[-10:]
            completed = True
            return True
        finally:
            self._voice_action = False
            if completed and not getattr(self, "_wake_visible_session", False) and (action in ("terminal", "focus_terminal")
                              or (is_voice and action in ("calculator", "notepad", "explorer", "taskmgr"))):
                #НП: Терминал не перекрывается диалогом, голосовое прослушивание имени возобновится.
                QTimer.singleShot(0, self.hide)
            elif not completed or action not in ("shutdown", "restart", "lock", "sleep"):
                self._resume_voice()

    def submit(self):
        text = self.edit.toPlainText().strip()
        if self._voice_quick_pending is not None:
            self.status.setText("Команда уже отправлена — проверяю ответ сервера NPCore…")
            return
        if not self.send.isEnabled():
            self.status.setText("Николас ещё обрабатывает предыдущий запрос")
            return
        if not text:
            self.status.setText("Сначала скажи фразу в микрофон или напиши её в поле ввода")
            return
        if getattr(self, "_resolve_close_clarification", lambda *args, **kwargs: False)(text, is_voice=False):
            return
        if self._handle_pc_command(text, is_voice=False):
            return
        if not self.app.rem.connected:
            self.status.setText("Подключи Николаса к NPCore")
            return
        delete_intent = parse_delete_command(text)
        if delete_intent is not None:
            if self._voice_running:
                self.microphone.stop(cancel=True)
                self._voice_running = False
            self._begin_record_delete(delete_intent, text)
            return
        if looks_like_windows_intent(text) or looks_like_windows_action_request(text):
            self._request_pc_intent(text, is_voice=False)
        else:
            self._send_chat(text)

    def _request_pc_intent(self, text, *, is_voice=False):
        if self._pc_intent_pending is not None:
            return
        if self._voice_running:
            self.microphone.stop(cancel=True)
            self._voice_running = False
        self._pc_intent_pending = {"text": text, "is_voice": is_voice}
        self._voice_action = True
        self.send.setEnabled(False)
        self.status.setText("Уточняю смысл команды через NPCore…")
        self.app.companion.windows_intent(text, list(self.history))

    def pc_intent_result(self, data, err):
        pending = self._pc_intent_pending
        self._pc_intent_pending = None
        self._voice_action = False
        self.send.setEnabled(True)
        if pending is None or not self.isVisible():
            return
        text = pending["text"]
        if (not err and isinstance(data, dict) and data.get("ok") is True
                and data.get("intent") == "windows_target"):
            action, target = data.get("action"), data.get("target")
            target = " ".join(target.casefold().replace("ё", "е").split()) if isinstance(target, str) else ""
            phrase_normalized = " ".join(text.casefold().replace("ё", "е").split())
            if (2 <= len(target) <= 65
                    and re.search(r"(?<!\w)" + re.escape(target) + r"(?!\w)", phrase_normalized)
                    and (action in NAMED_WINDOW_ACTIONS or action == "program_open")):
                if action == "program_open":
                    phrase = "открой " + target
                    handler = getattr(self.app, "run_allowed_program_command", None)
                    if callable(handler) and handler(phrase, self, is_voice=False) is not None:
                        return
                    outcome = "Приложение не разрешено. Добавь его EXE в меню «Разрешённые программы»."
                elif action == "window_close" and russian_question(
                        self, "Подтверждение закрытия",
                        f"ИИ предложил закрыть окно «{target}». Подтвердить?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
                    outcome = "Закрытие отменено."
                else:
                    outcome = execute_named_window_action(
                        action, target, self.app.state.get("allowed_programs", []),
                        on_verified=(self._report_window_close_result
                                     if action == "window_close" else None))
                self._task_focus = None
                self.status.setText(outcome)
                self.transcript.appendPlainText(
                    "\nТы" + (" (голос)" if pending["is_voice"] else "") + ": " + text
                    + "\nНиколас: " + outcome)
                self.edit.clear()
                self._resume_voice()
                return
        if (not err and isinstance(data, dict) and data.get("ok") is True
                and data.get("intent") == "windows"
                and type(data.get("action")) is str
                and data["action"] in WINDOWS_PC_TITLES):
            if self._handle_pc_command(
                    text, is_voice=pending["is_voice"],
                    action_override=data["action"]):
                return
        if (not err and isinstance(data, dict) and data.get("ok") is True
                and data.get("intent") == "clarify"):
            question = str(data.get("question") or "").strip()[:160]
            if question:
                self._voice_auto = False
                self.status.setText("Николас уточняет: " + question)
                self.transcript.appendPlainText(
                    "\nТы: " + text + "\nНиколас: " + question +
                    "\nПожалуйста, уточни команду — никакое действие не выполнено.")
                return
        if looks_like_windows_action_request(text):
            self._voice_auto = False
            target = unresolved_activation_target(text)
            description = ("«" + target + "»" if target else "указанным объектом")
            message = ("Не удалось однозначно понять, какое действие выполнить с "
                       + description + ". Назови конкретную программу или функцию "
                       "и повтори команду. Ничего не выполнял.")
            self.status.setText("Команда требует уточнения")
            self.transcript.appendPlainText(
                "\nТы" + (" (голос)" if pending["is_voice"] else "") + ": " + text
                + "\nНиколас: " + message)
            self._resume_voice()
            return
        self._send_chat(text)

    def _send_chat(self, text):
        if not self.app.rem.connected:
            self.status.setText("Подключи Николаса к NPCore")
            return
        if self._voice_running:
            self.microphone.stop(cancel=True)
            self._voice_running = False
        self._chat_voice_feedback_pending = bool(self._conversation_until)
        self.transcript.appendPlainText("\nТы: " + text)
        self.edit.clear()
        self.send.setEnabled(False)
        self.status.setText("Николас думает…")
        if self._chat_voice_feedback_pending:
            self.app._voice_feedback("⏳ Запрос передан NPCore. Жду ответа…",
                                     stage="processing")
        self.app.companion.chat(text, list(self.history), self._task_focus)
        self.history.append({"role": "user", "content": text})
        self.history = self.history[-10:]

    def finished_answer(self, data, err):
        self.send.setEnabled(True)
        voice_feedback = bool(self._chat_voice_feedback_pending)
        self._chat_voice_feedback_pending = False
        if not self.isVisible():
            return
        if err:
            self.status.setText("Ошибка: " + err[1])
            self.transcript.appendPlainText("\nНиколас: Не удалось получить ответ сервера.")
            if voice_feedback:
                self.app._voice_feedback("❌ NPCore не ответил: " + str(err[1])[:160],
                                         stage="error")
            return
        answer = str((data or {}).get("content") or "").strip()
        if not answer:
            self.status.setText("Пустой ответ ИИ")
            if voice_feedback:
                self.app._voice_feedback("⚠️ NPCore вернул пустой ответ.",
                                         stage="error")
            return
        if voice_feedback:
            self.app._voice_feedback("✅ Ответ Николаса: " + format_nicholas_chat(answer)[:270],
                                     stage="success", duration=14.0)
        self.transcript.appendPlainText("\nНиколас: " + format_nicholas_chat(answer))
        incoming_focus = data.get("focus") if isinstance(data, dict) else None
        self._task_focus = incoming_focus if (
            isinstance(incoming_focus, dict)
            and incoming_focus.get("kind") == "tasks"
            and isinstance(incoming_focus.get("ids"), list)) else None
        self.history.append({"role": "assistant", "content": answer[:1400]})
        self.history = self.history[-10:]
        talker = getattr(self.app, "speech", None)
        if talker is not None:
            talker.speak(answer, chat=self)
        sources = (data or {}).get("sources")
        if isinstance(sources, dict):
            labels = (("tasks", "задачи"), ("reminders", "напом."),
                      ("notes", "заметки"), ("shared", "общие"))
            summary = [f"{name}: {sources[key]}" for key, name in labels
                       if type(sources.get(key)) is int]
            self.status.setText("Готов · " + ", ".join(summary))
        else:
            self.status.setText("Готов к следующему вопросу")
        proposal = data.get("reminder_proposal") if isinstance(data, dict) else None
        if isinstance(proposal, dict) and self._task_focus is not None:
            rid = proposal.get("task_id")
            desc = proposal.get("text")
            due = proposal.get("at_ts")
            if (type(rid) is int and rid == self._task_focus.get("selected")
                    and type(due) is int and due > int(time.time()) + 60
                    and isinstance(desc, str) and 0 < len(desc.strip()) <= 300):
                when = dt.datetime.fromtimestamp(due, dt.timezone(dt.timedelta(hours=3)))
                approval = russian_question(
                    self, "Создать напоминание NPCore",
                    f"Задача №{rid}: {desc}\n"
                    f"Напомнить: {when.strftime('%d.%m.%Y %H:%M')} МСК\n\n"
                    "Создать напоминание в NPCore?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No,
                ) == QMessageBox.StandardButton.Yes
                if approval:
                    label = f"Напомнить о задаче №{rid}: {desc.strip()}"
                    self._voice_quick_pending = (label, "auto")
                    self._voice_action = True
                    self.send.setEnabled(False)
                    self.status.setText("Создаю подтверждённое напоминание…")
                    if not self.app.rem.quick(
                            label, "auto", items=[{"type": "reminder",
                                                  "text": label, "at_ts": due}]):
                        self._voice_quick_pending = None
                        self._voice_action = False
                        self.send.setEnabled(True)
                        self.status.setText("Не удалось отправить напоминание")
                    return
                self.status.setText("Напоминание отменено — ничего не создано")
                self._resume_voice()
                return
        self._resume_voice()


class NPCoreTasksDialog(QDialog):
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self.items = []
        self._verify_done_id = None
        self._submitted_done_id = None
        self.setWindowTitle("Николас · задачи NPCore")
        self.resize(580, 440)
        self.setStyleSheet("QDialog {background:#10161d;color:#e6edf3;} QListWidget {background:#161b22;color:#e6edf3;border:1px solid #56606e;} QCheckBox {color:#e6edf3;} QPushButton {background:#223a33;color:white;border:1px solid #4ade80;border-radius:5px;padding:8px;} QPushButton:disabled {background:#273039;color:#919ba7;border-color:#56606e;}")
        lay = QVBoxLayout(self)
        self.status = QLabel("Загружаю задачи…")
        self.list = QListWidget()
        lay.addWidget(self.status)
        lay.addWidget(self.list)
        self.show_done = QCheckBox("Показывать выполненные")
        self.show_done.setChecked(False)
        self.show_done.toggled.connect(self._render)
        lay.addWidget(self.show_done)
        btns = QHBoxLayout()
        for label, action in (("Обновить", self.refresh), ("Добавить задачу", self.create)):
            b = QPushButton(label)
            b.clicked.connect(action)
            btns.addWidget(b)
        self.done_button = QPushButton("Отметить выполненной")
        self.done_button.clicked.connect(self.complete_selected_task)
        btns.addWidget(self.done_button)
        lay.addLayout(btns)
        self.refresh()

    def refresh(self):
        if not self.app.rem.connected:
            self.status.setText("Подключи Николаса к NPCore")
            return
        self.status.setText("Загружаю задачи…")
        self.app.companion.tasks()

    def _render(self, checked=None):
        selected = self.list.currentItem()
        selected_id = selected.data(Qt.ItemDataRole.UserRole) if selected else None
        self.list.clear()
        for task in self.items:
            if task.get("done") and not self.show_done.isChecked():
                continue
            deadline = task.get("deadline_at")
            try:
                date = (dt.datetime.fromtimestamp(deadline).strftime(" · %d.%m %H:%M")
                        if type(deadline) is int else "")
            except (OverflowError, OSError, ValueError):
                date = ""
            priority = "❗ " if task.get("priority") == "high" and not task.get("done") else ""
            entry = QListWidgetItem(("✓ " if task.get("done") else "□ ") + priority
                                    + str(task.get("text") or "") + date)
            entry.setData(Qt.ItemDataRole.UserRole, task["id"])
            self.list.addItem(entry)
            if task["id"] == selected_id:
                self.list.setCurrentItem(entry)

    def loaded(self, data, err):
        if err or not isinstance(data, dict) or not data.get("ok"):
            if self._submitted_done_id is None:
                self.done_button.setEnabled(True)
            self._verify_done_id = None
            detail = err[1] if err else str((data or {}).get("error") or "некорректный ответ сервера")
            self.status.setText("Ошибка загрузки: " + detail)
            return
        self.items = [v for v in data.get("items", []) if isinstance(v, dict) and type(v.get("id")) is int]
        self.items.sort(key=lambda v: (bool(v.get("done")), v.get("deadline_at") is None,
                                      v.get("deadline_at") or 0, v["id"]))
        self._render()
        outstanding = sum(not bool(v.get("done")) for v in self.items)
        message = f"Открытых задач: {outstanding} · всего: {len(self.items)}"
        if self._verify_done_id is not None:
            target = next((v for v in self.items if v["id"] == self._verify_done_id), None)
            if target is not None and not target.get("done"):
                message = "Сервер не закрыл задачу. " + message
            else:
                message = "Задача выполнена. " + message
            self._verify_done_id = None
            self.done_button.setEnabled(True)
        if self._submitted_done_id is not None:
            message = "Отмечаю выполнение…"
        self.status.setText(message)

    def create(self):
        text, ok = russian_text_input(self, "Новая задача NPCore", "Название задачи:")
        if ok and text.strip():
            self.status.setText("Создаю задачу…")
            self.app.companion.create(text.strip())

    def complete_selected_task(self):
        current = self.list.currentItem()
        if current is None:
            self.status.setText("Выбери задачу из списка")
            return
        tid = current.data(Qt.ItemDataRole.UserRole)
        target = next((x for x in self.items if x.get("id") == tid), None)
        if target is None:
            self.status.setText("Задача не найдена. Обнови список")
            return
        if target.get("done"):
            self.status.setText("Задача уже выполнена")
            return
        if self._submitted_done_id is not None or self._verify_done_id is not None:
            return
        self._submitted_done_id = tid
        self.done_button.setEnabled(False)
        self.status.setText("Отмечаю выполнение…")
        self.app.companion.done(tid)

    def saved(self, data, err, kind=""):
        if err or not isinstance(data, dict) or not data.get("ok"):
            if kind == "done":
                self._submitted_done_id = None
                self._verify_done_id = None
                self.done_button.setEnabled(True)
            detail = err[1] if err else str((data or {}).get("error") or "неизвестная ошибка")
            self.status.setText("Ошибка выполнения: " + detail)
            return
        if kind == "done":
            self._verify_done_id = self._submitted_done_id
            self._submitted_done_id = None
            self.status.setText("Проверяю выполнение на сервере…")
        self.refresh()

class NPCoreCompanion(QObject):
    response = Signal(str, object, object)

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.response.connect(self._on_result)
        self._pending = set()
        self.report_timer = QTimer(self)
        self.report_timer.timeout.connect(self.maybe_auto_report)
        self.report_timer.start(60000)
        QTimer.singleShot(5000, self.maybe_auto_report)

    def _run(self, kind, method, path, body=None):
        if not self.app.rem.link:
            return
        if kind in self._pending:
            return
        self._pending.add(kind)
        server, token = self.app.rem.link

        def job():
            try:
                reply = http_json(method, server + path, token, body, timeout=130 if kind == "voice" else 80 if kind == "chat" else 20)
                self.response.emit(kind, reply, None)
            except Exception as e:
                self.response.emit(kind, None, _http_error(e))
        threading.Thread(target=job, daemon=True, name="nicholas-companion-" + kind).start()

    def tasks(self):
        self._run("tasks", "GET", "/api/desk/todos")

    def create(self, text):
        self._run("create", "POST", "/api/desk/todos", {"text": text[:500]})

    def done(self, task_id):
        self._run("done", "POST", f"/api/desk/todos/{task_id}/done", {})

    def chat(self, text, history, focus=None):
        self._run("chat", "POST", "/api/desk/chat",
                  {"text": text, "history": history, "focus": focus})

    def windows_intent(self, text, history):
        entries = normalize_allowed_programs(self.app.state.get("allowed_programs", []))
        names = [item["name"] for item in entries[:20]]
        self._run("windows_intent", "POST", "/api/desk/windows/interpret",
                  {"text": text[:300], "history": history[-6:],
                   "allowed_programs": names})

    def voice(self, wav):
        self._run("voice", "POST", "/api/desk/voice",
                  {"audio_b64": base64.b64encode(wav).decode("ascii")})

    def voice_create(self, text):
        self._run("voice_create", "POST", "/api/desk/todos", {"text": text[:500]})

    def voice_done(self, task_id):
        self._run("voice_done", "POST", f"/api/desk/todos/{task_id}/done", {})

    def record_preview(self, operation):
        self._run("record_preview", "POST", "/api/desk/records/preview",
                  {k: operation[k] for k in ("section", "id", "list_id") if k in operation})

    def record_delete(self, token):
        self._run("record_delete", "POST", "/api/desk/records/delete",
                  {"confirm_token": token})

    def report(self, period, automatic=False):
        self._run("report:" + period + (":auto" if automatic else ":manual"), "GET", "/api/desk/todos")

    def maybe_auto_report(self):
        if not self.app.state.get("npcore_daily_reports", True) or not self.app.rem.connected:
            return
        if self.app.probe.busy or self.app.state.get("hidden") or self.app.pet.activity in ("sleep", "nap_desk"):
            return
        now = dt.datetime.now()
        period = "morning" if 8 <= now.hour < 12 else "evening" if 19 <= now.hour < 23 else None
        if not period or self.app.state.get("npcore_last_" + period) == now.date().isoformat():
            return
        self.report(period, automatic=True)

    def _on_result(self, kind, data, err):
        self._pending.discard(kind)
        if kind == "voice":
            dlg = self.app._npcore_chat
            if dlg:
                dlg.voice_result(data, err)
            return
        if kind == "windows_intent":
            dlg = self.app._npcore_chat
            if dlg:
                dlg.pc_intent_result(data, err)
            return
        if kind in ("record_preview", "record_delete"):
            dlg = self.app._npcore_chat
            if dlg:
                if kind == "record_preview":
                    dlg.record_preview_result(data, err)
                else:
                    dlg.record_delete_result(data, err)
            return
        if kind in ("voice_create", "voice_done"):
            dlg = self.app._npcore_chat
            if dlg:
                dlg.voice_action_result(data, err)
            return
        if kind == "chat":
            dlg = self.app._npcore_chat
            if dlg:
                dlg.finished_answer(data, err)
            return
        if kind == "tasks":
            dlg = self.app._npcore_tasks
            if dlg:
                dlg.loaded(data, err)
            return
        if kind in ("create", "done"):
            dlg = self.app._npcore_tasks
            if dlg:
                dlg.saved(data, err, kind)
            return
        if kind.startswith("report:"):
            if err or not isinstance(data, dict) or not data.get("ok"):
                if not kind.endswith(":auto"):
                    self.app.pet.say("status", force=True, report="Не получил отчёт NPCore: " + (err[1] if err else "ошибка сервера"))
                return
            _, period, mode = kind.split(":")
            text = npcore_report_text(data.get("items") or [], self.app.rem.upcoming(5), period)
            weather = getattr(self.app.weather, "current", None)
            if isinstance(weather, dict) and time.time() - float(getattr(self.app.weather, "updated_at", 0)) < WEATHER_STALE_SEC:
                temp = weather.get("temperature")
                if isinstance(temp, (int, float)):
                    summary = f"{temp:+.0f} °C"
                    if weather.get("desc"):
                        summary += ", " + str(weather["desc"])[:45]
                    text += "\nПогода: " + summary + "."
            if mode == "auto":
                self.app.state["npcore_last_" + period] = dt.datetime.now().date().isoformat()
                save_state(self.app.state)
            self.app.pet.say("status", force=True, report=text)
            if self.app.tray and mode == "auto":
                self.app.rem.suspend_tray_reminder(12)
                self.app.tray.showMessage("Николас · " + ("утро" if period == "morning" else "вечер"),
                                          text[:220], QSystemTrayIcon.MessageIcon.Information, 12000)



#НП: Безопасная подготовка корпоративного ПК к сдаче без удаления рабочих данных.
HANDOVER_ITEMS = (
    "Проверены личные файлы; нужное сохранено с разрешения работодателя",
    "Выполнен выход из личных аккаунтов и браузерной синхронизации",
    "Отключена личная привязка NPCore",
    "Отключена голосовая активация по имени «Николас»",
    "Проверены личные данные Николаса и другие персональные программы",
    "Корпоративные документы и средства защиты оставлены нетронутыми",
    "Передача компьютера согласована с ИТ-отделом",
)


def handover_report(checked: dict[str, bool], *, connected: bool) -> str:
    lines = ["ПОДГОТОВКА ПК К СДАЧЕ", "Чек-лист самопроверки — не подтверждает очистку Windows.", ""]
    lines += [("[x] " if checked.get(item, False) else "[ ] ") + item for item in HANDOVER_ITEMS]
    lines += ["", "NPCore: " + ("подключён" if connected else "локально отключён"),
              "При отсутствии интернета отзыв токена на сервере необходимо проверить отдельно.",
              "Удаление корпоративных данных и сброс Windows — только через ИТ-службу."]
    return "\n".join(lines)


class WorkstationHandoverDialog(QDialog):
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self.setWindowTitle("Николас · Подготовка ПК к сдаче")
        self.resize(720, 610)
        self.setMinimumWidth(560)
        self.setStyleSheet("""
            QDialog {background:#10161d;color:#e6edf3;}
            QLabel, QCheckBox {color:#e6edf3;font-size:12px;}
            QCheckBox {spacing:9px;padding:4px;}
            QListWidget {background:#161b22;color:#e6edf3;border:1px solid #56606e;padding:6px;}
            QListWidget::item {padding:5px;}
            QListWidget::item:selected {background:#1f6f43;color:white;}
            QPushButton {background:#223a33;color:white;border:1px solid #4ade80;
                         border-radius:5px;padding:8px;}
            QPushButton:disabled {background:#273039;color:#919ba7;border-color:#56606e;}
        """)
        layout = QVBoxLayout(self)
        warning = QLabel(
            "Рабочий компьютер принадлежит работодателю. Этот мастер ничего не "
            "удаляет, не сбрасывает Windows, не очищает журналы и не меняет "
            "корпоративные настройки. Отмечай пункты только после личной проверки."
        )
        warning.setWordWrap(True)
        layout.addWidget(warning)
        header = QLabel("Чек-лист перед передачей")
        header.setStyleSheet("font-size:14px;font-weight:600;color:#4ade80;")
        layout.addWidget(header)
        self.checks = {}
        for label in HANDOVER_ITEMS:
            box = QCheckBox(label)
            box.setToolTip("Этот пункт отмечается вручную; Николас не выполняет очистку автоматически.")
            self.checks[label] = box
            layout.addWidget(box)
        layout.addWidget(QLabel("Места для ручной проверки"))
        self.folders = QListWidget()
        self.folders.setMaximumHeight(130)
        home = Path(os.environ.get("USERPROFILE") or str(Path.home()))
        locations = (("Рабочий стол", home / "Desktop"),
                     ("Документы", home / "Documents"),
                     ("Загрузки", home / "Downloads"),
                     ("Изображения", home / "Pictures"),
                     ("Данные Николаса", DATA_DIR),
                     ("Локальная голосовая модель NicholasVoice", NICHOLAS_VOICE_DIR))
        for label, path in locations:
            item = QListWidgetItem(f"{label} — {path}")
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.folders.addItem(item)
        self.folders.setCurrentRow(0)
        layout.addWidget(self.folders)
        locations_row = QHBoxLayout()
        browse = QPushButton("Открыть папку")
        browse.clicked.connect(self.open_folder)
        locations_row.addWidget(browse)
        accounts = QPushButton("Личные аккаунты Windows")
        accounts.clicked.connect(self.open_accounts)
        locations_row.addWidget(accounts)
        layout.addLayout(locations_row)
        self.link_status = QLabel()
        self.link_status.setWordWrap(True)
        layout.addWidget(self.link_status)
        self.disconnect = QPushButton("Отключить NPCore на этом компьютере")
        self.disconnect.clicked.connect(self.disconnect_npcore)
        layout.addWidget(self.disconnect)
        self.wake_status = QLabel()
        self.wake_status.setWordWrap(True)
        layout.addWidget(self.wake_status)
        self.disable_wake = QPushButton("Отключить активацию по имени")
        self.disable_wake.clicked.connect(self.disable_voice_activation)
        layout.addWidget(self.disable_wake)
        notice = QLabel(
            "Для полного сброса Windows, удаления профиля или переустановки ОС "
            "передай компьютер уполномоченному ИТ-специалисту."
        )
        notice.setWordWrap(True)
        layout.addWidget(notice)
        bottom = QHBoxLayout()
        copy = QPushButton("Скопировать чек-лист")
        copy.clicked.connect(self.copy_checklist)
        bottom.addWidget(copy)
        bottom.addStretch(1)
        close = QPushButton("Закрыть")
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        layout.addLayout(bottom)
        self.refresh_status()

    def refresh_status(self):
        connected = self.app.rem.connected
        self.link_status.setText("NPCore: " + ("подключён" if connected else "локально отключён"))
        self.disconnect.setEnabled(connected)
        awake = bool(self.app.state.get("wake_by_name", True))
        self.wake_status.setText(
            "Активация по имени: " + ("включена" if awake else "отключена"))
        self.disable_wake.setEnabled(awake)

    def disable_voice_activation(self):
        if not self.app.state.get("wake_by_name", True):
            self.refresh_status()
            return
        answer = russian_question(
            self, "Отключение голосовой активации",
            "Отключить фоновое распознавание обращения «Николас» на этом ПК?\n"
            "Модель останется на диске для ручной проверки перед сдачей.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.app._toggle_wake(False)
        self.refresh_status()

    def open_folder(self):
        item = self.folders.currentItem()
        if item is None:
            return
        folder = Path(item.data(Qt.ItemDataRole.UserRole))
        if not folder.is_dir():
            russian_information(self, "Подготовка ПК к сдаче",
                                    "Папка не найдена: " + str(folder))
            return
        try:
            if not IS_WIN:
                raise OSError("Открытие папок поддерживается только в Windows")
            os.startfile(str(folder))
        except OSError as exc:
            russian_warning(self, "Подготовка ПК к сдаче",
                                "Не удалось открыть папку: " + str(exc))

    def open_accounts(self):
        try:
            if not IS_WIN:
                raise OSError("Этот раздел доступен только в Windows")
            os.startfile("ms-settings:emailandaccounts")
        except OSError as exc:
            russian_warning(self, "Подготовка ПК к сдаче",
                                "Не удалось открыть настройки: " + str(exc))

    def disconnect_npcore(self):
        if not self.app.rem.connected:
            self.refresh_status()
            return
        answer = russian_question(
            self, "Отключить NPCore",
            "Отключить личный NPCore от этого ПК?\n\n"
            "Локальная привязка будет удалена. Отзыв токена на сервере "
            "потребует доступного соединения; записи и задачи на сервере сохранятся.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.app.rem.disconnect()
        self.refresh_status()
        russian_information(
            self, "NPCore", "Локальная привязка удалена. Проверь отзыв доступа "
            "к устройству в NPCore, особенно если интернета сейчас нет.")

    def copy_checklist(self):
        result = handover_report(
            {label: cb.isChecked() for label, cb in self.checks.items()},
            connected=self.app.rem.connected)
        QGuiApplication.clipboard().setText(result)
        russian_information(self, "Подготовка ПК к сдаче",
                                "Чек-лист скопирован в буфер обмена.")



#НП: Диагностика читает только состояния компонентов, без токенов и содержимого записей NPCore.
def nicholas_diagnostic_lines(app, *, now: float | None = None) -> list[tuple[str, str]]:
    if now is None:
        now = time.time()
    link = app.rem
    names = {"ok": "Соединение установлено", "off": "Не подключён",
             "auth": "Требуется переподключение", "old": "Нужна новая версия сервера",
             "net": "Нет связи с сервером", "err": "Ошибка связи"}
    connected = bool(link.connected)
    status = names.get(str(link.status), "Требует проверки") if connected else "Не подключён"
    last_ok = getattr(link, "last_ok", 0)
    recent = (f"{int(now - last_ok)} с назад"
              if type(last_ok) in (int, float) and 0 < last_ok <= now
              else "Нет успешного ответа в текущем сеансе")
    if not app.state.get("voice_control_enabled", True):
        voice = "Голосовое управление отключено (микрофон не используется)"
    elif not app.state.get("wake_by_name", False):
        voice = "Отключена пользователем"
    elif app.wake.installing:
        voice = "Установка модели"
    elif not wake_assets_present():
        voice = "Отсутствует локальная модель"
    elif app.wake.failed:
        voice = "Приостановлена после ошибок"
    elif app.wake.paused:
        voice = "На паузе (диалог или другое действие)"
    else:
        voice = "Включена"
    hotkey = getattr(app, "hotkey", None)
    if not app.state.get("hotkey", False):
        key = "Выключена"
    elif hotkey is None:
        key = "Не зарегистрирована"
    elif hotkey.ok:
        key = "Зарегистрирована"
    else:
        key = "Занята другой программой"
    script_mode = not getattr(sys, "frozen", False) and SCRIPT_PATH.name.casefold() == "nicholas.py"
    update_status = ("Доступно при подключении NPCore" if connected else
                     "Нужно подключение к NPCore") if script_mode else "Недоступно для данного способа запуска"
    error_file = SCRIPT_PATH.with_name("Nicholas-update-error.txt")
    frame = getattr(getattr(app, "pet", None), "frame", None)
    frame_ms = frame.interval() if frame is not None else 0
    cpu_percent = getattr(getattr(app, "cpu_meter", None), "percent", None)
    return [
        ("Операционная система", "Windows" if IS_WIN else "Другая ОС"),
        ("Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"),
        ("Переносимый Runtime", "Найден" if (ROOT / "Runtime" / "pythonw.exe").is_file()
                                  else "Не найден рядом с приложением"),
        ("NPCore", status),
        ("Последний успешный ответ NPCore", recent),
        ("Активация по имени", voice),
        ("Чувствительность микрофона", {"maximum": "Максимальная (тихий голос)", "high": "Высокая", "normal": "Обычная", "low": "Низкая"}.get(app.state.get("mic_sensitivity", "normal"), "Обычная")),
        ("Ошибок микрофона подряд", str(getattr(app.wake, "_fails", 0))),
        ("Речевых записей в сеансе", str(getattr(app.wake, "capture_count", 0))),
        ("Распознано обращений", str(getattr(app.wake, "wake_count", 0))),
        ("Последнее подтверждение имени для жеста",
         dt.datetime.fromtimestamp(app.wake.last_wake_ack_at).strftime("%H:%M:%S")
         if getattr(app.wake, "last_wake_ack_at", 0) else "Не было"),
        ("Основание последнего жеста",
         str(getattr(app.wake, "last_wake_ack_origin", "Нет"))),
        ("Фраза, вызвавшая жест",
         str(getattr(app.wake, "last_wake_ack_phrase", "") or "Нет данных")),
        ("Текущая анимация персонажа", str(getattr(getattr(app, "pet", None), "activity", "неизвестно"))),
        ("Экономия ресурсов", "Включена" if app.state.get("resource_saver", True) else "Выключена"),
        ("Частота перерисовки",
         str(round(1000 / frame_ms)) + " кадров/с" if frame_ms > 0 else "Нет данных"),
        ("Загрузка CPU Николасом",
         f"{cpu_percent:.1f}% от всех логических процессоров"
         if cpu_percent is not None else "Вычисляется"),
        ("Последняя фраза Vosk", getattr(app.wake, "last_recognized_phrase", "") or "Нет данных"),
        ("Длительность захвата и потокового распознавания",
         str(app.wake.last_audio_capture_ms) + " мс"
         if getattr(app.wake, "last_audio_capture_ms", None) is not None else "Нет данных"),
        ("Завершение распознавания Vosk",
         str(app.wake.last_vosk_finalize_ms) + " мс"
         if getattr(app.wake, "last_vosk_finalize_ms", None) is not None else "Нет данных"),
        ("Выполнение команды закрытия окна",
         str(app.wake.last_window_action_ms) + " мс"
         if getattr(app.wake, "last_window_action_ms", None) is not None else "Нет данных"),
        ("Последнее распознавание", dt.datetime.fromtimestamp(app.wake.last_wake_at).strftime("%H:%M:%S") if getattr(app.wake, "last_wake_at", 0) else "Нет"),
        ("Горячая клавиша", key),
        ("Обновление Nicholas", update_status),
        ("Процесс обновления", "Выполняется" if app._github_update_busy else "Не выполняется"),
        ("Предыдущая ошибка обновления", "Есть локальный отчёт" if error_file.is_file() else "Нет отчёта"),
    ]


def probe_nicholas_microphone_capture(recorder=None, *, duration=1.5) -> str:
    """Проверяет открытие устройства и запуск записи. Записанный звук не сохраняет."""
    if not IS_WIN:
        return "Проверка захвата доступна только в Windows."
    record = recorder or _nicholas_record_microphone
    stop = threading.Event()
    timer = threading.Timer(duration, stop.set)
    timer.daemon = True
    timer.start()
    try:
        record(stop)
    except OSError:
        return "Не удалось открыть микрофон или начать запись. Проверь разрешения Windows и другие приложения."
    except Exception:
        return "Ошибка пробной записи. Проверь устройство и настройки Windows."
    finally:
        stop.set()
        timer.cancel()
    return "Захват микрофона запущен успешно. Качество и разборчивость речи не проверялись."


class NicholasDiagnosticsDialog(QDialog):
    probe_result = Signal(str, str)
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self._probe_busy = set()
        self._probe_messages = {}
        self._probe_history = deque(maxlen=12)
        self._resume_wake_after_mic_probe = False
        self.probe_result.connect(self._finish_probe)
        self.setWindowTitle("Николас · Диагностика")
        self.resize(670, 480)
        self.setStyleSheet("""
            QDialog {background:#10161d;color:#e6edf3;}
            QLabel {color:#e6edf3;}
            QPlainTextEdit {background:#161b22;color:#e6edf3;border:1px solid #56606e;
                            border-radius:5px;padding:10px;font-size:13px;}
            QPushButton {background:#223a33;color:white;border:1px solid #4ade80;
                         border-radius:5px;padding:8px;}
        """)
        layout = QVBoxLayout(self)
        heading = QLabel("Состояние компонентов Nicholas")
        heading.setStyleSheet("font-size:16px;font-weight:600;color:#4ade80;")
        layout.addWidget(heading)
        message = QLabel("Последнее известное состояние. Диагностика не отправляет "
                         "данные на сервер и не выполняет новых сетевых запросов.")
        message.setWordWrap(True)
        layout.addWidget(message)
        self.report = QPlainTextEdit(self)
        self.report.setReadOnly(True)
        layout.addWidget(self.report)
        actions = QHBoxLayout()
        self.network_button = QPushButton("Проверить NPCore")
        self.network_button.clicked.connect(self.check_network)
        actions.addWidget(self.network_button)
        self.mic_button = QPushButton("Проверить микрофон")
        self.mic_button.setEnabled(bool(self.app.state.get("voice_control_enabled", True)))
        self.mic_button.clicked.connect(self.check_microphone)
        actions.addWidget(self.mic_button)
        refresh = QPushButton("Обновить")
        refresh.clicked.connect(self.refresh_report)
        actions.addWidget(refresh)
        copy = QPushButton("Скопировать отчёт")
        copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.report.toPlainText()))
        actions.addWidget(copy)
        actions.addStretch(1)
        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        actions.addWidget(close)
        layout.addLayout(actions)
        self.refresh_report()

    def refresh_report(self):
        rows = nicholas_diagnostic_lines(self.app)
        text = "\n".join(f"{title}: {value}" for title, value in rows)
        for title, value in self._probe_messages.items():
            text += f"\n{title}: {value}"
        if self._probe_history:
            text += "\n\nИстория проверок текущего окна:"
            for item in self._probe_history:
                text += "\n" + item
        self.report.setPlainText(text)

    def _start_probe(self, name, worker):
        if name in self._probe_busy:
            return
        self._probe_busy.add(name)
        button = self.network_button if name == "Проверка NPCore" else self.mic_button
        button.setEnabled(False)
        self._probe_messages[name] = "Проверяю…"
        self.refresh_report()

        def run():
            try:
                value = worker()
            except Exception:
                log.warning("Диагностика %s завершилась с ошибкой", name)
                value = "Проверка не завершена. Повтори её позже."
            self.probe_result.emit(name, value)

        threading.Thread(target=run, name="nicholas-diagnostic", daemon=True).start()

    def _finish_probe(self, name, value):
        self._probe_busy.discard(name)
        self._probe_messages[name] = value
        self._probe_history.append(f"{dt.datetime.now():%H:%M:%S} — {name}: {value}")
        if name == "Проверка микрофона" and self._resume_wake_after_mic_probe:
            self._resume_wake_after_mic_probe = False
            self.app.wake.resume()
        button = self.network_button if name == "Проверка NPCore" else self.mic_button
        button.setEnabled(name != "Проверка микрофона" or
                          bool(self.app.state.get("voice_control_enabled", True)))
        self.refresh_report()

    def check_network(self):
        link = self.app.rem.link
        if not link:
            self._probe_messages["Проверка NPCore"] = "Не подключён. Выполни привязку NPCore."
            self.refresh_report()
            return
        server, token = link

        def probe():
            try:
                response = http_json("GET", server + "/api/desk/reminders", token, timeout=7)
                if not isinstance(response, dict):
                    return "Ответ получен, но имеет неожиданный формат."
                return "Сервер ответил, авторизация успешна."
            except Exception as exc:
                category, _ = _http_error(exc)
                return {"auth": "Авторизация не прошла. Переподключи NPCore.",
                        "net": "Нет связи с NPCore. Проверь сеть и адрес сервера.",
                        "old": "Сервер не поддерживает проверяемый маршрут.",
                        "err": "Сервер вернул ошибку."}.get(category, "Ошибка соединения.")

        self._start_probe("Проверка NPCore", probe)

    def check_microphone(self):
        if not self.app.state.get("voice_control_enabled", True):
            self._probe_messages["Проверка микрофона"] = "Голосовое управление выключено. Микрофон не открывался."
            self.refresh_report()
            return
        if "Проверка микрофона" in self._probe_busy:
            return
        if not IS_WIN:
            self._start_probe("Проверка микрофона", probe_nicholas_microphone_capture)
            return
        self._resume_wake_after_mic_probe = not self.app.wake.paused
        if self._resume_wake_after_mic_probe:
            self.app.wake.pause()

        def probe():
            worker = self.app.wake.worker
            if worker is not None and worker.is_alive():
                worker.join(timeout=3.0)
                if worker.is_alive():
                    return "Фоновое прослушивание ещё не остановлено. Повтори проверку."
            return probe_nicholas_microphone_capture()

        self._start_probe("Проверка микрофона", probe)


#НП: Только явно разрешённые локальные EXE и PYW, без сетевых путей и произвольных аргументов.
def normalize_allowed_programs(entries) -> list[dict[str, str]]:
    if not isinstance(entries, list):
        return []
    result = []
    seen = set()
    dangerous = frozenset(("cmd.exe", "powershell.exe", "pwsh.exe", "wscript.exe",
                           "cscript.exe", "mshta.exe", "rundll32.exe",
                           "regsvr32.exe", "msiexec.exe"))
    for item in entries[:60]:
        if not isinstance(item, dict):
            continue
        alias = item.get("name")
        path = item.get("path")
        if not isinstance(alias, str) or not isinstance(path, str):
            continue
        alias = " ".join(alias.strip().split())
        folded = alias.casefold().replace("ё", "е")
        if (not 1 <= len(alias) <= 36 or
                not re.fullmatch(r"[а-яА-ЯёЁa-zA-Z0-9][а-яА-ЯёЁa-zA-Z0-9 _.-]{0,35}", alias) or
                folded in seen or len(result) >= 20):
            continue
        #НП: UNC, относительные пути, device paths и аргументы запуска запрещены.
        if (not 5 <= len(path) <= 320 or path.startswith(("\\\\", "//")) or
                not re.fullmatch(r"[A-Za-z]:\\[^\"*?<>|:\r\n\x00]+\.(?:exe|pyw)", path, re.IGNORECASE) or
                any(part in ("", ".", "..") for part in path[3:].split("\\")) or
                not ntpath.isabs(path) or
                ntpath.basename(path).casefold() in dangerous):
            continue
        seen.add(folded)
        program = {"name": alias, "path": ntpath.normpath(path)}
        raw_aliases = item.get("aliases", [])
        if isinstance(raw_aliases, list):
            aliases = []
            for raw in raw_aliases[:12]:
                if not isinstance(raw, str):
                    continue
                value = " ".join(raw.casefold().replace("ё", "е").split())
                if (3 <= len(value) <= 48 and re.fullmatch(r"[а-яa-z0-9 ]+", value)
                        and value != folded and value not in aliases):
                    aliases.append(value)
                if len(aliases) >= 10:
                    break
            if aliases:
                program["aliases"] = aliases
        result.append(program)
    return result


def approved_program_launch_argv(path: Path, runtime_dir: Path) -> list[str]:
    """Для PYW используется только переносимый pythonw.exe из Launcher/Runtime."""
    if ntpath.splitext(str(path))[1].casefold() == ".pyw":
        pythonw = runtime_dir / "pythonw.exe"
        if not pythonw.is_file() or pythonw.is_symlink():
            raise OSError("Не найден переносимый Runtime\\pythonw.exe для запуска PYW")
        return [str(pythonw), str(path)]
    return [str(path)]


#НП: Отделяем запросы на приложения от обычных вопросов NPCore.
def unresolved_activation_target(text: str) -> str | None:
    if not isinstance(text, str) or not 0 < len(text) <= 130:
        return None
    phrase = text.casefold().replace("ё", "е").strip()
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра)\s+", "", phrase)
    if not re.match(r"^включ(?:и|ить)\b", phrase):
        return None
    return requested_program_target(text)


def requested_program_target(text: str) -> str | None:
    if not isinstance(text, str) or not 0 < len(text) <= 130:
        return None
    phrase = text.casefold().replace("ё", "е").strip()
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", "", phrase)
    phrase = re.sub(r"[.!?]+$", "", phrase).strip()
    match = re.fullmatch(r"(?:открой|открыть|запусти|запустить|включи|включить)\s+(?:программу\s+|приложение\s+)?([а-яa-z0-9][а-яa-z0-9 ._-]{0,49})", phrase)
    return " ".join(match.group(1).split()) if match else None


KNOWN_APP_NAMES = frozenset((
    "google chrome", "гугл хром", "хром", "chrome", "google", "гугл", "firefox",
    "mozilla firefox", "edge", "microsoft edge", "telegram",
    "телеграм", "discord", "дискорд", "visual studio code",
    "vs code", "word", "excel", "paint", "spotify",
))


def program_phrase_needs_configuration(text: str, entries) -> bool:
    name = requested_program_target(text)
    if name is None or allowed_program_for_phrase(text, entries) is not None:
        return False
    return normalized_program_voice_name(name) in KNOWN_APP_NAMES or name in KNOWN_APP_NAMES or bool(re.search(
        r"(?:открой|открыть|запусти|запустить|включи|включить)\s+(?:программу|приложение)\s+",
        text.casefold().replace("ё", "е"),
    ))


PROGRAM_VOICE_ALIASES = {
    "google chrome": ("google chrome", "гугл хром", "хром", "chrome", "google", "гугл"),
    "telegram": ("telegram", "телеграм"),
    "microsoft edge": ("microsoft edge", "майкрософт эдж", "edge", "эдж"),
    "mozilla firefox": ("mozilla firefox", "firefox", "фаерфокс"),
    "visual studio code": ("visual studio code", "vs code", "вс код"),
}


def normalized_program_voice_name(name: str) -> str:
    normalized = " ".join(name.casefold().replace("ё", "е").split())
    for canonical, variants in PROGRAM_VOICE_ALIASES.items():
        if normalized in variants:
            return canonical
    return normalized


def allowed_program_for_phrase(text, entries):
    if not isinstance(text, str) or not 0 < len(text) <= 130:
        return None
    phrase = text.strip().casefold().replace("ё", "е")
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = re.sub(r"\s+", " ", phrase).strip()
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра)\s+", "", phrase)
    phrase = " ".join(phrase.split())
    match = re.fullmatch(r"(?:открой|открыть|запусти|запустить|включи|включить)\s+(?:программу\s+|приложение\s+)?(.+)", phrase)
    if not match:
        return None
    target = match.group(1).strip()
    matches = []
    for program in normalize_allowed_programs(entries):
        if (target == program["name"].casefold().replace("ё", "е") or
                target in program.get("aliases", []) or any(
                target in variants and program["name"].casefold().replace("ё", "е") in variants
                for variants in (
                    ("google chrome", "гугл хром", "хром", "chrome", "google", "гугл"),
                    ("telegram", "телеграм"),
                    ("microsoft edge", "майкрософт эдж", "edge", "эдж"),
                    ("mozilla firefox", "firefox", "фаерфокс"),
                    ("visual studio code", "vs code", "вс код"),
                ))):
            matches.append(program)
    return matches[0] if len(matches) == 1 else None



def allowed_program_focus_for_phrase(text, entries):
    if not isinstance(text, str) or not 0 < len(text) <= 130:
        return None
    phrase = text.strip().casefold().replace("ё", "е")
    phrase = re.sub(r"^(?:(?:эй|слушай)\s*[,!:;.\-—]*\s*)?(?:николас|ник)\b\s*[,!:;.\-—]*\s*", "", phrase)
    phrase = re.sub(r"\bпожалуйста\b", " ", phrase)
    phrase = re.sub(r"[,!:;.\-—?]+", " ", phrase)
    phrase = re.sub(r"\s+", " ", phrase).strip()
    phrase = re.sub(r"^(?:ты можешь|можешь|не мог бы|будь добр|будь добра)\s+", "", phrase)
    phrase = " ".join(phrase.split())
    match = re.fullmatch(r"(?:переключись на|переключиться на|перейди в|покажи окно|покажи|верни|выведи окно|подними окно)\s+(.+)", phrase)
    if not match:
        match = re.fullmatch(r"(?:выведи|подними|перемести|верни)\s+(.+?)\s+на (?:первый|передний) план", phrase)
    if not match:
        match = re.fullmatch(r"(?:выведи|подними)\s+на (?:первый|передний) план\s+(.+)", phrase)
    if not match:
        return None
    matches = []
    for program in normalize_allowed_programs(entries):
        if (match.group(1).strip() == program["name"].casefold().replace("ё", "е") or
                match.group(1).strip() in program.get("aliases", [])):
            matches.append(program)
    return matches[0] if len(matches) == 1 else None


def focus_allowed_program_window(program, candidates):
    target = ntpath.normcase(program["path"])
    for candidate in candidates:
        if len(candidate) < 4:
            continue
        hwnd, executable, title, image_path = candidate[:4]
        if (type(hwnd) is int and hwnd > 0 and isinstance(title, str) and title.strip()
                and isinstance(image_path, str) and ntpath.normcase(image_path) == target
                and ntpath.basename(image_path).casefold() == executable):
            return hwnd
    return None


class NicholasAllowedProgramsDialog(QDialog):
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self.setWindowTitle("Николас · Разрешённые программы")
        self.resize(700, 440)
        self.setStyleSheet("""
            QDialog {background:#10161d;color:#e6edf3;}
            QLabel {color:#e6edf3;}
            QListWidget {background:#161b22;color:#e6edf3;border:1px solid #56606e;
                         border-radius:5px;padding:8px;}
            QPushButton {background:#223a33;color:white;border:1px solid #4ade80;
                         border-radius:5px;padding:8px;}
        """)
        layout = QVBoxLayout(self)
        hint = QLabel("Добавляй только программы, которым доверяешь. Николас не принимает пути "
                      "от ИИ: запуск разрешён лишь по выбранному имени, после подтверждения.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.items = QListWidget()
        layout.addWidget(self.items)
        buttons = QHBoxLayout()
        add = QPushButton("Добавить EXE / PYW…")
        add.clicked.connect(self.add_program)
        buttons.addWidget(add)
        aliases_button = QPushButton("Синонимы названия…")
        aliases_button.clicked.connect(self.edit_aliases)
        buttons.addWidget(aliases_button)
        remove = QPushButton("Удалить из списка")
        remove.clicked.connect(self.remove_program)
        buttons.addWidget(remove)
        buttons.addStretch()
        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)
        self.refresh_items()

    def refresh_items(self):
        self.items.clear()
        for app in normalize_allowed_programs(self.app.state.get("allowed_programs", [])):
            item = QListWidgetItem(f'{app["name"]} — {ntpath.basename(app["path"])}')
            item.setData(Qt.ItemDataRole.UserRole, app["name"])
            item.setToolTip(app["path"])
            self.items.addItem(item)

    def add_program(self):
        if not IS_WIN:
            russian_warning(self, "Разрешённые программы", "Доступно только в Windows.")
            return
        entries = normalize_allowed_programs(self.app.state.get("allowed_programs", []))
        if len(entries) >= 20:
            russian_warning(self, "Разрешённые программы", "Не более 20 программ.")
            return
        path, _ = QFileDialog.getOpenFileName(self, "Выбери программу или Python-скрипт",
                                               str(Path.home()), "Программы и скрипты (*.exe *.pyw);;Программы Windows (*.exe);;Python без консоли (*.pyw)")
        if not path:
            return
        path = ntpath.normpath(path)
        if not Path(path).is_file() or Path(path).is_symlink():
            russian_warning(self, "Разрешённые программы", "Файл не найден или является ссылкой.")
            return
        name, ok = russian_text_input(self, "Название команды", "Как назвать программу?",
                                      text=ntpath.splitext(ntpath.basename(path))[0][:36])
        if not ok:
            return
        item = {"name": name, "path": path}
        valid = normalize_allowed_programs([item])
        if not valid or len(normalize_allowed_programs(entries + valid)) != len(entries) + 1:
            russian_warning(self, "Разрешённые программы",
                            "Недопустимое или уже занятое имя, либо небезопасный путь.")
            return
        self.app._set("allowed_programs", entries + valid)
        self.refresh_items()

    def edit_aliases(self):
        item = self.items.currentItem()
        if item is None:
            russian_information(self, "Синонимы программы", "Сначала выбери программу.")
            return
        selected = item.data(Qt.ItemDataRole.UserRole)
        entries = normalize_allowed_programs(self.app.state.get("allowed_programs", []))
        program = next((p for p in entries if p["name"] == selected), None)
        if program is None:
            return
        value, ok = russian_text_input(
            self, "Синонимы программы",
            "Введи до 10 синонимов через запятую. Пустое поле удалит все синонимы:",
            text=", ".join(program.get("aliases", [])))
        if not ok:
            return
        raw = [v.strip() for v in value.split(",") if v.strip()]
        normalized = [" ".join(v.casefold().replace("ё", "е").split()) for v in raw]
        if len(raw) > 10 or len(set(normalized)) != len(normalized):
            russian_warning(self, "Синонимы программы", "Не более 10 уникальных синонимов.")
            return
        changed = dict(program)
        changed["aliases"] = raw
        parsed = normalize_allowed_programs([changed])
        if not parsed or parsed[0].get("aliases", []) != normalized:
            russian_warning(self, "Синонимы программы", "Недопустимая фраза (3–48 букв, цифр или пробелов).")
            return
        others = [p for p in entries if p["name"] != selected]
        for alias in normalized:
            if (allowed_program_for_phrase("открой " + alias, others) is not None
                    or allowed_program_focus_for_phrase("покажи " + alias, others) is not None
                    or parse_windows_pc_command("открой " + alias) is not None):
                russian_warning(self, "Синонимы программы", "Фраза уже занята другим действием.")
                return
        entries = [parsed[0] if p["name"] == selected else p for p in entries]
        self.app._set("allowed_programs", entries)
        self.refresh_items()

    def remove_program(self):
        item = self.items.currentItem()
        if item is None:
            return
        selected = item.data(Qt.ItemDataRole.UserRole)
        entries = [entry for entry in normalize_allowed_programs(
            self.app.state.get("allowed_programs", [])) if entry["name"] != selected]
        self.app._set("allowed_programs", entries)
        self.refresh_items()


#НП: Очередь созданных офлайн-записей показываем локально и удаляем только с подтверждением.
def pending_capture_rows(entries) -> list[dict]:
    if not isinstance(entries, list):
        return []
    result = []
    for item in entries[:20]:
        if not isinstance(item, dict):
            continue
        rid = item.get("rid")
        text = item.get("text")
        if not isinstance(rid, str) or not 4 <= len(rid) <= 120:
            continue
        if not isinstance(text, str) or not text.strip():
            continue
        result.append({"rid": rid, "text": text[:1000], "mode": item.get("mode")})
    return result


class NicholasOfflineQueueDialog(QDialog):
    def __init__(self, app):
        super().__init__(None)
        self.app = app
        self.setWindowTitle("Николас · Отложенные записи NPCore")
        self.resize(710, 470)
        self.setStyleSheet("""
            QDialog {background:#10161d;color:#e6edf3;}
            QLabel {color:#e6edf3;}
            QListWidget {background:#161b22;color:#e6edf3;border:1px solid #56606e;
                         border-radius:5px;padding:8px;}
            QPushButton {background:#223a33;color:white;border:1px solid #4ade80;
                         border-radius:5px;padding:8px;}
        """)
        layout = QVBoxLayout(self)
        hint = QLabel("Здесь только записи, сохранённые при отсутствии связи с NPCore. "
                      "Николас отправляет их автоматически после восстановления соединения. "
                      "Удаление из этого списка не удаляет записи с сервера.")
        hint.setWordWrap(True)
        layout.addWidget(hint)
        self.items = QListWidget()
        layout.addWidget(self.items)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        controls = QHBoxLayout()
        retry = QPushButton("Попробовать отправить")
        retry.clicked.connect(self.retry)
        controls.addWidget(retry)
        remove = QPushButton("Удалить отложенную запись")
        remove.clicked.connect(self.remove_selected)
        controls.addWidget(remove)
        update = QPushButton("Обновить список")
        update.clicked.connect(self.refresh_items)
        controls.addWidget(update)
        controls.addStretch()
        close = QPushButton("Закрыть")
        close.clicked.connect(self.accept)
        controls.addWidget(close)
        layout.addLayout(controls)
        self.refresh_items()

    def refresh_items(self):
        self.items.clear()
        entries = pending_capture_rows(self.app.state.get("capture_queue"))
        for entry in entries:
            text = " ".join(entry["text"].split())
            item = QListWidgetItem("🕓 " + (text[:110] + "…" if len(text) > 110 else text))
            item.setData(Qt.ItemDataRole.UserRole, entry["rid"])
            item.setToolTip(entry["text"])
            self.items.addItem(item)
        self.status.setText(f"Отложенных записей: {len(entries)}")

    def retry(self):
        if not self.app.rem.connected:
            self.status.setText("Сначала подключи NPCore. Записи сохраняются локально.")
            return
        busy_before = any(name.startswith("quick:") for name in self.app.rem._busy)
        self.app.flush_captures()
        busy_after = any(name.startswith("quick:") for name in self.app.rem._busy)
        if busy_after and not busy_before:
            self.status.setText("Отправка началась. Запись исчезнет из очереди после ответа NPCore.")
        else:
            self.status.setText("Отправка сейчас недоступна или уже выполняется. Записи сохранены.")

    def remove_selected(self):
        selected = self.items.currentItem()
        if selected is None:
            self.status.setText("Выбери запись из списка.")
            return
        rid = selected.data(Qt.ItemDataRole.UserRole)
        entries = pending_capture_rows(self.app.state.get("capture_queue"))
        item = next((row for row in entries if row["rid"] == rid), None)
        if item is None:
            self.refresh_items()
            return
        accepted = russian_question(
            self, "Удаление отложенной записи",
            "Удалить эту локальную запись без отправки в NPCore?\n\n"
            + item["text"][:300] + "\n\nДействие необратимо.",
        ) == QMessageBox.StandardButton.Yes
        if not accepted:
            self.status.setText("Удаление отменено, запись сохранена.")
            return
        #НП: Нельзя удалять запись, если её уже отправляет фоновый работник.
        active = any(name.startswith("quick:") for name in self.app.rem._busy)
        if active:
            self.status.setText("Идёт отправка. Повтори удаление после завершения.")
            return
        queue = self.app.state.get("capture_queue")
        if not isinstance(queue, list):
            return
        self.app.state["capture_queue"] = [row for row in queue if
                                           not isinstance(row, dict) or row.get("rid") != rid]
        save_state(self.app.state)
        self.refresh_items()



class PersistentCheckMenuFilter(QObject):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._pressed_menu = None
        self._pressed_action = None

    def eventFilter(self, obj, event):
        if not isinstance(obj, QMenu):
            return False
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            action = obj.actionAt(event.position().toPoint())
            if (action is not None and action.isEnabled()
                    and action.isCheckable() and action.menu() is None):
                self._pressed_menu = obj
                self._pressed_action = action
                obj.setActiveAction(action)
                return True
            self._pressed_menu = None
            self._pressed_action = None
        if kind == QEvent.Type.MouseButtonRelease and event.button() == Qt.MouseButton.LeftButton:
            if self._pressed_menu is obj:
                action = self._pressed_action
                self._pressed_menu = None
                self._pressed_action = None
                if (action is not None and action.isEnabled() and action.isCheckable()
                        and action.menu() is None):
                    if obj.actionAt(event.position().toPoint()) is action:
                        action.trigger()
                    return True
            action = obj.actionAt(event.position().toPoint())
            if action is not None and action.isEnabled() and action.isCheckable() and action.menu() is None:
                action.trigger()
                return True
        if kind == QEvent.Type.KeyPress and event.key() in (
                Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            action = obj.activeAction()
            if action is not None and action.isEnabled() and action.isCheckable() and action.menu() is None:
                action.trigger()
                return True
        return False


class NicholasWindowLayerFilter(QObject):
    def __init__(self, app):
        super().__init__(app)
        self.app = app

    def eventFilter(self, widget, event):
        if isinstance(widget, QDialog) and event.type() == QEvent.Type.Polish:
            widget.setWindowFlag(
                Qt.WindowType.WindowStaysOnTopHint,
                bool(self.app.state.get("always_on_top", True)),
            )
        return False


class NicholasApp(QObject):
    github_update_checked = Signal(object, str)

    def __init__(self, server: QLocalServer, launcher: tuple[int, int] | None):
        super().__init__()
        self.server = server
        self.state = load_state()
        self.probe = SysProbe()
        self.pet = Pet(self.state, self.probe)
        self.pet.parent_app = self
        self._window_layer_filter = NicholasWindowLayerFilter(self)
        QApplication.instance().installEventFilter(self._window_layer_filter)
        self._quitting = False
        self.cpu_meter = NicholasCpuMeter()
        self._cpu_timer = QTimer(self)
        self._cpu_timer.timeout.connect(self.cpu_meter.sample)
        self._cpu_timer.start(3000)
        self._github_update_busy = False
        self._persistent_menu_filter = PersistentCheckMenuFilter(self)
        self.github_update_checked.connect(self._github_update_finished)
        self.watch = LauncherWatch(self)
        self.watch.gone.connect(self.quit)
        if launcher:
            self.watch.attach(*launcher)
        self.server.newConnection.connect(self._on_conn)
        self.lc = LaptopCareLink(self)
        self.rem = ReminderLink(self)
        self.calm = CalmSounds(self)
        self.weather = WeatherLink(self)
        self._npcore_chat: NPCoreChatDialog | None = None
        self._npcore_tasks: NPCoreTasksDialog | None = None
        self._handover_dialog: WorkstationHandoverDialog | None = None
        self.companion = NPCoreCompanion(self)
        self.speech = NicholasSpeech(self)
        self.wake = NicholasWakeListener(self)
        self._wake_gesture_early = False
        self.wake.acknowledged.connect(self._on_wake_acknowledged)
        self.wake.progress.connect(self._on_wake_progress)
        self.wake.recording_finished.connect(self._on_wake_recording_finished)
        self.wake.observed.connect(self._on_wake_observed)
        self.wake.rejected.connect(self._on_wake_rejected)
        self.wake.detected.connect(self._on_wake_detected)
        self.wake.notice.connect(self._on_wake_error)
        self._wake_timer = QTimer(self)
        self._wake_timer.timeout.connect(self.wake.refresh)
        self._wake_timer.start(10000)
        QTimer.singleShot(3000, self.wake.refresh)
        QTimer.singleShot(8000, self._prompt_wake_setup)
        self._capture: QuickCaptureDialog | None = None
        self._old_until = 0.0                      # до какого момента не повторять запись на старый сервер
        self.hotkey = GlobalHotkey(self, self.open_capture) if self.state.get("hotkey", True) else None

        self.tray = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(make_icon(), self)
            self.tray.setToolTip("Николас")
            self.tray.activated.connect(self._tray_click)
            self.tray.messageClicked.connect(self.rem.tray_message_clicked)
            self.tray_menu = self.build_menu()
            self.tray_menu.aboutToShow.connect(lambda: self.build_menu(self.tray_menu))
            self.tray.setContextMenu(self.tray_menu)
            self.tray.show()
            t = QTimer(self)
            t.timeout.connect(self._tray_tip)
            t.start(5000)
        if not self.state["hidden"]:
            self.pet.show()
            self.pet._keep_on_top()

    def _prompt_wake_setup(self):
        if (not IS_WIN or not self.state.get("voice_control_enabled", True)
                or not self.state.get("wake_by_name", True)
                or wake_assets_present() or self.state.get("wake_setup_prompted", False)):
            return
        self.state["wake_setup_prompted"] = True
        save_state(self.state)
        answer = russian_question(
            None, "Николас · активация по имени",
            "Активация по имени включена по умолчанию.\n\n"
            "Для локального распознавания русского слова «Николас» потребуется "
            "один раз загрузить модель (~45 МБ) и библиотеку Vosk. "
            "Звук до обращения по имени не отправляется в NPCore.\n\n"
            "Установить сейчас? Позже можно сделать это в меню «Настройки Николаса → Поведение».",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.wake.start_install()

    def _toggle_voice_control(self, enabled: bool):
        enabled = bool(enabled)
        self.state["voice_control_enabled"] = enabled
        save_state(self.state)
        chat = getattr(self, "_npcore_chat", None)
        if not enabled:
            self.wake.pause()
            self.wake.set_status("Голосовое управление выключено")
            if getattr(self, "_wake_gesture_early", False):
                self.pet.release_wake_ack()
                self._wake_gesture_early = False
            if chat is not None:
                if getattr(chat, "_conversation_until", 0.0):
                    chat.end_continuous_session()
                chat._voice_auto = False
                chat.microphone.stop(cancel=True)
                chat._voice_running = False
                chat.mic_button.setEnabled(False)
                chat.mic_button.setText("🎙 Говорить")
                chat.status.setText("Голосовое управление выключено. Можно печатать.")
        else:
            if chat is not None:
                chat.mic_button.setEnabled(True)
                if chat.isVisible():
                    chat.status.setText("Голосовое управление включено. Можно говорить или печатать.")
            self.wake._reset_failures()
            self.wake.resume()

    def _toggle_wake(self, enabled: bool):
        if not self.state.get("voice_control_enabled", True):
            return
        self.state["wake_by_name"] = bool(enabled)
        save_state(self.state)
        if enabled:
            self.wake._reset_failures()
            self.wake.resume()
        else:
            self.wake.pause()
            self.wake.set_status("Выключено")

    def _add_voice_macro(self):
        name, ok = russian_text_input(None, "Голосовой сценарий",
            "Название сценария (например, рабочий режим):")
        if not ok:
            return
        name = " ".join(name.casefold().replace("ё", "е").split())
        if not normalize_voice_aliases({name: "calculator"}) or parse_windows_pc_command(name):
            russian_warning(None, "Голосовой сценарий", "Недопустимое или занятое название.")
            return
        aliases = normalize_voice_aliases(self.state.get("voice_aliases", {}))
        macros = normalize_voice_macros(self.state.get("voice_macros", {}))
        if name in aliases or (name not in macros and len(macros) >= 12):
            russian_warning(None, "Голосовой сценарий", "Название занято или достигнут лимит 12 сценариев.")
            return
        options = "\n".join(f"{i}. {label}" for i, label in enumerate(CUSTOM_VOICE_ACTIONS.values(), 1))
        values, ok = russian_text_input(None, "Действия сценария",
            "Введи от 1 до 5 номеров через запятую. Порядок сохраняется:\n" + options)
        if not ok:
            return
        parts = [part.strip() for part in values.split(",")]
        actions = list(CUSTOM_VOICE_ACTIONS)
        if not 1 <= len(parts) <= 5 or any(not part.isascii() or not part.isdecimal() or not 1 <= int(part) <= len(actions) for part in parts):
            russian_warning(None, "Голосовой сценарий", "Нужны номера от 1 до 7, максимум пять действий.")
            return
        macros[name] = [actions[int(part) - 1] for part in parts]
        self._set("voice_macros", macros)

    def _remove_voice_macro(self):
        macros = normalize_voice_macros(self.state.get("voice_macros", {}))
        if not macros:
            russian_information(None, "Голосовые сценарии", "Сценариев пока нет.")
            return
        ordered = sorted(macros)
        choices = "\n".join(f"{i}. {name}" for i, name in enumerate(ordered, 1))
        answer, ok = russian_text_input(None, "Удаление сценария",
            "Выбери номер сценария:\n" + choices)
        if not ok or not answer.strip().isascii() or not answer.strip().isdecimal():
            return
        index = int(answer.strip()) - 1
        if not 0 <= index < len(ordered):
            return
        if russian_question(None, "Удаление сценария", f"Удалить «{ordered[index]}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
            macros.pop(ordered[index])
            self._set("voice_macros", macros)

    def _run_voice_macro(self, phrase):
        normalized = " ".join(phrase.casefold().replace("ё", "е").strip(" ,:;.!?-—").split())
        steps = normalize_voice_macros(self.state.get("voice_macros", {})).get(normalized)
        if steps is None:
            return False
        results = []
        for action in steps:
            try:
                results.append(execute_windows_pc_command(action))
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                results.append("Сценарий остановлен: " + str(exc)[:120])
                break
        self.pet.say("status", force=True, report="; ".join(results)[:300])
        return True

    def _add_voice_alias(self):
        phrase, ok = russian_text_input(None, "Своя голосовая фраза",
            "Произнеси эту фразу после обращения «Николас». Введи короткое уникальное название:")
        if not ok:
            return
        name = " ".join(phrase.casefold().replace("ё", "е").split())
        if normalize_voice_aliases({name: "calculator"}).get(name) is None:
            russian_warning(None, "Голосовая фраза", "Используй от 3 до 48 букв, цифр или пробелов.")
            return
        if (parse_windows_pc_command(name) is not None or
                name in normalize_voice_macros(self.state.get("voice_macros", {}))):
            russian_warning(None, "Голосовая фраза", "Эта фраза уже занята системной командой или сценарием.")
            return
        options = "\n".join(f"{i}. {label}" for i, label in enumerate(CUSTOM_VOICE_ACTIONS.values(), 1))
        selected, ok = russian_text_input(None, "Действие голосовой фразы",
            "Введи номер разрешённого действия:\n" + options)
        if not ok or not selected.strip().isdigit():
            return
        index = int(selected.strip()) - 1
        actions = list(CUSTOM_VOICE_ACTIONS)
        if not 0 <= index < len(actions):
            russian_warning(None, "Голосовая фраза", "Неизвестный номер действия.")
            return
        aliases = normalize_voice_aliases(self.state.get("voice_aliases", {}))
        if name not in aliases and len(aliases) >= 30:
            russian_warning(None, "Голосовая фраза", "Можно сохранить не более 30 фраз.")
            return
        aliases[name] = actions[index]
        self._set("voice_aliases", aliases)

    def _edit_voice_alias(self):
        aliases = normalize_voice_aliases(self.state.get("voice_aliases", {}))
        if not aliases:
            russian_information(None, "Синонимы команд", "Сохранённых синонимов пока нет.")
            return
        ordered = sorted(aliases)
        options = "\n".join(f"{i}. {name} — {CUSTOM_VOICE_ACTIONS[aliases[name]]}"
                            for i, name in enumerate(ordered, 1))
        selected, ok = russian_text_input(None, "Изменить синоним команды",
            "Введи номер синонима для редактирования:\n" + options)
        if not ok or not selected.strip().isascii() or not selected.strip().isdecimal():
            return
        index = int(selected.strip()) - 1
        if not 0 <= index < len(ordered):
            russian_warning(None, "Синонимы команд", "Неизвестный номер.")
            return
        old_name = ordered[index]
        proposed, ok = russian_text_input(None, "Изменить фразу",
            "Новая фраза (оставь пустой для сохранения прежней):")
        if not ok:
            return
        new_name = " ".join(proposed.casefold().replace("ё", "е").split()) or old_name
        if (normalize_voice_aliases({new_name: "calculator"}).get(new_name) is None
                or (new_name != old_name and
                    (new_name in aliases or parse_windows_pc_command(new_name) is not None
                     or new_name in normalize_voice_macros(self.state.get("voice_macros", {}))))):
            russian_warning(None, "Синонимы команд", "Недопустимая или уже занятая фраза.")
            return
        actions = list(CUSTOM_VOICE_ACTIONS)
        choices = "\n".join(f"{i}. {CUSTOM_VOICE_ACTIONS[action]}"
                            for i, action in enumerate(actions, 1))
        answer, ok = russian_text_input(None, "Изменить действие",
            "Номер нового действия (оставь пустым для сохранения прежнего):\n" + choices)
        if not ok:
            return
        if answer.strip():
            if not answer.strip().isascii() or not answer.strip().isdecimal():
                russian_warning(None, "Синонимы команд", "Введи номер действия.")
                return
            action_index = int(answer.strip()) - 1
            if not 0 <= action_index < len(actions):
                russian_warning(None, "Синонимы команд", "Неизвестный номер действия.")
                return
            action = actions[action_index]
        else:
            action = aliases[old_name]
        aliases.pop(old_name)
        aliases[new_name] = action
        self._set("voice_aliases", aliases)

    def _remove_voice_alias(self):
        aliases = normalize_voice_aliases(self.state.get("voice_aliases", {}))
        if not aliases:
            russian_information(None, "Голосовые фразы", "Сохранённых фраз пока нет.")
            return
        ordered = sorted(aliases)
        options = "\n".join(f"{i}. {name} — {CUSTOM_VOICE_ACTIONS[aliases[name]]}"
                             for i, name in enumerate(ordered, 1))
        selected, ok = russian_text_input(None, "Удаление голосовой фразы",
            "Введи номер фразы для удаления:\n" + options)
        if not ok or not selected.strip().isdigit():
            return
        index = int(selected.strip()) - 1
        if not 0 <= index < len(ordered):
            russian_warning(None, "Голосовые фразы", "Неизвестный номер фразы.")
            return
        phrase = ordered[index]
        answer = russian_question(None, "Удаление голосовой фразы",
            f"Удалить фразу «{phrase}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            aliases.pop(phrase)
            self._set("voice_aliases", aliases)

    def _clear_voice_aliases(self):
        if not normalize_voice_aliases(self.state.get("voice_aliases", {})):
            return
        result = russian_question(None, "Очистка голосовых фраз",
            "Удалить все свои голосовые фразы? Системные команды останутся.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if result == QMessageBox.StandardButton.Yes:
            self._set("voice_aliases", {})

    def _install_wake(self):
        if not self.state.get("voice_control_enabled", True):
            russian_information(None, "Николас · голос",
                                "Голосовое управление выключено. Сначала включи его в настройках.")
            return
        if self.wake.installing:
            return
        if wake_assets_present():
            russian_information(None, "Николас", "Локальная модель Vosk уже установлена.")
            self.wake._reset_failures()
            self.wake.resume()
            return
        answer = russian_question(None, "Николас · голос",
            "Установить локальную русскую модель (~45 МБ) и Vosk без прав администратора? "
            "Распознавание до обращения по имени работает на этом компьютере.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No)
        if answer == QMessageBox.StandardButton.Yes:
            self.wake.start_install()

    def _voice_feedback(self, message: str, *, stage: str = "status",
                        log_chat: bool = False, duration: float = 0.0,
                        record_history: bool = True) -> None:
        """Видимое состояние голосового диалога, даже если TTS отключена."""
        message = str(message or "").strip()[:360]
        if not message:
            return
        wake = getattr(self, "wake", None)
        if wake is not None:
            wake.last_voice_feedback = message
            wake.last_voice_feedback_at = time.time()
            wake.set_status(message.replace("\n", " ")[:160])
        chat = getattr(self, "_npcore_chat", None)
        if chat is not None and chat.isVisible():
            chat.status.setText(message)
            if log_chat:
                chat.transcript.appendPlainText("\nНиколас: " + message)
        pet = getattr(self, "pet", None)
        if pet is None or not pet.isVisible() or pet._notice_live():
            return
        now = time.monotonic()
        lifespan = duration or (5.0 if stage in ("listening", "processing") else 10.0)
        lifespan = max(lifespan, speech_duration(message, pet.st.get("speech", "normal")))
        pet.bubble = (message, now, lifespan)
        if record_history:
            pet.said.append((dt.datetime.now().strftime("%H:%M"), message.replace("\n", " ")))
        if stage not in ("listening",):
            pet.talk = ("talk", now, min(lifespan, 5.0))
        pet.update()

    def show_last_voice_command(self) -> None:
        wake = self.wake
        phrase = str(getattr(wake, "last_user_phrase", "") or "").strip()
        status = str(getattr(wake, "last_voice_feedback", "") or "").strip()
        timestamp = float(getattr(wake, "last_voice_feedback_at", 0.0) or 0.0)
        date_text = (dt.datetime.fromtimestamp(timestamp).strftime("%d.%m.%Y %H:%M:%S")
                     if timestamp else "Пока нет данных")
        russian_information(
            None, "Николас · Последнее обращение",
            "Последнее распознавание:\n" + (phrase or "Нет подтверждённой фразы") +
            "\n\nПоследнее состояние:\n" + (status or "Нет данных") +
            "\n\nОбновлено: " + date_text +
            "\n\nПодробная переписка — в окне «Разговор с Николасом».",
        )

    def _on_wake_acknowledged(self):
        if (self._quitting or self.wake.paused
                or not self.state.get("voice_control_enabled", True)
                or not self.state.get("wake_by_name", True)):
            return
        if not self._wake_gesture_early:
            self._wake_gesture_early = True
            self.wake.last_wake_ack_at = time.time()
            self.wake.last_wake_progress_at = time.monotonic()
            self.pet.start("wake_ack", 2.4)
            self.pet.update()
            self._voice_feedback("🎙 Слышу обращение. Говори команду до конца фразы.",
                                 stage="listening")

    def _on_wake_progress(self, text: str) -> None:
        if (not self._wake_gesture_early or self._quitting or self.wake.paused
                or not self.state.get("voice_control_enabled", True)):
            return
        heard = str(text or "").strip()[:150]
        if heard:
            self._voice_feedback("🎙 Слышу: «" + heard + "»\nПродолжай говорить…",
                                 stage="listening", record_history=False)

    def _on_wake_recording_finished(self):
        if self._wake_gesture_early:
            self.pet.release_wake_ack()
            self._voice_feedback("⏳ Закончил слушать. Распознаю сказанное…",
                                 stage="processing")

    def _on_wake_rejected(self, reason: str):
        if not self._wake_gesture_early:
            return
        self.pet.release_wake_ack()
        self._wake_gesture_early = False
        self.wake.last_user_phrase = str(getattr(self.wake, "last_recognized_phrase", "") or "")[:180]
        self._voice_feedback("⚠️ " + str(reason)[:180] +
                             ". Повтори: «Ник, открой блокнот».",
                             stage="error", log_chat=True)

    def _on_wake_observed(self, heard_name):
        if not heard_name and self._wake_gesture_early:
            phrase = str(getattr(self.wake, "last_recognized_phrase", "") or "").strip()
            detail = ("Распознал: «" + phrase[:120] + "». " if phrase and phrase != "(речь не распознана)" else "")
            self._on_wake_rejected(detail + "Не удалось уверенно подтвердить обращение по имени")

    def _on_wake_error(self, message):
        self.pet.release_wake_ack()
        self._wake_gesture_early = False
        if (self._quitting or self.wake.paused
                or not self.state.get("voice_control_enabled", True)
                or not self.state.get("wake_by_name", True)):
            return
        self.wake._fails += 1
        self.wake.set_status(message)
        log.warning("wake listener attempt %s: %s", self.wake._fails, message)
        delay = min(300, 15 * 2 ** min(max(self.wake._fails - 1, 0), 5))
        self.wake._retry_at = time.monotonic() + delay
        self.wake.set_status(f"Микрофон временно недоступен. Повторная попытка через {delay} с.")
        self._voice_feedback(f"⚠️ Ошибка микрофона. Повторная попытка через {delay} с.",
                             stage="error")
        QTimer.singleShot(delay * 1000, self.wake.refresh)

    def _on_wake_detected(self, wav, phrase):
        if (self._quitting or not self.state.get("voice_control_enabled", True)
                or not self.state.get("wake_by_name", True)):
            return
        self.wake._reset_failures()
        self.wake.pause()
        pet = getattr(self, "pet", None)
        if pet is not None:
            if not self._wake_gesture_early:
                self.wake.last_wake_ack_at = time.time()
                self.wake.last_wake_ack_phrase = phrase[:180]
                self.wake.last_wake_ack_origin = "Подтверждённая итоговая фраза"
                pet.start("wake_ack", 2.4)
            pet.release_wake_ack()
        self._wake_gesture_early = False
        self.open_npcore_chat()
        if self.rem.connected:
            self._npcore_chat.begin_continuous_session()
        command = remaining_nicholas_command(phrase)
        if command and nicholas_voice_session_goodbye(command):
            if not self._npcore_chat._conversation_heard(command):
                self._voice_feedback("✅ Обращайся!", stage="success", log_chat=True)
                self.wake.resume()
            return
        recognized = str(phrase or "").strip()[:180]
        self.wake.last_user_phrase = recognized
        self._npcore_chat.transcript.appendPlainText("\nТы (голос, локально): " +
                                                     (recognized or "Обращение не расшифровано"))
        if command:
            self._voice_feedback("📝 Услышал: «" + recognized +
                                 "»\n⏳ Проверяю команду…",
                                 stage="processing", duration=8.0)
        else:
            self._voice_feedback("🎙 Услышал обращение «" + (recognized or "Ник") +
                                 "», но самой команды пока нет. Говори, что сделать.",
                                 stage="listening", duration=8.0)
        macro_runner = getattr(self, "_run_voice_macro", None)
        if command and callable(macro_runner) and macro_runner(command):
            self._voice_feedback("✅ Голосовой макрос принят: " + command[:140],
                                 stage="success", log_chat=True)
            self._npcore_chat._resume_voice()
            return
        if command and self._npcore_chat._handle_choice_voice_command(command, is_voice=True):
            return
        action = parse_windows_pc_command(command, self.state.get("voice_aliases", {})) if command else None
        if action in WINDOWS_PC_TITLES and action not in WINDOWS_PC_CONFIRM:
            try:
                result = execute_windows_pc_command(action)
            except (OSError, RuntimeError, ValueError, subprocess.TimeoutExpired) as exc:
                self._voice_feedback("❌ Не удалось выполнить команду: " + str(exc)[:120],
                                         stage="error", log_chat=True)
            else:
                self._voice_feedback("✅ " + result, stage="success", log_chat=True)
                self._focus_builtin_after_launch(action)
            finally:
                self._npcore_chat._resume_voice()
            return
        entries = self.state.get("allowed_programs", [])
        program = allowed_program_for_phrase(command, entries) if command else None
        focus_only = False
        if program is None and command:
            program = allowed_program_focus_for_phrase(command, entries)
            focus_only = program is not None
        if program is not None:
            path = Path(program["path"])
            try:
                if focus_only:
                    hwnd = focus_allowed_program_window(program, available_windows_targets())
                    if hwnd is None:
                        raise OSError("Открытое окно программы не найдено")
                    if not bring_window_to_foreground(hwnd):
                        raise OSError("Windows не разрешила вывести окно на передний план")
                    message = f'Вывел «{program["name"]}» на передний план.'
                else:
                    if not IS_WIN or not path.is_file() or path.is_symlink():
                        raise OSError("Программа отсутствует либо путь больше не разрешён")
                    subprocess.Popen(approved_program_launch_argv(path, RUNTIME_DIR),
                                     shell=False, cwd=str(path.parent),
                                     close_fds=True, creationflags=CREATE_NO_WINDOW)
                    self._focus_after_launch(program)
                    message = f'Запустил «{program["name"]}».'
            except (OSError, RuntimeError) as exc:
                message = "Не удалось переключить окно: " + str(exc)[:200] if focus_only else (
                    "Не удалось запустить программу: " + str(exc)[:200])
            try:
                if pet is not None:
                    self._voice_feedback(message, stage="success", log_chat=True)
            finally:
                self._npcore_chat._resume_voice()
            return
        if command:
            named = requested_named_window_action(command)
            if named is not None:
                outcome = execute_named_window_action(
                    named[0], named[1], entries,
                    on_verified=(lambda message: self._voice_feedback(message, stage="success", log_chat=True)
                                 if pet is not None else None)
                    if named[0] == "window_close" else None)
                if pet is not None:
                    self._voice_feedback(outcome, stage="success", log_chat=True)
                self._npcore_chat._resume_voice()
                return
            close_started = time.perf_counter()
            close_result = close_visible_window_command(
                command, entries,
                on_verified=(lambda message: self._voice_feedback(message, stage="success", log_chat=True)
                             if pet is not None else None))
            if close_result is not None:
                self.wake.last_window_action_ms = round(
                    (time.perf_counter() - close_started) * 1000
                )
                if pet is not None:
                    self._voice_feedback(close_result, stage="success", log_chat=True)
                self._npcore_chat._resume_voice()
                return
            focus_result = focus_visible_window_command(command, entries)
            if focus_result is not None:
                if pet is not None:
                    self._voice_feedback(focus_result, stage="success", log_chat=True)
                self._npcore_chat._resume_voice()
                return
        dlg = self._npcore_chat
        dlg.status.setText("🎙 Слышу тебя. Говори команду…" if not command else
                           "🎙 Услышал «Николас». Проверяю команду…")
        if (command and not self.rem.connected and
                (parse_windows_pc_command(command, self.state.get("voice_aliases", {})) or
                 allowed_program_for_phrase(command, self.state.get("allowed_programs", [])))):
            dlg._voice_auto = False
        if command and dlg._handle_pc_command(command, is_voice=True):
            return
        if not command:
            if not self.rem.connected:
                self._voice_feedback(
                    "⚠️ NPCore отключён. Скажи локальную команду вместе с именем: "
                    "«Ник, открой блокнот».",
                    stage="error", log_chat=True)
                dlg.end_continuous_session()
                return
            dlg.activate_voice_after_wake()
            return
        if not self.rem.connected:
            self._voice_feedback(
                "⚠️ Услышал: «" + command[:150] +
                "», но не нашёл подходящей локальной команды, а NPCore не подключён.",
                stage="error", log_chat=True)
            self._npcore_chat._resume_voice()
            return
        if not wav:
            self._voice_feedback("⚠️ Услышал обращение, но команду не удалось выделить. Повтори фразу.",
                                 stage="error", log_chat=True)
            self._npcore_chat._resume_voice()
            return
        dlg._voice_request = True
        dlg.status.setText("🎙 Услышал «Николас». Обрабатываю команду…")
        self.companion.voice(wav)

    def _tray_tip(self) -> None:
        if self.tray:
            act = {"sleep": "спит", "work_sit": "работает", "work_stand": "работает", "coffee": "пьёт кофе",
                   "walk": "гуляет", "hot": "изнывает от жары", "newspaper": "читает газету",
                   "phone": "говорит по телефону", "nap_desk": "уснул за ноутбуком", "chase": "ловит курсор",
                   "sit_edge": "сидит на окне", "lean": "стоит, опершись на окно", "dance": "танцует",
                   "dizzy": "приходит в себя", "parachute": "спускается на зонтике", "enter": "идёт на работу",
                   "leave": "уходит домой", "remind": "напоминает", "tie": "поправляет галстук",
                   "scratch": "чешет затылок", "rub": "потирает руки", "beard": "гладит бороду",
                   "drum": "барабанит пальцами", "cross": "скрестил руки", "knuckles": "разминает пальцы",
                   "cuff": "поправляет запонку", "report": "докладывает", "breathe": "дышит",
                   "umbrella": "стоит под зонтом", "matrix": "показывает матрицу",
                   "high_five_offer": "ждёт «пять»", "high_five": "даёт пять", "handshake_offer": "протягивает руку",
                   "handshake": "жмёт руку", "point_cursor": "показывает на курсор",
                   "point_cursor_l": "показывает на курсор", "umbrella_shake": "стряхивает зонт",
                   "brush": "отряхивает снег", "warm_hands": "греет руки", "fan": "обмахивается",
                   "think": "думает", "yawn": "зевает"}.get(self.pet.activity, "на месте")
            if self.pet.platform is not None and act == "на месте":
                act = "стоит на окне"
            self.tray.setToolTip(f"Николас — {act}\nЭнергия {int(self.pet.energy)}% · "
                                 f"настроение {int(self.pet.mood)}%")

    def _tray_click(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self.pet.isVisible():
                self.pet.status_report()
            else:
                self.pet.show_pet()
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.pet.call_here()

    @staticmethod
    def _fit_menu_widths(root: QMenu) -> None:
        """Ширина каждого бокового меню учитывает длинные подписи и индикаторы Qt."""
        from math import ceil

        screen = QGuiApplication.screenAt(cursor_pos()) or QGuiApplication.primaryScreen()
        available = screen.availableGeometry().width() if screen is not None else 1366
        maximum = max(180, available - 24)

        def fit(menu: QMenu) -> None:
            metrics = QFontMetricsF(menu.font())
            minimum = 0
            for action in menu.actions():
                child = action.menu()
                if child is not None:
                    fit(child)
                if action.isSeparator():
                    continue
                label, _, shortcut = action.text().replace("&", "").partition("\t")
                text_width = metrics.horizontalAdvance(label)
                if shortcut:
                    text_width += metrics.horizontalAdvance(shortcut) + 26
                #НП: Учитываем поля QSS, галочку слева и стрелку вложенного меню.
                needed = ceil(text_width + 96 + (16 if child is not None else 0))
                minimum = max(minimum, needed)
            menu.setMinimumWidth(min(maximum, minimum))

        fit(root)

    @staticmethod
    def _promote_context_menu(menu: QMenu) -> None:
        if (not IS_WIN or not menu.isVisible()
                or not bool(menu.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)):
            return
        try:
            set_position = ctypes.windll.user32.SetWindowPos
            set_position.argtypes = (
                ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
            )
            set_position.restype = ctypes.c_int
            set_position(
                ctypes.c_void_p(int(menu.winId())), ctypes.c_void_p(-1),
                0, 0, 0, 0, 0x0001 | 0x0002 | 0x0010 | 0x0200,
            )
        except (OSError, ValueError, AttributeError, TypeError, RuntimeError):
            log.debug("Не удалось установить контекстное меню поверх персонажа", exc_info=True)

    def _prepare_context_menu_layer(self, root: QMenu) -> None:
        visited = set()

        def visit(menu: QMenu) -> None:
            if id(menu) in visited:
                return
            visited.add(id(menu))
            menu.setWindowFlag(
                Qt.WindowType.WindowStaysOnTopHint,
                bool(self.state.get("always_on_top", True)))
            if not menu.property("_nicholas_topmost_menu_hook"):
                menu.setProperty("_nicholas_topmost_menu_hook", True)
                menu.aboutToShow.connect(
                    lambda current=menu: QTimer.singleShot(
                        0, lambda: self._promote_context_menu(current)
                    )
                )
            for action in menu.actions():
                child = action.menu()
                if child is not None:
                    visit(child)

        visit(root)

    def build_menu(self, m: QMenu | None = None) -> QMenu:
        pet, st = self.pet, self.state
        if m is None:
            m = QMenu()
        m.clear()
        m.setMinimumWidth(0)
        m.setStyleSheet("""
            QMenu { background: #10161d; color: #e6edf3; border: 1px solid #30363d; padding: 4px; }
            QMenu::item { padding: 5px 22px 5px 22px; border-radius: 4px; }
            QMenu::item:selected { background: #1f6f43; }
            QMenu::item:disabled { color: #4ade80; font-weight: 600; }
            QMenu::separator { height: 1px; background: #30363d; margin: 4px 8px; }
            QMenu::indicator { width: 12px; height: 12px; left: 5px; }
        """)
        hdr = m.addAction(f"Николас · энергия {int(pet.energy)}% · настроение {int(pet.mood)}%")
        hdr.setEnabled(False)
        m.addSeparator()
        actions = m.addMenu("Действия")
        actions.addAction("☕  Налить кофе", lambda: pet.coffee())
        actions.addAction("💻  Пусть поработает", pet.work)
        actions.addAction("☀  Разбудить" if pet.activity == "sleep" else "🌙  Уложить спать", pet.toggle_sleep)
        actions.addAction("📊  Как дела у компьютера?", pet.status_report)
        actions.addAction("😄  Расскажи анекдот", pet.tell_joke)
        actions.addAction("🕺  Станцуй!", pet.dance)
        actions.addAction("👋  Позвать к курсору", pet.call_here)
        actions.addAction("✋  Дай пять!", pet.offer_five)
        actions.addSeparator()
        actions.addAction("🖥  Управление Windows…", self.show_windows_commands)
        actions.addAction("🗂  Разрешённые программы…", self.show_allowed_programs)
        actions.addAction("🎙  Что услышал Николас?…", self.show_last_voice_command)
        m.addSeparator()
        npcore = m.addMenu("NPCore")
        cap = npcore.addAction(f"📝  Записать в NPCore…\t{HOTKEY_TEXT}" if self.hotkey and self.hotkey.ok
                               else "📝  Записать в NPCore…", lambda: self.open_capture())
        cap.setToolTip("Напоминание или заметка одной строкой — сразу в бота и Mini App")
        npcore.addAction("💬  Разговор с Николасом…", self.open_npcore_chat)
        npcore.addAction("🕓  Отложенные записи…", self.show_offline_queue)
        hk = npcore.addAction(f"Горячая клавиша {HOTKEY_TEXT} — записать" +
                         (" (занята другой программой)" if self.hotkey is not None and not self.hotkey.ok and IS_WIN
                          else ""))
        hk.setCheckable(True)
        hk.setChecked(bool(st.get("hotkey", True)))
        hk.toggled.connect(self._toggle_hotkey)
        if pet.platform is not None:
            actions.addAction("⬇  Слезай с окна", pet.climb_down)
        m.addSeparator()
        settings = m.addMenu("Настройки Николаса")
        settings.addAction("Карточка Николаса…", self.show_stats)
        settings.addAction("Диагностика Николаса…", self.show_diagnostics)
        chat = settings.addMenu("Болтливость")
        g1 = QActionGroup(chat)
        for lvl, name in ((0, "Молчун — только важное"), (1, "Обычный"), (2, "Болтун")):
            a = chat.addAction(name)
            a.setCheckable(True)
            a.setChecked(int(st["chattiness"]) == lvl)
            a.triggered.connect(lambda _c=False, v=lvl: self._set("chattiness", v))
            g1.addAction(a)
        sp = settings.addMenu("Реплики")
        g8 = QActionGroup(sp)
        for key, name in (("short", "Показывать коротко"), ("normal", "Показывать обычно"),
                          ("long", "Показывать дольше")):
            a = sp.addAction(name)
            a.setCheckable(True)
            a.setChecked(st.get("speech", "normal") == key)
            a.triggered.connect(lambda _c=False, k=key: self._set("speech", k))
            g8.addAction(a)
        sp.addSeparator()
        hist = sp.addMenu("Что он говорил")
        if pet.said:
            for when, text in reversed(pet.said):
                short = text if len(text) <= 56 else text[:55] + "…"
                hist.addAction(f"{when} — {short}", lambda t=text: pet.repeat_line(t))
        else:
            na = hist.addAction("Пока ничего")
            na.setEnabled(False)
        saver = settings.addAction("Экономия ресурсов (адаптивная анимация)")
        saver.setCheckable(True)
        saver.setChecked(bool(st.get("resource_saver", True)))
        saver.setToolTip("Уменьшает частоту перерисовки в ожидании и во сне; движения и жесты остаются плавными.")
        saver.toggled.connect(lambda enabled: self._set("resource_saver", bool(enabled)))
        transparency = settings.addAction("Полупрозрачный режим (50%)")
        transparency.setCheckable(True)
        transparency.setChecked(bool(st.get("transparency_mode", False)))
        transparency.setToolTip("Выключено: Николас полностью непрозрачный. Включено: 50%, под курсором — 100%.")
        transparency.toggled.connect(self._toggle_transparency)
        click_through = settings.addAction("Пропускать клики")
        click_through.setCheckable(True)
        click_through.setChecked(bool(st.get("click_through", True)))
        click_through.setToolTip("Включено: клики проходят к окнам под Николасом; перемещение — Ctrl + левая кнопка. Выключено: Николас принимает клики мыши.")
        click_through.toggled.connect(self._toggle_click_through)
        on_top = settings.addAction("Поверх всех окон (Николас и его окна)")
        on_top.setCheckable(True)
        on_top.setChecked(bool(st.get("always_on_top", True)))
        on_top.setToolTip("Управляет персонажем, его репликами, диалогами и окнами NPCore.")
        on_top.toggled.connect(self._toggle_always_on_top)
        size = settings.addMenu("Размер")
        g2 = QActionGroup(size)
        for key, name in (("S", "Маленький"), ("M", "Обычный"), ("L", "Большой")):
            a = size.addAction(name)
            a.setCheckable(True)
            a.setChecked(st["size"] == key)
            a.triggered.connect(lambda _c=False, k=key: (pet.set_size(k), save_state(st)))
            g2.addAction(a)
        ward = settings.addMenu("Гардероб")
        g3 = QActionGroup(ward)
        for key, name in (("auto", "По календарю (авто)"), ("suit", "Костюм"), ("sweater", "Свитер"),
                          ("shirt", "Без пиджака")):
            a = ward.addAction(name)
            a.setCheckable(True)
            a.setChecked(st.get("wardrobe", "auto") == key)
            a.triggered.connect(lambda _c=False, k=key: self._set("wardrobe", k))
            g3.addAction(a)
        ward.addSeparator()
        a = ward.addAction("Шапки и шарфы по сезону")
        a.setCheckable(True)
        a.setChecked(bool(st.get("seasonal", True)))
        a.toggled.connect(lambda v: self._set("seasonal", v))
        ward.addAction("Мой день рождения…", self.ask_birthday)
        weather = ward.addMenu("Погода")
        wstat = weather.addAction(self.weather.status)
        wstat.setEnabled(False)
        enabled = weather.addAction("Одеваться по погоде")
        enabled.setCheckable(True)
        enabled.setChecked(bool(st.get("weather_on", True)))
        enabled.toggled.connect(self._enable_weather)
        weather.addSeparator()
        g9 = QActionGroup(weather)
        for key, name in (("auto", "Погода дома из NPCore (как в Mini App)"),
                          ("city", "По городу (Open-Meteo)…")):
            a = weather.addAction(name)
            a.setCheckable(True)
            a.setChecked(st.get("weather_src", "auto") == key)
            a.triggered.connect(lambda _c=False, k=key: self._weather_source(k))
            g9.addAction(a)
        if not self.rem.connected:
            hint = weather.addAction("   NPCore не подключён — нужен город")
            hint.setEnabled(False)
        weather.addAction("Обновить погоду", self.weather.poll)
        night = ward.addAction("Ночной режим после 23:00")
        night.setCheckable(True)
        night.setChecked(bool(st.get("night_mode", True)))
        night.toggled.connect(lambda v: self._set("night_mode", v))
        behavior = settings.addMenu("Поведение")
        voice_control_action = behavior.addAction("🎙 Голосовое управление (микрофон)")
        voice_control_action.setCheckable(True)
        voice_control_action.setChecked(bool(st.get("voice_control_enabled", True)))
        voice_control_action.setToolTip("Выключено: Николас не открывает микрофон и не запускает распознавание речи. Текстовые команды работают.")
        voice_control_action.toggled.connect(self._toggle_voice_control)
        wake_action = behavior.addAction("🎙 Активация по имени «Николас» / «Ник»")
        wake_action.setCheckable(True)
        wake_action.setChecked(bool(st.get("wake_by_name", True)))
        wake_action.setEnabled(bool(st.get("voice_control_enabled", True)))
        wake_action.toggled.connect(self._toggle_wake)
        wake_status = behavior.addAction("Статус: " + self.wake.status)
        wake_status.setEnabled(False)
        behavior.addAction("Что я услышал в последний раз…", self.show_last_voice_command)
        sensitivity_menu = behavior.addMenu("Чувствительность микрофона")
        sensitivity_menu.setEnabled(bool(st.get("voice_control_enabled", True)))
        sensitivity_group = QActionGroup(sensitivity_menu)
        for level, label in (("maximum", "Максимальная (тихий голос)"),
                             ("high", "Высокая"), ("normal", "Обычная"), ("low", "Низкая")):
            option = sensitivity_menu.addAction(label)
            option.setCheckable(True)
            option.setChecked(st.get("mic_sensitivity", "normal") == level)
            option.triggered.connect(lambda checked=False, value=level: self._set("mic_sensitivity", value))
            sensitivity_group.addAction(option)
        behavior.addAction("Добавить голосовой сценарий…", self._add_voice_macro)
        behavior.addAction("Удалить голосовой сценарий…", self._remove_voice_macro)
        behavior.addAction("Добавить синоним команды…", self._add_voice_alias)
        behavior.addAction("Изменить синоним команды…", self._edit_voice_alias)
        behavior.addAction("Удалить синоним команды…", self._remove_voice_alias)
        behavior.addAction("Очистить синонимы команд…", self._clear_voice_aliases)
        setup_wake = behavior.addAction("Установить локальную модель…", self._install_wake)
        setup_wake.setEnabled(not self.wake.installing)
        voice_menu = settings.addMenu("Голосовые ответы")
        voice_toggle = voice_menu.addAction("Озвучивать ответы NPCore")
        voice_toggle.setCheckable(True)
        voice_toggle.setChecked(bool(st.get("tts_on", False)))
        voice_toggle.toggled.connect(self._toggle_speech)
        voice_menu.addAction("Остановить озвучивание", self.speech.stop)
        voice_menu.addSeparator()
        speed_menu = voice_menu.addMenu("Скорость")
        speed_group = QActionGroup(speed_menu)
        for rate, name in ((-0.25, "Медленно"), (0.0, "Обычно"), (0.25, "Быстро")):
            option = speed_menu.addAction(name)
            option.setCheckable(True)
            option.setChecked(float(st.get("tts_rate", 0.0)) == rate)
            option.triggered.connect(lambda checked=False, value=rate: self.speech.set_rate(value))
            speed_group.addAction(option)
        volume_menu = voice_menu.addMenu("Громкость")
        volume_group = QActionGroup(volume_menu)
        for volume, name in ((0.35, "Тихо"), (0.65, "Средне"), (1.0, "Громко")):
            option = volume_menu.addAction(name)
            option.setCheckable(True)
            option.setChecked(abs(float(st.get("tts_volume", 0.8)) - volume) < 0.01)
            option.triggered.connect(lambda checked=False, value=volume: self.speech.set_volume(value))
            volume_group.addAction(option)
        social = behavior.addAction("Игра с курсором")
        social.setCheckable(True)
        social.setChecked(bool(st.get("social_gestures", True)))
        social.toggled.connect(lambda v: self._set("social_gestures", v))
        clap = behavior.addAction("Звук хлопка при «дай пять»")
        clap.setCheckable(True)
        clap.setChecked(bool(st.get("sound_effects", True)))
        clap.toggled.connect(lambda v: self._set("sound_effects", v))
        inertia = behavior.addAction("Инерция одежды и ноутбука")
        inertia.setCheckable(True)
        inertia.setChecked(bool(st.get("inertia", True)))
        inertia.toggled.connect(lambda v: self._set("inertia", v))
        ent = settings.addMenu("Появление при запуске")
        g4 = QActionGroup(ent)
        for key, name in (("walk", "Выходит из-за правого края"), ("umbrella", "Спускается на зонтике")):
            a = ent.addAction(name)
            a.setCheckable(True)
            a.setChecked(st.get("entrance", "walk") == key)
            a.triggered.connect(lambda _c=False, k=key: self._set("entrance", k))
            g4.addAction(a)
        a = behavior.addAction("Комментировать мои программы")
        a.setCheckable(True)
        a.setChecked(bool(st.get("app_comments", True)))
        a.toggled.connect(lambda v: self._set("app_comments", v))
        cm = settings.addMenu("Звуки для спокойствия")
        h3 = cm.addAction(self.calm.status_line())
        h3.setEnabled(False)
        g5 = QActionGroup(cm)
        for key, name in CALM_SOUNDS.items():
            a = cm.addAction(name)
            a.setCheckable(True)
            a.setChecked(self.calm.kind == key)
            a.triggered.connect(lambda _c=False, k=key: self.calm_play(k))
            g5.addAction(a)
        a = cm.addAction("Тишина")
        a.setCheckable(True)
        a.setChecked(not self.calm.kind)
        a.triggered.connect(self.calm_stop)
        g5.addAction(a)
        cm.addSeparator()
        vm = cm.addMenu("Громкость")
        g6 = QActionGroup(vm)
        for key, (name, _v) in CALM_VOLUMES.items():
            a = vm.addAction(name)
            a.setCheckable(True)
            a.setChecked(self.calm.cfg["volume"] == key)
            a.triggered.connect(lambda _c=False, k=key: self.calm.set_volume(k))
            g6.addAction(a)
        tm = cm.addMenu("Выключить через")
        g7 = QActionGroup(tm)
        for mins, name in ((15, "15 минут"), (30, "30 минут"), (60, "1 час"), (90, "1,5 часа"), (0, "Не выключать")):
            a = tm.addAction(name)
            a.setCheckable(True)
            a.setChecked(int(self.calm.cfg["timer"]) == mins)
            a.triggered.connect(lambda _c=False, v=mins: self.calm.set_timer(v))
            g7.addAction(a)
        a = cm.addAction("Приглушать в полноэкранных приложениях")
        a.setCheckable(True)
        a.setChecked(bool(self.calm.cfg["duck"]))
        a.toggled.connect(lambda v: (self.calm.cfg.__setitem__("duck", v), save_state(self.state)))
        cmenu = npcore.addMenu("Задачи и отчёты")
        cmenu.addAction("✅  Мои задачи…", self.open_npcore_tasks)
        cmenu.addSeparator()
        cmenu.addAction("☀  Утренний отчёт", lambda: self.companion.report("morning"))
        cmenu.addAction("🌙  Вечерний отчёт", lambda: self.companion.report("evening"))
        toggle = cmenu.addAction("Автоматические отчёты (08–12 и 19–23)")
        toggle.setCheckable(True)
        toggle.setChecked(bool(self.state.get("npcore_daily_reports", True)))
        toggle.toggled.connect(lambda val: self._set("npcore_daily_reports", val))
        cmenu.setEnabled(self.rem.connected)
        rm = npcore.addMenu("Подключение и напоминания")
        hdr2 = rm.addAction(self.rem.status_line())
        hdr2.setEnabled(False)
        if self.rem.connected:
            rm.addAction("Что у меня дальше?", self.say_upcoming)
            rm.addAction("Подключить заново…", self.ask_pair)
            rm.addAction("Отключить этот компьютер", self.unpair)
        else:
            rm.addAction("Подключить…", self.ask_pair)
        lcm = m.addMenu("LaptopCare")
        a = lcm.addAction("Передавать его подсказки")
        a.setCheckable(True)
        a.setChecked(bool(st.get("lc_hints", True)))
        a.toggled.connect(lambda v: self._set("lc_hints", v))
        lcm.addAction("Открыть LaptopCare", lambda: self.lc.open_tab(""))
        settings.addSeparator()
        settings.addAction("Подготовка ПК к сдаче", self.open_workstation_handover)
        a = settings.addAction("Прятаться в полноэкранных приложениях")
        a.setCheckable(True)
        a.setChecked(bool(st["hide_fullscreen"]))
        a.toggled.connect(lambda v: self._set("hide_fullscreen", v))
        m.addSeparator()
        if pet.isVisible():
            settings.addAction("Спрятать Николаса", pet.hide_pet)
        else:
            settings.addAction("Показать Николаса", pet.show_pet)
        update_action = m.addAction("🔄  Обновить с GitHub", self.update_from_github)
        update_action.setEnabled(not self._github_update_busy)
        m.addSeparator()
        m.addAction("Выход", self.quit_animated)
        self._fit_menu_widths(m)
        self._prepare_context_menu_layer(m)
        self._install_persistent_menu_filter(m)
        return m

    def _install_persistent_menu_filter(self, root: QMenu) -> None:
        visited = set()
        def visit(menu):
            if id(menu) in visited:
                return
            visited.add(id(menu))
            menu.removeEventFilter(self._persistent_menu_filter)
            menu.installEventFilter(self._persistent_menu_filter)
            for action in menu.actions():
                child = action.menu()
                if child is not None:
                    visit(child)
        visit(root)

    def update_from_github(self) -> None:
        if self._github_update_busy:
            return
        if getattr(sys, "frozen", False) or SCRIPT_PATH.name.casefold() != "nicholas.py":
            russian_warning(None, "Обновление Николаса",
                                "Автообновление доступно для Nicholas.py, запущенного через Python/Choice.")
            return
        self._github_update_busy = True
        if self.tray:
            self.rem.suspend_tray_reminder(4)
            self.tray.showMessage("Николас", "Проверяю обновление в GitHub…",
                                  QSystemTrayIcon.MessageIcon.Information, 3500)
        threading.Thread(target=self._github_update_worker, daemon=True).start()

    def _github_update_worker(self, supplied_github_token: str = "") -> None:
        try:
            source_label = "GitHub (прямое подключение, main)"
            if supplied_github_token:
                content = fetch_nicholas_update_via_github(supplied_github_token)
                try:
                    save_nicholas_github_token(supplied_github_token)
                except (OSError, ValueError) as exc:
                    log.warning("GitHub token storage unavailable: %s", type(exc).__name__)
            else:
                try:
                    content = fetch_nicholas_update_via_npcore()
                    source_label = "NPCore → GitHub (main)"
                except Exception as npcore_exc:
                    try:
                        content = fetch_nicholas_update_via_github()
                    except PermissionError:
                        token = load_nicholas_github_token()
                        if not token:
                            self.github_update_checked.emit(
                                None, "GITHUB_TOKEN_REQUIRED:" + str(npcore_exc))
                            return
                        try:
                            content = fetch_nicholas_update_via_github(token)
                        except PermissionError:
                            clear_nicholas_github_token()
                            self.github_update_checked.emit(
                                None, "GITHUB_TOKEN_REQUIRED:" + str(npcore_exc))
                            return
            self._nicholas_update_source = source_label
            self.github_update_checked.emit(content, "")
        except Exception as exc:
            self.github_update_checked.emit(None, str(exc))

    def _github_update_finished(self, content: bytes | None, error: str) -> None:
        self._github_update_busy = False
        if error.startswith("GITHUB_TOKEN_REQUIRED:"):
            reason = error.partition(":")[2]
            if not ask_russian_confirmation(
                None, "Обновление Николаса",
                reason + "\n\nСервер NPCore недоступен. "
                "GitHub запросил авторизацию. Ввести токен для прямого обновления?\n"
                "Потребуется токен с доступом Contents: Read только к Nicholas.",
            ):
                return
            dialog = QInputDialog()
            dialog.setWindowTitle("Николас · доступ к GitHub")
            dialog.setLabelText(
                "Токен GitHub для Nikita-Postnov/Nicholas:\n"
                "После успешной проверки он сохранится зашифрованным для текущего пользователя Windows.")
            dialog.setTextEchoMode(QLineEdit.EchoMode.Password)
            dialog.setOkButtonText("ОК")
            dialog.setCancelButtonText("Отмена")
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            token = dialog.textValue().strip()
            if not token:
                return
            self._github_update_busy = True
            threading.Thread(target=self._github_update_worker, args=(token,), daemon=True).start()
            return
        if error:
            russian_warning(None, "Обновление Николаса", error)
            return
        if content is None:
            russian_warning(None, "Обновление Николаса", "Не удалось получить Nicholas.py.")
            return
        try:
            source_label = getattr(self, "_nicholas_update_source", "GitHub (main)")
            local_sha = hashlib.sha256(SCRIPT_PATH.read_bytes()).hexdigest()
            received_sha = hashlib.sha256(content).hexdigest()
            if local_sha == received_sha:
                russian_information(
                    None, "Обновление Николаса",
                    "Файлы совпадают. Обновление не требуется.\nИсточник: " + source_label,
                )
                return
            if not ask_russian_confirmation(
                None, "Обновление Николаса",
                "Полученный Nicholas.py отличается от установленного.\n"
                "Источник: " + source_label + "\n"
                "Установленный SHA-256: " + local_sha[:12] + "\n"
                "Полученный SHA-256: " + received_sha[:12] + "\n\n"
                "Заменить текущий файл? Будет создана резервная копия, затем Николас перезапустится.\n"
                "Настройки и данные NPCore не удаляются.",
            ):
                return
            pending = stage_nicholas_update(SCRIPT_PATH, content)
            args = [arg for arg in sys.argv[1:]
                    if not arg.startswith(("--launcher=", "--nicholas-update-ready="))]
            spec = self.watch.spec or launcher_from_args(sys.argv[1:])
            args.extend(launcher_arg(spec))
            cmd = [sys.executable, "-c", NICHOLAS_UPDATE_HELPER,
                   str(os.getpid()), str(SCRIPT_PATH), str(pending),
                   hashlib.sha256(content).hexdigest(), sys.executable,
                   str(len(args)), *args]
            flags = (CREATE_NO_WINDOW | 0x01000000) if IS_WIN else 0
            try:
                if IS_WIN:
                    try:
                        subprocess.Popen(cmd, cwd=str(SCRIPT_PATH.parent),
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, close_fds=True, creationflags=flags)
                    except OSError:
                        subprocess.Popen(cmd, cwd=str(SCRIPT_PATH.parent),
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                         stderr=subprocess.DEVNULL, close_fds=True, creationflags=CREATE_NO_WINDOW)
                else:
                    subprocess.Popen(cmd, cwd=str(SCRIPT_PATH.parent),
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                     stderr=subprocess.DEVNULL, close_fds=True)
            except Exception:
                pending.unlink(missing_ok=True)
                raise
            self.quit()
        except Exception as exc:
            russian_critical(None, "Обновление Николаса",
                                 "Не удалось подготовить обновление: " + str(exc))

    def _set(self, key: str, value) -> None:
        self.state[key] = value
        save_state(self.state)
        self.pet._refresh_look()

    def _toggle_always_on_top(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.state["always_on_top"] = enabled
        save_state(self.state)
        self._apply_window_layer(enabled)

    def _apply_window_layer(self, enabled: bool) -> None:
        for widget in QApplication.topLevelWidgets():
            if widget is self.pet or widget is self.pet.bubble_win or isinstance(widget, QDialog):
                visible = widget.isVisible()
                widget.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, enabled)
                if visible:
                    widget.show()

        # Qt.setWindowFlag не всегда снимает нативный WS_EX_TOPMOST у уже
        # показанного HWND. После show() явно переводим оба отдельных окна
        # Николаса в обычный Z-порядок Windows, не активируя их.
        if IS_WIN and not enabled:
            try:
                set_pos = ctypes.windll.user32.SetWindowPos
                set_pos.argtypes = (
                    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint,
                )
                set_pos.restype = ctypes.c_int
                for widget in (self.pet, self.pet.bubble_win):
                    if widget.isVisible():
                        set_pos(ctypes.c_void_p(int(widget.winId())),
                                ctypes.c_void_p(-2), 0, 0, 0, 0,
                                0x0001 | 0x0002 | 0x0010)
            except (OSError, ValueError, AttributeError, TypeError, RuntimeError):
                log.warning("Не удалось снять нативный topmost у окон Николаса", exc_info=True)

        if self.pet.isVisible() and enabled:
            self.pet._keep_on_top()
        if self.pet.bubble_win.isVisible():
            self.pet.bubble_win._keep_behind_foreground()

    def _toggle_click_through(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.state["click_through"] = enabled
        save_state(self.state)
        QTimer.singleShot(0, lambda: self._apply_click_through(enabled))

    def _apply_click_through(self, enabled: bool) -> None:
        if bool(self.state.get("click_through", True)) != enabled:
            return
        pet = self.pet
        was_visible = pet.isVisible()
        pet.hide()
        flags = (Qt.WindowType.FramelessWindowHint
                 | (Qt.WindowType.WindowStaysOnTopHint if self.state.get("always_on_top", True)
                    else Qt.WindowType(0))
                 | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
                 | Qt.WindowType.NoDropShadowWindowHint)
        if enabled:
            flags |= Qt.WindowType.WindowTransparentForInput
        pet.setWindowFlags(flags)
        pet.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
        # Не делаем Qt-дерево прозрачным для мыши: облачко — интерактивное дочернее окно.
        # Сам персонаж пропускает ввод через WindowTransparentForInput и WS_EX_TRANSPARENT.
        pet.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        if not enabled:
            pet.setWindowFlag(Qt.WindowType.WindowTransparentForInput, False)
        if was_visible:
            pet.show()
            pet._keep_on_top()
            #НП: После пересоздания HWND при переключении кликов сохраняем
            #НП: обычный Z-порядок реплики, если режим «Поверх всех окон» отключён.
            if pet.bubble_win.isVisible():
                pet.bubble_win._keep_behind_foreground()
        if IS_WIN:
            QTimer.singleShot(100, lambda: self._sync_click_through_native(enabled))

    def _sync_click_through_native(self, enabled: bool) -> None:
        if not IS_WIN or bool(self.state.get("click_through", True)) != enabled:
            return
        pet = self.pet
        hwnd = int(pet.winId())
        user32 = ctypes.windll.user32
        getter = user32.GetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.GetWindowLongW
        setter = user32.SetWindowLongPtrW if ctypes.sizeof(ctypes.c_void_p) == 8 else user32.SetWindowLongW
        getter.argtypes = [ctypes.c_void_p, ctypes.c_int]
        getter.restype = ctypes.c_ssize_t
        setter.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        setter.restype = ctypes.c_ssize_t
        previous = getter(hwnd, -20)
        mask = 0x00000020
        expected = (previous | mask) if enabled else (previous & ~mask)
        if previous != expected:
            setter(hwnd, -20, expected)
        user32.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
        user32.SetWindowPos.restype = ctypes.c_int
        user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0020)
        actual = getter(hwnd, -20)
        log.info("Nicholas click-through: enabled=%s hwnd=%s exstyle=0x%08X transparent=%s",
                 enabled, hwnd, actual & 0xFFFFFFFF, bool(actual & mask))
        log.info("Nicholas input Qt: flag=%s attribute=%s visible=%s hwnd=%s",
                 bool(pet.windowFlags() & Qt.WindowType.WindowTransparentForInput),
                 pet.testAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents),
                 pet.isVisible(), int(pet.winId()))

    def _toggle_transparency(self, enabled: bool) -> None:
        enabled = bool(enabled)
        self.state["transparency_mode"] = enabled
        self.state["opacity"] = 0.5 if enabled else 1.0
        self.state["hover_solid"] = enabled
        if not enabled:
            self.pet.opacity = 1.0
        save_state(self.state)
        self.pet.update()
        self.pet.bubble_win.update()

    # ── «Записать в NPCore» ───────────────────────────────────────────────
    def open_capture(self, prefill: str = "", mode: str = "auto") -> None:
        """Окно быстрой записи (меню, Ctrl+Alt+N, текст, брошенный на Николаса)."""
        dlg = self._capture
        if dlg is not None and dlg.isVisible():
            if prefill:
                dlg.edit.setPlainText(prefill[:1000])
        else:
            dlg = self._capture = QuickCaptureDialog(self, prefill, mode)
            dlg.finished.connect(lambda _r: setattr(self, "_capture", None))
            geo = (QGuiApplication.screenAt(QPoint(int(self.pet.px), int(self.pet.py) - 40))
                   or QGuiApplication.primaryScreen()).availableGeometry()
            dlg.adjustSize()
            x = max(geo.left() + 8, min(geo.right() - dlg.width() - 8, int(self.pet.px - dlg.width() / 2)))
            y = max(geo.top() + 8, int(self.pet.py - 230 * self.pet.s - dlg.height()))
            dlg.move(x, y)
            dlg.show()
        dlg.raise_()
        dlg.activateWindow()
        dlg.edit.setFocus()
        pet = self.pet
        if pet.isVisible() and pet.activity in GAZE_FREE_ACTS | {"happy"} and not pet.airborne:
            pet.glance_at(dlg.x() + dlg.width() / 2, dlg.y() + dlg.height() / 2, 2.0)

    def _toggle_hotkey(self, on: bool) -> None:
        self._set("hotkey", bool(on))
        if self.hotkey is not None:
            self.hotkey.close()
            self.hotkey = None
        if on:
            self.hotkey = GlobalHotkey(self, self.open_capture)
            if IS_WIN and not self.hotkey.ok:
                self.pet.say("status", force=True, report=f"{HOTKEY_TEXT} уже занята другой программой.")

    def ask_quick_reminder(self) -> None:          # совместимость со старым меню
        self.open_capture()

    def ask_quick_note(self, prefill: str = "") -> None:
        self.open_capture(prefill, "note")

    def quick_submit(self, text: str, mode: str = "auto") -> bool:
        if not self.rem.quick(text, mode):
            self.pet.say("status", force=True, report="Сначала подключи меня к NPCore — меню «NPCore → Подключение и напоминания».")
            return False
        pet = self.pet
        if not (pet.airborne or pet.dragging or pet.activity in MOVING or pet.activity in ("sleep", "nap_desk")):
            pet.start("think", 15.0)
        pet.say("status", force=True, report="Секунду, записываю…")
        return True

    def flush_captures(self) -> None:
        """Записи, сделанные без связи, уходят по одной после удачного опроса сервера."""
        q = self.state.get("capture_queue") or []
        if not q or not self.rem.connected or any(op.startswith("quick:") for op in self.rem._busy):
            return
        if time.monotonic() < self._old_until:       # сервер ещё не обновили — не долбим каждую минуту
            return
        it = q[0]
        self.rem.quick(it.get("text", ""), it.get("mode", "auto"), it.get("rid", ""), queued=True,
                       items=it.get("items"))

    def quick_done(self, data, err) -> None:
        pet = self.pet
        src = getattr(self.rem, "_last_quick", None)
        if self._npcore_chat is not None:
            self._npcore_chat.voice_quick_result(data, err, src)
        q = self.state.setdefault("capture_queue", [])
        if src and src[3] and (not err or err[0] not in ("net", "old")):   # отложенная запись дошла (или безнадёжна)
            self.state["capture_queue"] = q = [x for x in q if x.get("rid") != src[2]]
            save_state(self.state)
        if err and err[0] == "old":                    # дашборд ещё без записи с компьютера — попробуем позже
            self._old_until = time.monotonic() + 5 * 60
        if err and err[0] in ("net", "old") and src:
            if not src[3]:                             # нет связи — не потерять: в очередь, отправит сам
                entry = {"text": src[0], "mode": src[1], "rid": src[2], "t": time.time()}
                if src[1] != "note":                   # «через 20 минут» считаем от «сейчас», а не от отправки
                    try:
                        msg, ts = parse_quick_reminder(src[0])
                    except ValueError:
                        pass
                    else:
                        entry["items"] = [{"type": "reminder", "text": msg, "at_ts": ts}]
                q.append(entry)
                del q[:-20]
                save_state(self.state)
                if pet.activity == "think":
                    pet.start("shrug", 1.4)
                if err[0] == "net":
                    pet.say("status", force=True, report="Нет связи с сервером — записал себе. Отправлю, "
                                                          "как только он ответит.")
                else:
                    pet.say("status", force=True, report="Сервер NPCore ещё старой версии — запись с компьютера "
                                                          "заработает после деплоя PR #3. Записал себе: отправлю "
                                                          "сам, как только сервер обновят.")
            return
        if err:
            kind, reason = err
            if kind == "auth":
                text = "Бот меня больше не пускает — подключи заново в меню «NPCore → Подключение и напоминания»."
            else:
                text = f"Не записал: {reason}. Щёлкни по облачку — попробую ещё раз."
            if pet.activity == "think":
                pet.start("shrug", 1.6)
            retry = bool(src) and kind == "err"
            if not retry:
                text = text.replace(" Щёлкни по облачку — попробую ещё раз.", "")
            pet.notify("info", text, "Щёлкни — ещё раз · правой — забыть" if retry else "",
                       (lambda s=src: self.quick_submit(s[0], s[1])) if retry else None,
                       dur=15.0, key=f"quick:{time.monotonic()}")
            return
        items = [it for it in (data or {}).get("items") or [] if it.get("ok")]
        failed = [it for it in (data or {}).get("items") or [] if not it.get("ok")]
        lines = []
        for it in items[:4]:
            short = it["text"] if len(it["text"]) <= 60 else it["text"][:59] + "…"
            lines.append(f"⏰ {when_text(it['at_ts'])} — «{short}»" if it["type"] == "reminder"
                         else f"📝 «{short}»")
        if not items:
            msg = "Не получилось записать" + (f": {failed[0]['error']}" if failed and failed[0].get("error") else ".")
            if pet.activity == "think":
                pet.start("shrug", 1.6)
            pet.say("status", force=True, report=msg)
            return
        pet._stat("captures", len(items))
        if (data or {}).get("queued"):
            lines.insert(0, "(это из отложенного)")
            QTimer.singleShot(1500, self.flush_captures)
        head = "Записал в NPCore:" if len(items) > 1 else (
            "Напомню!" if items[0]["type"] == "reminder" else "Записал в заметки:")
        tail = ("\n" + (data or {}).get("hint", "")) if (data or {}).get("hint") else ""
        if failed:
            tail += f"\nЕщё {len(failed)} — не вышло: {failed[0].get('error') or 'ошибка'}"
        if not (pet.airborne or pet.dragging or pet.activity in MOVING or pet.activity in ("sleep", "nap_desk")):
            pet.start("remind", 3.2)
        pet.say("status", force=True, report=head + "\n" + "\n".join(lines) + tail)

    def _enable_weather(self, enabled: bool) -> None:
        self._set("weather_on", bool(enabled))
        self.weather.poll()                            # выключили — снимет погодный наряд

    def _weather_source(self, key: str) -> None:
        if key == "city":
            self.ask_weather_city()
            return
        self._set("weather_src", "auto")
        if not self.rem.connected and not self.state.get("weather_city"):
            self.pet.say("status", force=True, report="Погоду дома беру из NPCore — подключи меня в меню "
                                                        "«NPCore → Подключение и напоминания», или укажи город.")
        self.weather.poll()

    def ask_weather_city(self) -> None:
        city, ok = russian_text_input(None, "Николас · погода", "Город (без адреса):",
                                         text=self.state.get("weather_city", ""))
        if not ok:
            return
        city = " ".join(city.strip().split())[:80]
        self._set("weather_city", city)
        self._set("weather_src", "city" if city else "auto")
        self._set("weather_on", True)
        self.weather.poll()

    def ask_birthday(self) -> None:
        cur = self.state.get("birthday") or ""
        shown = f"{cur[3:5]}.{cur[0:2]}" if len(cur) == 5 else ""
        text, ok = russian_text_input(None, "Николас", "Когда у тебя день рождения? (ДД.ММ)", text=shown)
        if not ok:
            return
        text = text.strip()
        if not text:
            self.state["birthday"] = ""
        else:
            try:
                d = dt.datetime.strptime(text, "%d.%m")
            except ValueError:
                self.pet.say("status", force=True, report="Не понял дату. Напиши как 26.10")
                return
            self.state["birthday"] = d.strftime("%m-%d")
            self.pet.say("status", force=True, report=f"Запомнил: {text}. Готовлю колпак!")
        save_state(self.state)
        self.pet._refresh_look()

    def calm_play(self, kind: str) -> None:
        if not self.calm.play(kind):
            return
        pet = self.pet
        pet.say("calm_" + kind, force=True)
        if pet.activity in ("sleep", "nap_desk") or pet.airborne or pet.dragging or pet.activity in MOVING:
            return
        if kind == "rain":
            pet.start("umbrella")
        elif kind == "fire":
            pet.start("rub", 2.2, warm=True)
        else:
            pet.start("breathe")

    def calm_stop(self) -> None:
        if self.calm.kind:
            self.calm.stop()
            self.pet.say("calm_off", force=True)

    def show_windows_commands(self) -> None:
        russian_information(None, "Николас · управление Windows",
            "Скажи «Николас, ...» или напиши в разговоре:\n\n"
            "• Выключи ПК / Выключи компьютер / Перезапусти ПК\n"
            "• Заблокируй экран / Переведи компьютер в спящий режим\n"
            "• Сделай громче / Сделай тише / Переключи звук\n"
            "• Открой калькулятор / блокнот / проводник / диспетчер задач\n"
            "• Открой командную строку / Переключи на командную строку\n"
            "• Закрой калькулятор / Закрой окно Chrome / Закрой блокнот\n"
            "• Открой настройки Windows / Покажи рабочий стол\n"
            "• Сверни активное окно / Разверни текущее окно / Восстанови окно\n"
            "• Переключись на браузер / Переключись на VS Code\n"
            "• Переключись на Choice / Покажи окно LaptopCare / Перейди в Chrome\n"
            "• Выведи калькулятор на первый план / Выведи 1С на первый план\n"
            "• Поставь воспроизведение на паузу / Следующий трек / Предыдущий трек\n\n"
            "Понимаю также короткие и разговорные варианты: «Выруби комп», "
            "«Сделай потише», «Запусти блокнот», «Николас, пожалуйста, выключи ПК».\n"
            "Команды из распознанной фразы обрабатываются локально до обращения к NPCore.\n\n"
            "Выключение, перезагрузка, блокировка и сон требуют подтверждения. "
            "Произвольные команды и скрипты Николас не выполняет. "
            "Локальные голосовые команды работают без NPCore при установленной модели Vosk. "
            "Для остальных голосовых запросов требуется подключение к NPCore.")

    def open_npcore_chat(self) -> None:
        if self._npcore_chat is None:
            self._npcore_chat = NPCoreChatDialog(self)
        self._npcore_chat.show()
        self._npcore_chat.raise_()
        self._npcore_chat.activateWindow()

    def open_workstation_handover(self) -> None:
        if self._handover_dialog is None:
            self._handover_dialog = WorkstationHandoverDialog(self)
        self._handover_dialog.refresh_status()
        self._handover_dialog.show()
        self._handover_dialog.raise_()
        self._handover_dialog.activateWindow()

    def open_npcore_tasks(self) -> None:
        if self._npcore_tasks is None:
            self._npcore_tasks = NPCoreTasksDialog(self)
        self._npcore_tasks.show()
        self._npcore_tasks.raise_()
        self._npcore_tasks.activateWindow()
        self._npcore_tasks.refresh()

    def ask_pair(self) -> None:
        clip = QGuiApplication.clipboard().text() if QGuiApplication.clipboard() else ""
        pre = clip.strip() if '"code"' in clip and '"server"' in clip else ""
        text, ok = russian_text_input(
            None, "Николас · напоминания",
            "Mini App → Напоминания → «Николас на компьютере» → Получить код → Копировать подключение.\n"
            "Вставь сюда то, что скопировалось:", text=pre)
        if not ok or not text.strip():
            return
        problem = self.rem.pair(text)
        if problem:
            self.pet.say("status", force=True, report=f"Не получилось: {problem}. Скопируй подключение ещё раз.")
        else:
            self.pet.start("think", 3.0)
            self.pet.say("status", force=True, report="Секунду, договариваюсь с ботом…")

    def unpair(self) -> None:
        self.rem.disconnect()
        self.pet.say("status", force=True, report="Отключился. Напоминания снова только в Telegram.")

    def say_upcoming(self) -> None:
        items = self.rem.upcoming(3)
        if not items:
            self.pet.say("status", force=True, report="В ближайшие сутки напоминаний нет. Свобода!")
            return
        today = dt.date.today()

        def when(ts: int) -> str:
            d = dt.datetime.fromtimestamp(ts)
            day = "" if d.date() == today else ("завтра " if d.date() == today + dt.timedelta(days=1)
                                                  else d.strftime("%d.%m "))
            return day + d.strftime("%H:%M")
        lines = "\n".join(f"{when(i['ts'])} — {i['text'][:60]}" for i in items)
        self.pet.start("remind", 6.0)
        self.pet.say("status", force=True, report="Дальше по плану:\n" + lines)

    def show_stats(self) -> None:
        StatsDialog(self.pet).exec()

    def show_diagnostics(self) -> None:
        NicholasDiagnosticsDialog(self).exec()

    def show_offline_queue(self) -> None:
        NicholasOfflineQueueDialog(self).exec()

    def _toggle_speech(self, enabled: bool) -> None:
        if not self.speech.enable(enabled):
            russian_warning(None, "Озвучивание Николаса", self.speech.problem)
            if self.tray is not None:
                self.build_menu(self.tray_menu)
        if self._npcore_chat is not None:
            self._npcore_chat.stop_tts_button.setEnabled(bool(self.state.get("tts_on", False)))


    def show_allowed_programs(self) -> None:
        NicholasAllowedProgramsDialog(self).exec()

    def _focus_window_when_ready(self, predicate, *, attempts=24) -> None:
        if not IS_WIN:
            return

        def retry(remaining: int) -> None:
            if self._quitting:
                return
            try:
                candidates = available_windows_targets()
                for candidate in candidates:
                    if predicate(candidate):
                        if bring_window_to_foreground(candidate[0]):
                            return
            except (OSError, ValueError, AttributeError):
                pass
            if remaining > 1:
                QTimer.singleShot(250, lambda: retry(remaining - 1))
        QTimer.singleShot(250, lambda: retry(attempts))

    def _focus_after_launch(self, program) -> None:
        if not isinstance(program, dict):
            return
        path = program.get("path")
        if not isinstance(path, str):
            return
        target = ntpath.normcase(path)
        self._focus_window_when_ready(
            lambda candidate: (len(candidate) >= 4
                and isinstance(candidate[3], str)
                and ntpath.normcase(candidate[3]) == target))

    def _focus_builtin_after_launch(self, action: str) -> None:
        if action in ("calculator", "notepad", "explorer", "taskmgr"):
            self._focus_window_when_ready(
                lambda candidate: builtin_window_matches(action, candidate))

    def run_allowed_program_command(self, phrase: str, dialog, *, is_voice: bool = False) -> str | None:
        entries = self.state.get("allowed_programs", [])
        program = allowed_program_for_phrase(phrase, entries)
        focus_only = False
        if program is None:
            program = allowed_program_focus_for_phrase(phrase, entries)
            focus_only = program is not None
        if program is None:
            return None
        if getattr(dialog, "_voice_running", False):
            dialog.microphone.stop(cancel=True)
            dialog._voice_running = False
        path = Path(program["path"])
        label = program["name"]
        approved = QMessageBox.StandardButton.Yes if is_voice else russian_question(
            dialog, "Переключение окна" if focus_only else "Запуск разрешённой программы",
            (f'Переключиться на окно «{label}»?\n\nФайл: {path}\n\n' if focus_only else
             f'Запустить «{label}»?\n\nФайл: {path}\n\n')
            + ("Новая копия программы не запускается." if focus_only else
               "Выполняется только выбранная программа без дополнительных аргументов."),
        ) == QMessageBox.StandardButton.Yes
        if not approved:
            message = "Переключение отменено." if focus_only else "Запуск программы отменён."
        elif focus_only:
            try:
                if not IS_WIN:
                    raise OSError("Доступно только в Windows")
                hwnd = focus_allowed_program_window(program, available_windows_targets())
                if hwnd is None:
                    raise OSError("Открытое окно разрешённой программы не найдено")
                if not bring_window_to_foreground(hwnd):
                    raise OSError("Windows не разрешила переключение на окно")
                message = f'Переключился на «{label}».'
            except (OSError, RuntimeError) as exc:
                message = "Не удалось переключить окно: " + str(exc)[:200]
        else:
            try:
                if not IS_WIN or not path.is_file() or path.is_symlink():
                    raise OSError("Программа отсутствует либо путь больше не разрешён")
                subprocess.Popen(approved_program_launch_argv(path, RUNTIME_DIR),
                                 shell=False, cwd=str(path.parent),
                                 close_fds=True, creationflags=CREATE_NO_WINDOW)
                focus = getattr(self, "_focus_after_launch", None)
                if callable(focus):
                    focus(program)
                message = f'Запустил «{label}».'
            except OSError as exc:
                message = "Не удалось запустить программу: " + str(exc)[:200]
        dialog._task_focus = None
        dialog.status.setText(message)
        dialog.transcript.appendPlainText("\nНиколас: " + message)
        dialog.edit.clear()
        if is_voice and not focus_only and message.startswith("Запустил") and not getattr(dialog, "_wake_visible_session", False):
            hide = getattr(dialog, "hide", None)
            if callable(hide):
                QTimer.singleShot(0, hide)
        else:
            resume = getattr(dialog, "_resume_voice", None)
            if callable(resume):
                resume()
        return message



    def _on_conn(self) -> None:
        sock = self.server.nextPendingConnection()
        if sock:
            sock.readyRead.connect(lambda s=sock: self._on_msg(s))
            sock.disconnected.connect(sock.deleteLater)
            if sock.bytesAvailable():
                self._on_msg(sock)

    def _on_msg(self, sock) -> None:
        args = bytes(sock.readAll().data()).decode("utf-8", "replace").split()
        if not args or args[0] != "show":
            return
        spec = launcher_from_args(args[1:])
        if spec and spec != self.watch.spec:
            self.watch.attach(*spec)
        self.pet.show_pet()
        self.pet.start("idle", 1.2)
        self.pet.say("already")

    def quit_animated(self) -> None:
        """«Выход» из меню: Николас прощается и убегает за край экрана, потом программа закрывается.
        Choice и Windows закрывают сразу (quit) — им ждать нельзя."""
        if self._quitting:
            return
        if self.pet.leave():
            QTimer.singleShot(4500, self.quit)       # страховка, если что-то помешало добежать
        else:
            self.quit()

    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        self.speech.stop()
        self.wake.pause()
        if self.hotkey is not None:
            self.hotkey.close()
        self.calm.stop(fade=False)
        self.watch.detach()
        self.pet.save()
        self.server.close()
        if self.tray:
            self.tray.hide()
        QApplication.quit()


def activate_existing_instance(launcher: tuple[int, int] | None) -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(" ".join(["show", *launcher_arg(launcher)]).encode())
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main() -> int:
    if sys.stdout:
        try:
            print(SIGNATURE)
        except Exception:
            pass
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=str(DATA_DIR / "nicholas.log"), level=logging.INFO, encoding="utf-8",
                        format="%(asctime)s %(levelname)s %(message)s")
    launcher = launcher_from_args(sys.argv[1:]) or find_launcher_ancestor()
    app = QApplication(sys.argv)
    enable_russian_qt_ui(app)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(make_icon())
    app.setQuitOnLastWindowClosed(False)
    if activate_existing_instance(launcher):
        return 0
    ready_token = update_ready_token(sys.argv[1:])
    if ready_token is None and relaunch_under_own_exe(launcher):
        return 0
    if IS_WIN:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("NPCore.Nicholas")
        except Exception:
            pass
    QLocalServer.removeServer(SERVER_NAME)
    server = QLocalServer()
    server.listen(SERVER_NAME)
    nick = NicholasApp(server, launcher)
    if ready_token:
        QTimer.singleShot(1200, lambda: acknowledge_nicholas_update(ready_token, server, nick))
    rc = app.exec()
    nick.quit()
    return rc


if __name__ == "__main__":
    sys.exit(main())
