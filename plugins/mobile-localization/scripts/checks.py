"""Offline checks for decoded Apple strings, plus non-shipping pseudo previews."""

from collections import Counter
from datetime import date
import re
from typing import Optional
import unicodedata
import xml.etree.ElementTree as ET


def required(locale: str) -> set[str]:
    """Return common CLDR 49 cardinal branches plus Apple's mandatory fallback."""
    if locale == "ru-RU":
        return {"one", "few", "many", "other"}
    if locale in {"de-DE", "en-US", "es-ES", "fr-FR", "pt-BR"}:
        return {"one", "other"}
    raise ValueError(f"No plural profile for {locale}")


# Separate lexing from argument binding. A dynamic width or precision consumes
# its own argument before the value, including in an implicitly numbered string.
_INTEGER = r"(?:hh?|ll?|[jztq])?[diouxX]|[DOU]"
_FLOAT = r"[Ll]?[aAeEfFgG]"
_NUMERIC = re.compile(f"(?:{_INTEGER}|{_FLOAT})")
_PRINTF = re.compile(
    r"%(?:(?P<index>[1-9][0-9]{0,6})\$)?"
    r"(?P<flags>[-+ 0#']*)"
    r"(?P<width>[1-9][0-9]*|\*(?:(?P<windex>[1-9][0-9]{0,6})\$)?)?"
    r"(?P<precision>\.(?:[0-9]*|\*(?:(?P<pindex>[1-9][0-9]{0,6})\$)?))?"
    rf"(?P<type>{_INTEGER}|{_FLOAT}|l?[cs]|[CS@p])"
)
_RULE = re.compile(r"%(?:(?P<index>[1-9][0-9]{0,6})\$)?(?P<type>#@[\w.-]+@)")
_NAME = re.compile(r"\{\{[\w.-]+\}\}|[$%]?\{[\w.-]+\}")
_ICU = re.compile(r"\{\s*[^,{}\s]+\s*,")
_LINK = re.compile(
    r"(?<![\w.+-])(?:(?:[a-zA-Z][a-zA-Z0-9+.-]*://|mailto:|tel:|www\.)[^\s<>\"'\x60]+"
    r"|[\w.+-]+@[\w.-]+\.\w+)"
)
_TOKEN = re.compile(r"[%{}]|\$\{")
_CONTROL = re.compile(r"[\x00-\x1f\x7f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]|\\(?:u[0-9a-fA-F]{4}|.)")
_TAG = re.compile(r"""</?[A-Za-z_](?:"[^"]*"|'[^']*'|[^"'<>])*>""")
_ENTITY = re.compile(r"&(?:#(?:[0-9]+|x[0-9a-fA-F]+)|[a-zA-Z]\w*);")
_MARK = re.compile(r"\\.|[\x60]+|[~]{2}|\*+|_+|[\^!]?\[|\]|</?[a-zA-Z_]")
_IDENTIFIER = re.compile(
    r"(?<!\w)(?![A-Za-z]\.[A-Za-z]\.)(?:[A-Za-z][A-Za-z0-9]*(?:[_.][A-Za-z0-9]+)+"
    r"|[A-Za-z]+-?[0-9]+[A-Za-z0-9-]*|[A-Z]{2,}(?:-[A-Z0-9]+)+"
    r"|[0-9]+(?:\.[0-9]+){2,})(?!\w)"
)
_NUMBER = re.compile(r"[-−+]?(?:[0-9]+(?:[., \u00a0\u202f][0-9]{3})*(?:[.,][0-9]+)?|[.,][0-9]+)(?![0-9])")
_DATE = re.compile(r"(?<![\w./])([0-9]{1,2})([./])([0-9]{1,2})\2([0-9]{4})(?!\w|[./]\d)")
_CURRENCY = re.compile(
    r"(?<![A-Za-z])(?:US|CA?|AU?|NZ|HK|SG?|MX|R|NT|AR|CL|CO)\$|[$€£¥₽₹₩]"
    r"|(?<![A-Za-z])(?:USD|CAD|AUD|EUR|GBP|JPY|RUB|BRL|CHF|CNY|INR|NZD|HKD|SGD|MXN)(?![A-Za-z])"
)


