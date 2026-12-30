"""Lossless Apple localization readers. The caller owns discovery and writes."""

import codecs
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple
from xml.parsers import expat
from xml.sax.saxutils import escape

import checks

# Locale and table key stay separate from the path through a variation tree.
Identity = Tuple[str, str, Tuple[str, ...]]
CATEGORIES = {"zero", "one", "two", "few", "many", "other"}
SUPPORTED_DEVICES = {"iphone", "ipad", "ipod", "mac", "appletv", "applewatch", "applevision", "other"}


class CatalogError(ValueError):
    """A malformed localization invalidates coverage of the whole catalog."""

    def __init__(self, locale, key, variant, reason):
        self.locale, self.key, self.variant = locale, key, variant
        self.reason = reason
        location = " / ".join((locale, key, *variant))
        super().__init__(f"{location}: {reason}")


@dataclass(frozen=True)
class Leaf:
    """One localizable value with its source and formatting constraints."""

    value: str
    comment: Optional[str] = None
    state: Optional[str] = None
    value_type: Optional[str] = None
    arg_num: Optional[int] = None
    implicit: bool = False
    translatable: bool = True
    stale: bool = False
    substitution_args: Optional[Dict[str, int]] = None


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _language(name):
    _require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z]{2,8}(?:[-_][a-zA-Z0-9]{1,8})*", name),
             f"Invalid Apple locale {name!r}")
    return name


def _value_type(value):
    _require(isinstance(value, str) and re.fullmatch(r"(?:hh?|ll?|[jztq])?[diuoxX]|[DOU]|[lL]?[fFeEgGaA]", value),
             f"Unsupported numeric format specifier {value!r}. Expected a bare type such as 'lld'.")
    return value


def _references(text, names, declared=None):
    # A literal %% consumes both signs, even immediately before a reference.
    found = {m[1] for m in re.finditer(r"%%|%(?:[1-9][0-9]*\$)?#@([^@]+)@", text) if m[1]}
    _require(found == set(names), f"Substitution references {sorted(found)} do not match {sorted(names)}")
    if not found or found == set(declared or {}):
        return declared or {}
    positions = checks.substitution_arguments(text, declared, catalog=declared is not None)
    _require(found == positions.keys(), f"Cannot determine substitution arguments for {sorted(found)}")
    return positions


def _encoding(raw):
    for bom, encoding in ((codecs.BOM_UTF8, "utf-8"), (codecs.BOM_UTF16_LE, "utf-16-le"),
                          (codecs.BOM_UTF16_BE, "utf-16-be")):
        if raw.startswith(bom):
            return bom, encoding
    return b"", "utf-8"


def parse(path: Path, raw: bytes, *, allow_format_repairs=False):
    """Parse bytes without reading the path. Inventory can expose conflicting formats for repair."""
    bom, encoding = _encoding(raw)
    text = raw[len(bom):].decode(encoding)
    if path.suffix == ".xcstrings":
        _require(encoding == "utf-8", "Expected a UTF-8 string catalog")
        kind = _Catalog
    elif path.suffix in (".strings", ".stringsdict"):
        kind = _XML if path.suffix == ".stringsdict" or text.lstrip().startswith("<") else _Strings
    else:
        raise ValueError(f"Unsupported resource {path}")
    doc = kind()
    doc.path, doc.bom, doc.encoding = path, bom, encoding
    doc.text = text
    doc.newline = "\r\n" if "\r\n" in text else "\n"
    if kind is not _Catalog:
        folders = [d.stem for d in path.parents if d.suffix == ".lproj"]
        _require(len(folders) == 1, f"Expected one .lproj folder for {path}")
        doc.locale = _language(folders[0])
    try:
        doc.read()
    except (RecursionError, expat.ExpatError) as exc:
        raise ValueError(f"Invalid {path}: {exc}") from exc
    if kind is _Catalog and doc.format_conflicts and not allow_format_repairs:
        raise next(iter(doc.format_conflicts.values()))
    return doc


