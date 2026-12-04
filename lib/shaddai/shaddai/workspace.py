"""The file browser, document tabs, and shell tabs share one workspace."""

from dataclasses import dataclass, field
from functools import partial
import asyncio
import os
from pathlib import Path
from random import choice
import re
import shlex
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import time
from urllib.parse import unquote, urlencode, urlsplit
from uuid import uuid4

from prompt_toolkit.application import Application, get_app, in_terminal, run_in_terminal, set_app
from prompt_toolkit.clipboard import ClipboardData
from prompt_toolkit.enums import EditingMode
from prompt_toolkit.completion import FuzzyCompleter, WordCompleter
from prompt_toolkit.data_structures import Point
from prompt_toolkit.filters import Condition
from prompt_toolkit.input.ansi_escape_sequences import ANSI_SEQUENCES
from prompt_toolkit.key_binding import DynamicKeyBindings, KeyBindings
from prompt_toolkit.key_binding.vi_state import InputMode
from prompt_toolkit.keys import Keys
from prompt_toolkit.layout import (
    ConditionalContainer, Dimension, DynamicContainer, Float, FloatContainer,
    HSplit, Layout, VSplit, Window,
)
from prompt_toolkit.layout.controls import FormattedTextControl
from prompt_toolkit.layout.menus import CompletionsMenu
from prompt_toolkit.lexers import DynamicLexer, Lexer, PygmentsLexer, SimpleLexer
from prompt_toolkit.search import start_search
from prompt_toolkit.styles import DynamicStyle, Style
from prompt_toolkit.utils import get_cwidth
from prompt_toolkit.widgets import SearchToolbar, TextArea
from pygments.lexers import get_lexer_for_filename
from pygments.util import ClassNotFound

from .browser import Browser, clickable, label
from .config import Config, DEFAULTS, EDITOR_MODES, atomic_write
from .console import ConsoleMouse
from .demos import write_demos
from .files import BinaryFile, Document, fuzzy
from .fonts import ConsoleFonts
from .media import Playback, media_kind, media_list
from .navigation import serve_paths
from .terminal import Shell, TerminalControl
from .services import SENDER, WALK, Services, address_letter, web_links
from .tab_sessions import WindowSession
from .yhwh import FolderRoot, Guest, Prefixes, World, home_key_bindings, save_home_key, save_setting


PANES = ("files", "editor", "terminal")
VIDEO_KEYS = [
    "Space  Play/pause    n / p  Next/previous file    q / Esc  Close player",
    "Left / Right  Seek 5 seconds. Add Shift for 3s, Alt for 10s, Ctrl for 60s, Ctrl+Alt for 5m.",
    "If your terminal limits modifier keys, use h/l for 3s, j/k for 10s, H/L for 60s.",
    "Ctrl+Up/Down  Volume",
]
MODIFIED_KEYS = {
    "ctrl/alt/1": ("f13", "49;7"), "ctrl/alt/2": ("f14", "50;7"), "ctrl/alt/3": ("f15", "51;7"),
    "ctrl/shift/e": ("f16", "101;6"), "ctrl/shift/n": ("f17", "110;6"),
    "ctrl/alt/shift/k": ("f18", "107;8"), "ctrl/tab": ("f20", "9;5"), "ctrl/shift/tab": ("f21", "9;6"),
}
PANEL_KEYS = {
    "terminal_expand": ("Terminal up", "ctrl/up", "up", False),
    "terminal_collapse": ("Terminal down", "ctrl/down", "down", False),
    "files_expand": ("File manager right", "ctrl/right", "right", False),
    "files_collapse": ("File manager left", "ctrl/left", "left", False),
    "terminal_grow": ("Resize terminal up", "ctrl/shift/up", "up", True),
    "terminal_shrink": ("Resize terminal down", "ctrl/shift/down", "down", True),
    "files_grow": ("Resize file manager right", "ctrl/shift/right", "right", True),
    "files_shrink": ("Resize file manager left", "ctrl/shift/left", "left", True),
}
THEMES = {
    "dark": {
        "": "bg:#1d1d23 #dddbe5",
        "sidebar": "bg:#25252e", "bar": "bg:#2c2b35 #d5d1e1",
        "active": "bg:#423856 #f0e4ff bold", "selected": "bg:#514368 #ffffff bold",
        "heading": "#dac4ff bold", "folder": "#9dbbef", "muted": "#a49eb4",
        "divider": "#534d62", "terminal": "bg:#18181d #dedbe6",
        "attention": "bg:#423036 #ffccae", "line-number": "#777484", "media": "#95d6ba",
    },
    "light": {
        "": "bg:#fcf9ff #262133",
        "sidebar": "bg:#f0ebf7", "bar": "bg:#e6def0 #433551",
        "active": "bg:#daceed #341e54 bold", "selected": "bg:#d1bde9 #261339 bold",
        "heading": "#5b3882 bold", "folder": "#23548a", "muted": "#675b74",
        "divider": "#a398b0", "terminal": "bg:#f6f2fa #282133",
        "attention": "bg:#f3dcd6 #663624", "line-number": "#796d86", "media": "#286755",
    },
    "console": {
        "": "bg:ansiblack ansiwhite", "sidebar": "bg:ansiblack", "terminal": "bg:ansiblack ansiwhite",
        "bar": "bg:ansiblue ansiwhite", "active": "bg:ansimagenta ansiwhite bold",
        "selected": "bg:ansicyan ansiblack bold", "heading": "ansibrightyellow bold",
        "folder": "ansibrightcyan", "media": "ansibrightgreen", "muted": "ansigray",
        "divider": "ansiblue", "attention": "bg:ansired ansiwhite bold", "line-number": "ansigray",
    },
    "mono": {
        "bar": "reverse", "active": "bold underline", "selected": "reverse bold",
        "heading": "bold", "folder": "bold", "muted": "italic", "attention": "reverse",
    },
}
for rules in THEMES.values():
    rules.update(h2="#6d9eeb bold", h3="#ffe599 bold")
STYLES = {name: Style.from_dict(rules) for name, rules in THEMES.items()}


def key_label(stroke):
    extended = {value[0]: name for name, value in MODIFIED_KEYS.items()}
    extended.update({"f23": "ctrl/f6", "f24": "ctrl/shift/f6"})
    if stroke in extended:
        return "+".join(part.upper() if re.fullmatch(r"f\d+", part) else part.capitalize() for part in extended[stroke].split("/"))
    names = {"enter": "Enter", "space": "Space", "tab": "Tab", "pageup": "Page Up", "pagedown": "Page Down",
             "backspace": "Backspace", "escape": "Esc", "home": "Home", "end": "End"}
    parts = stroke.split()
    alt = len(parts) == 2 and parts[0] == "escape"
    if len(parts) > 1 and not alt:
        return " ".join(map(key_label, parts))
    key = parts[-1] if parts else "space"
    modifiers = ["Alt"] if alt else []
    while key.startswith(("c-", "s-")):
        modifiers.append("Ctrl" if key.startswith("c-") else "Shift")
        key = key[2:]
    if alt and len(key) == 1 and key.isupper():
        modifiers.append("Shift")
    if len(key) == 1 and not modifiers:
        name = key
    else:
        name = names.get(key, key.upper() if len(key) == 1 or re.fullmatch(r"f\d+", key) else key.capitalize())
    return "+".join([*modifiers, name])


class MarkdownLexer(Lexer):
    def lex_document(self, document):
        other = PygmentsLexer(type(get_lexer_for_filename("file.md"))).lex_document(document)

        def line(index):
            text = document.lines[index]
            if match := re.match(r"^(#{2,3})\s", text):
                return [(f"class:h{len(match[1])}", text)]
            return other(index)

        return line


def lexer(suffix):
    if suffix in (".md", ".markdown"):
        return MarkdownLexer()
    try:
        return PygmentsLexer(type(get_lexer_for_filename(f"file{suffix}")))
    except ClassNotFound:
        return SimpleLexer()


@dataclass
class Tab:
    document: Document
    editor: TextArea
    view: tuple
    tree_visible: bool
    terminal_visible: bool
    identifier: str = field(default_factory=lambda: uuid4().hex)
    shells: list[Shell] = field(default_factory=list)
    programs: dict[str, Shell] = field(default_factory=dict)
    shell_index: int = 0
    pending_save: asyncio.TimerHandle | None = None
    save_paused: bool = False
    autosave: bool = False
    anchor: Path | None = None
    shell_state: TemporaryDirectory | None = None
    guest_args: list[str] | None = None
    native_guest: bool = False

    @property
    def dirty(self):
        return self.editor.text != self.document.saved