def blank(value):
    """Zero-width formatting and combining marks alone cannot label a control."""
    return not any(not ch.isspace() and unicodedata.category(ch) not in ("Cf", "Cc", "Mn", "Me")
                   for ch in value)


def _amounts(text, values, symbols):
    """Bind each sign only when its adjacent value is unambiguous in the actual text."""
    result = Counter()
    before = {end: value for _, end, value in values}
    after = {start: value for start, _, value in values}
    for start, end, symbol in symbols:
        left, right = start, end
        while left > 0 and text[left - 1] in " \t\u00a0\u202f":
            left -= 1
        while right < len(text) and text[right] in " \t\u00a0\u202f":
            right += 1
        adjacent = {v for v in (before.get(left), after.get(right)) if v is not None}
        if len(adjacent) == 1:
            result[symbol, adjacent.pop()] += 1
    return result


def _calendar_dates(literal, locale, counterpart):
    """Compare unambiguous supported numeric patterns in each region's order."""
    dates = Counter()
    if not locale:
        return literal, dates
    separator = "." if locale in ("de-DE", "ru-RU") else "/"
    for match in _DATE.finditer(literal):
        if match[2] != separator:
            continue
        if separator == "." and match.group() in counterpart:
            continue  # An unchanged dotted version must remain an identifier in both texts.
        day, month = int(match[1]), int(match[3])
        if locale == "en-US":
            day, month = month, day
        try:
            stamp = date(int(match[4]), month, day)
        except ValueError:
            continue  # Keep the original numbers or identifier for regular comparison.
        dates[stamp] += 1
        literal = _hide(literal, *match.span())
    return literal, dates


def _number(raw, locale):
    """Compare magnitudes as strings to keep arbitrarily long digit sequences exact."""
    decimal = "." if locale == "en-US" else ","
    if locale is None:
        decimal = "," if "," in raw and "." not in raw else "."
    raw = raw.replace("−", "-")
    integer, sep, fraction = raw.partition(decimal)
    if sep and integer in ("", "-", "+"):
        integer += "0"  # .99 USD and 0,99 USD denote the same price.
    group = "," if decimal == "." else "."
    integer = re.sub(r"[ \u00a0\u202f]", group, integer)
    if (sep and not fraction.isdecimal()) or (group in integer and not re.fullmatch(
            r"[+-]?[0-9]{1,3}(?:" + re.escape(group) + r"[0-9]{3})+", integer)):
        return raw  # Leave ambiguous patterns for review.
    return integer.replace(group, "") + "." + fraction.rstrip("0")


def _hide(text, start, end):
    return text[:start] + " " * (end - start) + text[end:]


def _literal_percent(text, start):
    """Distinguish a percentage followed by prose from a space-flagged format."""
    if not text[:start].rstrip()[-1:].isdigit():
        return False
    arg = _PRINTF.match(text, start)
    if not arg:
        pos = start + 1
        return pos == len(text) or text[pos].isspace() or text[pos] in ".+-*"
    # In "20% off" and "20 % d’économie" the apparent conversion starts
    # a word. In "Sensor 1 % d °C" Foundation consumes an integer.
    if not arg["flags"].isspace() or not arg["type"].isalpha() or arg["width"] or arg["precision"]:
        return False
    end = arg.end()
    after = text[end:end + 1]
    if after.isalpha() or (after in ("'", "’") and text[end + 1:end + 2].isalpha()):
        return True
    # A tight percentage can also precede a one-letter article, preposition
    # or conjunction in the Latin-script profiles, e.g. "10% a year".
    return (text[start - 1].isdigit() and arg["type"] in ("a", "e", "o")
            and after.isspace() and text[end:].lstrip()[:1].isalnum())


def _destination(text, start):
    """Consume a Markdown destination, including escaped or nested parentheses."""
    depth = 1
    pos = start + 1
    while pos < len(text):
        char = text[pos]
        if char == "\\":
            pos += 1
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return pos + 1
        pos += 1
    raise ValueError("unclosed link destination")