class _Document:
    source_language = None

    def __init__(self):
        self.entries: Dict[Identity, Leaf] = {}
        self.spans = {}

    def add(self, identity, leaf, span):
        _require(identity not in self.entries, f"Duplicate key {identity!r}")
        self.entries[identity] = leaf
        self.spans[identity] = span

    def replacement(self, identity, value):
        return (*self.spans[identity], self.quote(value))

    def supports_insertion(self, key, variant):
        """Check static insertion limits. Related edits still need combined preflight."""
        return True

    def render(self, changes: Dict[Identity, str]) -> bytes:
        """Return patched bytes, checking that only the requested leaves changed."""
        edits, missing = [], {}
        for identity, value in changes.items():
            _require(isinstance(value, str) and "\x00" not in value, "Invalid replacement string")
            old = self.entries.get(identity)
            if old is None:
                missing[identity] = value
                continue
            _require(old.translatable and not old.stale and not old.implicit,
                     f"Cannot edit protected key {identity!r}")
            if old.value != value:
                edits.append(self.replacement(identity, value))
        edits.extend(self.insertions(missing))

        # Build once in source order. Repeated string splices become quadratic.
        parts = []
        offset = 0
        for start, end, replacement in sorted(edits):
            _require(start >= offset, "Overlapping localization edits")
            parts.extend((self.text[offset:start], replacement))
            offset = end
        parts.append(self.text[offset:])
        raw = self.bom + "".join(parts).encode(self.encoding)
        if edits:
            after = parse(self.path, raw).entries
            _require(after.keys() == self.entries.keys() | missing.keys(), "Key set changed unexpectedly")
            for identity, leaf in after.items():
                if identity in changes:
                    _require(leaf.value == changes[identity], f"Failed to encode {identity!r}")
                else:
                    _require(leaf == self.entries[identity], f"Unexpected change to {identity!r}")
        return raw


class _Strings(_Document):
    # Only the quoted OpenStep form. Never infer values from a partial match.
    # Apple ends a line comment at either Unicode separator too. Other Unicode
    # spaces such as NBSP are valid inside a string, but not between tokens.
    token = re.compile(r'[ \t-\r\u2028\u2029]+|/\*.*?\*/|//[^\r\n\u2028\u2029]*|"(?:[^"\\]|\\.)*"|[=;]', re.S)
    escapes = dict(zip('abfnrtv"\\', '\a\b\f\n\r\t\v"\\'))

    @classmethod
    def quote(cls, value):
        encode = {v: "\\" + k for k, v in cls.escapes.items()}
        return '"' + "".join(encode.get(c, c) for c in value) + '"'

    @classmethod
    def unquote(cls, value):
        def decode(match):
            code = match[1]
            if code.startswith("U") and len(code) == 5:
                return chr(int(code[1:], 16))
            if code.isdigit() and int(code, 8) < 128:
                return chr(int(code, 8))
            if code in ("'", "?", "\r", "\n", "/"):
                return code
            if code not in cls.escapes:
                raise ValueError(f"Unsupported .strings escape \\{code}")
            return cls.escapes[code]

        result = re.sub(r"\\(U[0-9a-fA-F]{4}|[0-7]{1,3}|.)", decode, value[1:-1], flags=re.S)
        # \Uhhhh denotes a UTF-16 code unit, including a possible surrogate pair.
        return result.encode("utf-16-le", "surrogatepass").decode("utf-16-le")

    def read(self):
        comments, offset, stage = [], 0, 0
        while offset < len(self.text):
            match = self.token.match(self.text, offset)
            _require(match, f"Invalid .strings syntax at character {offset}")
            token, offset = match[0], match.end()
            if token.isspace():
                continue
            if token.startswith("/"):
                if not stage:
                    comments.append((token[2:-2] if token.startswith("/*") else token[2:]).strip())
                continue
            expected = ('"', "=", '"', ";")[stage]
            _require(token[0] == expected, f"Invalid .strings entry at character {match.start()}")
            if stage == 0:
                key = self.unquote(token)
            elif stage == 2:
                self.add((self.locale, key, ()), Leaf(self.unquote(token), "\n".join(comments) or None),
                         match.span())
                comments.clear()
            stage = (stage + 1) % 4
        _require(stage == 0, "Incomplete .strings entry")

    def insertions(self, missing):
        if not missing:
            return []
        rows = []
        for (locale, key, variant), value in sorted(missing.items()):
            _require(locale == self.locale and not variant, f"Invalid .strings destination for {key!r}")
            rows.append(f"{self.quote(key)} = {self.quote(value)};")
        prefix = self.newline if self.text and not self.text.endswith(("\r", "\n")) else ""
        return [(len(self.text), len(self.text), prefix + self.newline.join(rows) + self.newline)]


