"""Offline checks for decoded Apple strings, plus non-shipping pseudo previews."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from itertools import chain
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
_POSITION = r"%(?:(?P<index>[1-9][0-9]{0,6})\$)?"
_FORMAT = (
    r"(?P<flags>[-+ 0#']*)"
    r"(?P<width>[1-9][0-9]*|\*(?:(?P<windex>[1-9][0-9]{0,6})\$)?)?"
    r"(?P<precision>\.(?:[0-9]*|\*(?:(?P<pindex>[1-9][0-9]{0,6})\$)?))?"
    rf"(?P<type>{_INTEGER}|{_FLOAT}|l?[cs]|[CS@p])"
)
_PRINTF = re.compile(_POSITION + _FORMAT)
_CATALOG_PRINTF = re.compile(_POSITION + r"(?:\((?P<name>[\w .-]+)\))?" + _FORMAT)
_CATALOG_NAME = re.compile(_POSITION + r"\(")
# Only the subset exercised with xcstringstool compile and generate-symbols.
# %(price)*.2f remains literal. Plain %*.2f can still be consumed by printf.
_SYMBOL_FORMAT = re.compile(r"[+-]?[0-9]*(?:\.[0-9]+)?(?:l{0,2}[du]|l?f|g|@)")
_RULE = re.compile(_POSITION + r"(?P<type>#@[\w.-]+@)")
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


def validate_context(context):
    """Validate opt-in, per-key value constraints before checking any locale."""
    if "line_breaks" in context:
        rule = context["line_breaks"]
        if (not isinstance(rule, dict) or set(rule) != {"kind", "purpose"} or
                rule["kind"] not in ("required", "layout") or
                not isinstance(rule["purpose"], str) or blank(rule["purpose"])):
            raise ValueError("line_breaks needs kind required or layout and a specific purpose")
    roles = context.get("number_roles", {})
    if not isinstance(roles, dict):
        raise ValueError("number_roles must map role IDs to labels by profile")
    seen = set()
    for role, labels in roles.items():
        if not role.strip() or not isinstance(labels, dict) or not labels:
            raise ValueError(f"Invalid number_roles entry {role!r}")
        for profile, label in labels.items():
            if (not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", profile) or
                    not isinstance(label, str) or blank(label)):
                raise ValueError(f"Expected a profile and preceding label in number_roles for {role!r}")
            pair = profile, label.strip().casefold()
            if pair in seen:
                raise ValueError(f"Ambiguous number_roles label {label!r} for {profile}")
            seen.add(pair)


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
    while True:
        arg = _PRINTF.match(text, start)
        if not arg:
            char = text[start + 1:start + 2]
            return not char or (not char.isalnum() and char not in "%$(#@{")
        # In "20% off" and "20 % d’économie" the apparent conversion starts
        # a word. In "Sensor 1 % d °C" Foundation consumes an integer.
        if (arg["index"] or not arg["flags"].isspace() or not arg["type"].isalpha()
                or arg["width"] or arg["precision"]):
            return False
        end = arg.end()
        after = text[end:end + 1]
        if after.isalpha() or (after in ("'", "’") and text[end + 1:end + 2].isalpha()):
            return True
        if arg["type"] not in ("to", "a", "e", "o") or not after.isspace():
            return False
        # A second literal percentage permits spacing in "40 % a 20 %".
        # Inspect its sign too, since "20%%" and "20%lld" can be formats.
        following = text[end:].lstrip()
        number = _NUMBER.match(following)
        tail = following[number.end():].lstrip() if number else ""
        if not tail.startswith("%"):
            # A tight percentage can also precede prose such as "10% a year".
            return arg["type"] != "to" and text[start - 1].isdigit() and following[:1].isalnum()
        start = len(text) - len(tail)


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


def _label_hint(name):
    """Approximate common Swift label collisions without changing the catalog binding."""
    first, *rest = re.split("[ ._-]+", name.strip(" .-"))
    label = first.lower() if first.isupper() else first[:1].lower() + first[1:]
    return label + "".join(word.capitalize() if word.isupper() else word[:1].upper() + word[1:] for word in rest)


@dataclass(frozen=True)
class _Argument:
    """Keep the original token for diagnostics, compare by its effective binding."""
    number: int
    kind: str
    shape: tuple
    name: Optional[str]
    raw: str = field(compare=False)
    span: tuple = field(compare=False)


class _BindingConflict(ValueError):
    """The same Swift parameter has incompatible uses in one catalog string."""


class _Message:
    def __init__(self, text, locale, substitutions=None, counterpart="", *, plural_arg_num=None, catalog=False):
        self.errors = []
        self.binding_error = None
        self.warnings = []
        self.tokens = []
        self.values = []
        self.symbols = []
        self.names = Counter()
        self.markdown = Counter()
        self.tags = []
        self.text = text
        self.display = text
        self.controls = _CONTROL.findall(text)
        self.entities = Counter(_ENTITY.findall(text))
        self.urls = Counter()
        # URI escapes are distinct from printf arguments, but an embedded
        # %@ still binds an argument and can change the order of later ones.
        url_spans, ambiguous = [], []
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
            printf = _CATALOG_PRINTF if catalog else _PRINTF
            for escape in re.finditer("%%|%[a-fA-F0-9]{2}", url):
                if escape.group() == "%%":
                    continue  # Leave both signs of %%20 for the format parser.
                directive = _RULE.match(url, escape.start()) or printf.match(url, escape.start())
                if directive:
                    suffix = url[directive.end():directive.end() + 1]
                    if directive["index"] or (directive.end() > escape.end() and not suffix.isalnum()):
                        continue  # /%02d and /%10$(amount)lld both consume a slot.
                    if catalog:
                        ambiguous.append((match.start() + escape.start(), directive.group()))
                masked = _hide(masked, match.start() + escape.start(), match.start() + escape.end())
        if ambiguous:
            # A static URL may contain %20discount. With another format
            # argument Xcode also consumes %20d, shifting all later slots.
            remaining = masked.replace("%%", "  ")
            if (_RULE.search(remaining) or any(not _literal_percent(remaining, m.start())
                                               for m in _CATALOG_PRINTF.finditer(remaining))):
                self.warnings.append(("format-context", "warning", f"URL escape at {ambiguous[0][0]} overlaps "
                                      "a format. Verify Swift parameters and %% escaping at the caller"))
                for start, raw in ambiguous:
                    if _SYMBOL_FORMAT.fullmatch(raw[1:]):
                        masked = masked[:start] + text[start:start + 3] + masked[start + 3:]
        self._formats(masked, substitutions, plural_arg_num, catalog)
        self.args = Counter(self.tokens)
        for start, end in url_spans:
            self.literal = _hide(self.literal, start, end)
        try:
            self._markup(text)
        except (ValueError, ET.ParseError) as error:
            self.errors.append(("markup", str(error)))
        literal = self.literal
        for pattern in (_ENTITY, _CONTROL):
            literal = pattern.sub(lambda m: " " * len(m.group()), literal)
        self.visible = literal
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

    def _formats(self, text, substitutions, plural_arg_num, catalog):
        if _ICU.search(text):
            self.errors.append(("unsupported-icu", "ICU MessageFormat requires a separate parser"))
            self.literal = text
            return
        explicit = set()
        # Inside a substitution, Foundation starts implicit arguments at the
        # wrapper's count slot. Explicit %n$ references remain absolute.
        position = (plural_arg_num or 1) - 1
        types = {}
        named_slots = {}
        printf = _CATALOG_PRINTF if catalog else _PRINTF

        def slot(index, kind, name=None):
            nonlocal position
            position += 1
            # Xcode inserts the catalog's argNum for an unnumbered %#@name@.
            # Ordinary implicit arguments still occupy their original positions.
            bound = (substitutions or {}).get(kind[2:-1]) if kind.startswith("#@") else None
            if bound is not None:
                if type(bound) is not int or bound < 1 or (index and int(index) != bound):
                    raise _BindingConflict(f"{kind} conflicts with catalog argument {bound}")
                number = bound
            else:
                explicit.add(index is not None)
                number = int(index) if index is not None else position
            if types.setdefault(number, (kind, name)) != (kind, name):
                raise _BindingConflict(f"inconsistent type or name at argument {number}: "
                                       f"{types[number]!r} vs {(kind, name)!r}")
            if name and named_slots.setdefault(name, number) != number:
                raise _BindingConflict(f"catalog name {name!r} bound to both arguments {named_slots[name]} and {number}")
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
                elif arg := (_RULE.match(text, start) or printf.match(text, start)):
                    fields = arg.groupdict()
                    kind = fields["type"]
                    name = fields.get("name")
                    if name and (not re.search(r"\w", name) or
                                 not _SYMBOL_FORMAT.fullmatch(text[arg.end("name") + 1:arg.end()])):
                        raise ValueError(f"unsupported named catalog format {arg.group()!r}. Check generated symbols")
                    if arg.group() == "% to" and text[:start].rstrip()[-1:].isdigit():
                        self.warnings.append(("percent-context", "warning",
                                              f"Ambiguous '% to' at {start}. Verify a static label or the caller's "
                                              "printf argument list and escaping"))
                    if kind == "@" and "#" in fields["flags"]:
                        raise ValueError("malformed Apple substitution")
                    shape = [fields.get("flags", "")]
                    for key in ("width", "precision"):
                        part = fields.get(key) or ""
                        if "*" in part:
                            part = slot(fields[key[0] + "index"], "d")
                        shape.append(part)
                    number = slot(fields["index"], kind, name)
                    self.tokens.append(_Argument(number, kind, tuple(shape), name, arg.group(), arg.span()))
                    pos = arg.end()
                    self.values.append((start, pos, ("arg", number)))
                elif catalog and _CATALOG_NAME.match(text, start):
                    raise ValueError("unrecognized named catalog format. Check literal text and generated symbols")
                elif pos < len(text) and (text[pos].isalnum() or text[pos] in "$*#@.+-"):
                    raise ValueError("unrecognized format")
                else:
                    self.names["%"] += 1
                    self.symbols.append((start, pos, "%"))
                text = _hide(text, start, pos)
        except ValueError as error:
            reason = f"{error} at position {start} near {text[start:start + 32]!r}"
            if isinstance(error, _BindingConflict):
                self.binding_error = reason
            self.errors.append(("placeholder", reason))
        if len(explicit) > 1:
            self.errors.append(("placeholder", "mixed positional and implicit arguments. Number all arguments, "
                                "including dynamic widths and precisions"))
        if self.tokens and self.names["%"]:
            self.errors.append(("placeholder", "Escape literal percent signs as %% in a format string. "
                                "Confirm the caller's format arguments or static text"))
        if named_slots and not self.errors:
            dynamic = any(isinstance(part, int) for token in self.tokens for part in token.shape)
            if dynamic or (plural_arg_num is None and max(types) != len(types)):
                self.warnings.append(("format-context", "warning", "Check the generated Swift signature against "
                                      "the printf caller. Dynamic formats or skipped positions may differ"))
            if len(named_slots) > 1:
                labels = {}
                for name in named_slots:
                    prior = labels.setdefault(_label_hint(name), name)
                    if prior != name:
                        self.warnings.append(("format-context", "warning", "Check generated Swift symbols. "
                                              f"{prior!r} and {name!r} may produce the same argument label"))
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
        return Counter({arg: n for arg, n in self.args.items() if _NUMERIC.fullmatch(arg.kind)})


def catalog_binding_error(value, substitutions=None):
    """Check unfiltered Swift parameter identities without treating prose as a format error."""
    if not substitutions and value.count("%") < 2:
        return None
    return _Message(value, None, substitutions, catalog=True).binding_error


def numeric_arguments(value: str, *, catalog=False) -> set:
    """Return Xcode's count candidates including literal flags, width and precision."""
    # xcstringstool infers a count only with an optional sign, static width
    # and a nonempty precision if present. Other printf flags still bind slots.
    return {(arg.number, "".join(arg.shape) + arg.kind)
            for arg in _Message(value, None, catalog=catalog).numeric_args()
            if all(isinstance(part, str) for part in arg.shape)
            and re.fullmatch(r"[+-]?0*", arg.shape[0]) and arg.shape[2] != "."}