class _Message:
    def __init__(self, text, locale, substitutions=None, counterpart="", *, plural_arg_num=None):
        self.errors = []
        self.args = Counter()
        self.values = []
        self.symbols = []
        self.names = Counter()
        self.markdown = Counter()
        self.tags = []
        self.display = text
        self.controls = _CONTROL.findall(text)
        self.entities = Counter(_ENTITY.findall(text))
        self.urls = Counter()
        # URI escapes are distinct from printf arguments, but an embedded
        # %@ still binds an argument and can change the order of later ones.
        url_spans = []
        masked = text
        for match in _LINK.finditer(text):
            url = match.group().rstrip(".,!?:;…")
            for marker in ("***", "**", "*", "~~"):
                if text.endswith(marker, 0, match.start()) and url.endswith(marker):
                    url = url[:-len(marker)]
                    break
            depth = 0
            for i, char in enumerate(url):
                if char == "(":
                    depth += 1
                elif char == ")":
                    if depth == 0:
                        url = url[:i]
                        break
                    depth -= 1
            self.urls[url] += 1
            url_spans.append((match.start(), match.start() + len(url)))
            for escape in re.finditer("%[a-fA-F0-9]{2}", url):
                directive = _PRINTF.match(url, escape.start())
                if directive and directive.end() > escape.end() and (
                        directive.end() == len(url) or not url[directive.end()].isalnum()):
                    continue  # A complete width directive such as /%02d also consumes a slot.
                masked = _hide(masked, match.start() + escape.start(), match.start() + escape.end())
        self._formats(masked, substitutions, plural_arg_num)
        for start, end in url_spans:
            self.literal = _hide(self.literal, start, end)
        try:
            self._markup(text)
        except (ValueError, ET.ParseError) as error:
            self.errors.append(("markup", str(error)))
        literal = self.literal
        for pattern in (_ENTITY, _CONTROL):
            literal = pattern.sub(lambda m: " " * len(m.group()), literal)
        literal, self.dates = _calendar_dates(literal, locale, counterpart)
        self.identifiers = Counter()
        for match in _IDENTIFIER.finditer(literal):
            token = match.group()
            # A dot-grouped amount (1.000.000,00) resembles a version number.
            if locale not in (None, "en-US") and re.fullmatch(r"[1-9]\d{0,2}(?:\.\d{3})+", token):
                continue
            self.identifiers[token] += 1
            literal = _hide(literal, *match.span())
        self.symbols.extend((*m.span(), m.group()) for m in _CURRENCY.finditer(literal))
        # A leading minus can precede the currency itself, as in -$9.99.
        prefixes = {end: start for start, end, symbol in self.symbols if symbol != "%"}

        def prefix_sign(index):
            preceding = self.display[:index].rstrip()
            start = prefixes.get(len(preceding))
            if start is not None:
                preceding = self.display[:start].rstrip()
            sign = preceding[-1:]
            return sign.replace("−", "-") if sign in ("-", "−", "+") else ""

        self.values = [(start, end, (*binding, prefix_sign(start))) for start, end, binding in self.values]
        self.signed_args = Counter(binding for _, _, binding in self.values if binding[-1])
        self.numbers = Counter()
        for match in _NUMBER.finditer(literal):
            value = _number(match.group(), locale)
            # A sign can be separated by a narrow space, including when
            # the currency follows the amount (− 9.99 USD).
            if not match.group().startswith(("-", "−", "+")):
                value = prefix_sign(match.start()) + value
            self.numbers[value] += 1
            self.values.append((*match.span(), ("number", value)))
        self.amounts = _amounts(self.display, self.values, self.symbols)
        self.currency = Counter(_CURRENCY.findall(literal))
        self.literal = _CURRENCY.sub(lambda m: " " * len(m.group()), literal)

    def _formats(self, text, substitutions, plural_arg_num):
        if _ICU.search(text):
            self.errors.append(("unsupported-icu", "ICU MessageFormat requires a separate parser"))
            self.literal = text
            return
        explicit = set()
        # Inside a substitution, Foundation starts implicit arguments at the
        # wrapper's count slot. Explicit %n$ references remain absolute.
        position = (plural_arg_num or 1) - 1
        types = {}

        def slot(index, kind):
            nonlocal position
            position += 1
            # Xcode inserts the catalog's argNum for an unnumbered %#@name@.
            # Ordinary implicit arguments still occupy their original positions.
            bound = (substitutions or {}).get(kind[2:-1]) if kind.startswith("#@") else None
            if bound is not None:
                if type(bound) is not int or bound < 1 or (index and int(index) != bound):
                    raise ValueError(f"{kind} conflicts with catalog argument {bound}")
                number = bound
            else:
                explicit.add(index is not None)
                number = int(index) if index is not None else position
            if types.setdefault(number, kind) != kind:
                raise ValueError(f"inconsistent types for argument {number}")
            return number

        pos = 0
        try:
            while match := _TOKEN.search(text, pos):
                start = match.start()
                pos = match.end()
                if named := _NAME.match(text, start):
                    self.names[named.group()] += 1
                    pos = named.end()
                    self.values.append((start, pos, ("name", named.group())))
                elif text.startswith("%%", start):
                    self.names["%%"] += 1
                    pos += 1
                    self.symbols.append((start, pos, "%"))
                elif text[start] != "%":
                    raise ValueError("unrecognized or unbalanced brace syntax")
                elif _literal_percent(text, start):
                    self.names["%"] += 1
                    self.symbols.append((start, pos, "%"))
                elif arg := (_RULE.match(text, start) or _PRINTF.match(text, start)):
                    fields = arg.groupdict()
                    kind = fields["type"]
                    if kind == "@" and "#" in fields["flags"]:
                        raise ValueError("malformed Apple substitution")
                    shape = [fields.get("flags", "")]
                    for key in ("width", "precision"):
                        part = fields.get(key) or ""
                        if "*" in part:
                            part = slot(fields[key[0] + "index"], "d")
                        shape.append(part)
                    number = slot(fields["index"], kind)
                    self.args[number, kind, tuple(shape)] += 1
                    pos = arg.end()
                    self.values.append((start, pos, ("arg", number)))
                elif pos < len(text) and (text[pos].isalnum() or text[pos] in "$*#@.+-"):
                    raise ValueError(f"unrecognized format at position {start}")
                else:
                    self.names["%"] += 1
                    self.symbols.append((start, pos, "%"))
                text = _hide(text, start, pos)
            if len(explicit) > 1:
                raise ValueError("mixed positional and implicit arguments")
            if self.args and self.names["%"]:
                raise ValueError("Escape literal percent signs as %% in a format string")
        except ValueError as error:
            self.errors.append(("placeholder", str(error)))
        self.literal = text

    def _markup(self, text):
        stack, labels = [], []
        pos = 0
        while match := _MARK.search(text, pos):
            start, pos = match.span()
            token = match.group()
            if token.startswith("<"):
                if self.literal[pos - 1:pos] == " ":
                    continue  # Markdown autolink
                tag = _TAG.match(text, start)
                if not tag:
                    raise ValueError("incomplete inline tag")
                pos = tag.end()
                value = tag.group()
                if re.fullmatch(r"<(?:br|hr)\s*>", value):
                    value = value[:-1] + "/>"
                self.tags.append(value)
                self.display = _hide(self.display, start, pos)
            elif token.startswith("\x60"):
                end = text.find(token, pos)
                if end < 0:
                    raise ValueError("unclosed inline code")
                pos = end + len(token)
                self.markdown[text[start:pos]] += 1
            elif token.endswith("[") and not token.startswith("\\"):
                labels.append((token, pos))
            elif token == "]":
                label = labels.pop() if labels else None
                if text[pos:pos + 1] == "(":
                    if label is None:
                        raise ValueError("missing link label")
                    end = _destination(text, pos)
                    marker, begin = label
                    self.markdown[marker, text[pos:end], blank(text[begin:start])] += 1
                    pos = end
            elif token[0] in "*_~":
                if self.literal[start] == " ":
                    continue
                before, after = text[start - 1:start], text[pos:pos + 1]
                if before.isalnum() and after.isalnum():
                    continue
                if stack and before.strip() and token.startswith(stack[-1]):
                    while stack and token.startswith(stack[-1]):
                        marker = stack.pop()
                        self.markdown[marker] += 1
                        token = token[len(marker):]
                    if token:
                        raise ValueError("unmatched closing emphasis")
                elif before.isalnum() and token.startswith("_"):
                    continue
                elif after.strip():
                    stack.append(token)
                elif before.strip() and stack:
                    raise ValueError("mismatched emphasis")
                self.display = _hide(self.display, start, pos)
            self.literal = _hide(self.literal, start, pos)
        if stack:
            raise ValueError("unclosed emphasis")
        if self.tags:
            # Validate case, attributes and nesting without parsing prose as XML.
            tags = "".join(self.tags).replace("&", "&amp;")
            ET.fromstring("<fragment>" + tags + "</fragment>")

    def width(self):
        return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1
                   for c in self.literal if not c.isspace() and not unicodedata.combining(c))

    def numeric_args(self):
        return Counter({arg: n for arg, n in self.args.items() if _NUMERIC.fullmatch(arg[1])})