def _plist(text, encoding):
    """Parse XML dictionaries, keeping string token ranges and leading key comments."""
    from xml.etree.ElementTree import TreeBuilder

    parser, builder = expat.ParserCreate(), TreeBuilder()
    comments, notes, spans = [], {}, {}
    encoded = text.encode("utf-8")
    byte = char = 0

    def position():
        # Expat gives UTF-8 offsets for str input regardless of the file encoding.
        nonlocal byte, char
        end = parser.CurrentByteIndex
        char += len(encoded[byte:end].decode("utf-8"))
        byte = end
        return char

    def start(tag, attrs):
        _require(tag in ("plist", "dict", "key", "string"), f"Unsupported plist tag {tag}")
        _require(not attrs or (tag == "plist" and attrs == {"version": "1.0"}),
                 f"Unsupported attributes on <{tag}>")
        node = builder.start(tag, attrs)
        if tag == "key":
            notes[node] = "\n".join(comments) or None
        elif tag == "string":
            spans[node] = position()
        comments.clear()

    def end(tag):
        node = builder.end(tag)
        if tag == "string":
            left = spans[node]
            right = position()
            _require("<!--" not in text[left:right], "Comments inside a plist value are unsupported")
            if text.startswith("</string", right):
                left = text.index(">", left) + 1
            spans[node] = left, right
        comments.clear()

    def characters(data):
        # Expat normalizes literal CR and CRLF to LF. Apple's plist reader keeps
        # them verbatim, including in keys. Leave character references decoded.
        if data == "\n" and encoded.startswith(b"\r", parser.CurrentByteIndex):
            data = "\r\n" if encoded.startswith(b"\r\n", parser.CurrentByteIndex) else "\r"
        builder.data(data)

    def doctype(name, system, public, internal):
        _require(name == "plist" and not internal, "Unsupported property list doctype")

    def declaration(version, name, standalone):
        if name:
            codec = name.lower().replace("-", "")
            actual = encoding.replace("-", "")
            _require(codec == actual or (codec == "utf16" and actual.startswith("utf16")),
                     "XML declaration conflicts with file encoding")

    def unexpected(*args):
        raise ValueError("Unsupported XML construct in property list")

    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    parser.XmlDeclHandler = declaration
    parser.StartDoctypeDeclHandler = doctype
    parser.ProcessingInstructionHandler = parser.EntityDeclHandler = unexpected
    parser.CommentHandler = lambda note: comments.append(note.strip())
    parser.Parse(text, True)
    root = builder.close()
    _require(root.tag == "plist" and len(root) == 1, "Expected plist with one root dictionary")
    for node in root.iter():
        _require(not (node.tail or "").strip(" \t\r\n"), "Unexpected text between plist elements")
        if node.tag in ("key", "string"):
            _require(not len(node), f"Invalid nested content in <{node.tag}>")
        else:
            _require(not (node.text or "").strip(" \t\r\n"), "Unexpected text in plist container")

    def unpack(node):
        _require(node.tag == "dict" and len(node) % 2 == 0, "Invalid plist dictionary")
        result = {}
        for label, item in zip(node[::2], node[1::2]):
            _require(label.tag == "key", "Expected plist key")
            key = label.text or ""
            _require(key not in result, f"Duplicate key {key!r}")
            result[key] = (item if item.tag == "string" else unpack(item), notes[label])
        return result

    return unpack(root[0]), spans