def displayed_count_type(value: str, arg_num: int) -> Optional[str]:
    """Return the conversion at a catalog substitution's slot, if the branch displays it."""
    parsed = _Message(value, None, plural_arg_num=arg_num, catalog=True)
    return next((arg.kind for arg in parsed.args if arg.number == arg_num), None)


def single_count_type(value: str) -> Optional[str]:
    """Return a plain legacy table's unambiguous single numeric argument type."""
    message = _Message(value, None)
    if (message.errors or message.names.keys() - {"%", "%%"} or sum(message.args.values()) != 1):
        return None
    arg = message.tokens[0]
    if arg.number == 1 and _NUMERIC.fullmatch(arg.kind) and all(isinstance(part, str) for part in arg.shape):
        return arg.kind
    return None


def substitution_arguments(value: str, declared=None, *, catalog=False) -> dict:
    """Resolve each named plural's caller argument from the surrounding format."""
    positions = {}
    for arg in _Message(value, None, declared, catalog=catalog).args:
        if arg.kind.startswith("#@"):
            name = arg.kind[2:-1]
            if positions.setdefault(name, arg.number) != arg.number:
                raise ValueError(f"Ambiguous plural argument for {name!r}")
    return positions


def _count_slots(args, index):
    """Isolate the bound count without treating other numbers as quantities."""
    return Counter({arg: n for arg, n in args.items() if index is None or arg.number == index})