def numeric_arguments(value: str) -> set:
    """Return Xcode's count candidates including literal flags, width and precision."""
    # xcstringstool infers a count only with an optional sign, static width
    # and a nonempty precision if present. Other printf flags still bind slots.
    return {(index, "".join(shape) + kind)
            for index, kind, shape in _Message(value, None).numeric_args()
            if all(isinstance(part, str) for part in shape)
            and re.fullmatch(r"[+-]?0*", shape[0]) and shape[2] != "."}


def single_count_type(value: str) -> Optional[str]:
    """Return a plain legacy table's unambiguous single numeric argument type."""
    message = _Message(value, None)
    if (message.errors or message.names.keys() - {"%", "%%"} or sum(message.args.values()) != 1):
        return None
    index, kind, shape = next(iter(message.args))
    if index == 1 and _NUMERIC.fullmatch(kind) and all(isinstance(part, str) for part in shape):
        return kind
    return None


def substitution_arguments(value: str, declared=None) -> dict:
    """Resolve each named plural's caller argument from the surrounding format."""
    positions = {}
    for index, kind, _ in _Message(value, None, declared).args:
        if kind.startswith("#@"):
            name = kind[2:-1]
            if positions.setdefault(name, index) != index:
                raise ValueError(f"Ambiguous plural argument for {name!r}")
    return positions