class _XML(_Document):
    def supports_insertion(self, key, variant):
        return (len(variant) == 4 and variant[::2] == ("substitution", "plural")
                and variant[-1] in CATEGORIES and (key, variant[1]) in self.anchors)

    @staticmethod
    def quote(value):
        return escape(value).replace("\r", "&#13;")

    def replacement(self, identity, value):
        start, end = self.spans[identity]
        text = self.quote(value)
        if self.text.startswith("<string", start):  # Self-closing <string/>.
            text = "<string>" + text + "</string>"
        return start, end, text

    def read(self):
        data, spans = _plist(self.text, self.encoding)
        self.anchors = {}

        def scalar(node):
            _require(not isinstance(node, dict), "Expected a string in property list")
            return node.text or ""

        for key, (entry, comment) in data.items():
            if self.path.suffix == ".strings":
                self.add((self.locale, key, ()), Leaf(scalar(entry), comment), spans[entry])
                continue
            wrapper = "NSStringLocalizedFormatKey"
            _require(isinstance(entry, dict) and wrapper in entry, f"Missing {wrapper} for {key!r}")
            fmt, _ = entry.pop(wrapper)
            value = scalar(fmt)
            _require(entry, f"Missing plural variables for {key!r}")
            positions = _references(value, entry)
            self.add((self.locale, key, ()), Leaf(value, comment), spans[fmt])
            for name, (rules, note) in entry.items():
                _require(isinstance(rules, dict) and
                         {"NSStringFormatSpecTypeKey", "NSStringFormatValueTypeKey", "other"} <= rules.keys(),
                         f"Incomplete plural definition for {key!r} / {name!r}")
                # Insert after the last complete value, before any trailing comments.
                last, _ = next(reversed(rules.values()))
                scalar(last)
                end = spans[last][1]
                close = re.compile(r"</string\s*>").match(self.text, end)
                self.anchors[key, name] = close.end() if close else end
                _require(scalar(rules.pop("NSStringFormatSpecTypeKey")[0]) == "NSStringPluralRuleType",
                         f"Unsupported stringsdict rule for {key!r} / {name!r}")
                spec = _value_type(scalar(rules.pop("NSStringFormatValueTypeKey")[0]))
                for category, (unit, detail) in rules.items():
                    _require(category in CATEGORIES, f"Invalid plural category {category!r}")
                    variant = ("substitution", name, "plural", category)
                    self.add((self.locale, key, variant), Leaf(scalar(unit), detail or note or comment,
                                                              value_type=spec, arg_num=positions[name]), spans[unit])

    def insertions(self, missing):
        grouped = {}
        for (locale, key, variant), value in sorted(missing.items()):
            _require(locale == self.locale and self.supports_insertion(key, variant),
                     f"Cannot insert into {self.path}: {key!r} {variant!r}")
            pos = self.anchors[key, variant[1]]
            grouped.setdefault(pos, []).extend([f"<key>{variant[-1]}</key>", f"<string>{self.quote(value)}</string>"])
        for pos, elements in grouped.items():
            opening = self.text.rfind("<string", 0, pos)
            begin = opening
            while begin and self.text[begin - 1] in " \t":
                begin -= 1
            sep = self.newline + self.text[begin:opening] if begin and self.text[begin - 1] == "\n" else ""
            yield pos, pos, sep + sep.join(elements)