def check_plural_source(value: str, other: Optional[str], plural_arg_num=None, *, catalog=False, siblings=()) -> list:
    """Compare displayed counts and the Swift argument bindings shared by catalog forms."""
    branch = _Message(value, None, plural_arg_num=plural_arg_num, catalog=catalog)
    if catalog:
        # A conflicting second use stops tokenization. Never infer a valid
        # signature from the arguments seen before that error.
        for code, reason in branch.errors:
            if code == "placeholder":
                return [("source-placeholder", "blocker", reason)]
    reference = None
    if other and value != other:
        reference = _Message(other, None, plural_arg_num=plural_arg_num, catalog=catalog)
    if catalog and branch.args:
        # A worded singular or a wrapper may omit arguments altogether. Where
        # they do appear, one name and type must identify the same caller slot.
        # A %#@rule@ selects the plural instead of displaying its argument.
        slots = {arg.number: arg for arg in branch.args}
        names = {arg.name: arg for arg in branch.args if arg.name}
        related = (_Message(text, None, bindings, plural_arg_num=index, catalog=True)
                   for text, index, bindings in siblings)
        for sibling in chain((reference,) if reference else (), related):
            for arg in sibling.args:
                if arg.kind.startswith("#@"):
                    continue
                current = slots.get(arg.number) or names.get(arg.name)
                if current and (current.number, current.kind, current.name) != (arg.number, arg.kind, arg.name):
                    diff = _argument_diff(Counter({arg: sibling.args[arg]}), Counter({current: branch.args[current]}))
                    return [("source-plural-type", "blocker", "Inconsistent catalog arguments. " + diff)]
    if not reference:
        return []
    actual, expected = branch.numeric_args(), reference.numeric_args()
    if actual and expected and actual != expected:
        if plural_arg_num is not None:
            left, right = _count_slots(actual, plural_arg_num), _count_slots(expected, plural_arg_num)
            if actual - left == expected - right:
                if bool(left) != bool(right):
                    return []
                # Xcode can display a declared count with different padding in
                # each form. The catalog reader checks inferred formats, and
                # each translation must still match its own source exactly.
                if (catalog and sum(left.values()) == sum(right.values()) == 1
                        and all(isinstance(part, str) for arg in left | right for part in arg.shape)):
                    return []
        return [("source-plural-type", "blocker", "Source plural forms: " + _argument_diff(expected, actual))]
    return []


