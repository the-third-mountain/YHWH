"""Character-cell Markdown presentation with source positions intact."""

import re

from prompt_toolkit.layout.processors import Processor, Transformation
from prompt_toolkit.layout.utils import explode_text_fragments


HEADING = re.compile(r"^( {0,3})(#{1,6})[ \t]+")
INLINE = re.compile(r"(?<!\\)(`+)([^`\n]+)\1|(?<!\\)(\*\*|__|\*|_)([^*_\n]+)\3|"
                    r"\[\[([^|\]\n]+)(?:\|([^\]\n]+))?\]\]|\[([^\]\n]+)\]\([^\n)]+\)")


class LivePreview(Processor):
    def apply_transformation(self, line):
        text = line.document.lines[line.lineno]
        selection = line.document.selection
        # Preserve raw selection and cursor behavior while editing the line.
        if line.lineno == line.document.cursor_position_row or selection or not text:
            return Transformation(line.fragments)
        hidden = set()
        styles = {}
        if heading := HEADING.match(text):
            hidden.update(range(heading.start(2), heading.end()))
        for match in INLINE.finditer(text):
            group = next(group for group in (2, 4, 6, 5, 7) if match[group] is not None)
            first, last = match.span(group)
            hidden.update(range(match.start(), first))
            hidden.update(range(last, match.end()))
            style = "class:md-code" if group == 2 else "class:md-link" if group in (5, 6, 7) else "bold" if len(match[3]) == 2 else "italic"
            styles.update((offset, style) for offset in range(first, last))
        if not hidden:
            return Transformation(line.fragments)
        fragments, source, display = [], [], []
        for i, (style, char, *rest) in enumerate(explode_text_fragments(line.fragments)):
            source.append(len(fragments))
            if i not in hidden:
                display.append(i)
                fragments.append((style + " " + styles.get(i, ""), char, *rest))
        source.append(len(fragments))
        display.append(len(text))
        return Transformation(fragments, lambda offset: source[min(offset, len(source) - 1)],
                              lambda offset: display[min(offset, len(display) - 1)])