def _catalog_json(text):
    """Use the JSON grammar for validation and index edit boundaries in original text."""
    def unique(pairs):
        obj = {}
        for key, value in pairs:
            _require(key not in obj, f"Duplicate key {key!r}")
            key.encode()
            if isinstance(value, str):
                value.encode()
            obj[key] = value
        return obj

    def invalid(constant):
        raise ValueError(f"Invalid JSON number {constant}")

    decoder = json.JSONDecoder(object_pairs_hook=unique, parse_constant=invalid)
    root = decoder.decode(text)
    _require(isinstance(root, dict), "Expected a catalog object")
    ends, values = {}, {}
    whitespace = re.compile(r"[ \t\r\n]*")

    def skip(i):
        return whitespace.match(text, i).end()

    def index(obj, start):
        # The decoder has already verified the separators and key order.
        i = start + 1
        for n, (key, child) in enumerate(obj.items()):
            if n:
                i = skip(i) + 1  # comma
            _, i = decoder.raw_decode(text, skip(i))
            i = skip(skip(i) + 1)  # colon
            if isinstance(child, dict):
                i = index(child, i)
            else:
                _, end = decoder.raw_decode(text, i)
                if key == "value":
                    values[id(obj)] = (i, end)
                i = end
        ends[id(obj)] = i
        return skip(i) + 1

    index(root, skip(0))
    return root, ends, values


def _object(node, name):
    _require(isinstance(node, dict), f"Invalid {name}, expected an object")
    return node


def _count_arguments(node, variant=()):
    """Keep count candidates per branch so a mismatched sibling can still be repaired."""
    if variant[:1] == ("substitution",):
        node = node.get("substitutions", {}).get(variant[1], {})
    devices = node.get("variations", {}).get("device", {})
    if devices:
        node = devices.get(variant[1] if variant else "other", devices.get("other", {}))
    if "stringUnit" in node:
        return {None: checks.numeric_arguments(node["stringUnit"]["value"], catalog=True)}
    cases = node.get("variations", {}).get("plural", {})
    return {name: checks.numeric_arguments(case["stringUnit"]["value"], catalog=True) for name, case in cases.items()}