def check_variant(value: str, format_type, optional_arg_num=None, *, other=None, catalog=False) -> list:
    """Check a plural branch against its numeric metadata. A count may be implicit."""
    if format_type is not None and not _NUMERIC.fullmatch(format_type):
        return [("plural-type", "blocker", f"Unsupported plural type {format_type!r}")]
    parsed = _Message(value, None, plural_arg_num=optional_arg_num, catalog=catalog)
    # A worded count can still show a name or folder number. For numbers,
    # require a sibling that proves which slots are separate from the count.
    if (optional_arg_num is not None and parsed.numeric_args()
            and not any(arg.number == optional_arg_num for arg in parsed.args)):
        sibling = _Message(other or "", None, plural_arg_num=optional_arg_num, catalog=catalog).numeric_args()
        counts = _count_slots(sibling, optional_arg_num)
        if not counts or parsed.numeric_args() != sibling - counts:
            return [("plural-type", "blocker", f"Expected count at argument {optional_arg_num}")]
    for arg in parsed.args:
        if optional_arg_num is not None and arg.number != optional_arg_num:
            continue
        if format_type is None and not _NUMERIC.fullmatch(arg.kind):
            return [("plural-type", "blocker", f"Expected numeric count, found {arg.raw} at {arg.span[0]}")]
        if format_type is not None and arg.kind != format_type:
            return [("plural-type", "blocker", f"Expected %{format_type}, found {arg.raw} at {arg.span[0]}")]
    return []