def _count_slots(args, index):
    """Isolate the bound count without treating other numbers as quantities."""
    return Counter({key: n for key, n in args.items() if index is None or key[0] == index})


def check_plural_source(value: str, other: str, plural_arg_num=None) -> list:
    """Compare displayed count arguments across source siblings, allowing spelled-out counts."""
    if not other or value == other:
        return []
    actual = _Message(value, None, plural_arg_num=plural_arg_num).numeric_args()
    expected = _Message(other, None, plural_arg_num=plural_arg_num).numeric_args()
    if actual and expected and actual != expected:
        if plural_arg_num is not None:
            left, right = _count_slots(actual, plural_arg_num), _count_slots(expected, plural_arg_num)
            if bool(left) != bool(right) and actual - left == expected - right:
                return []
        return [("source-plural-type", "blocker", "Numeric arguments disagree between source plural forms")]
    return []


def check_variant(value: str, format_type, optional_arg_num=None, *, other=None) -> list:
    """Check a plural branch against its numeric metadata. A count may be implicit."""
    if format_type is not None and not _NUMERIC.fullmatch(format_type):
        return [("plural-type", "blocker", f"Unsupported plural type {format_type!r}")]
    parsed = _Message(value, None, plural_arg_num=optional_arg_num)
    # A worded count can still show a name or folder number. For numbers,
    # require a sibling that proves which slots are separate from the count.
    if (optional_arg_num is not None and parsed.numeric_args()
            and not any(i == optional_arg_num for i, _, _ in parsed.args)):
        sibling = _Message(other or "", None, plural_arg_num=optional_arg_num).numeric_args()
        counts = _count_slots(sibling, optional_arg_num)
        if not counts or parsed.numeric_args() != sibling - counts:
            return [("plural-type", "blocker", f"Expected count at argument {optional_arg_num}")]
    for index, kind, _ in parsed.args:
        if optional_arg_num is not None and index != optional_arg_num:
            continue
        if format_type is None and not _NUMERIC.fullmatch(kind):
            return [("plural-type", "blocker", f"Expected numeric count, found %{kind}")]
        if format_type is not None and kind != format_type:
            return [("plural-type", "blocker", f"Expected %{format_type}, found %{kind}")]
    return []