class _Catalog(_Document):
    @staticmethod
    def quote(value):
        return json.dumps(value, ensure_ascii=False)

    def read(self):
        self.data, self.ends, self.values = _catalog_json(self.text)
        self.format_conflicts = {}
        self.source_language = _language(self.data.get("sourceLanguage"))
        _require(self.data.get("version") == "1.0", "Expected string catalog version 1.0")
        strings = _object(self.data.get("strings"), "catalog strings")
        # Xcode coalesces canonically equivalent keys during compilation.
        seen = set()
        for key, item in strings.items():
            canonical = unicodedata.normalize("NFC", key)
            _require(canonical not in seen, f"Duplicate catalog key after Unicode normalization: {key!r}")
            seen.add(canonical)
            _require("\x00" not in key, f"Unsupported NUL in catalog key {key!r}")
            _object(item, key)
            comment = item.get("comment")
            extraction = item.get("extractionState")
            translatable = item.get("shouldTranslate", True)
            _require(("comment" not in item or isinstance(comment, str))
                     and isinstance(item.get("isCommentAutoGenerated", False), bool)
                     and isinstance(translatable, bool)
                     and ("extractionState" not in item or isinstance(extraction, str)),
                     f"Invalid metadata for {key!r}")
            info = dict(comment=comment, translatable=translatable, stale=extraction == "stale")
            locales = _object(item.get("localizations", {}), "localizations")
            # Validate the explicit source first. Xcode can infer a translated
            # plural's count from source values, but never from the key alone.
            if self.source_language in locales:
                self.collect(self.source_language, key, (), locales[self.source_language], info)
            else:
                if reason := checks.catalog_binding_error(key):
                    self.format_conflict(self.source_language, key, (), info, reason)
                self.add((self.source_language, key, ()), Leaf(key, implicit=True, **info), None)
            for locale, node in locales.items():
                if locale != self.source_language:
                    self.collect(_language(locale), key, (), node, info)

    def collect(self, locale, key, variant, node, info, related=None):
        try:
            self._collect(locale, key, variant, node, info, related)
        except CatalogError:
            raise
        except ValueError as exc:
            raise CatalogError(locale, key, variant, str(exc)) from exc

    def format_conflict(self, locale, key, variant, info, reason):
        error = CatalogError(locale, key, variant, reason)
        if info["stale"] or not info["translatable"]:
            raise error  # Protected keys may have no review rows at all.
        self.format_conflicts.setdefault((locale, key, variant), error)

    def check_bindings(self, locale, key, variant, info, child, related):
        text = child["stringUnit"]["value"]
        index = info.get("arg_num")
        for _, _, reason in checks.check_plural_source(text, None, index, catalog=True, siblings=related):
            self.format_conflict(locale, key, variant, info, reason)
        related.append((text, index, None))

    def _collect(self, locale, key, variant, node, info, related):
        _object(node, "localization")
        _require(("stringUnit" in node) != ("variations" in node),
                 "Expected a string unit or variations")
        if "variations" in node:
            _require("plural" not in variant[::2] and variant != ("device", "other"),
                     "Cannot further vary a plural case or device fallback")
            variations = _object(node["variations"], "variations")
            _require(len(variations) == 1 and "substitutions" not in node, "Unsupported variation shape")
            dimension, cases = next(iter(variations.items()))
            _require(dimension in ("plural", "device") and dimension not in variant[::2],
                     f"Unsupported variation {dimension!r}")
            _require(_object(cases, dimension), f"Empty {dimension} variations")
            # Device-specific text and any nested plurals share the fallback's
            # Swift arguments. Check the fallback first regardless of JSON order.
            if related is None:
                related = []
            order = sorted(cases, key=lambda k: (k != "other", k))
            for case in (order if dimension == "device" else cases):
                child = cases[case]
                path = variant + (dimension, case)
                if case not in (CATEGORIES if dimension == "plural" else SUPPORTED_DEVICES):
                    raise CatalogError(locale, key, path, f"Unsupported {dimension} case {case!r}")
                self.collect(locale, key, path, child, info, related)
                if dimension == "device" and "stringUnit" in child:
                    self.check_bindings(locale, key, path, info, child, related)
            if dimension != "plural":
                return
            group = variant + ("plural",)
            if declared := info.get("value_type"):
                # Another slot can legitimately display a different numeric
                # type. A worded count need not appear in the branch at all.
                for case, child in cases.items():
                    actual = checks.displayed_count_type(child["stringUnit"]["value"], info["arg_num"])
                    if actual and actual != declared:
                        self.format_conflict(locale, key, group + (case,), info,
                                             f"Declared %{declared} but found %{actual} at argument {info['arg_num']}")
            else:
                counts = _count_arguments(node)
                inherited = locale != self.source_language and not any(counts.values())
                if inherited:
                    source = self.data["strings"][key]["localizations"].get(self.source_language, {})
                    counts = _count_arguments(source, variant)
                if not any(counts.values()):
                    raise CatalogError(locale, key, group, "Cannot infer numeric plural argument")
                formats = {}
                for case, args in counts.items():
                    branch = group + (case,) if case else group
                    if len({spec for _, spec in args}) > 1:
                        raise CatalogError(locale, key, branch, f"Multiple numeric plural formats: {sorted(args)}")
                    if variant[:1] != ("substitution",) and len(args) > 1:
                        raise CatalogError(locale, key, branch, "Unsupported ambiguous plural argument. "
                                           "Use a named substitution.")
                    if args:
                        formats[case] = next(iter(args))[1]
                # A target can inherit the source type even if a branch
                # disagrees. Keep the same specifier across this whole group.
                if not inherited and len(set(formats.values())) > 1:
                    reference = "other" if "other" in formats else min(formats)
                    case = min(k for k in formats if formats[k] != formats[reference])
                    self.format_conflict(locale, key, group + (case,), info,
                                         f"Multiple numeric plural formats: {formats}")
            # Symbol generation also needs one name and type for each shared
            # position, including objects omitted by the numeric reference form.
            for case in order:
                self.check_bindings(locale, key, group + (case,), info, cases[case], related)
            return
        unit = _object(node["stringUnit"], "stringUnit")
        state, value = unit.get("state"), unit.get("value")
        _require(isinstance(state, str) and state and isinstance(value, str),
                 "Invalid stringUnit state or value")
        _require("\x00" not in value, "Unsupported NUL in catalog value")
        substitutions = _object(node.get("substitutions", {}), "substitutions")
        _require(not substitutions or not variant, "Nested substitution definitions")
        bindings = {}
        for name, child in substitutions.items():
            _object(child, name)
            _require(name and "plural" in _object(child.get("variations"), "substitution variations"),
                     f"Unsupported substitution {name!r}")
            arg = child.get("argNum")
            _require("argNum" not in child or (type(arg) is int and arg > 0),
                     f"Invalid argNum for {name!r}")
            if arg is not None:
                bindings[name] = arg
        # Only declared bindings can override a wrapper's implicit numbering.
        # The branches also need the effective positions inferred from its text.
        positions = _references(value, substitutions, bindings)
        if not variant and (reason := checks.catalog_binding_error(value, bindings)):
            self.format_conflict(locale, key, variant, info, reason)
        # All substitutions in a sentence contribute to the same Swift signature.
        related = [(value, None, bindings)]
        for name in sorted(substitutions, key=positions.get):
            child = substitutions[name]
            spec = _value_type(child["formatSpecifier"]) if "formatSpecifier" in child else None
            self.collect(locale, key, variant + ("substitution", name), child,
                         dict(info, value_type=spec, arg_num=positions[name]), related)
        leaf = Leaf(value, state=state, substitution_args=bindings or None, **info)
        self.add((locale, key, variant), leaf, self.values[id(unit)])

    def insertions(self, missing):
        if not missing:
            return []
        # Group insertions by nearest existing ancestor. Multiple new locales may
        # share a missing localizations object, and each variant must survive.
        additions, groups = {}, {}

        def ensure(parent, name, depth):
            if name in parent:
                return _object(parent[name], name)
            if id(parent) in self.ends:
                _, parent, _ = additions.setdefault(id(parent), (parent, {}, depth))
            return parent.setdefault(name, {})

        for (locale, key, variant), value in sorted(missing.items()):
            item = self.data["strings"].get(key)
            _require(item is not None and item.get("shouldTranslate", True)
                     and item.get("extractionState") != "stale" and locale != self.source_language,
                     f"Cannot insert localization for {key!r}")
            locales = ensure(item, "localizations", 2)
            node = ensure(locales, _language(locale), 3)
            source = locales.get(self.source_language, {})
            depth = 4
            _require(len(variant) % 2 == 0, "Invalid variant path")
            for kind, name in zip(variant[::2], variant[1::2]):
                if kind == "substitution":
                    sub = source.get("substitutions", {}).get(name)
                    node = ensure(ensure(node, "substitutions", depth), name, depth + 1)
                    if id(node) not in self.ends:
                        _require(sub is not None, f"Unknown substitution {name!r}")
                        for field in ("formatSpecifier", "argNum"):
                            if field in sub:
                                node[field] = sub[field]
                    source = sub or {}
                    depth += 2
                else:
                    _require(kind in ("device", "plural"), f"Invalid dimension {kind!r}")
                    options = ensure(ensure(node, "variations", depth), kind, depth + 1)
                    groups[id(options)] = (options, key, kind)
                    node = ensure(options, name, depth + 2)
                    source = source.get("variations", {}).get(kind, {}).get(name, {})
                    depth += 3
            ensure(node, "stringUnit", depth).update(state="machine_translated", value=value)

        for identity, (options, key, kind) in groups.items():
            additional = additions[identity][1] if identity in additions else {}
            _require("other" in options or "other" in additional,
                     f"Include the {kind} fallback 'other' for {key!r}")

        indent = re.match(r'\s*\{\s*\n([ \t]+)"', self.text)
        colon = " : " if re.search(r'"(?:strings|sourceLanguage)" : ', self.text) else ": "
        for identity, (parent, delta, depth) in additions.items():
            pos = self.ends[identity]
            if indent:
                step = indent[1]
                fragment = json.dumps(delta, ensure_ascii=False, indent=step, separators=(",", colon))
                body = fragment[1:-2].replace("\n", self.newline + step * depth)
                if self.text[pos] == "}":
                    body += self.newline + step * depth
            else:
                body = self.quote(delta)[1:-1]
            yield pos, pos, ("," if parent else "") + body