def _optional_count(source, target, other, plural_arg_num, catalog):
    """Allow only a single numeric display difference, bound to existing evidence."""
    before = _count_slots(source.numeric_args(), plural_arg_num)
    after = _count_slots(target.numeric_args(), plural_arg_num)
    if (before and after) or source.args - before != target.args - after:
        return False
    args = after or before
    if sum(args.values()) != 1:
        return False
    if any(isinstance(part, int) for part in next(iter(args)).shape):
        return False  # Dynamic width or precision also consumes a caller argument.
    if not after:
        return True
    if not other:
        return False
    fallback = _Message(other, None, plural_arg_num=plural_arg_num, catalog=catalog)
    return not fallback.errors and after == _count_slots(fallback.numeric_args(), plural_arg_num)


def _argument_diff(expected, actual):
    def describe(args, other):
        return ", ".join(f"{arg.raw!r} at {arg.span[0]} (argument {arg.number}, uses {count})"
                         for arg, count in args.items() if count != other[arg]) or "none"

    return f"Expected {describe(expected, actual)}. Found {describe(actual, expected)}"


def _fragment(message, span=None):
    """Positions refer to decoded text, before markup and placeholders were masked."""
    if span is None:
        return f"{message.text[:48]!r}"
    start, end = span
    return f"{message.text[max(0, start - 18):end + 18]!r} at {start}"


def _number_diff(a, b, arguments):
    def location(message, other):
        if arguments:
            changed = {arg[:2] for arg in (a.signed_args - b.signed_args) | (b.signed_args - a.signed_args)}
        else:
            changed = {("number", value) for value in message.numbers - other.numbers}
        for start, end, value in message.values:
            if value[:2] in changed:
                return _fragment(message, (start, end))
        return _fragment(message)

    signs = arguments or any(value.startswith(("+", "-"))
                             for value in (a.numbers - b.numbers) | (b.numbers - a.numbers))
    reason = ("Check the sign attached to the value" if signs else
              "Numeric values changed. Verify equivalence, including digits versus words")
    return f"{reason}. Source {location(a, b)}, translation {location(b, a)}"


def _symbol_diff(a, b, name):
    def location(message, other):
        diff = getattr(message, name) - getattr(other, name)
        for start, end, _ in message.symbols:
            if message.text[start:end] in diff:
                return _fragment(message, (start, end))
        for start, end, value in message.values:
            if (value[0] == "name" and value[1] in diff) or (name == "amounts" and any(v == value for _, v in diff)):
                return _fragment(message, (start, end))
        return _fragment(message)

    return f"Source {location(a, b)}, translation {location(b, a)}"


def _bind_roles(message, locale, roles, source=False):
    """Bind only declared labels immediately preceding a value, with optional currency."""
    bound, issues = {}, []
    for role, labels in roles.items():
        if locale not in labels:
            continue
        label = labels[locale].strip()
        prefix = re.compile(r"(?<!\w)" + re.escape(label) + r"\s*(?:[:=]\s*)?(?:[-+−]\s*)?"
                            r"(?:(?:" + _CURRENCY.pattern + r")\s*)?\Z", re.I)
        matches = [(binding, _fragment(message, (start, end))) for start, end, binding in message.values
                   if prefix.search(message.display, 0, start)]
        if len(matches) == 1:
            bound[role] = matches[0]
        else:
            code = "source-number-role" if source else "number-role"
            issues.append((code, "blocker", f"Expected one value after {label!r} for {role!r}, "
                           f"found {len(matches)} in {_fragment(message)}"))
    return bound, issues