def _optional_count(source, target, other, plural_arg_num):
    """Allow only a single numeric display difference, bound to existing evidence."""
    before = _count_slots(source.numeric_args(), plural_arg_num)
    after = _count_slots(target.numeric_args(), plural_arg_num)
    if (before and after) or source.args - before != target.args - after:
        return False
    args = after or before
    if sum(args.values()) != 1:
        return False
    _, _, shape = next(iter(args))
    if any(isinstance(part, int) for part in shape):
        return False  # Dynamic width or precision also consumes a caller argument.
    if not after:
        return True
    if not other:
        return False
    fallback = _Message(other, None, plural_arg_num=plural_arg_num)
    return not fallback.errors and after == _count_slots(fallback.numeric_args(), plural_arg_num)


def check(source: str, target: str, locale: str, *, plural: bool = False,
          source_locale=None, plural_other=None, plural_arg_num=None,
          source_substitutions=None, target_substitutions=None) -> list:
    """Compare decoded strings, binding catalog substitution names to their argNum values."""
    if not source or not target:
        return []
    a = _Message(source, source_locale, source_substitutions, target, plural_arg_num=plural_arg_num)
    issues = [("source-" + code, "blocker", reason) for code, reason in a.errors]
    same = source == target and source_substitutions == target_substitutions
    if same and (not (a.numbers or a.dates or a.identifiers) or source_locale in (None, locale)):
        return issues
    b = _Message(target, locale, target_substitutions, source, plural_arg_num=plural_arg_num)
    if not same:
        issues.extend((code, "blocker", reason) for code, reason in b.errors)
    if any(code in ("placeholder", "unsupported-icu") for code, _ in a.errors + b.errors):
        # A partial token mask would turn argument indexes and $ into prices.
        return issues
    if a.args != b.args:
        if plural and _optional_count(a, b, plural_other, plural_arg_num):
            issues.append(("plural-count", "warning", "Check whether the count should be shown in this branch"))
        else:
            issues.append(("placeholder", "blocker", "Argument index, type, multiplicity or formatting changed"))
    for name, category, reason in (
        ("names", "placeholder", "Named variables, brace style or percent escapes changed"),
        ("signed_args", "amount" if a.symbols or b.symbols else "number", "A sign attached to an argument changed"),
        ("tags", "markup", "Inline tags, nesting or attributes changed"),
        ("entities", "markup", "Character references changed"),
        ("markdown", "markdown", "Link target, emphasis or code changed"),
        ("controls", "escape", "Control characters or escapes changed"),
        ("urls", "url", "URL or email changed"),
        ("identifiers", "identifier", "Technical identifiers changed"),
        ("dates", "date", "Calendar date changed or is not in the expected regional order"),
        ("numbers", "number", "Numeric values changed"),
        ("currency", "currency", "Currency symbols or codes changed"),
    ):
        if getattr(a, name) != getattr(b, name):
            issues.append((category, "blocker", reason))
    if a.dates and a.dates == b.dates and not same:
        issues.append(("date", "warning", "Confirm date order, and rule out version identifiers"))
    if not any(issue[1] == "blocker" for issue in issues) and a.amounts != b.amounts:
        # A detached symbol can be intentional (e.g. markup enclosing the amount).
        level = "blocker" if sum(a.amounts.values()) == sum(b.amounts.values()) else "warning"
        issues.append(("amount", level, "A currency or percent sign moved to a different value. Verify the amount."))
    if not blank(a.literal) and blank(b.literal) and not (b.values or b.urls or b.identifiers or b.dates):
        issues.append(("empty", "blocker", "No visible translation remains outside the markup"))
    original, translated = a.width(), b.width()
    if translated >= max(14, original * 1.5) and original:
        issues.append(("overflow", "warning",
                       f"Approximate visible units grew from {original} to {translated}. Check the actual UI"))
    return issues


def pseudo(text: str) -> str:
    """Return a padded preview. Keep unsupported syntax completely untouched."""
    message = _Message(text, None)
    if message.errors:
        return text
    accents = str.maketrans("aeiouAEIOU", "äëïöüÄËÏÖÜ")
    visible = "".join(char.translate(accents) if literal.strip() else char
                      for char, literal in zip(text, message.literal))
    # Separate padding from a terminal URL to preserve its destination.
    return "⟦" + visible + " " + "·" * max(2, (message.width() + 2) // 3) + "⟧"