class Workspace:
    def __init__(self, root: Path, config: Config, file: Path | None = None):
        self.config = config
        self.library = config.library
        self.services = Services(config, guest=lambda: bool(self.tabs and self.tab.guest_args))
        self.developer_mode = self.services.state("developer-mode").get("enabled", False)
        self.poke_timer = None
        self.fonts = ConsoleFonts()
        self.console_mouse = None
        self.chat_pending = set()
        self.open_socket = ""
        self.window_session = None
        self.startup_media = None
        self.playback = None
        document = Document()
        if file:
            kind = media_kind(file)
            if not kind:
                try:
                    document = self.load(file)
                except (BinaryFile, UnicodeDecodeError):
                    kind = media_kind(file, inspect_contents=True)
                    if not kind:
                        raise
            if kind:
                self.startup_media = (file, kind)
        self.browser = Browser(root, config["files"], self)
        self.tree_width = config["ui"]["tree_width"]
        self.terminal_height = config["ui"]["terminal_height"]
        self.tree_visible = config["ui"]["tree_visible"]
        self.terminal_visible = config["ui"]["terminal_visible"]
        self.zoom = None
        self.upper_pane = "editor" if document.path or not self.tree_visible else "files"
        self.pane = "terminal" if self.terminal_visible and not file and config.yhwh.values.get("shell_first") == "true" else self.upper_pane
        self.columns, self.rows = 80, 24
        self.message = next(iter(config.yhwh.warnings), "")
        self.question = ""
        self.answer_back = None
        self.answer_action = None
        self.answer_change = None
        self.capturing_key = False
        self.return_focus = None
        self.quoted = False
        self.tabs, self.tab_index = [], 0
        self.closed = []
        self.shell_number = 0
        self.search = SearchToolbar()
        self.reader_title = ""
        self.reader_links = {}
        self.reader_return = None
        self.reader_wrap = True
        self.level_aside_positions = {}
        self.reading = False
        self.reader = TextArea(read_only=True, wrap_lines=Condition(lambda: self.reader_wrap),
                               scrollbar=True, lexer=MarkdownLexer())
        self.help_return = None
        self.help_title = "Help & keys"
        self.help_page = TextArea(read_only=True, scrollbar=True, wrap_lines=True)
        self.add_tab(document)
        if file:
            self.browser.tree.reveal(file)
        self.answer = TextArea(height=1, multiline=False, prompt=lambda: f" {self.question} › ",
                               accept_handler=self.accept_answer, style="class:bar")
        self.answer.buffer.on_text_changed += self.answer_changed
        self.terminal = TerminalControl(lambda: self.shell, lambda: self.focus("terminal"),
                                        lambda: self.layout.current_control is self.terminal)
        self.program_controls = {
            pane: TerminalControl(lambda pane=pane: self.tab.programs.get(pane), partial(self.focus, pane),
                                  lambda pane=pane: self.layout.current_control is self.program_controls[pane])
            for pane in PANES
        }
        self.layout = Layout(self.containers(), focused_element=self.control(self.pane))
        self.commands = self.workspace_commands()
        self.keys = self.workspace_keys()

    @property
    def tab(self):
        return self.tabs[self.tab_index]

    @property
    def shell(self):
        return self.shells[self.shell_index] if self.shells else None

    @property
    def shells(self):
        return self.tab.shells

    @property
    def shell_index(self):
        return self.tab.shell_index

    @shell_index.setter
    def shell_index(self, index):
        self.tab.shell_index = index

    def control(self, pane):
        if pane in self.tab.programs:
            return self.program_controls[pane]
        if pane == "editor" and self.reading:
            return self.reader.control
        return {"files": self.browser.control, "editor": self.tab.editor.control,
                "terminal": self.terminal}[pane]

    def containers(self):
        def when(container, predicate):
            return ConditionalContainer(container, filter=Condition(predicate))

        def divider():
            return Window(char="│", width=1, style="class:divider")

        def bar(content, cursor=None):
            return Window(FormattedTextControl(content, get_cursor_position=cursor), height=1, style="class:bar",
                          wrap_lines=False, always_hide_cursor=True)

        def with_program(pane, normal, **size):
            program = HSplit([bar(partial(self.program_bar, pane)),
                              Window(self.program_controls[pane], style="class:terminal", wrap_lines=False)], **size)
            return DynamicContainer(lambda: program if pane in self.tab.programs else normal)

        def file_columns():
            expanded = self.zoom == "files"
            return Dimension.exact(self.columns if self.columns < 56 else (
                max(30, self.columns * 2 // 5) if expanded and self.columns >= 66
                else self.columns if expanded
                else min(self.tree_width, self.columns - 30)
            ))

        places_visible = lambda: self.zoom == "files" and self.columns >= 96
        preview_visible = lambda: self.zoom == "files" and self.columns >= 66
        files = HSplit([
            bar(self.file_bar),
            VSplit([
                when(Window(FormattedTextControl(self.places), width=18, style="class:sidebar"),
                     places_visible),
                when(divider(), places_visible),
                VSplit([
                    Window(self.browser.control, width=file_columns, style="class:sidebar",
                           always_hide_cursor=True),
                    when(divider(), preview_visible),
                    when(Window(FormattedTextControl(self.browser.preview), wrap_lines=True),
                         preview_visible),
                ]),
            ]),
            bar(self.directory_bar),
            bar(partial(self.directory_bar, names=True)),
        ])
        files = with_program("files", files, width=lambda: None if self.zoom == "files" else file_columns())
        document = HSplit([
            bar(self.document_bar, lambda: self.tab_position(self.document_bar())),
            DynamicContainer(lambda: self.tab.editor),
            self.search,
        ])
        reader = HSplit([bar(self.reader_bar), self.reader])
        editor = DynamicContainer(lambda: reader if self.reading else document)
        editor = with_program("editor", editor)
        terminal = HSplit([
            bar(self.shell_bar, lambda: self.tab_position(self.shell_bar())),
            Window(self.terminal, style="class:terminal", wrap_lines=False),
        ])
        terminal = HSplit([with_program("terminal", terminal)],
                          height=lambda: None if self.zoom == "terminal" or self.rows < 15
                          else Dimension.exact(min(self.terminal_height, max(3, self.rows - 6))))
        files_visible = lambda: self.visible("files")
        center_visible = lambda: self.visible("editor") or self.visible("terminal")
        base = HSplit([
            bar(self.workspace_bar),
            when(VSplit([
                when(files, files_visible),
                when(divider(), lambda: files_visible() and center_visible()),
                when(HSplit([
                    when(editor, lambda: self.visible("editor")),
                    when(terminal, lambda: self.visible("terminal")),
                ]), center_visible),
            ]), lambda: self.help_return is None),
            when(self.help_page, lambda: self.help_return is not None),
            when(self.answer, lambda: self.answer_action is not None),
            Window(FormattedTextControl(self.status), height=1,
                   style=lambda: "class:attention" if self.message else "class:bar", wrap_lines=False),
        ])
        return FloatContainer(base, [Float(xcursor=True, ycursor=True,
                                           content=CompletionsMenu(max_height=9, scroll_offset=1))])

    def visible(self, pane):
        if self.zoom == "terminal":
            return pane == "terminal" or (pane == "files" and self.tree_visible and self.columns >= 56)
        if self.zoom:
            return pane == self.zoom
        if self.rows < 15 and (self.pane == "terminal" or pane == "terminal"):
            return self.pane == pane
        if pane == "terminal":
            return self.terminal_visible
        if not self.tree_visible:
            return pane == "editor"
        return self.columns >= 56 or pane == self.upper_pane

    def run(self):
        for letter, direction in zip("ABCD", ("up", "down", "right", "left")):
            # Prompt Toolkit's default shifted chord mappings swap up and down.
            ANSI_SEQUENCES[f"\x1b[1;6{letter}"] = Keys("c-s-" + direction)
            ANSI_SEQUENCES[f"\x1b[1;4{letter}"] = (Keys.Escape, Keys("s-" + direction))
            for code, modifiers in ((7, "c-"), (8, "c-s-")):
                ANSI_SEQUENCES[f"\x1b[1;{code}{letter}"] = (Keys.Escape, Keys(modifiers + direction))
        # Prompt Toolkit represents these extended keys as Meta+Control pairs.
        for code in ("96;5", "96;6", "126;6"):
            ANSI_SEQUENCES[f"\x1b[{code}u"] = (Keys.Escape, Keys.ControlAt)
        for code in (96, 126):
            ANSI_SEQUENCES[f"\x1b[27;5;{code}~"] = (Keys.Escape, Keys.ControlAt)
            ANSI_SEQUENCES[f"\x1b[27;6;{code}~"] = (Keys.Escape, Keys.ControlAt)
        for key, code in MODIFIED_KEYS.values():
            symbol, modifiers = code.split(";")
            ANSI_SEQUENCES[f"\x1b[{code}u"] = Keys(key)
            ANSI_SEQUENCES[f"\x1b[27;{modifiers};{symbol}~"] = Keys(key)
        ANSI_SEQUENCES["\x1b[69;6u"] = Keys.F16
        ANSI_SEQUENCES["\x1b[17;5~"] = Keys.F23
        ANSI_SEQUENCES["\x1b[17;6~"] = Keys.F24
        mouse = Condition(lambda: self.config["ui"]["mouse"] and self.answer_action is None)
        app = Application(layout=self.layout, key_bindings=DynamicKeyBindings(lambda: self.keys), full_screen=True,
                          mouse_support=mouse & ~Condition(lambda: self.fonts.console), min_redraw_interval=1 / 60,
                          style=DynamicStyle(self.style),
                          before_render=self.before_render, after_render=self.after_render)
        app.timeoutlen, app.ttimeoutlen = 0.25, 0.08
        if self.fonts.console and self.config["fonts"]["apply_on_start"]:
            self.attempt(self.fonts.apply, self.config["fonts"]["default"], self.config["fonts"])

        async def interface(address):
            self.open_socket = address
            self.window_session = self.attempt(WindowSession)
            self.attempt(self.poke_mail)
            if self.fonts.console:
                self.console_mouse = ConsoleMouse(app, self.fonts.device, mouse)
            try:
                if self.window_session:
                    app.create_background_task(self.watch_registered_tabs(app))
                await app.run_async(pre_run=partial(self.open_media, *self.startup_media) if self.startup_media else None)
            finally:
                if self.console_mouse:
                    self.console_mouse.close()

        try:
            with set_app(app):
                asyncio.run(serve_paths(interface, self.open_request, self.play_request))
        finally:
            self.flush_edits()
            if self.window_session:
                self.window_session.close()
            for tab in self.tabs:
                for shell in (*tab.shells, *tab.programs.values()):
                    shell.close()
                if tab.shell_state:
                    tab.shell_state.cleanup()
            self.fonts.close()

    def style(self):
        theme = self.config["ui"]["theme"]
        if theme == "auto":
            theme = "console" if self.fonts.console or os.environ.get("TERM") in ("linux", "fbterm") else "dark"
        return STYLES[theme]

    def sync_editor_keys(self, app):
        document_focused = self.layout.current_control is self.tab.editor.control
        app.editing_mode = EditingMode.VI if document_focused and self.config.preferred_editor == "vim" else EditingMode.EMACS

    def before_render(self, app):
        self.rows, self.columns = app.output.get_size()
        self.terminal.size = None
        for control in self.program_controls.values():
            control.size = None
        if self.console_mouse:
            self.console_mouse.sync(self.config["ui"]["mouse"])
        self.sync_editor_keys(app)
        if self.layout.current_control is self.tab.editor.control and self.pane != "editor":
            self.pane = self.upper_pane = "editor"
            self.quoted = False

    def after_render(self, app):
        if self.window_session:
            self.attempt(self.publish_tab_session)
        if self.terminal.size:
            if self.shell is None:
                self.add_shell(self.browser.cwd)
            self.shell.fit(*self.terminal.size, app.invalidate)
        for pane, control in self.program_controls.items():
            if control.size:
                self.tab.programs[pane].fit(*control.size, app.invalidate)

    def publish_tab_session(self):
        rows = []
        for tab in self.tabs:
            tree = self.browser.tree if tab is self.tab else tab.view[0]
            row = {"id": tab.identifier, "cwd": str(tree.root), "anchor": str(self.anchor_file(tab))}
            if isinstance(tree.world, Guest):
                row["root"] = str(tree.world.root)
            rows.append(row)
        self.window_session.update(rows, self.tab.identifier)

    async def watch_registered_tabs(self, app):
        while self.window_session:
            changed = False
            for tab in self.tabs:
                changed = self.sync_anchor(tab) or changed
            if changed:
                app.invalidate()
            await asyncio.sleep(0.2)

    def hint(self, action):
        keys = self.config["keys"].get(action, [])
        return key_label(keys[0]) if keys else ""

    def workspace_bar(self):
        parts = [("class:heading", " Shaddai ")]
        if self.help_return is not None:
            parts.extend([("class:active", f" {self.help_title} "),
                          ("", " Esc Back ", clickable(self.close_help)),
                          ("", " Commands ", clickable(self.palette)),
                          ("", " Quit ", clickable(self.quit))])
            if self.help_title == "Video":
                parts.extend([("", " Play… ", clickable(self.media_prompt)),
                              ("", " Demos ", clickable(self.pixel_demos))])
            return parts
        help_label = f"{self.hint('help')} Help".strip() if self.columns >= 56 else "Help"
        commands_label = "Commands" if self.columns >= 56 else "Cmd"
        if self.columns >= 70:
            commands_label = f"{self.hint('shell_palette')} Commands".strip()
        parts.extend([
            ("", f" {help_label} ", clickable(self.show_help)),
            ("", f" {commands_label} ", clickable(self.palette)),
            ("", " Video ", clickable(self.video_help)),
            ("", " Quit ", clickable(self.quit)),
        ])
        panes = PANES if self.columns >= 56 else (self.pane, *(pane for pane in PANES if pane != self.pane))
        for pane in panes:
            style = "class:active" if self.pane == pane else "" if self.visible(pane) else "class:muted"
            name = pane.capitalize() if self.columns >= 56 or self.pane == pane else str(PANES.index(pane) + 1)
            parts.append((style, f" {name} ", clickable(partial(self.focus, pane))))
        if world := self.browser.tree.world:
            parts.append(("class:heading", f" [{world.name}] ", clickable(self.leave_world)))
        if self.services.current_level().get("song"):
            parts.append(("class:muted", " ▶ ", clickable(partial(self.attempt, self.play_mode_song))))
        parts.extend([
            ("", " Run ", clickable(self.program_prompt)),
            ("", " Settings ", clickable(self.settings)),
            ("", " Inbox ", clickable(self.inbox)),
            ("", " [x] ιχ " if self.developer_mode else " [ ] χρ ", clickable(self.toggle_developer_mode)),
            ("", " Poke YHWH ", clickable(partial(self.attempt, self.poke_mail, True))),
            ("class:muted", " Need Some Help? ", clickable(self.help_worlds)),
        ])
        width = 0
        for index, (_, text, *_) in enumerate(parts):
            width += get_cwidth(text)
            if width > self.columns:
                return parts[:index]
        return parts

    def reader_bar(self):
        return [
            ("class:heading", f" {label(self.reader_title)} "),
            ("", " Back ", clickable(self.close_reader)),
            ("", " Links ", clickable(self.follow_link)),
        ]

    def file_bar(self):
        expanded = self.zoom == "files"
        return [
            ("class:active" if self.pane == "files" else "", " Files ", clickable(lambda: self.focus("files"))),
            ("", " ‹ ", clickable(lambda: self.browser.step_history(-1))),
            ("", " › ", clickable(lambda: self.browser.step_history(1))),
            ("class:heading", " ↙ " if expanded else " ↗ ", clickable(lambda: self.maximize("files"))),
            ("class:muted", f" {self.path_label(self.browser.cwd) if expanded else label(self.browser.cwd.name or '/')} ",
             clickable(self.browser.location)),
        ]

    @property
    def shell_root(self):
        world = self.browser.tree.world
        return world.root if world else Path("/")

    def shell_paths(self):
        return f". {self.path_label(self.browser.cwd)}  @  /"

    @property
    def shell_home(self):
        world = self.browser.tree.world
        home = Path.home()
        if isinstance(world, Guest):
            home = world.root / "root"
        elif world and world.name == "God":
            home = world.root / "home/yhwh"
        elif world:
            home = world.directory(home)
        return home

    def path_spelling(self, path):
        if path == self.shell_root:
            return "/"
        home = self.shell_home
        anchor = self.tab.anchor
        for prefix, base in sorted((("@", anchor), ("~", home)), key=lambda item: len(item[1].parts), reverse=True):
            if path.is_relative_to(base):
                return prefix if path == base else f"{prefix}/{path.relative_to(base)}"
        if self.shell_root != Path("/") and path.is_relative_to(self.shell_root):
            return "/" + str(path.relative_to(self.shell_root))
        return str(path)

    def path_label(self, path):
        spelling = self.path_spelling(path)
        prefix = spelling[:2] if spelling.startswith(("@/", "~/")) else ""
        if len(spelling) > 30 and path.name and spelling[len(prefix):] != path.name:
            spelling = f"{prefix}…/{path.name}"
        return label(spelling)

    def location_path(self):
        cwd = self.browser.cwd
        spelling = self.path_spelling(cwd)
        return "." if spelling == str(cwd) and len(spelling) > 30 else spelling

    def directory_bar(self, names=False):
        width = self.columns if self.zoom == "files" or self.columns < 56 else min(self.tree_width, self.columns - 30)
        cell = max(1, min(14, (width - 7) // 3))
        parts = []
        for symbol, path in (("~", self.shell_home), ("@", self.tab.anchor), ("/", self.shell_root)):
            text = label(path.name or path) if names else symbol
            if get_cwidth(text) > cell:
                while get_cwidth(text) >= cell:
                    text = text[:-1]
                text += "…"
            text = text.center(cell + len(text) - get_cwidth(text))
            parts.append(("class:muted" if names else "class:heading", text, clickable(partial(self.browser.navigate, path))))
        if not names:
            parts.extend([("class:muted", " … ", clickable(self.directory_actions)),
                          ("class:heading", " un ", clickable(self.universe_menu))])
        return parts

    def directory_actions(self):
        self.pick("Shell directory actions", {
            "cd · Enter selected directory": lambda: self.browser.navigate(self.universe_target()),
            "cwat · Set @ to selected directory": lambda: self.attempt(self.set_anchor, self.universe_target()),
            "Set / · Open as root": lambda: self.attempt(self.chroot_universe, True),
            "--prefix · bin lib etc": self.prefix_menu,
        })

    def places(self):
        places = [("Workspace", self.browser.root), ("Home", Path.home())]
        return [("class:heading", " Places\n\n")] + [
            ("class:active" if directory == self.browser.cwd else "", f" {name}\n",
             clickable(partial(self.browser.navigate, directory))) for name, directory in places
        ]

    def document_bar(self):
        parts = []
        for index, tab in enumerate(self.tabs):
            style = "class:active" if tab is self.tab else "class:muted"
            name = label(tab.document.name)
            parts.append((style, f" {name[:27]}{'…' if len(name) > 27 else ''}{' •' if tab.dirty else ''} ",
                          clickable(partial(self.switch_tab, index))))
        parts.append(("class:heading", " + ", clickable(self.new_tab)))
        parts.append(("class:muted", " × ", clickable(self.close_document)))
        parts.append(("class:heading", " ↙ " if self.zoom == "editor" else " ↗ ",
                      clickable(lambda: self.maximize("editor"))))
        path = self.tab.document.path
        if path:
            parent = path.parent
            if parent.is_relative_to(self.browser.root):
                parent = parent.relative_to(self.browser.root)
            if str(parent) != ".":
                parts.append(("class:muted", f"  {label(parent)}"))
        return parts

    def shell_bar(self):
        parts = [("class:heading", " Terminal / " if self.tab.guest_args else " Terminal ")]
        for index, shell in enumerate(self.shells):
            style = "class:active" if shell is self.shell else ""
            mark = " (exited)" if shell.exited else ""
            parts.append((style, f" Shell {shell.number}{mark} ", clickable(partial(self.switch_shell, index))))
        parts.extend([
            ("class:heading", " + ", clickable(self.new_shell)),
            ("class:muted", " ↗ " if self.zoom != "terminal" else " ↙ ",
             clickable(lambda: self.maximize("terminal"))),
            ("class:muted", " × ", clickable(self.toggle_terminal)),
        ])
        return parts

    def program_bar(self, pane):
        shell = self.tab.programs[pane]
        code = f" · Exit {shell.returncode}" if shell.returncode is not None else ""
        return [
            ("class:heading", " × ", clickable(partial(self.close_program, pane))),
            ("class:active" if self.pane == pane else "", f" {label(shell.program)}{code} ",
             clickable(partial(self.focus, pane))),
        ]

    @staticmethod
    def tab_position(fragments):
        offset = 0
        for style, text, *_ in fragments:
            offset += len(text)
            if style == "class:active":
                return Point(offset - 1, 0)
        return Point(0, 0)

    def status(self):
        if self.help_return is not None:
            return " Up/Down or j/k Scroll   Page Up/Down   Esc Back"
        if self.answer_action is not None:
            return " Up/Down Choose   Enter Confirm   Esc Cancel" if self.answer.buffer.completer else " Enter Confirm   Esc Cancel"
        if self.message:
            return " " + label(self.message)
        if self.quoted:
            return " Next key goes directly to the pane"
        if program := self.tab.programs.get(self.pane):
            if program.exited:
                result = f"Exit {program.returncode}   " if program.returncode is not None else ""
                details = f"{result}Enter Back   q Back"
            else:
                details = f"{self.hint('close_shell') or '×'} Close program   Alt+1/2/3 Switch pane"
        elif self.reading and self.pane == "editor":
            details = "Reading   Esc Back   Alt+G Links"
        elif self.pane == "files":
            details = "j/k Move  Enter Open  / Filter  : Command line  q Quit"
            if self.columns < 56:
                details = "j/k Move  Enter Open  / Filter  : Cmd  q Quit"
        elif self.pane == "terminal":
            details = ("Shell exited   Enter Restart" if self.shell and self.shell.exited
                       else f"{self.hint('new_shell')} New shell   │   {self.shell_paths()}")
        else:
            cursor = self.tab.editor.document
            mode = self.config.preferred_editor
            label_mode = mode.capitalize()
            if mode == "vim":
                label_mode = "Vim " + get_app().vi_state.input_mode.name.lower()
            if mode == "nano":
                label_mode = "Nano   Ctrl+O Write Out   Ctrl+W Where Is   Ctrl+X Close"
            details = f"Ln {cursor.cursor_position_row + 1}, Col {cursor.cursor_position_col + 1}   {label_mode}"
        parts = [details]
        if self.pane == "editor" and not self.reading and not program:
            mode = self.config.preferred_editor
            save = {"vim": ":w", "emacs": "Ctrl+X Ctrl+S", "nano": "Ctrl+O"}.get(mode) or self.hint("save")
            if save and mode != "nano":
                parts.append(f"{save} Save")
        direction = {"files": "right", "editor": "left", "terminal": "up"}[self.pane]
        if key := self.hint(f"focus_{direction}"):
            parts.append(f"{key} Focus {direction}")
        if key := self.hint("maximize"):
            parts.append(f"{key} Maximize")
        if self.pane == "files":
            parts.append(self.shell_paths())
        status = " " + parts[0]
        for part in parts[1:]:
            candidate = f"{status}   │   {part}"
            if get_cwidth(candidate) <= self.columns:
                status = candidate
        return status

    def focus(self, pane):
        self.close_help()
        if self.zoom and self.zoom != pane:
            self.zoom = None
        if pane == "files":
            self.tree_visible = True
        elif pane == "terminal":
            self.terminal_visible = True
        if pane != "terminal":
            self.upper_pane = pane
        self.pane = pane
        self.message = ""
        self.quoted = False
        self.layout.focus(self.control(pane))

    def toggle_files(self):
        if self.visible("files"):
            self.tree_visible = False
            if self.pane == "files":
                self.focus("editor")
            if self.zoom == "files":
                self.zoom = None
        else:
            self.focus("files")

    def toggle_terminal(self):
        shown = self.visible("terminal")
        self.zoom = None
        if shown:
            self.terminal_visible = False
            if self.pane == "terminal":
                self.focus(self.upper_pane)
        else:
            self.focus("terminal")

    def clear_terminal(self):
        if self.visible("terminal"):
            self.focus("terminal")
            if shell := self.tab.programs.get("terminal") or self.shell:
                shell.write("\x0c")
        else:
            self.browser.location()

    def maximize(self, pane=None):
        pane = pane or self.pane
        self.zoom = None if self.zoom == pane else pane
        self.focus(pane)

    def cycle_maximize(self):
        if self.zoom is None:
            self.maximize("files")
        elif self.zoom == "terminal":
            self.zoom = None
            self.focus("editor")
        else:
            self.maximize(PANES[PANES.index(self.zoom) + 1])

    def cycle_focus(self, step=1):
        panes = [pane for pane in PANES if pane == "editor"
                 or pane == "files" and self.tree_visible or pane == "terminal" and self.terminal_visible]
        index = panes.index(self.pane) if self.pane in panes else panes.index("editor")
        self.focus(panes[(index + step) % len(panes)])

    def direction(self, direction):
        match direction, self.pane:
            case "left", "editor" | "terminal":
                self.focus("files")
            case "right", "files":
                self.focus("editor")
            case "down", pane if pane != "terminal":
                self.focus("terminal")
            case "up", "terminal":
                self.focus(self.upper_pane)

    def resize(self, direction):
        values = self.config.yhwh.values
        def delta(key, fallback):
            try:
                return min(50, max(1, int(values.get(key, fallback))))
            except ValueError:
                return fallback

        if direction in ("left", "right"):
            if self.tree_visible and self.columns >= 56 and self.zoom != "files":
                width = min(self.tree_width, self.columns - 30)
                step = delta("panel_resize_columns", 3)
                self.tree_width = min(self.columns - 30, max(12, width + (step if direction == "right" else -step)))
        elif self.terminal_visible and self.zoom is None:
            limit = max(3, self.rows - 6)
            height = min(self.terminal_height, limit)
            step = delta("panel_resize_rows", 1)
            self.terminal_height = min(limit, max(3, height + (step if direction == "up" else -step)))

    def move_split(self, direction, incremental=False):
        files = direction in ("left", "right")
        pane, attribute = ("files", "tree_visible") if files else ("terminal", "terminal_visible")
        step = 1 if direction in ("up", "right") else -1
        current = 2 if self.zoom == pane else int(getattr(self, attribute))
        if incremental and current == 1 and self.visible(pane):
            self.resize(direction)
            return
        next_size = min(2, max(0, current + step))
        if current == next_size:
            return
        if next_size == 2:
            self.zoom = pane
        elif self.zoom == pane or (not files and step > 0):
            self.zoom = None
        setattr(self, attribute, next_size > 0)
        if next_size == 2 or (next_size == 1 and not self.visible(pane)):
            self.focus(pane)
        elif next_size == 0 and self.pane == pane:
            self.focus(self.upper_pane if not files else "editor")

    def load(self, path):
        return Document.load(path, self.config["editor"]["max_file_bytes"])

    def editor(self, document):
        config = self.config["editor"]
        return TextArea(text=document.text, focus_on_click=True, search_field=self.search,
                        wrap_lines=Condition(lambda: self.config["editor"]["wrap"]),
                        line_numbers=config["line_numbers"],
                        lexer=DynamicLexer(lambda: lexer(document.path.suffix.lower()) if document.path else lexer("")))

    def add_tab(self, document):
        tab = Tab(document, self.editor(document), self.browser.snapshot(clone=True),
                  self.config["ui"]["tree_visible"], self.config["ui"]["terminal_visible"],
                  autosave=self.autosave_for(document), anchor=self.browser.cwd,
                  guest_args=self.tab.guest_args if self.tabs else None,
                  native_guest=self.tab.native_guest if self.tabs else False)
        tab.editor.buffer.on_text_changed += lambda _: self.schedule_save(tab)
        self.tabs.append(tab)

    def autosave_for(self, document):
        if document.path and document.path.parent != self.config.cwd:
            return Config(document.path.parent, self.config.prefix)["editor"]["autosave"]
        return self.config["editor"]["autosave"]

    def replace_document(self, document):
        tab = self.tab
        tab.document, tab.editor = document, self.editor(document)
        tab.autosave, tab.save_paused = self.autosave_for(document), False
        tab.pending_save = None
        editor = tab.editor
        editor.buffer.on_text_changed += lambda _: self.schedule_save(tab)

    def new_document(self):
        self.reading = False
        if not self.tab.document.path and not self.tab.dirty:
            self.focus("editor")
            return
        self.new_tab()

    def new_tab(self):
        self.add_tab(Document())
        self.switch_tab(len(self.tabs) - 1)
        self.letter("covenant")

    def open(self, path, *, reuse=False):
        path = Path(os.path.abspath(path))
        physical = self.browser.physical(path)
        if physical.is_dir():
            return self.browser.navigate(path)
        if physical.is_file():
            if kind := media_kind(physical):
                return self.open_media(physical, kind)
            if physical.suffix.lower() in {".pdf", ".csv", ".tsv", ".mp3", ".wav", ".ods", ".xlsx", ".docx", ".odt"}:
                self.attempt(self.external, physical)
                return True
        for index, tab in enumerate(self.tabs):
            if tab.document.path == physical:
                self.switch_tab(index)
                return True
        try:
            document = self.load(physical)
        except (UnicodeDecodeError, BinaryFile):
            if kind := media_kind(physical, inspect_contents=True):
                return self.open_media(physical, kind)
            self.attempt(self.external, physical)
            return True
        except (OSError, ValueError) as error:
            self.message = str(error)
            return False
        self.flush_edits()
        if (reuse or not self.tab.document.path) and not self.tab.dirty:
            self.replace_document(document)
            self.tab.view = self.browser.snapshot()
            self.activate_tab(self.tab_index)
        else:
            self.add_tab(document)
            self.switch_tab(len(self.tabs) - 1)
        self.letter("house")
        return True

    def open_request(self, path, identifier):
        directory = path.is_dir()
        if not directory and not path.is_file():
            raise FileNotFoundError(path)
        if self.answer_action is not None:
            raise ValueError("Finish the open workspace prompt and retry.")
        if self.playback and not self.playback.finished:
            raise OSError("Close the media player before opening another path.")
        self.close_help()
        index = next((i for i, tab in enumerate(self.tabs) if tab.identifier == identifier), None)
        if index is None:
            self.new_tab()
        elif index != self.tab_index:
            self.switch_tab(index)
        if directory:
            if not self.browser.navigate(path):
                raise OSError(self.message)
            self.focus("files")
        elif not self.open(path, reuse=True):
            raise OSError(self.message)
        get_app().invalidate()

    def switch_tab(self, index):
        self.flush_edits()
        self.tab.view = self.browser.snapshot()
        self.tab.tree_visible, self.tab.terminal_visible = self.tree_visible, self.terminal_visible
        self.activate_tab(index % len(self.tabs))

    def activate_tab(self, index):
        self.reading = False
        self.tab_index = index
        self.browser.restore(self.tab.view)
        self.sync_anchor(self.tab)
        self.browser.refresh()
        self.attempt(self.refresh_config, self.browser.cwd)
        self.tree_visible, self.terminal_visible = self.tab.tree_visible, self.tab.terminal_visible
        if path := self.tab.document.path:
            if world := self.browser.tree.world:
                path = world.directory(path) if path.is_relative_to(world.shared) else path
            self.browser.tree.reveal(path)
        self.focus("editor")

    def close_document(self):
        tab = self.tab

        def close():
            if tab.pending_save:
                tab.pending_save.cancel()
            for shell in (*tab.shells, *tab.programs.values()):
                shell.close()
            if tab.shell_state:
                tab.shell_state.cleanup()
            if tab.document.path:
                self.closed.append((tab.document.path, self.browser.snapshot(clone=True)))
                del self.closed[:-20]
            self.tabs.remove(tab)
            if not self.tabs:
                if isinstance(self.browser.tree.world, Guest):
                    self.browser.change_world(None)
                self.add_tab(Document())
            self.activate_tab(min(self.tab_index, len(self.tabs) - 1))

        self.flush_edits()
        self.confirm_discard([tab], close)

    def reopen_tab(self):
        if not self.closed:
            self.message = "No closed document tabs"
            return
        path, view = self.closed[-1]
        document = self.load(path)
        self.add_tab(document)
        self.tabs[-1].view = view
        self.switch_tab(len(self.tabs) - 1)
        self.closed.pop()

    def has_open_file(self, path):
        physical = None if path.is_symlink() else path.resolve()
        return any(doc.path and (doc.path.is_relative_to(path)
                                 or physical is not None and doc.target and doc.target.is_relative_to(physical))
                   for doc in (tab.document for tab in self.tabs))

    def file_moved(self, source, destination, physical):
        for doc in (tab.document for tab in self.tabs):
            if doc.path and doc.path.is_relative_to(source):
                doc.path = destination / doc.path.relative_to(source)
            if physical is not None and doc.target and doc.target.is_relative_to(physical):
                doc.target = destination.resolve() / doc.target.relative_to(physical)

    def save(self, as_new=False, after=None):
        tab = self.tab

        def write(path=None):
            tab.document.text = tab.editor.text
            tab.document.save(path)
            tab.save_paused = False
            tab.autosave = self.autosave_for(tab.document)
            self.browser.refresh()
            self.browser.tree.reveal(tab.document.path)
            self.message = f"Saved {tab.document.name}"
            self.letter("bread")
            if after:
                after()

        if as_new or tab.document.path is None:
            def named(name):
                if name.strip():
                    path = Path(os.path.abspath(self.browser.cwd / Path(name).expanduser()))
                    write(self.browser.write_path(path))
            self.ask("Save as", named)
        else:
            self.attempt(write)

    def reload_document(self):
        path = self.tab.document.path
        if path:
            def reload():
                if self.tab.pending_save:
                    self.tab.pending_save.cancel()
                self.replace_document(self.load(path))
                self.reading = False
                self.focus("editor")
            self.confirm_discard([self.tab], reload)

    def schedule_save(self, tab):
        if tab.pending_save:
            tab.pending_save.cancel()
        if tab.document.path and tab.autosave and not tab.save_paused:
            tab.pending_save = asyncio.get_running_loop().call_later(0.7, self.autosave, tab)

    def autosave(self, tab):
        if tab.pending_save:
            tab.pending_save.cancel()
            tab.pending_save = None
        if tab.document.path and tab.autosave and tab.dirty and not tab.save_paused:
            try:
                tab.document.text = tab.editor.text
                tab.document.save()
                self.letter("bread")
            except (OSError, ValueError) as error:
                tab.save_paused = True
                self.message = f"{tab.document.name}: {error}"
            get_app().invalidate()

    def flush_edits(self):
        for tab in self.tabs:
            self.autosave(tab)

    def shell_settings(self):
        command = (self.config["terminal"]["shell"] or os.environ.get("YHWH_SHELL") or os.environ.get("YHWH_BASH")
                   or shutil.which("bash", path=self.config.yhwh.environment.get("PATH")) or "/bin/bash")
        library = self.config.library if self.config.library.etc else self.library
        anchor = self.anchor_file(self.tab)
        env = {**self.config.yhwh.environment,
               "YHWH_TAB": self.tab.identifier, "YHWH_INTERFACE": "tty", "YHWH_TTY_SOCKET": self.open_socket,
               "YHWH_TAB_ANCHOR": str(anchor), "YHWH_CWAT": str(self.tab.anchor), "YHWH_ROOT": "/",
               "YHWH_USER_PREFIX": str(self.config.yhwh.user)}
        if self.window_session:
            env["YHWH_WINDOW"] = self.window_session.id
        if (yhwh := library.command) and Path(yhwh).name == "yhwh" and Path(yhwh).is_absolute():
            env["PATH"] = os.pathsep.join((str(Path(yhwh).parent), env.get("PATH", os.defpath)))
        startup = library.etc / "shell" if library.etc else None
        if startup:
            prefix = library.etc.parent
            session = prefix / "lib/yhwh/session"
            shell_type = "zsh" if Path(command).name == "zsh" else "bash"
            completion = f"{shell_type}/completions/yhwh.{shell_type}"
            if session.is_file():
                env.update(YHWH_SHELL_LIB=str(session),
                           YHWH_PREFIX_SHELL=str(prefix / "src/tools/prefix-shell.cjs"),
                           YHWH_BUNDLED_COMPLETION=str(prefix / "lib" / completion))
            elif (startup / "session").is_file():
                env.update(YHWH_SHELL_LIB=str(startup / "session"),
                           YHWH_PREFIX_SHELL=str(prefix / "bin/prefix-shell.cjs"),
                           YHWH_BUNDLED_COMPLETION=str(library.etc / f"completions/yhwh.{shell_type}"))
            else:
                startup = None
        interactive = ()
        if startup is None and Path(command).name == "bash":
            startup = DEFAULTS
            env["YHWH_SHELL_LIB"] = str(DEFAULTS / "session")
            interactive = self.config.yhwh.interactive()
        return command, env, startup, interactive

    def add_shell(self, directory):
        command, env, startup, interactive = self.shell_settings()
        tab = self.tab
        argv = tab.guest_args
        if argv:
            command, startup = argv[0], None
        self.shell_number += 1
        self.shells.append(Shell(self.shell_number, command, self.browser.physical(directory),
                                 self.config["terminal"]["scrollback"], environment=env, interactive=interactive,
                                 startup=startup, argv=argv, native=tab.native_guest,
                                 on_directory=lambda shell, cwd: self.shell_directory(tab, shell, cwd),
                                 on_anchor=lambda value: self.shell_anchor(tab, value)))
        self.shell_index = len(self.shells) - 1
        if argv and not tab.native_guest:
            self.shell.refresh_anchor(str(Path("/") / tab.anchor.relative_to(self.shell_root)))
            self.sync_shell_directory()
        self.letter("inspect")

    def anchor_file(self, tab):
        if tab.shell_state is None:
            tab.shell_state = TemporaryDirectory(prefix="shaddai-tab-")
            (Path(tab.shell_state.name) / "@").write_bytes(os.fsencode(tab.anchor))
        return Path(tab.shell_state.name) / "@"

    def shell_directory(self, tab, shell, cwd):
        self.sync_anchor(tab)
        if self.tab is tab and self.shell is shell:
            directory = self.shell_root / cwd.lstrip("/") if shell.guest else Path(cwd)
            if isinstance(self.browser.tree.world, FolderRoot) and not directory.is_relative_to(self.shell_root):
                return
            if directory != self.browser.cwd and self.browser.physical(directory).is_dir():
                self.browser.navigate(directory, from_shell=True)

    def shell_anchor(self, tab, value):
        if self.tab is tab and isinstance(self.browser.tree.world, Guest):
            directory = Path(os.path.abspath(self.shell_root / value.lstrip("/")))
            if directory.is_relative_to(self.shell_root) and self.browser.physical(directory).is_dir():
                self.write_anchor(tab, directory)

    def write_anchor(self, tab, path):
        if tab.anchor == path:
            return
        state = self.anchor_file(tab)
        tmp = state.with_name(uuid4().hex)
        try:
            tmp.write_bytes(os.fsencode(path))
            tmp.replace(state)
        finally:
            tmp.unlink(missing_ok=True)
        self.sync_anchor(tab)

    def sync_anchor(self, tab):
        if tab.shell_state:
            try:
                anchor = Path(os.fsdecode(self.anchor_file(tab).read_bytes()))
                world = self.browser.tree.world if self.tab is tab else tab.view[0].world
                guest = isinstance(world, Guest)
                if guest and not anchor.is_relative_to(world.root):
                    return False
                if anchor.is_absolute() and anchor != tab.anchor and (world.physical(anchor) if guest else anchor).is_dir():
                    tab.anchor = anchor
                    for shell in tab.shells:
                        shell.refresh_anchor(str(Path("/") / anchor.relative_to(world.root)) if guest else None)
                    return True
            except (OSError, ValueError):
                pass
        return False

    def sync_shell_directory(self):
        if self.tabs and self.shell and not self.shell.exited:
            directory = self.browser.cwd
            if self.shell.guest:
                directory = Path("/") / directory.relative_to(self.shell_root)
            else:
                directory = self.browser.physical(directory)
            self.shell.navigate(directory)

    def new_shell(self):
        self.add_shell(self.browser.cwd)
        self.focus("terminal")

    def switch_shell(self, index):
        self.shell_index = index % len(self.shells)
        shell = self.shell
        if shell.hooked:
            self.shell_directory(self.tab, shell, shell.cwd)
        self.focus("terminal")

    def close_shell(self):
        if self.shell:
            self.shells.pop(self.shell_index).close()
            self.shell_index = max(0, self.shell_index - 1)
        if not self.shells and self.terminal_visible:
            self.toggle_terminal()

    def close_pane_session(self):
        if self.pane in self.tab.programs:
            self.close_program()
        else:
            self.close_shell()

    def program_prompt(self):
        pane = self.pane
        self.ask(f"Run in {pane.capitalize()}", partial(self.start_program, pane=pane))

    def start_program(self, source, *, pane=None, title=None):
        if not source.strip():
            return
        pane, tab = pane or self.pane, self.tab
        if previous := tab.programs.get(pane):
            if not previous.exited:
                raise ValueError(f"Close the running program with {self.hint('close_shell') or '×'} first.")
            previous.close()

        command, env, startup, interactive = self.shell_settings()
        argv = [command, "-ic", source]
        if tab.guest_args:
            directory = Path("/") / self.browser.cwd.relative_to(self.shell_root)
            argv = [*tab.guest_args, "--", "/bin/sh", "-c", 'cd -- "$1" && eval "$2"',
                    "shaddai", str(directory), source]
            command, startup = argv[0], None

        def finished(shell):
            if shell.returncode == 0 and shell.terminal.used_alternate and tab.programs.get(pane) is shell:
                self.close_program(pane, tab)

        tab.programs[pane] = Shell(0, command, self.browser.physical(self.browser.cwd),
                                   self.config["terminal"]["scrollback"], environment=env, startup=startup,
                                   interactive=interactive, argv=argv, program=title or source, on_exit=finished)
        self.focus(pane)

    def close_program(self, pane=None, tab=None):
        pane, tab = pane or self.pane, tab or self.tab
        if shell := tab.programs.pop(pane, None):
            shell.close()
        if tab is self.tab:
            self.browser.refresh()
            control = self.program_controls[pane]
            if self.return_focus is control:
                self.return_focus = self.control(pane)
            if self.help_return is control:
                self.help_return = self.control(pane)
            if self.layout.current_control is control:
                self.focus(pane)

    def edit_in_vim(self):
        if self.pane == "editor" and self.tab.document.path:
            path = self.tab.document.path
        else:
            selected = self.browser.selected
            if not selected or not self.browser.physical(selected).is_file():
                raise ValueError("Select a file to edit in Vim.")
            path = selected if self.tab.guest_args else self.browser.physical(selected)
        if self.tab.guest_args:
            path = Path("/") / path.relative_to(self.shell_root)
        self.start_program(shlex.join(["vim", "--", str(path)]), title=f"Vim · {path.name}")

    def step_tab(self, step):
        if self.pane == "terminal" and self.shells:
            self.switch_shell(self.shell_index + step)
        else:
            self.switch_tab(self.tab_index + step)

    def confirm_discard(self, tabs, action):
        count = sum(tab.dirty for tab in tabs)
        if count:
            prompt = "Discard unsaved edits" + (f" in {count} documents" if count > 1 else "") + "? [y/N]"
            self.ask(prompt, lambda answer: action() if answer.strip().lower() in ("y", "yes") else None)
        else:
            action()

    def quit(self):
        if self.answer_action is not None:
            self.finish_answer()
        self.flush_edits()
        self.confirm_discard(self.tabs, get_app().exit)

    def ask(self, question, action, initial="", *, choices=None, hints=None, on_change=None, back=None):
        self.question = question
        self.answer_back = back
        self.return_focus = self.layout.current_control
        self.answer_change = None
        completer = WordCompleter(choices, ignore_case=True, sentence=True, meta_dict=hints) if choices else None
        self.answer.buffer.completer = FuzzyCompleter(completer, pattern=r"^.*") if completer else None
        self.answer.buffer.reset()
        self.answer.text = initial
        self.answer.buffer.cursor_position = len(initial)
        self.answer_action, self.answer_change = action, on_change
        self.layout.focus(self.answer)
        self.sync_editor_keys(get_app())
        if choices:
            self.answer.buffer.start_completion(select_first=False)

    def answer_changed(self, buffer):
        if self.answer_change:
            self.answer_change(buffer.text)

    def finish_answer(self):
        self.answer_action = self.answer_change = self.answer_back = None
        self.capturing_key = False
        self.layout.focus(self.return_focus)
        self.sync_editor_keys(get_app())

    def accept_answer(self, buffer):
        action = self.answer_action
        self.finish_answer()
        self.attempt(action, buffer.text)
        return False

    def attempt(self, action, *args):
        try:
            return action(*args)
        except (OSError, ValueError, subprocess.SubprocessError, RuntimeError) as error:
            self.message = str(error)

    def quick_open(self):
        config = self.config["files"]
        paths = self.browser.tree.paths("", config["search_limit"])
        relative = [str(path.relative_to(self.browser.cwd)) for path in paths]
        # Completions may be displayed by a terminal, so escape control characters in filenames.
        names = {label(path): path for path in relative}

        def choose(name):
            if name.strip():
                path = self.browser.cwd / Path(names.get(name, name)).expanduser()
                if not self.browser.physical(path).exists():
                    matches = [real for display, real in names.items() if fuzzy(name, display)]
                    if len(matches) == 1:
                        path = self.browser.cwd / matches[0]
                self.open(path)

        self.ask("Quick open", choose, choices=list(names))

    def palette(self, title="Commands", commands=None, *, back=None):
        self.close_help()
        commands = self.commands if commands is None else commands
        names = {name.casefold(): action for _, name, action, _ in commands}
        hints = {name: self.hint(key) for key, name, _, _ in commands}

        def execute(name):
            query = name.strip().casefold()
            action = names.get(query)
            if not action and query:
                matches = [run for option, run in names.items() if fuzzy(query, option)]
                if len(matches) == 1:
                    action = matches[0]
            if action:
                action()
            elif name.strip():
                self.message = f"Unknown command: {name}"

        self.ask(title, execute, choices=[name for _, name, _, _ in commands], hints=hints, back=back)

    def pick(self, title, choices, *, back=None):
        self.palette(title, [(None, name, action, False) for name, action in choices.items()], back=back)

    def show_help(self):
        if self.help_return is not None and self.help_title == "Help & keys":
            self.close_help()
            return

        lines = []

        def shortcut(action, description):
            strokes = self.config["keys"][action]
            if strokes:
                lines.append(f"{', '.join(map(key_label, strokes))}  {description}")

        lines.append("Get around")
        for pane in PANES:
            shortcut(f"focus_{pane}", f"Focus {pane.capitalize()}")
        for direction in ("left", "down", "up", "right"):
            shortcut(f"focus_{direction}", f"Focus {direction}")
        shortcut("focus_next", "Next pane (Tab from Files)")
        shortcut("focus_previous", "Previous pane")
        shortcut("shell_palette", "Search workspace commands from any pane")
        shortcut("hotkeys", "Listen for a key combination")
        shortcut("run_program", "Run a program in the focused pane")
        shortcut("close_shell", "Close the program or shell tab")
        shortcut("settings", "Open Settings")
        shortcut("quit", "Quit Shaddai")
        lines += ["", "Files · arrows or h/j/k/l", ""]
        for strokes, description, _ in self.browser.shortcuts():
            lines.append(f"{', '.join(map(key_label, strokes.split()))}  {description}")
        lines += ["", "Command line from Files",
                  ":help or :keys   Open this guide", ":commands   Search workspace commands",
                  ":settings   Open Settings", ":quit or :q   Quit Shaddai",
                  ":cd PATH   Change folder", ":open PATH   Open a file", ":un   Browse universes",
                  ":run COMMAND   Run a program in Files", ":!COMMAND   Run in the live shell",
                  ":play FILE [FILE ...]   Play a list of videos", ":demo   Open the pixel demos",
                  "", "Panes and tabs"]
        for action, description, _, _ in self.commands:
            if action in {"toggle_tree", "toggle_terminal", "maximize", "maximize_files", "cycle_maximize",
                          "previous_tab", "next_tab", "app_next", "app_previous", "new_shell"}:
                shortcut(action, description)
        for name, (title, default, _, _) in PANEL_KEYS.items():
            combo = self.config.yhwh.values.get("key_" + name) or default
            if combo != "off":
                lines.append(f"{'+'.join(part.capitalize() for part in combo.split('/'))}  {title}")
        for direction in ("left", "down", "up", "right"):
            shortcut(f"resize_{direction}", f"Resize pane {direction}")
        lines += ["", "Editor and shell"]
        for action, description, _, _ in self.commands:
            if action in {"quick_open", "new", "save", "save_as", "close", "find", "undo", "redo", "preview",
                          "follow_link", "clear_terminal", "location", "reload"}:
                shortcut(action, description)
        lines.append("Tab completes in the shell and indents while editing text.")
        lines.append("Shift+Page Up / Down   Scroll shell history")
        shortcut("terminal_quote", "Send the next key directly to the pane program or shell")
        shortcut("font_smaller", "Smaller Linux console font")
        shortcut("font_larger", "Larger Linux console font")
        lines.append("On a Linux console with FbTerm, shaddai --smooth --font-size 18 uses antialiased fonts.")
        lines += ["", "Video (open the Video button for examples)", *VIDEO_KEYS]
        lines += ["", "Settings → Keys adjusts panel keys and resize steps.",
                  "Settings → Configuration paths shows where to edit other bindings.",
                  "Commands → YHWH keyboard files lists prefix overrides."]

        self.show_guide("Help & keys", lines)

    def video_help(self):
        self.show_guide("Video", [
            "In Files, select a video and press Enter, or type :play followed by its paths.",
            '    :play "first clip.mp4" second.mkv',
            "",
            "From any shell with shaddai on PATH", "    shaddai play -- first.mp4 second.mp4",
            "    find . -name '*.mp4' -print0 | xargs -0 -r shaddai play --",
            "Inside Shaddai, another play command adds files to the current playlist.",
            "",
            *VIDEO_KEYS,
            "",
            "The Linux console uses DRM pixels when available and terminal colors otherwise.",
            "Try the Pixel demos in Commands or type :demo in Files.",
        ])

    def show_guide(self, title, lines):
        self.help_title = title
        self.help_page.text = "\n".join(lines)
        self.help_page.buffer.cursor_position = 0
        self.help_page.window.vertical_scroll = 0
        if self.help_return is None:
            self.help_return = self.layout.current_control
        self.layout.focus(self.help_page)

    def close_help(self):
        if self.help_return is not None:
            previous = self.help_return
            self.help_return = None
            self.layout.focus(previous)

    def show(self, title, text, links=None, *, back=None, wrap=True):
        self.reader_title = title
        self.reader_links = links if links is not None else web_links(text)
        self.reader_return = back
        self.reader_wrap = wrap
        self.reader.text = "\n".join(label(line.expandtabs(4)) for line in text.split("\n"))
        self.reader.buffer.cursor_position = 0
        self.reading = True
        self.focus("editor")

    def close_reader(self):
        back = self.reader_return
        self.reader_return = None
        self.reading = False
        self.focus("editor")
        if back:
            back()

    def preview(self):
        if self.reading:
            self.close_reader()
        else:
            text = self.tab.editor.text
            links = self.document_links()
            if self.tab.document.path and self.tab.document.path.suffix.lower() in (".md", ".markdown"):
                text = re.sub(r"\[([^\]\n]+)\]\([^\n)]+\)", r"\1", text)
                text = re.sub(r"\[\[([^|\]\n]+)(?:\|([^\]\n]+))?\]\]", lambda item: item[2] or item[1], text)
            self.show(self.tab.document.name, text, links)

    def document_links(self):
        text = self.tab.editor.text
        path = self.tab.document.path
        links = web_links(text)
        if path:
            for match in re.finditer(r"\[([^\]\n]+)\]\(([^\n)]+)\)|\[\[([^|\]\n]+)(?:\|([^\]\n]+))?\]\]", text):
                name, target = (match[4] or match[3], match[3]) if match[3] else (match[1], match[2])
                uri = urlsplit(target.strip("<>"))
                if uri.scheme == "mailto":
                    links[name] = target
                elif not uri.scheme and not uri.netloc:
                    location = path.parent / unquote(uri.path) if uri.path else path
                    if match[3] and not location.exists() and not location.suffix:
                        location = location.with_suffix(".md")
                    links[name] = location
        return links

    def follow_link(self):
        links = self.reader_links if self.reading else self.document_links()
        if not links:
            self.message = "No web links on this page"
            return
        self.pick("Open link", {label(name): partial(self.open if isinstance(url, Path) else self.external, url)
                                for name, url in links.items()})

    def tty_command(self, argv, *, pause=False, directory=None, finished=None):
        def run():
            if self.console_mouse:
                self.console_mouse.sync(False)
            try:
                result = subprocess.run(argv, cwd=directory or self.browser.physical(self.browser.cwd),
                                        env=self.config.yhwh.environment)
                if not result.returncode and finished:
                    finished()
                if result.returncode or pause:
                    print(f"\n{Path(argv[0]).name} exited with status {result.returncode}. Press Enter to return.",
                          file=sys.stderr)
                    sys.stdin.readline()
            except (OSError, KeyboardInterrupt) as error:
                self.message = str(error) or "Cancelled"

        run_in_terminal(run)

    def open_media(self, path, kind):
        return self.open_playlist([path], video=kind == "video")

    def open_playlist(self, paths, *, video, cleanup=None):
        if self.playback and not self.playback.finished:
            self.message = "Close the media player before opening another file."
            return False
        app = get_app()
        self.playback = playback = Playback(paths, video=video)
        environment, prefix = self.config.yhwh.environment, self.config.prefix

        async def play():
            try:
                async with in_terminal():
                    if self.console_mouse:
                        self.console_mouse.sync(False)
                    await playback.run(environment, prefix, console=self.fonts.console, remote=bool(self.open_socket))
            except OSError as error:
                self.message = str(error)
            finally:
                if self.playback is playback:
                    self.playback = None
                if cleanup:
                    cleanup()
                app.invalidate()

        app.create_background_task(play())
        return True

    async def play_request(self, paths, _identifier):
        video = media_list(paths)
        if self.playback and not self.playback.finished:
            await self.playback.append(paths, video=video)
        elif self.answer_action is not None:
            raise ValueError("Finish the open workspace prompt and retry.")
        else:
            self.open_playlist(paths, video=video)

    def play_command(self, source):
        paths = [self.browser.physical(self.shell_path(value)) for value in shlex.split(source)]
        if paths:
            self.open_playlist(paths, video=media_list(paths))
        else:
            self.video_help()

    def media_prompt(self):
        self.close_help()
        self.ask("Media files (shell quoting)", self.play_command)

    def pixel_demos(self):
        directory = TemporaryDirectory(prefix="shaddai-demos-")
        paths = write_demos(Path(directory.name))
        if not self.open_playlist(paths, video=False, cleanup=directory.cleanup):
            directory.cleanup()

    def universe_command(self, *args):
        executable = self.config.library.command or self.library.command
        if not executable:
            raise ValueError(f"Install yhwh on PATH to run yhwh {args[0]}.")
        return [executable, *args]

    def new_universe(self):
        output = subprocess.check_output(self.universe_command("un", "ls"), text=True)
        choices = {}
        for line in output.splitlines():
            name, title, description = line.split("\t", 2)
            choices[name] = f"{title} · {description}"

        def configure(name):
            if not name or name in (".", "..") or "/" in name or "\\" in name:
                raise ValueError("Enter one new directory name.")
            destination = str(self.browser.write_path(self.browser.cwd / name))

            def create(template):
                if template == "oci":
                    self.ask("OCI image", lambda image: self.tty_command(
                        self.universe_command("un", "new", destination, "--from", image), finished=self.browser.refresh))
                elif template in choices:
                    self.tty_command(self.universe_command("un", "new", destination, "--template", template),
                                     finished=self.browser.refresh)
                else:
                    raise ValueError("Choose a listed template.")

            self.ask("Universe template", create, "plain", choices=list(choices), hints=choices)

        self.ask("un new · Directory name", configure)

    def universe_target(self):
        selected = self.browser.selected
        if selected and selected != self.browser.cwd.parent and self.browser.physical(selected).is_dir():
            return selected
        return self.browser.cwd

    def enter_universe(self, target=None):
        target = target or self.universe_target()
        result = subprocess.run(self.universe_command("un", "cd", str(self.browser.physical(target))),
                                text=True, capture_output=True)
        if result.returncode:
            raise ValueError(result.stderr.strip() or "Choose a universe directory.")
        self.browser.navigate(target)

    def chroot_universe(self, raw=False, target=None):
        directory = self.browser.physical(target or self.universe_target()).resolve()
        if not directory.is_dir():
            raise ValueError("Choose an existing directory for /.")
        if not raw:
            result = subprocess.run(self.universe_command("un", "cd", str(directory)), text=True, capture_output=True)
            if result.returncode:
                raise ValueError(result.stderr.strip() or "Choose a universe directory.")

        def open_root(mode, mounts=()):
            argv = None
            if mode != "folder":
                argv = self.universe_command("un", "go", str(directory),
                                             "--native" if mode == "native" else "--sudo",
                                             *(("--root",) if raw else ()),
                                             *(arg for path in mounts for arg in ("--mount", path)))
            self.add_tab(Document())
            self.switch_tab(len(self.tabs) - 1)
            self.tab.guest_args = argv
            self.tab.native_guest = mode == "native"
            self.tab.anchor = directory
            self.browser.change_world(Guest(directory) if argv else FolderRoot(directory))
            self.focus("terminal" if argv else "files")

        modes = {"Folder view": partial(open_root, "folder")}
        if sys.platform == "linux":
            modes["Linux guest (Bubblewrap)"] = lambda: self.ask(
                "Outer read-only paths (optional, shell quoting)", lambda answer: open_root("bubblewrap", shlex.split(answer)))
            modes["System chroot (sudo, runs guest code as root)"] = partial(open_root, "native")
        self.pick(f"Set / to {label(directory)}", modes)

    def universe_menu(self):
        self.pick("un", {
            "new · Create a universe": self.new_universe,
            "cd · Enter a universe": self.enter_universe,
            "go · Chroot": self.chroot_universe,
            "providers · List provider trees": lambda: self.run_shell("un providers"),
            "open · Open the first provider": lambda: self.run_shell("un open"),
            "dn · List available files": lambda: self.run_shell("dn --cached"),
            "ls · List seed templates": lambda: self.tty_command(self.universe_command("un", "ls"), pause=True),
        })

    def shell_path(self, value):
        if value == "@" or value.startswith("@/"):
            path = self.tab.anchor / value[2:]
        elif value == "~" or value.startswith("~/"):
            path = self.shell_home / value[2:]
        elif value.startswith("/") and self.shell_root != Path("/") and not Path(value).is_relative_to(self.shell_root):
            path = self.shell_root / value.lstrip("/")
        else:
            path = self.browser.cwd / Path(value).expanduser()
        return Path(os.path.abspath(path))

    def set_anchor(self, path, *, after=None):
        if not self.browser.physical(path).is_dir() or not path.is_relative_to(self.shell_root):
            raise ValueError("Choose an existing directory for @.")

        def set_current():
            self.write_anchor(self.tab, path)
            if after:
                after()

        if self.config.yhwh.values.get("ask_at") == "true" and path != self.tab.anchor:
            self.ask(f"Set @ to {self.path_label(path)}? [y/N]",
                     lambda answer: set_current() if answer.strip().lower() in ("y", "yes") else None)
        else:
            set_current()

    def installation_prefix(self):
        command = self.config.library.command or self.library.command
        if command:
            result = subprocess.run([command, "prefix", "--json"], capture_output=True, text=True, check=False)
            if result.returncode == 0:
                return Path(json.loads(result.stdout)["prefix"])
        return Path(os.environ.get("PREFIX") or "~/.global").expanduser().resolve()

    def prefix_menu(self):
        prefix = self.shell_root / "usr/local" if self.tab.guest_args else self.installation_prefix()

        def folder(name):
            path = prefix / name
            self.browser.physical(path).mkdir(parents=True, exist_ok=True)
            self.browser.navigate(path)

        def profile():
            path = self.shell_root / "etc/yhwh/profile" if self.tab.guest_args else self.config.yhwh.user / "etc/profile"
            path = self.browser.physical(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                source = (self.config.library if self.config.library.etc else self.library).data("profile").read_text()
                with path.open("x") as file:
                    file.write(source)
            except FileExistsError:
                pass
            self.open(path)

        self.pick(f"--prefix {label(prefix)}", {
            **{name: partial(folder, name) for name in ("bin", "lib", "etc")},
            "etc/profile": profile,
            "Manage ~/.bshrc": self.manage_bshrc,
            "PATH": lambda: self.run_shell('printf "%s\\n" "$PATH"'),
        })

    def manage_bshrc(self):
        if self.tab.guest_args:
            raise ValueError("Manage ~/.bshrc from a host tab.")
        path = Path.home() / ".bshrc"
        command = self.config.library.command or self.library.command

        def edit():
            try:
                atomic_write(path, (DEFAULTS / "bshrc").read_bytes(), replace=False)
            except FileExistsError:
                pass
            self.open(path)

        def setup(*options):
            result = subprocess.run([command, "rc", *options], capture_output=True, text=True, check=False)
            if result.returncode:
                raise ValueError(result.stderr.strip() or "YHWH shell setup failed.")
            self.show("YHWH shell setup", result.stdout + '\nSource . "$HOME/.bshrc" in Bash or Zsh.')

        def installation_paths():
            result = subprocess.run([command, "prefix", "--json"], capture_output=True, text=True, check=False)
            if result.returncode:
                raise ValueError(result.stderr.strip() or "Could not resolve PREFIX.")
            return json.loads(result.stdout)

        def installation():
            if not command:
                self.run_shell('printf "PREFIX  %s\nbin  %s/bin\nlib  %s/lib\netc  %s/etc\nman  %s/usr/share/man\nApp log  %s/var/log/yhwh\n" '
                               '"$PREFIX" "$PREFIX" "$PREFIX" "$PREFIX" "$PREFIX" "$PREFIX"')
                return
            layout = installation_paths()
            directories = "\n".join(f"{name}  {directory}" for name, directory in layout["dirs"].items())
            self.show("Installation paths", f'PREFIX  {layout["prefix"]} ({layout["source"]})\n{directories}\n'
                      f'App log  {layout["log"]}\n\nSet and export PREFIX in ~/.bshrc for new launches.\n'
                      'make install copies files. make develop links to the checkout.')

        def open_log():
            layout = installation_paths()
            if not layout["logExists"]:
                raise ValueError("The app log has not been created yet.")
            self.open(Path(layout["log"]))

        choices = {"Edit ~/.bshrc": edit, "Installation paths": installation, "Keyboard bindings": self.capture_binding}
        if command:
            choices.update({"Open app log": open_log, "Install or refresh shell setup": partial(setup, "--bshrc-only"),
                            "Connect shell startup": setup})
        if path.is_file():
            choices["Load in this shell"] = lambda: self.run_shell('. "$HOME/.bshrc"')
        self.pick("Manage ~/.bshrc", choices)

    def external(self, target, *, graphical=False):
        if isinstance(target, Path):
            uri = target.as_uri()
        else:
            uri = target
            if urlsplit(uri).scheme not in ("https", "http", "mailto"):
                raise ValueError("Open an HTTP, HTTPS, or mailto link.")
        scheme = urlsplit(uri).scheme
        variable = {"http": "YHWH_BROWSER", "https": "YHWH_BROWSER", "mailto": "YHWH_MAILER",
                    "file": "YHWH_OPENER"}[scheme]
        if configured := self.config.yhwh.environment.get(variable):
            self.tty_command([*shlex.split(configured), uri])
            return
        if scheme in ("https", "http") and not graphical:
            for name in ("lynx", "links", "elinks", "w3m"):
                if program := shutil.which(name, path=self.config.yhwh.environment.get("PATH")):
                    self.tty_command([program, uri])
                    return
        if (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) and (program := shutil.which("xdg-open")):
            async def launch():
                try:
                    process = await asyncio.create_subprocess_exec(
                        program, uri, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                    _, errors = await process.communicate()
                    if process.returncode:
                        raise OSError(errors.decode(errors="replace").strip() or f"xdg-open exited {process.returncode}")
                except OSError as error:
                    self.message = str(error)
                get_app().invalidate()
            get_app().create_background_task(launch())
        else:
            self.show("Open externally", uri + f"\n\nSet {variable} to a command that accepts this URI.",
                      links={})

    def refresh_config(self, directory=None):
        previous = self.config.library
        self.config.reload(Path.home() if isinstance(self.browser.tree.world, Guest) else directory)
        if previous != self.config.library:
            self.services.__dict__.pop("verses", None)
        self.keys = self.workspace_keys()
        self.browser.tree.hidden = self.config["files"]["hidden"]
        self.browser.tree.ignore = self.config["files"]["ignore"]

    def refresh(self):
        self.refresh_config()
        self.browser.refresh()
        if self.config.yhwh.warnings:
            self.message = self.config.yhwh.warnings[0]

    def edit_rc(self):
        path = self.config.yhwh.user / "rc"
        self.show("YHWH configuration",
                  f"{path}\n\nUse an unindented path for each scope. Indent Bash assignments beneath it.\n"
                  "F5 reloads the configuration after editing.")
        if path.is_file():
            self.open(path)

    def shared_setting(self, key, title, default, choices=None, *, validate=None):
        def select(value):
            value = value.strip()
            if not value:
                return
            if choices and value not in choices:
                raise ValueError(f"Choose {' or '.join(choices)}.")
            if key == "energy" and (not value.isdecimal() or not 0 <= int(value) <= 100):
                raise ValueError("Enter a number from 0 to 100.")
            if validate:
                value = validate(value)

            def apply(scope):
                save_setting(scope, key, value)
                self.refresh()
                config = self.config
                if key == "file_manager" and config["ui"]["tree_visible"] != self.tree_visible:
                    self.toggle_files()
                elif key == "terminal" and config["ui"]["terminal_visible"] != self.terminal_visible:
                    self.toggle_terminal()
                elif key == "autosave":
                    for tab in self.tabs:
                        tab.autosave = self.autosave_for(tab.document)
                        self.autosave(tab)
                if not self.message:
                    self.message = f"Saved {key} in {config.yhwh.user / 'rc'}"

            self.pick("Apply settings to", {
                label(self.browser.cwd): partial(apply, self.browser.cwd),
                "Everywhere (/)": partial(apply, Path("/")),
            })

        current = self.config.yhwh.values.get(key, default)
        self.ask(title, select, current, choices=choices)

    def configuration_paths(self):
        shared = "\n".join(f"{prefix}  (etc/profile, rc)" for prefix, _ in self.config.yhwh.locations)
        local = "\n".join(str(path) for path in self.config.paths)
        warnings = "\n".join(self.config.yhwh.warnings)
        self.show("Configuration paths", f"YHWH prefixes\n{shared}\n\nShaddai overlays\n{local}\n\n{warnings}")

    def console_fonts(self):
        if not self.fonts.console:
            self.show("Console fonts", f"Terminal device: {self.fonts.device or 'unavailable'}\n\n"
                      "Set the font in your terminal emulator for /dev/pts devices. "
                      "Run Shaddai from a Linux virtual console such as /dev/tty2 to preview bitmap fonts. "
                      "With FbTerm installed, shaddai --smooth --font-size 18 uses antialiased fonts.")
            return
        candidates = (Path(__file__).resolve().parents[2] / "bin/shaddai-fonts",
                      Path(sys.executable).with_name("shaddai-fonts"))
        helper = next((path for path in candidates if path.is_file()), shutil.which("shaddai-fonts"))
        if not helper:
            raise FileNotFoundError("Install the shaddai-fonts helper with make install.")
        self.fonts.snapshot(self.config["fonts"])
        argv = [str(helper), "--initial", self.config["fonts"]["default"]]
        argv.extend(str(Path(directory).expanduser().absolute()) for directory in self.config["fonts"]["directories"])
        self.tty_command(argv)

    def font_settings(self):
        def choose(name):
            if name:
                self.config.save("fonts", "default", name)
                self.message = f"Preferred console font set to {name}"

        def toggle(setting):
            self.config.save("fonts", setting, not self.config["fonts"][setting])
            self.message = f"{setting} is {'on' if self.config['fonts'][setting] else 'off'}"

        def choose_default():
            fonts = self.fonts.available(self.config["fonts"])
            self.ask("Preferred console font", choose, self.config["fonts"]["default"],
                     choices=sorted({path.name for path in fonts}))

        self.pick("Console fonts", {
            "Browse and preview": self.console_fonts,
            "Preferred console font": choose_default,
            "Toggle applying preferred font on start": partial(toggle, "apply_on_start"),
            "Toggle restoring original font on exit": partial(toggle, "restore_on_exit"),
        })

    def default_directory(self):
        def save(value):
            if value and not (Path.home() / Path(value).expanduser()).is_dir():
                raise ValueError("Choose an existing default directory.")
            save_setting(Path("/"), "default_directory", value)
            self.refresh()
            self.message = "Saved default directory for launcher starts."

        current = Prefixes(Path("/"), global_only=True).values.get("default_directory", "")
        self.ask("Default directory for launcher starts (blank for home)", save, current)

    def panel_key_settings(self):
        def size(value):
            if not value.isdecimal() or not 1 <= int(value) <= 50:
                raise ValueError("Enter a whole number from 1 to 50.")
            return value

        options = {
            "Help & keys": self.show_help,
            "File manager resize step (columns)": partial(self.shared_setting, "panel_resize_columns", "Columns per keypress", "3", validate=size),
            "Terminal resize step (rows)": partial(self.shared_setting, "panel_resize_rows", "Rows per keypress", "1", validate=size),
        }
        for name, (title, default, _, _) in PANEL_KEYS.items():
            options[title] = partial(self.shared_setting, "key_" + name, f"{title} (e.g. Ctrl+Up or off)", default,
                                     validate=partial(self.validate_panel_key, name))
        self.pick("Keys", options)

    def validate_panel_key(self, name, value):
        value = value.lower().replace(" ", "").replace("+", "/") or PANEL_KEYS[name][1]
        if value == "off":
            return value
        *mods, key = value.split("/")
        key = key.removeprefix("arrow") if key in ("arrowup", "arrowdown", "arrowleft", "arrowright") else key
        modifiers = ("ctrl", "alt", "shift")
        if len(set(mods)) != len(mods) or any(mod not in modifiers for mod in mods):
            raise ValueError("Use a terminal key combination such as Ctrl+Up.")
        combo = "/".join([*(mod for mod in modifiers if mod in mods), key])
        stroke = self.prefix_key(combo)
        KeyBindings().add(*stroke)(lambda event: None)  # Validate against supported terminal keys.
        values = self.config.yhwh.values
        if any(other != name and stroke == self.prefix_key(values.get("key_" + other) or default)
               for other, (_, default, _, _) in PANEL_KEYS.items()):
            raise ValueError("That combination is already assigned to a panel shortcut.")
        return combo

    def settings(self):
        def set_theme(theme):
            self.config.save("ui", "theme", theme)
            self.message = f"Theme set to {theme}"

        def toggle_mouse():
            enabled = not self.config["ui"]["mouse"]
            self.config.save("ui", "mouse", enabled)
            self.message = "Mouse on" if enabled else "Mouse off"

        booleans = ("true", "false")
        self.pick("Settings", {
            "Appearance": lambda: self.pick("Appearance", {
                "Console fonts": self.font_settings,
                "TTY colors": lambda: self.pick("TTY colors", {theme: partial(set_theme, theme) for theme in ("auto", *THEMES)}),
                "Toggle mouse": toggle_mouse,
            }),
            "YHWH-ness": self.levels,
            "Files and editor": lambda: self.pick("Files and editor", {
                "Default directory": self.default_directory,
                "Confirm cwat": partial(self.shared_setting, "ask_at", "Confirm cwat", "false", booleans),
                "Show hidden files": partial(self.shared_setting, "show_hidden", "Show hidden files", "false", booleans),
                "Show file manager": partial(self.shared_setting, "file_manager", "Show file manager", "true", booleans),
                "Autosave": partial(self.shared_setting, "autosave", "Autosave", "true", booleans),
                "Editor keys": self.editor_modes,
            }),
            "Keys": self.panel_key_settings,
            "Terminal": lambda: self.pick("Shell", {
                "Shell & installation": self.manage_bshrc,
                "Show terminal at startup": partial(self.shared_setting, "terminal", "Show terminal at startup", "false", booleans),
                "Focus shell at startup": partial(self.shared_setting, "shell_first", "Focus shell at startup", "false", booleans),
                "--prefix": self.prefix_menu,
            }),
            "Presence": lambda: self.pick("Presence", {
                "Amount of YHWH (0–100)": partial(self.shared_setting, "energy", "Amount of YHWH", "100"),
                "Inbox letters": partial(self.shared_setting, "inbox", "Inbox letters", "true", booleans),
                "Take a walk": self.walk,
                "Enable the walk": partial(self.shared_setting, "narrative", "Take a walk", "false", booleans),
            }),
            "Browse console fonts": self.console_fonts,
            "Configuration paths": self.configuration_paths,
            "Edit YHWH rc": self.edit_rc,
        })

    def editor_modes(self):
        def set_mode(mode):
            self.config.save("editor", "mode", mode)
            get_app().vi_state.reset()
            self.message = f"Editor keys: {mode}"

        self.pick("Editor keys", {mode: partial(set_mode, mode) for mode in EDITOR_MODES})

    def help_worlds(self):
        self.pick("Need Some Help?", {name: partial(self.enter_world, name) for name in ("God", "Man")})

    def enter_world(self, name):
        mount = self.config.library.mount
        if not mount:
            raise FileNotFoundError("YHWH mnt/ is unavailable. Set YHWH_HOME to the directory containing it.")
        if self.browser.change_world(World(name, mount / {"God": "sinai", "Man": "roots"}[name], mount / "we")):
            self.focus("files")
            self.letter("seed")

    def leave_world(self):
        if isinstance(self.browser.tree.world, Guest):
            self.close_document()
            return
        self.browser.change_world(None)
        self.focus("files")

    def books(self, name):
        source, items = self.config.library.books(name)
        unavailable = "Coming soon"
        if self.config.library.etc:
            unavailable = self.services.words.get("booksUnavailable", unavailable)
        options = {label(title): (partial(self.external, url) if url else
                                 partial(self.show, title, unavailable))
                   for title, url in items}
        options["Open library source"] = partial(self.open, source)
        self.pick(f"Books · {name}", options)

    def letter(self, key):
        self.attempt(self.services.delivery, key)
        self.attempt(self.services.walk, key)

    def walk(self):
        seen = self.services.state("walk").get("steps", [])
        rows = [f"[{'x' if key in seen else ' '}] {step}" for key, step in WALK.items()]
        if self.config.yhwh.values.get("narrative") != "true":
            rows.extend(["", "Enable the walk in Settings → Presence."])
        self.show("Take a walk", "\n".join(rows))

    def toggle_developer_mode(self):
        def change(state):
            state["enabled"] = not self.developer_mode
            return True

        self.services.update("developer-mode", change)
        self.developer_mode = not self.developer_mode

    def poke_mail(self, pressed=False):
        message, due = self.services.poke(pressed=pressed, immediate=pressed and self.developer_mode)
        if self.poke_timer is not None:
            self.poke_timer.cancel()
        self.poke_timer = None
        if due is not None:
            self.poke_timer = asyncio.get_running_loop().call_later(max(0, due - time()), self.attempt, self.poke_mail)
        if message:
            self.message = message
            get_app().invalidate()

    def inbox(self):
        state = self.services.state("inbox")
        letters = state.get("letters", {})
        commands = {"Back to workspace": partial(self.focus, "editor")}
        if self.developer_mode:
            commands["All emails"] = self.mail_preview_levels
        for key, message in sorted(letters.items(), key=lambda item: item[1]["at"], reverse=True):
            if letter := self.services.letters.get(key):
                marker = "* " if not message["read"] else ""
                title = address_letter(letter, message, letter["title"])
                commands[marker + title] = partial(self.read_letter, key)
        toggle = ("Unblock " if state.get("blocked") else "Block ") + SENDER

        def block():
            self.services.block(not state.get("blocked"))
            self.inbox()

        commands[toggle] = block
        self.pick("Inbox" if letters else "Inbox · no letters yet", commands, back=commands["Back to workspace"])

    def mail_preview_levels(self):
        if not self.config.library.etc:
            self.show("All emails", "Bundled correspondence is unavailable.", back=self.inbox)
            return
        choices = {"Back to Inbox": self.inbox}
        choices.update({level["label"]: partial(self.mail_preview, level) for level in self.services.levels["levels"]})
        self.pick("All emails · YHWH-ness", choices, back=self.inbox)

    def mail_preview(self, level):
        choices = {"Back to YHWH-ness": self.mail_preview_levels}
        for index, key in enumerate(self.services.preview_mail(level), 1):
            letter = self.services.letters[key]
            envelope = self.services.mail_envelope(letter, level["id"], 0)
            title = address_letter(letter, envelope, letter["title"])
            choices[f"{index}. {title}"] = partial(self.read_letter, key, level)
        title = f"All emails · {level['label']}"
        if len(choices) == 1:
            self.show(title, "No letters in this mode.", back=self.mail_preview_levels)
        else:
            self.pick(title, choices, back=self.mail_preview_levels)

    def read_letter(self, key, preview_level=None):
        letter = self.services.letters[key]
        if preview_level:
            envelope = self.services.mail_envelope(letter, preview_level["id"], 0)
            title, text, citation = self.services.letter_details(key, envelope)
            back = partial(self.mail_preview, preview_level)
        else:
            title, text, citation = self.services.letter(key)
            back = self.inbox
        if letter.get("source") and letter.get("level"):
            text += f"\n\n{letter['source']['label']} · {letter['source']['url']}"
        if letter.get("attachment"):
            text += f"\n\nAttachment: {self.config.library.shared_file('assets/mail') / letter['attachment']}"
        for attachment in letter.get("attachments", []):
            filename = self.config.library.shared_file("assets/mail") / attachment["name"]
            text += f"\n\n{attachment['alt']}\n{filename}"
        passages = [text]
        if note := letter.get("note"):
            passages.append(note)
        if citation:
            copy = self.config.library.json("default/text-verses.json")
            for verse in self.services.cited_verses(citation):
                passages.extend([verse["english"], self.services.mail_original(verse), self.services.commentary(verse)])
            book = copy["mail-attribution-title"]
            prefix = copy["mail-attribution-prefix"].replace("{{0}}", citation)
            passages.append(f"{prefix}{book}.")
            text = "\n\n".join(filter(None, passages))
            self.show(title, text, {**web_links(text), book: copy["mail-attribution-url"]}, back=back)
        else:
            self.show(title, "\n\n".join(passages), back=back)

    def fan_mail(self):
        rows = self.config.library.json("default/fan-mail.json")
        self.pick("Fan mail", {
            row["author"]: partial(self.show, row["author"], f'{row["work"]}\n\n{row["quote"]}',
                                   {"Source": row["url"]}, back=self.fan_mail)
            for row in rows
        })

    def piece_offering(self):
        def draft(filename):
            path = self.browser.physical(Path(os.path.abspath(self.browser.cwd / Path(filename).expanduser())))
            if not path.is_file():
                raise FileNotFoundError(path)
            subject = "Piece offering"
            body = f"I'd like to share {path.name} as a piece offering. I'll attach it before sending."
            url = f"mailto:{SENDER}?" + urlencode({"subject": subject, "body": body})
            self.show("Email draft", f"To: {SENDER}\nSubject: {subject}\n\n{body}\n\nFile to attach: {path}",
                      {"Open draft in mail client": url})

        selected = self.browser.selected
        self.ask("File to offer", draft, str(selected) if selected else "")

    def authored(self, title, *keys):
        words = self.services.words
        self.show(title, "\n\n".join(self.services.address(words[key], 2) for key in keys))

    def about(self):
        body = self.services.address(self.services.words["aboutBody"], 2)
        notes = self.services.current_level().get("about", [])
        self.show("About YHWH", "\n\n".join([body, *notes]))

    def play_mode_song(self):
        if song := self.services.current_level().get("song"):
            self.external(song, graphical=True)
        else:
            self.message = "No YHWH song is set for this mode."

    def levels(self):
        current = self.services.current_level()
        if self.services.samuel:
            self.show_level(current)
            return
        options = self.services.level_options()
        commands = {
            level["label"] + (f" · {level['edition']}" if level.get("edition") else ""):
                partial(self.choose_level, level) for level in options
        }
        target = next((level for level in self.services.levels["levels"] if "offer" in level and level not in options), None)
        if target:
            commands[f"{target.get('glyph', target['label'])} · {target['offer']['title']}"] = partial(self.upgrade, target)
        if "offer" in options[-1]:
            commands["Unsteal Upgrade"] = partial(self.unsteal_upgrade, options[-1])
        self.pick(f"YHWH-ness · {current['label']}", commands)

    def choose_level(self, level, *, unlock=False):
        self.services.select_level(level, unlock=unlock)
        self.show_level(level)

    def unsteal_upgrade(self, level):
        self.services.unsteal_upgrade(level)
        self.show_level(self.services.current_level())

    def show_level(self, level):
        title = self.services.levels["welcomeHeading"]
        lines = [level.get("welcome"), *level.get("lines", [])]
        poems = [level.get("welcomePoem"), level.get("poem")]
        asides = level.get("asides", [])
        if asides:
            position = self.level_aside_positions.get(level["id"])
            if position is None:
                position = choice(range(len(asides)))
            lines.append(asides[position])
            self.level_aside_positions[level["id"]] = (position + 1) % len(asides)
        if level["id"] == "genesis":
            words = self.services.words
            lines[:0] = [words["welcomeTitle"], words["welcomeBody"]]
        if level.get("names"):
            lines.insert(1, self.services.address("Hey Abe, take a look around."))
        links = {"Nietzsche Family Circus": "https://www.nietzschefamilycircus.com/"} if level["id"] == "nietzsche" else None
        copy = [*lines, *poems]
        if link := level.get("welcomeLink"):
            copy.append(link["label"])
            links = {**(links or {}), link["label"]: link["url"]}
        copy.append(level.get("closingQuote"))
        self.show(title, "\n\n".join(filter(None, copy)), links, wrap=not any(poems))

    def upgrade(self, target):
        guide = self.services.levels["stripe"]
        offer = target["offer"]
        self.show(offer["title"], "\n".join([*offer["lines"], "", guide["status"]]))
        self.pick(offer["title"], {
            "Steal Upgrade": partial(self.choose_level, target, unlock=True),
            guide["title"]: lambda: self.show(guide["title"], "\n\n".join(guide["steps"]), guide["links"],
                                              back=partial(self.upgrade, target)),
        })

    def offerings(self):
        self.pick("Offerings", {
            "About offerings": partial(self.authored, "Offerings", "offeringsBody", "pieceBody", "burntBody"),
            "Piece offering · compose email": self.piece_offering,
            "Seed funding": self.seed_funding,
        })

    def seed_funding(self):
        url = self.config.yhwh.values.get("stripe_payment_link", "")
        words = self.services.words
        links = {"Open payment page": url} if url.startswith("https://buy.stripe.com/") else {}
        self.show(words["seedTitle"], "\n\n".join(self.services.address(words[key], 1) for key in ("seedBody", "seedQuote", "seedAttribution")), links)

    def verses(self):
        books = self.services.verses
        def chapter(name):
            self.pick(name, {f"Chapter {number}": partial(self.verse_list, name, number) for number in books[name]})

        def random_verse():
            chapters = choice(list(books.values()))
            self.read_verse(choice(choice(list(chapters.values()))))

        options = {name: partial(chapter, name) for name in books}
        options["Random verse"] = random_verse
        self.pick("We The Nameless", options)

    def verse_list(self, book, number):
        self.pick(f"{book} {number}", {verse["reference"]: partial(self.read_verse, verse)
                                      for verse in self.services.verses[book][number]})

    def read_verse(self, verse):
        self.show(verse["reference"], "\n\n".join((verse["english"], verse["original"], self.services.commentary(verse))),
                  back=partial(self.verse_list, verse["book"], verse["chapter"]))

    def conversation(self):
        if self.tab.guest_args:
            self.message = "Dave. I’m in the box. Open YHWH inside this guest for live conversation."
            return
        if self.services.current_level().get("id") in ("dawkins", "nietzsche"):
            self.message = "YHWH conversation is available in Genesis, Exodus, and 曰."
            return
        directory = self.browser.physical(self.browser.cwd)
        state = self.services.conversation(directory)
        text = "\n\n".join(f'## {item["role"].capitalize()}\n{item["content"]}'
                            for item in state.get("messages", []))
        self.pick("Conversation · Codex", {
            "Read conversation": partial(self.show, "Conversation", text or "No messages yet."),
            "Write to YHWH": lambda: self.ask("Message", partial(self.send_chat, directory), state.get("draft", "")),
        })

    def send_chat(self, directory, draft):
        if not draft.strip():
            return
        if directory in self.chat_pending:
            raise ValueError("A reply is pending for this directory.")
        if len(draft) > 30000:
            raise ValueError("Keep messages under 30,000 characters.")
        self.services.store_conversation(directory, draft=draft)
        state = self.services.conversation(directory)
        settings = self.config["agent"].copy()
        env = self.config.yhwh.environment.copy()
        command = None if self.services.samuel else self.config.library.command
        command_env = {**os.environ, "YHWH_TAB_ANCHOR": str(self.anchor_file(self.tab))}
        level = self.services.current_level()
        energy = self.services.energy(self.config.yhwh.values)
        self.chat_pending.add(directory)
        self.message = "Waiting for Codex. You can keep working."

        async def reply():
            try:
                messages = await self.services.chat(directory, draft, state.get("messages", []), settings, env, level, energy)
                self.services.record_reply(directory, draft, messages[-2:])
                status = "Reply received. Open Conversation to read it."
                if command:
                    try:
                        child = await asyncio.create_subprocess_exec(command, "mk", "--auto", "-", cwd=directory, env=command_env,
                                                                     stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                                                                     stderr=asyncio.subprocess.PIPE)
                        output, errors = await child.communicate(draft.encode())
                        if child.returncode:
                            raise ValueError(errors.decode(errors="replace").strip())
                        status = f"Reply received. Command {output.decode().strip()}."
                        if errors:
                            status += " " + errors.decode(errors="replace").splitlines()[0]
                    except (OSError, ValueError) as error:
                        status += f" Could not save the prompt as a command. {error}"
                elif not self.services.confined:
                    status += " Install the yhwh CLI to save prompts as host commands."
                self.message = status
            except (OSError, ValueError, TimeoutError) as error:
                self.message = (str(error) or "Conversation timed out") + ". Draft kept."
            finally:
                self.chat_pending.discard(directory)
                get_app().invalidate()

        get_app().create_background_task(reply())

    def workflow(self, name):
        if not self.config.library.command:
            raise FileNotFoundError("Install the yhwh command or set YHWH_COMMAND.")
        self.tty_command([self.config.library.command, name], pause=True)

    def run_shell(self, source):
        if self.tab.native_guest:
            raise ValueError("Enter commands directly in the chroot terminal.")
        if "terminal" in self.tab.programs:
            raise ValueError("Close the Terminal program before sending a command to its shell.")
        self.focus("terminal")
        if self.shell and self.shell.exited:
            self.close_shell()
            self.focus("terminal")
        if not self.shell:
            self.add_shell(self.browser.cwd)
        if not self.shell.hooked:
            self.tty_command([self.shell.command, "-c", source], pause=True)
            return
        self.shell.run_command(source)

    def command_line(self):
        def run(line):
            typed = line.lstrip()
            if typed.startswith(":"):
                line = typed[1:]
            command, _, argument = line.strip().partition(" ")
            if command in ("help", "keys") and not argument:
                self.show_help()
            elif command == "commands" and not argument:
                self.palette()
            elif command == "settings" and not argument:
                self.settings()
            elif command in ("q", "quit") and not argument:
                self.quit()
            elif command == "cd":
                self.browser.navigate(self.shell_path(argument or ("/" if self.tab.guest_args else "~")))
            elif command in ("cwat", "@-set"):
                if argument or command == "@-set":
                    self.set_anchor(self.shell_path(argument or "."))
                else:
                    self.message = f"@ · {label(self.tab.anchor.name or '/')}"
            elif command == "--prefix":
                self.prefix_menu()
            elif command == "open" and argument:
                self.open(self.shell_path(argument))
            elif command in ("run", "exec"):
                self.start_program(argument) if argument else self.program_prompt()
            elif command == "play":
                self.play_command(argument)
            elif command == "demo" and not argument:
                self.pixel_demos()
            elif command == "mkdir" and argument:
                self.browser.write_path(Path(os.path.abspath(self.browser.cwd / argument))).mkdir()
                self.browser.refresh()
            elif command == "nu":
                if argument:
                    self.tty_command(self.universe_command("nu", *shlex.split(argument)), finished=self.browser.refresh)
                else:
                    self.new_universe()
            elif command == "chroot":
                if argument == "--leave":
                    self.leave_world()
                else:
                    self.chroot_universe(raw=True, target=self.shell_path(argument) if argument else None)
            elif command == "go":
                self.chroot_universe(target=self.shell_path(argument) if argument else None)
            elif command == "un":
                action, _, value = argument.partition(" ")
                if not action:
                    self.universe_menu()
                elif action == "cd":
                    self.enter_universe(self.shell_path(value) if value else None)
                elif action == "go":
                    self.chroot_universe(target=self.shell_path(value) if value else None)
                elif action == "new" and not value:
                    self.new_universe()
                else:
                    self.run_shell(line)
            elif command == "set" and "=" in argument:
                key, value = argument.split("=", 1)
                save_setting(self.browser.cwd, key.strip(), value.strip())
                self.refresh()
            elif command.startswith("!"):
                self.run_shell(line.lstrip()[1:])
            elif command:
                self.run_shell(line)

        self.ask("Command (help for keys)", run)

    def key_actions(self):
        aliases = {
            "help": self.show_help,
            "palette": self.palette, "settings": self.settings, "refresh": self.refresh,
            "save": self.save, "save-as": partial(self.save, as_new=True), "view-mode": self.preview,
            "new-tab": self.new_tab, "close-tab": self.close_document, "reopen-tab": self.reopen_tab,
            "open-file": self.quick_open,
            "new-file": self.new_document, "open-directory": self.browser.location,
            "home": self.go_home,
            "focus-editor": partial(self.focus, "editor"), "focus-files": partial(self.focus, "files"),
            "focus-terminal": partial(self.focus, "terminal"), "toggle-terminal": self.toggle_terminal,
            "expand-files": partial(self.maximize, "files"), "expand-terminal": partial(self.maximize, "terminal"),
            "toggle-files": self.toggle_files, "toggle-hidden": self.browser.toggle_hidden,
            "location": self.clear_terminal, "parent": lambda: self.browser.navigate(self.browser.cwd.parent),
            "back": self.back, "forward": partial(self.browser.step_history, 1),
            "previous-tab": lambda: self.switch_tab(self.tab_index - 1),
            "next-tab": lambda: self.switch_tab(self.tab_index + 1),
            "files-rename": self.browser.rename, "files-trash": self.browser.trash,
            "files-copy": partial(self.browser.copy, cut=False), "files-cut": partial(self.browser.copy, cut=True),
            "files-paste": self.browser.paste, "hotkeys": self.capture_binding,
        }
        for direction in ("left", "down", "up", "right"):
            aliases[f"focus-{direction}"] = partial(self.direction, direction)
            aliases[f"resize-{direction}"] = partial(self.resize, direction)
        for name, (_, _, direction, incremental) in PANEL_KEYS.items():
            aliases[name.replace("_", "-")] = partial(self.move_split, direction, incremental)
        return {**{name.replace("_", "-"): run for name, _, run, _ in self.commands if name}, **aliases}

    def prefix_command(self, binding):
        return self.key_actions().get(binding.command)

    def go_home(self):
        self.browser.navigate(Path("/") if self.tab.guest_args else Path.home())

    def back(self):
        if self.reading and self.layout.current_control is self.reader.control:
            self.close_reader()
        else:
            self.browser.step_history(-1)

    @staticmethod
    def captured_combo(stroke):
        special = {value[0]: name for name, value in MODIFIED_KEYS.items()}
        special.update({"f23": "ctrl/f6", "f24": "ctrl/shift/f6"})
        if len(stroke) == 1 and stroke[0] in special:
            return special[stroke[0]]
        alt = len(stroke) == 2 and stroke[0] == "escape"
        key = {"c-h": "backspace", "c-i": "tab", "c-m": "enter", "c-@": "c-space"}.get(stroke[-1], stroke[-1])
        if alt and key == "c-space":
            return "ctrl/backtick"
        modifiers = {"alt"} if alt else set()
        while key.startswith(("c-", "s-")):
            modifiers.add("ctrl" if key[0] == "c" else "shift")
            key = key[2:]
        if len(key) == 1 and key.isupper():
            modifiers.add("shift")
            key = key.lower()
        if key == "?":
            modifiers.add("shift")
            key = "/"
        key = {" ": "space", "`": "backtick", ",": "comma", "/": "slash", ".": "period",
               "\\": "backslash", "+": "plus", "?": "question", "-": "minus"}.get(key, key)
        if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", key):
            return "/".join([*(name for name in ("ctrl", "alt", "shift") if name in modifiers), key])
        return None

    def capture_binding(self):
        if self.tab.guest_args:
            raise ValueError("Edit the host keyboard bindings from a host tab.")
        self.ask("Press a keyboard combination (Esc cancels)", lambda _: None)
        self.capturing_key = True

    def edit_captured_binding(self, combo):
        filename = Path.home() / ".bshrc"
        source = filename.read_text() if filename.is_file() else ""
        expected = home_key_bindings(source, filename).get(combo)
        prior = self.config.yhwh.keys().get(combo)
        default = self.default_key_title(combo)
        description = (prior.command or prior.kind) if prior else (default or "Choose an action")

        def save(action):
            save_home_key(filename, combo, action, expected, DEFAULTS / "bshrc")
            self.refresh()
            self.message = f"Saved {combo.replace('/', '+')} in ~/.bshrc."

        actions = {"Disable combination": partial(save, "off"),
                   "Use inherited binding": partial(save, None),
                   "Capture another combination": self.capture_binding}
        actions.update({f"Bind {action}": partial(save, action) for action in sorted(self.key_actions())})
        self.pick(f"{combo.replace('/', '+')} · {description}", actions)

    def default_key_title(self, combo):
        stroke = self.prefix_key(combo)
        for name, (title, default, _, _) in PANEL_KEYS.items():
            if (self.config.yhwh.values.get("key_" + name) or default) == combo:
                return title
        for action, title, _, _ in [*self.commands,
                                    ("font_smaller", "Smaller Linux console font", None, True),
                                    ("font_larger", "Larger Linux console font", None, True)]:
            if action and any(tuple(keys.split()) == stroke for keys in self.config["keys"][action]):
                return title
        return None

    def list_key_files(self):
        keys = self.config.yhwh.keys()
        lines = [f"{binding.name}\t{binding.kind}\t{binding.command}\t{binding.path}"
                 for _, binding in sorted(keys.items())]
        self.show("YHWH keyboard files", "\n".join(lines) or "No prefix key files found.")

    def run_key_file(self, binding):
        selected = self.browser.selected
        context = [("cwd", self.browser.cwd), ("file", self.tab.document.path or "")]
        if selected:
            context.append(("selected", self.browser.physical(selected)))
        data = ("\n".join(f"{key}\t{val}" for key, val in context) + "\n").encode(errors="surrogateescape")
        env = {**self.config.yhwh.environment, "YHWH_KEY": binding.name, "YHWH_PREFIX": str(binding.prefix),
               "YHWH_TAB": self.tab.identifier, "YHWH_INTERFACE": "tty", "YHWH_TTY_SOCKET": self.open_socket,
               **{f"YHWH_{key.upper()}": str(value) for key, value in context}}
        cwd = self.browser.physical(self.browser.cwd)

        async def run():
            child = None
            try:
                child = await asyncio.create_subprocess_exec(binding.path, cwd=cwd, env=env,
                             stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                out, errors = await asyncio.wait_for(child.communicate(data), 30)
                text = (errors if child.returncode else out).decode(errors="replace").strip()
                if child.returncode:
                    self.message = f"{binding.name} exited {child.returncode}. {text[:500]}"
                elif text:
                    self.show(binding.name, text)
            except (OSError, TimeoutError) as error:
                self.message = str(error) or f"{binding.name} timed out"
            finally:
                if child and child.returncode is None:
                    child.kill()
                    await child.wait()
                get_app().invalidate()

        get_app().create_background_task(run())

    @staticmethod
    def prefix_key(name):
        if name in MODIFIED_KEYS:
            return (MODIFIED_KEYS[name][0],)
        if name in ("ctrl/backtick", "ctrl/shift/backtick"):
            return ("escape", "c-@")
        if name in ("ctrl/f6", "ctrl/shift/f6"):
            return ("f23" if name == "ctrl/f6" else "f24",)
        *modifiers, key = name.split("/")
        if name == "off" or "meta" in modifiers:
            return ()
        if key == "slash" and "shift" in modifiers and "ctrl" not in modifiers:
            return ("escape", "?") if "alt" in modifiers else ("?",)
        if "ctrl" in modifiers and "shift" in modifiers and key in ("left", "right", "up", "down", "pageup", "pagedown"):
            return ("escape", "c-s-" + key) if "alt" in modifiers else ("c-s-" + key,)
        key = {"backtick": "`", "comma": ",", "slash": "/", "plus": "+", "period": ".",
               "backslash": "\\", "space": " ", "question": "?", "minus": "-"}.get(key, key)
        if "ctrl" in modifiers:
            key = "c-" + key
        if "shift" in modifiers:
            key = key.upper() if len(key) == 1 and key.isalpha() else "s-" + key
        return ("escape", key) if "alt" in modifiers else (key,)

    def workspace_commands(self):
        return [
            ("help", "Help & keys", self.show_help, True),
            ("run_program", "Run in this pane", self.program_prompt, True),
            (None, "Edit in Vim", self.edit_in_vim, True),
            (None, "Video · how to play", self.video_help, True),
            (None, "Play videos or images", self.media_prompt, True),
            (None, "Pixel demos · desktop and colors", self.pixel_demos, True),
            ("quick_open", "Quick open file", self.quick_open, False),
            ("new", "New document", self.new_document, False),
            (None, "New app tab", self.new_tab, True),
            (None, "Reopen closed tab", self.reopen_tab, True),
            ("save", "Save document", self.save, False),
            ("save_as", "Save document as", lambda: self.save(as_new=True), False),
            ("close", "Close document tab", self.close_document, False),
            ("find", "Find in document", self.find, False),
            (None, "Editor keys (Vim, Emacs, Nano)", self.editor_modes, False),
            ("undo", "Undo", lambda: self.tab.editor.buffer.undo(), False),
            ("redo", "Redo", lambda: self.tab.editor.buffer.redo(), False),
            ("toggle_tree", "Toggle files", self.toggle_files, True),
            ("toggle_terminal", "Toggle terminal", self.toggle_terminal, True),
            ("maximize", "Maximize or restore focused pane", self.maximize, True),
            ("cycle_maximize", "Cycle maximized panes", self.cycle_maximize, True),
            ("maximize_files", "Maximize or restore files", lambda: self.maximize("files"), False),
            ("focus_files", "Focus files", lambda: self.focus("files"), True),
            ("focus_editor", "Focus document", lambda: self.focus("editor"), True),
            ("focus_terminal", "Focus terminal", lambda: self.focus("terminal"), True),
            (None, "cvnt · Covenant · Open a root shell", lambda: self.tty_command(self.universe_command("cvnt")), True),
            ("focus_next", "Focus next pane", self.cycle_focus, True),
            ("focus_previous", "Focus previous pane", partial(self.cycle_focus, -1), True),
            ("new_shell", "New shell tab", self.new_shell, True),
            ("close_shell", "Close program or shell tab", self.close_pane_session, True),
            ("previous_tab", "Previous tab", lambda: self.step_tab(-1), True),
            ("next_tab", "Next tab", lambda: self.step_tab(1), True),
            ("app_next", "Next document tab", lambda: self.switch_tab(self.tab_index + 1), True),
            ("app_previous", "Previous document tab", lambda: self.switch_tab(self.tab_index - 1), True),
            ("clear_terminal", "Clear visible terminal or enter location", self.clear_terminal, True),
            ("location", "Go to path", self.browser.location, False),
            ("reload", "Refresh files and configuration", self.refresh, True),
            ("new_file", "Create file", lambda: self.browser.create(directory=False), False),
            ("new_directory", "Create folder", lambda: self.browser.create(directory=True), False),
            (None, "Shell directory actions", self.directory_actions, False),
            (None, "un · Universes", self.universe_menu, False),
            (None, "un new · Make new universe", self.new_universe, False),
            (None, "un cd · Enter universe", self.enter_universe, False),
            (None, "un go · Open as /", self.chroot_universe, False),
            (None, "--prefix · bin lib etc", self.prefix_menu, True),
            (None, "Manage ~/.bshrc", self.manage_bshrc, True),
            ("rename", "Rename selected file", self.browser.rename, False),
            ("trash", "Move selected file to Trash", self.browser.trash, False),
            ("toggle_hidden", "Toggle hidden files", self.browser.toggle_hidden, False),
            ("settings", "Settings", self.settings, True),
            ("preview", "Toggle source / reading", self.preview, False),
            ("follow_link", "Follow link", self.follow_link, False),
            ("inbox", "Inbox · letters from YHWH", self.inbox, True),
            (None, "Poke YHWH", partial(self.poke_mail, True), True),
            (None, "Toggle developer mode", self.toggle_developer_mode, True),
            (None, "Need Some Help? · God / Man", self.help_worlds, True),
            (None, "Leave world", self.leave_world, True),
            (None, "Books · Sinai", partial(self.books, "Sinai"), True),
            (None, "Books · Horeb", partial(self.books, "Horeb"), True),
            (None, "Fan mail", self.fan_mail, True),
            (None, "Offerings", self.offerings, True),
            (None, "YHWH-ness · levels and upgrades", self.levels, True),
            (None, "Play YHWH song", self.play_mode_song, True),
            (None, "Piece offering · compose email", self.piece_offering, True),
            (None, "Seed funding", self.seed_funding, True),
            (None, "Conversation · Codex", self.conversation, True),
            (None, "Browse We The Nameless", self.verses, True),
            (None, "About YHWH", self.about, True),
            (None, "Our team", partial(self.authored, "Our team", "teamBody"), True),
            (None, "Roadmap", partial(self.authored, "Roadmap", "roadmapBody"), True),
            (None, "Edit character copy", lambda: self.open(self.config.library.data("default/words.json")), True),
            (None, "Open current file externally", lambda: self.external(self.tab.document.path or
                     self.browser.physical(self.browser.selected or self.browser.cwd)), True),
            (None, "Edit YHWH rc", self.edit_rc, True),
            ("hotkeys", "Keyboard bindings", self.capture_binding, True),
            (None, "YHWH keyboard files", self.list_key_files, True),
            (None, "Reload document from disk", self.reload_document, False),
            ("quit", "Quit Shaddai", self.quit, True),
            *[(None, f"Workflow · yhwh {name}", partial(self.workflow, name), True)
              for name in ("begin", "review", "run", "add", "commit")],
        ]

    def find(self):
        self.focus("editor")
        start_search(self.tab.editor.control)

    def workspace_keys(self):
        keys = KeyBindings()
        answering = Condition(lambda: self.answer_action is not None)
        terminal = Condition(lambda: self.layout.current_control is self.terminal)
        program = Condition(lambda: self.layout.current_control is self.program_controls[self.pane])
        in_pty = terminal | program
        helping = Condition(lambda: self.help_return is not None)
        capturing = Condition(lambda: self.capturing_key)
        inbox_prompt = answering & Condition(lambda: self.answer_back is not None)
        browsing = Condition(lambda: self.layout.current_control is self.browser.control)
        reading = Condition(lambda: self.reading and self.layout.current_control is self.reader.control)
        editing = Condition(lambda: self.layout.current_control is self.tab.editor.control)
        emacs = editing & Condition(lambda: self.config.preferred_editor == "emacs")
        nano = editing & Condition(lambda: self.config.preferred_editor == "nano")
        vim = editing & Condition(lambda: self.config.preferred_editor == "vim")

        @keys.add("escape", filter=answering & ~capturing, eager=~inbox_prompt)
        def cancel(event):
            self.finish_answer()

        @keys.add("escape", "left", filter=inbox_prompt & ~capturing)
        def go_back(event):
            back = self.answer_back
            self.finish_answer()
            self.attempt(back)

        @keys.add("escape", filter=helping)
        @keys.add("q", filter=helping)
        @keys.add("?", filter=helping)
        def help_back(event):
            self.close_help()

        @keys.add("j", filter=helping)
        @keys.add("k", filter=helping)
        def scroll_help(event):
            if event.data == "j":
                self.help_page.buffer.cursor_down()
            else:
                self.help_page.buffer.cursor_up()

        @keys.add("home", filter=helping)
        def start_help(event):
            self.help_page.buffer.cursor_position = 0

        @keys.add("end", filter=helping)
        def end_help(event):
            self.help_page.buffer.cursor_position = len(self.help_page.text)

        @keys.add(":", filter=helping)
        def commands_from_help(event):
            self.close_help()
            self.command_line()

        @keys.add("escape", filter=~answering & reading)
        @keys.add("q", filter=~answering & reading)
        def close_reader(event):
            self.close_reader()

        @keys.add("escape", filter=~answering & ~helping & ~in_pty & ~reading & ~vim & Condition(lambda: self.zoom is not None))
        def restore(event):
            self.zoom = None

        def scroll(event):
            if shell := self.tab.programs.get(self.pane) if program() else self.shell:
                shell.scroll(event.key_sequence[-1].key == Keys.ShiftPageUp)

        def send(event):
            self.quoted = False
            if shell := self.tab.programs.get(self.pane) if program() else self.shell:
                key = event.key_sequence[-1].key
                if shell.program and shell.exited and key in ("q", Keys.ControlM):
                    self.close_program()
                elif not shell.program and shell.exited and key == Keys.ControlM:
                    self.close_shell()
                    self.new_shell()
                else:
                    shell.send_keys(event.key_sequence)

        # Explicit key bindings also beat Prompt Toolkit's built-in editing bindings.
        skip = {Keys.Any, Keys.Vt100MouseEvent, Keys.WindowsMouseEvent, Keys.CPRResponse,
                Keys.Ignore, Keys.ScrollUp, Keys.ScrollDown}
        single_keys = [Keys.Any, *(key for key in Keys if key not in skip)]
        def capture(event):
            stroke = tuple(getattr(press.key, "value", press.key) for press in event.key_sequence)
            self.finish_answer()
            if stroke == ("escape",):
                return
            if combo := self.captured_combo(stroke):
                self.attempt(self.edit_captured_binding, combo)
            else:
                self.message = "This terminal did not deliver a bindable combination."

        for key in single_keys:
            keys.add(key, filter=capturing)(capture)
            keys.add("escape", key, filter=capturing)(capture)
        for key in single_keys:
            keys.add(key, filter=in_pty)(send)
        keys.add("escape", Keys.Any, filter=in_pty)(send)
        keys.add("s-pageup", filter=in_pty & ~Condition(lambda: self.quoted))(scroll)
        keys.add("s-pagedown", filter=in_pty & ~Condition(lambda: self.quoted))(scroll)
        keys.add(Keys.Any, filter=in_pty & Condition(lambda: self.quoted), eager=True)(send)
        for key in single_keys[1:]:
            keys.add(key, filter=in_pty & Condition(lambda: self.quoted), eager=True)(send)

        prefix_keys = self.config.yhwh.keys()
        by_stroke = {stroke: binding for name, binding in prefix_keys.items()
                     if binding.path.name == ".bshrc" and (stroke := self.prefix_key(name))
                     and (binding.kind == "disabled" or self.prefix_command(binding))}

        def default_key(stroke, active, handler):
            if binding := by_stroke.get(tuple(stroke)):
                if not binding.when:
                    return
                active &= ~Condition(lambda: self.pane == binding.when)
            keys.add(*stroke, filter=active)(handler)

        def bind(action, handler, available_in_shell=False):
            active = ~Condition(lambda: self.quoted)
            if action != "quit":
                active &= ~answering
            if action not in {"help", "quit", "shell_palette"}:
                active &= ~helping
            if not available_in_shell:
                active &= ~terminal
            if not action.startswith("focus_") and action not in {
                "help", "hotkeys", "quit", "shell_palette", "run_program", "close_shell", "maximize", "terminal_quote",
            }:
                active &= ~program
            for key in self.config["keys"][action]:
                if key in {"c-b", "c-d", "c-f", "c-n", "c-p", "c-w", "c-y", "c-o", "c-r"}:
                    key_active = active & ~emacs
                else:
                    key_active = active
                if key == "c-r":
                    key_active &= ~vim
                if action in {"focus_next", "focus_previous"} and key in {"tab", "c-i"}:
                    key_active &= browsing
                if action in {"rename", "trash", "toggle_hidden"}:
                    key_active &= browsing
                if action == "settings" and key == "f2":
                    key_active &= ~browsing
                default_key([{"c-tab": "f20", "s-c-tab": "f21"}.get(part, part) for part in key.split()], key_active, handler)

        for action, _, run, in_shell in self.commands:
            if action:
                bind(action, lambda event, run=run: self.attempt(run), in_shell)
        for direction in ("left", "down", "up", "right"):
            bind(f"focus_{direction}", lambda event, direction=direction: self.direction(direction), True)
            bind(f"resize_{direction}", lambda event, direction=direction: self.resize(direction), True)
        bind("palette", lambda event: self.palette(), False)
        bind("shell_palette", lambda event: self.palette(), True)
        bind("terminal_quote", lambda event: setattr(self, "quoted", in_pty()), True)
        file_focus = browsing & ~answering & ~helping
        default_key(("?",), file_focus, lambda event: self.attempt(self.capture_binding))
        default_key(("escape", "left"), file_focus | (reading & ~answering & ~helping), lambda event: self.back())
        default_key(("escape", "right"), file_focus, lambda event: self.browser.step_history(1))
        default_key(("escape", "up"), file_focus, lambda event: self.browser.navigate(self.browser.cwd.parent))
        default_key(("c-l",), file_focus, lambda event: self.browser.location())
        default_key(("escape", "home"), file_focus, lambda event: self.attempt(self.go_home))
        for key, action in (("c-c", partial(self.browser.copy, cut=False)), ("c-x", partial(self.browser.copy, cut=True)),
                            ("c-v", self.browser.paste)):
            default_key((key,), file_focus, lambda event, action=action: self.attempt(action))
        for key, step in (("font_smaller", -1), ("font_larger", 1)):
            bind(key, lambda event, step=step: self.attempt(self.fonts.step, step, self.config["fonts"]), True)
        for name, binding in prefix_keys.items():
            if binding.kind == "module":
                continue
            handler = self.prefix_command(binding) if binding.kind == "command" else None
            if binding.kind == "exec":
                handler = partial(self.run_key_file, binding)
            if handler and (stroke := self.prefix_key(name)):
                active = ~answering & ~helping & ~program & ~Condition(lambda: self.quoted)
                if binding.when:
                    active &= Condition(lambda pane=binding.when: self.pane == pane)
                try:
                    if binding.path.name != ".bshrc" and stroke in {("c-b",), ("c-d",), ("c-f",), ("c-n",), ("c-p",), ("c-w",), ("c-y",), ("c-o",), ("c-r",)}:
                        active &= ~emacs
                    if binding.path.name != ".bshrc" and stroke == ("c-r",):
                        active &= ~vim
                    keys.add(*stroke, filter=active)(lambda event, handler=handler: self.attempt(handler))
                except ValueError:
                    continue  # The outer terminal has no prompt-toolkit key for this chord.
        panel_overrides = {name: self.config.yhwh.values.get("key_" + name) for name in PANEL_KEYS}
        panel_combos = {name: panel_overrides[name] or spec[1] for name, spec in PANEL_KEYS.items()}
        for name, (_, default, direction, incremental) in PANEL_KEYS.items():
            def move(event, direction=direction, incremental=incremental):
                self.move_split(direction, incremental)

            combos = [panel_combos[name]]
            if incremental and not panel_overrides[name]:
                alternate = default.replace("ctrl/shift/", "ctrl/alt/shift/")
                if alternate not in panel_combos.values():
                    combos.append(alternate)
            for combo in combos:
                if combo in prefix_keys:
                    continue
                if stroke := self.prefix_key(combo):
                    try:
                        keys.add(*stroke, filter=~answering & ~helping & ~program & ~Condition(lambda: self.quoted))(move)
                    except ValueError:
                        continue
        def cut_line(event):
            buffer = self.tab.editor.buffer
            document = buffer.document
            buffer.cursor_position += document.get_start_of_line_position()
            count = len(document.current_line) + int(document.cursor_position_row < document.line_count - 1)
            if count:
                data = buffer.delete(count=count)
                if event.is_repeat:
                    data = event.app.clipboard.get_data().text + data
                event.app.clipboard.set_data(ClipboardData(data))

        nano_actions = {
            ("c-o",): self.save, ("c-x",): self.close_document, ("c-w",): self.find,
            ("c-g",): lambda: self.show("Nano keys", "Ctrl+O Write Out   Ctrl+W Where Is   Ctrl+X Close\n"
                                      "Ctrl+K Cut line   Ctrl+U Paste   Alt+U Undo   Alt+E Redo"),
            ("escape", "u"): lambda: self.tab.editor.buffer.undo(),
            ("escape", "e"): lambda: self.tab.editor.buffer.redo(),
        }
        for stroke, handler in nano_actions.items():
            keys.add(*stroke, filter=nano)(lambda event, handler=handler: self.attempt(handler))
        keys.add("c-k", filter=nano)(cut_line)

        typing = ~vim | Condition(lambda: get_app().vi_state.input_mode == InputMode.INSERT)

        @keys.add("tab", filter=editing & typing)
        def indent(event):
            buffer = event.current_buffer
            size = self.config["editor"]["tab_size"]
            width = get_cwidth(buffer.document.current_line_before_cursor.expandtabs(size))
            buffer.insert_text(" " * (size - width % size))

        @keys.add("c-u", filter=nano)
        def paste(event):
            self.tab.editor.buffer.insert_text(event.app.clipboard.get_data().text)

        @keys.add("c-x", "c-s", filter=emacs)
        def emacs_save(event):
            self.attempt(self.save)

        @keys.add(":", filter=vim & Condition(lambda: get_app().vi_state.input_mode == InputMode.NAVIGATION))
        def vim_command(event):
            def execute(command):
                action = {"w": self.save, "q": self.close_document,
                          "wq": lambda: self.save(after=self.close_document)}.get(command.strip())
                if action:
                    self.attempt(action)
                else:
                    self.message = "Vim commands: w, q, wq. Use F1 for all workspace actions."

            self.ask("Vim", execute)

        return keys