def _role_checks(a, b, locale, roles, original):
    bindings, issues = _bind_roles(b, locale, roles)
    for role, (before, left) in original.items():
        if role in bindings and before != bindings[role][0]:
            issues.append(("number-role", "blocker", f"Value for {role!r} changed from {left} to {bindings[role][1]}"))

    if issues or a.numbers != b.numbers or len(a.numbers) < 2:
        return issues
    # A changed sequence can be valid. Without confirmed labels there is no
    # basis for assigning the first number to a price, reward or other role.
    def numbers(message):
        return [(v, (start, end)) for start, end, v in message.values if v[0] == "number"]

    left, right = numbers(a), numbers(b)
    covered = Counter(original[r][0] for r in original.keys() & bindings.keys())
    if Counter(value for value, _ in left) - covered:
        for (before, source_span), (after, target_span) in zip(left, right):
            if before != after:
                issues.append(("number-role", "warning", "Number order changed. Verify each value's role in "
                               f"{_fragment(a, source_span)} and {_fragment(b, target_span)}"))
                break
    return issues


def _control_checks(a, b, rule):
    def layout(message):
        lines = [bool(line.strip()) for line in message.text.split("\n")]
        positions = Counter((value, message.text.count("\n", 0, start)) for start, _, value in message.values)
        return lines, positions

    if a.controls == b.controls:
        if "\n" not in a.controls:
            return []
        left, right = layout(a), layout(b)
        # A value change alone isn't a line break change. Compare placement
        # only when the same set of values is available on both sides.
        if left[0] == right[0] and (left[1] == right[1] or
                Counter(v for _, _, v in a.values) != Counter(v for _, _, v in b.values)):
            return []
    # A per-key layout note can relax only a decoded LF. Retain the strict
    # check for CRLF, escaped text, direction controls and mixed sequences.
    only_lf = set(a.controls + b.controls) == {"\n"}
    level = "warning" if only_lf and rule.get("kind") == "layout" else "blocker"
    purpose = rule.get("purpose", "Confirm the caller's required line breaks") if only_lf else "Preserve controls"
    index = next((i for i, pair in enumerate(zip(a.controls, b.controls)) if pair[0] != pair[1]),
                 min(len(a.controls), len(b.controls)) if a.controls != b.controls else 0)

    def location(message):
        match = next((m for i, m in enumerate(_CONTROL.finditer(message.text)) if i == index), None)
        return _fragment(message, match.span() if match else None)

    return [("escape", level, f"Control or line break changed. {purpose}. Source {location(a)}, "
             f"translation {location(b)}")]


def check(source: str, target: str, locale: str, *, plural: bool = False,
          source_locale=None, plural_other=None, plural_arg_num=None,
          source_substitutions=None, target_substitutions=None, catalog=False, context=None) -> list:
    """Compare decoded strings, binding catalog substitution names to their argNum values."""
    if not source or not target:
        return []
    a = _Message(source, source_locale, source_substitutions, target, plural_arg_num=plural_arg_num, catalog=catalog)
    issues = [("source-" + code, "blocker", reason) for code, reason in a.errors]
    issues.extend(("source-" + code, severity, reason) for code, severity, reason in a.warnings)
    context = context or {}
    roles = context.get("number_roles", {})
    source_roles, problems = _bind_roles(a, source_locale, roles, source=True)
    issues.extend(problems)
    same = source == target and source_substitutions == target_substitutions
    if same and (not (a.numbers or a.dates or a.identifiers or roles) or source_locale in (None, locale)):
        return issues
    b = _Message(target, locale, target_substitutions, source, plural_arg_num=plural_arg_num, catalog=catalog)
    if not same:
        issues.extend((code, "blocker", reason) for code, reason in b.errors)
        issues.extend(b.warnings)
    if any(code in ("placeholder", "unsupported-icu") for code, _ in a.errors + b.errors):
        # A partial token mask would turn argument indexes and $ into prices.
        return issues
    if a.args != b.args:
        if plural and _optional_count(a, b, plural_other, plural_arg_num, catalog):
            issues.append(("plural-count", "warning", "Check whether the count should be shown in this branch"))
        else:
            issues.append(("placeholder", "blocker", _argument_diff(a.args, b.args)))
    for name, category, reason in (
        ("names", "placeholder", "Named variables, brace style or percent escapes changed"),
        ("tags", "markup", "Inline tags, nesting or attributes changed"),
        ("entities", "markup", "Character references changed"),
        ("markdown", "markdown", "Link target, emphasis or code changed"),
        ("urls", "url", "URL or email changed"),
        ("identifiers", "identifier", "Technical identifiers changed"),
        ("dates", "date", "Calendar date changed or is not in the expected regional order"),
        ("currency", "currency", "Currency symbols or codes changed"),
    ):
        if getattr(a, name) != getattr(b, name):
            if name in ("names", "currency"):
                reason += ". " + _symbol_diff(a, b, name)
            issues.append((category, "blocker", reason))
    if a.signed_args != b.signed_args:
        issues.append(("amount" if a.symbols or b.symbols else "number", "blocker", _number_diff(a, b, True)))
    if a.numbers != b.numbers:
        issues.append(("number", "blocker", _number_diff(a, b, False)))
    if roles or len(a.numbers) > 1:
        issues.extend(_role_checks(a, b, locale, roles, source_roles))
    if a.controls or b.controls:
        issues.extend(_control_checks(a, b, context.get("line_breaks", {})))
    if a.dates and a.dates == b.dates and not same:
        issues.append(("date", "warning", "Confirm date order, and rule out version identifiers"))
    if not any(issue[1] == "blocker" for issue in issues) and a.amounts != b.amounts:
        # A detached symbol can be intentional (e.g. markup enclosing the amount).
        level = "blocker" if sum(a.amounts.values()) == sum(b.amounts.values()) else "warning"
        issues.append(("amount", level, "A currency or percent sign moved. " + _symbol_diff(a, b, "amounts")))
    if not blank(a.literal) and blank(b.literal) and not (b.values or b.urls or b.identifiers or b.dates):
        issues.append(("empty", "blocker", "No visible translation remains outside the markup"))
    original, translated = a.width(), b.width()
    if translated >= max(14, original * 1.5) and original:
        issues.append(("overflow", "warning",
                       f"Approximate visible units grew from {original} to {translated}. Check the actual UI"))
    return issues


def visible_text(value: str, *, catalog=False) -> str:
    """Return copy with protected syntax replaced by spaces at the same offsets."""
    return _Message(value, None, catalog=catalog).visible


def argument_names(value: str, *, catalog=False) -> set:
    """Identify parameter keys that may also be words such as author or reviewer."""
    message = _Message(value, None, catalog=catalog)
    names = {arg.name for arg in message.tokens if arg.name}
    names.update(arg.kind[2:-1] for arg in message.tokens if arg.kind.startswith("#@"))
    names.update(token.strip("$%{}") for token in message.names if "{" in token)
    return names


def has_words(value: str, *, catalog=False) -> bool:
    """Look for visible letters after stripping placeholders and protected spans."""
    return any(c.isalpha() for c in visible_text(value, catalog=catalog))


def pseudo(text: str, *, catalog=False, source_substitutions=None, plural_arg_num=None) -> str:
    """Return a padded preview. Keep unsupported syntax completely untouched."""
    message = _Message(text, None, source_substitutions, plural_arg_num=plural_arg_num, catalog=catalog)
    if message.errors:
        return text
    accents = str.maketrans("aeiouAEIOU", "äëïöüÄËÏÖÜ")
    visible = "".join(char.translate(accents) if literal.strip() else char
                      for char, literal in zip(text, message.literal))
    # Separate padding from a terminal URL to preserve its destination.
    return "⟦" + visible + " " + "·" * max(2, (message.width() + 2) // 3) + "⟧"
