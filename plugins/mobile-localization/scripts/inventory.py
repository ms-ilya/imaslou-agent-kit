"""Discover native tables, align variants and build content-bound review units."""

import hashlib
import json
import os
import re
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from functools import lru_cache
from pathlib import Path

import apple
import checks

PLUGIN = Path(__file__).resolve().parents[1]
WORK = ".mobile-localization"
CONFIG = "mobile-localization.json"
SKIP = {WORK, ".git", ".build", "build", "DerivedData", "Pods", "Carthage", "node_modules"}
REGIONS = {"ru": "ru-RU", "en": "en-US", "fr": "fr-FR", "es": "es-ES", "de": "de-DE", "pt": "pt-BR"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def digest(value):
    data = value if isinstance(value, bytes) else encode(value).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def unit_id(dest, key, locale, variant):
    return digest([dest, key, locale, variant])[:24]


def decode(data):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "Duplicate JSON field")
        return obj

    result = json.loads(data, object_pairs_hook=unique)
    encode(result).encode("utf-8")  # also reject nonfinite numbers and invalid Unicode
    return result


def safe_path(root, name):
    """Check all components, including missing targets with existing symlink parents."""
    path = root / name
    try:
        require(path.is_relative_to(root) and ".." not in path.parts and path.resolve() == path,
                f"Outside project or symbolic link: {name}")
    except RuntimeError as exc:  # Python 3.9 raises RuntimeError for a symlink loop.
        raise ValueError(f"Cannot resolve {name}: {exc}") from exc
    require(not path.is_symlink() and (not path.exists() or path.is_file()), f"Expected regular file: {name}")
    return path


def tag(name):
    require(isinstance(name, str) and re.fullmatch(r"[a-zA-Z]{2,8}(?:[-_][a-zA-Z0-9]{1,8})*", name),
            f"Invalid locale tag: {name!r}")
    return name


def profile(name, regions):
    canonical = tag(name).replace("_", "-")
    value = regions.get(name, REGIONS.get(canonical, canonical))
    require(value in REGIONS.values(), f"Unsupported or ambiguous locale {name}. Specify a supported region.")
    if name != "Base":
        require(value == canonical or value.split("-")[0] == canonical,
                f"Cannot reinterpret {name} as {value}")
    return value


def approved_forms(value):
    """A single approved spelling and a list of alternatives are equivalent."""
    return [value] if isinstance(value, str) else value


def settings(root):
    path = safe_path(root, CONFIG)
    cfg = decode(path.read_bytes()) if path.exists() else {}
    require(isinstance(cfg, dict) and not set(cfg) - {
        "source", "targets", "regions", "glossary", "history", "style", "context", "exceptions",
        "resources", "project_id"
    }, f"Unknown fields or invalid {CONFIG}")
    if "project_id" in cfg:
        require(isinstance(cfg["project_id"], str) and re.fullmatch(r"[\w.-]+", cfg["project_id"]),
                "Use a stable, project-specific project_id without paths")
    if "resources" in cfg:
        require(isinstance(cfg["resources"], list) and cfg["resources"], "Expected nonempty resources array")
    for key in ("regions", "style", "context"):
        require(isinstance(cfg.get(key, {}), dict), f"{key} must be an object")
    for key in ("glossary", "history", "exceptions", "targets"):
        require(isinstance(cfg.get(key, []), list), f"{key} must be an array")
    if "source" in cfg:
        tag(cfg["source"])
    for locale in cfg.get("targets", []):
        tag(locale)
    for raw in cfg.get("regions", {}):
        profile(raw, cfg["regions"])
    ids, concepts = set(), set()
    for term in cfg.get("glossary", []):
        require(isinstance(term, dict) and all(isinstance(term.get(k), str) and term[k].strip()
                for k in ("id", "source", "context", "meaning")), "Incomplete glossary entry")
        require(term["id"] not in ids, f"Duplicate concept: {term['id']}")
        ids.add(term["id"])
        sense = tuple(term[field].strip().casefold() for field in ("source", "meaning", "context"))
        require(sense not in concepts, f"Merge duplicate glossary sense: {term['id']}")
        concepts.add(sense)
        for flag in ("locked", "brand"):
            require(type(term.get(flag, False)) is bool, f"Invalid {flag} for {term['id']}")
        extra = term.get("source_forms", [])
        require(isinstance(extra, list) and all(isinstance(s, str) and s.strip() for s in extra),
                f"Invalid source_forms for {term['id']}")
        require(term.get("locked") or term.get("approved"), f"Missing approved terms: {term['id']}")
        for kind in ("approved", "forbidden", "inflection"):
            mapping = term.get(kind, {})
            require(isinstance(mapping, dict), f"Invalid {kind} for {term['id']}")
            for locale, forms in mapping.items():
                values = forms if kind == "forbidden" else [forms]
                if kind == "approved":
                    values = approved_forms(forms)
                require(locale in REGIONS.values() and isinstance(values, list) and (values or kind == "forbidden") and
                        all(isinstance(v, str) and v.strip() for v in values), f"Invalid {kind} for {locale}")
        approved = dict(term.get("approved", {}))
        if term.get("locked"):
            for locale in term.get("forbidden", {}):
                approved.setdefault(locale, term["source"])
        for locale, good in approved.items():
            allowed = approved_forms(good)
            if term.get("locked"):
                require(all(s == term["source"] for s in allowed), f"Locked term translated: {term['id']}")
                allowed = [*allowed, *extra]
            banned = term.get("forbidden", {}).get(locale, [])
            require(not {s.casefold() for s in allowed}.intersection(s.casefold() for s in banned),
                    f"Both approved and forbidden: {term['id']} / {locale}")
        require(isinstance(term.get("exceptions", []), list) and
                all(isinstance(k, str) and k for k in term.get("exceptions", [])), "Expected glossary key exceptions")
    for key, facts in cfg.get("context", {}).items():
        require(isinstance(facts, dict), f"Invalid context for {key}")
        bound = facts.get("concepts", [])
        require(isinstance(bound, list) and all(isinstance(c, str) and c in ids for c in bound),
                f"Expected known glossary IDs in concepts for {key}")
        if "count_domain" in facts:
            domain = facts["count_domain"]
            require(isinstance(domain, dict) and domain and set(domain) <= {"min", "max", "format"}
                    and all(type(domain[k]) is int for k in ("min", "max") if k in domain)
                    and ("min" not in domain or "max" not in domain or domain["min"] <= domain["max"])
                    and domain.get("format", "unknown") in ("integer", "compact", "unknown"),
                    f"Invalid count_domain for {key}. Check integer bounds and number format.")
    for entry in cfg.get("history", []):
        require(isinstance(entry, dict) and all(isinstance(entry.get(k), str) and entry[k].strip()
                for k in ("id", "date", "decision")), "Expected date, concept ID and decision in history")
    for rule in cfg.get("exceptions", []):
        require(isinstance(rule, dict) and set(rule) == {"file", "locale", "key", "check", "reason"}
                and all(isinstance(v, str) and v.strip() for v in rule.values())
                and rule["check"] in ("missing", "extra", "identical"), "Invalid key exception")
    return cfg


@lru_cache(maxsize=4096)
def term_pattern(*forms):
    alternatives = "|".join(re.escape(s) for s in sorted(map(str.casefold, forms), key=len, reverse=True))
    return re.compile(r"(?<!\w)(?:" + alternatives + r")(?!\w)")


def term_matches(pattern, text):
    """Report original spelling and offsets even when case folding expands ß to ss."""
    folded = text.casefold()
    offsets = None
    for match in pattern.finditer(folded):
        start, end = match.span()
        if len(folded) != len(text):
            if offsets is None:
                offsets = [i for i, char in enumerate(text) for _ in char.casefold()]
            start, end = offsets[start], offsets[end - 1] + 1
        yield text[start:end], start


def applicable_terms(terms, source, concepts, catalog):
    """Explicit senses disambiguate homonyms. Other terms still match by spelling."""
    if not terms:
        return []
    visible = checks.visible_text(source, catalog=catalog).casefold()
    selected = {t["source"].casefold() for t in terms if t["id"] in concepts}
    return [t for t in terms if t["id"] in concepts or
            ((t.get("locked") or t["source"].casefold() not in selected)
             and term_pattern(t["source"], *t.get("source_forms", [])).search(visible))]


def terminology(terms, source, target, locale, *, catalog=False):
    """Enforce the concepts selected from the source and key context."""
    if not terms:
        return []
    translated = checks.visible_text(target, catalog=catalog)
    issues = []
    for term in terms:
        word = term["source"]
        if term.get("locked"):
            # Preserve the source spellings, including their multiplicity. A
            # different case in the target can be an unrelated word (Pro/pro).
            pattern = term_pattern(word, *term.get("source_forms", []))
            visible = checks.visible_text(source, catalog=catalog)
            originals = Counter(s for s, _ in term_matches(pattern, visible)) or {word: 1}
            actual = Counter(s for s, _ in term_matches(pattern, translated))
            if any(actual[form] != n for form, n in originals.items()):
                issues.append(("locked-term", "blocker", f"Preserve source spellings and counts: {dict(originals)!r}"))
        for bad in term.get("forbidden", {}).get(locale, []):
            match = next(term_matches(term_pattern(bad), translated), None)
            if match:
                issues.append(("forbidden-term", "blocker",
                               f"{match[0]!r} at {match[1]} conflicts with {term['id']}"))
        good = approved_forms(term.get("approved", {}).get(locale, []))
        if good and not term_pattern(*good).search(translated.casefold()):
            issues.append(("terminology", "warning",
                           f"Check {term['id']} in {target!r} against approved forms {good!r}, including inflection"))
    return issues


def evaluate(item, value):
    """The same checks run on shipped strings and on proposed values."""
    source = item["source"]
    if not value or checks.blank(value):
        return [("empty", "blocker", "Empty value")]
    plural = "plural" in item["variant"][::2]
    catalog = item["file"].endswith(".xcstrings")
    issues = checks.check(source, value, item["profile"], plural=plural, source_locale=item["source_profile"],
                          catalog=catalog, context=item["context"],
                          plural_other=item["plural_siblings"].get("other", source),
                          source_substitutions=item["source_substitutions"],
                          target_substitutions=item["target_substitutions"], plural_arg_num=item["arg_num"])
    if plural and (item["value_type"] or item["arg_num"]):
        issues.extend(checks.check_variant(value, item["value_type"], item["arg_num"],
                                          other=item["plural_siblings"].get("other"), catalog=catalog))
    issues.extend(terminology(item["terms"], source, value, item["profile"], catalog=catalog))
    if (item["locale"] != item["source_locale"] and value == source and checks.has_words(value, catalog=catalog)
            and not any(t.get("locked") and source == t["source"] for t in item["terms"])):
        issues.append(("identical", "warning", "Same as source. Verify this is intentional."))
    return issues


def check_resource_spelling(root, name, entries, *, allow_missing=False):
    """Keep resource IDs and file-specific context tied to the spelling from discovery."""
    path = root
    for part in Path(name).parts:
        if path not in entries:
            entries[path] = set(os.listdir(path))
        child = path / part
        require(not child.is_symlink(), f"Linked resource: {name}")
        if part not in entries[path]:
            # A missing leaf can still alias an existing locale directory.
            require(allow_missing and not child.exists(), f"Use the exact resource path on disk: {name}. Rescan.")
            return
        path = child


def resources(root, selection):
    """Resolve explicit resources without shrinking the root used for caller evidence."""
    paths = set()
    entries = {}
    for name in selection:
        require(isinstance(name, str) and name and not Path(name).is_absolute(), "Expected relative resource path")
        parts = Path(name).parts
        require(parts and ".." not in parts and
                not any(p in SKIP or p.endswith((".app", ".framework", ".bundle")) for p in parts),
                f"Excluded resource: {name}")
        check_resource_spelling(root, name, entries)
        path = root / name
        if path.is_dir():
            matches = set(discover(root, path))
            require(matches, f"No supported resources under {name}")
            paths.update(matches)
        else:
            require(path.suffix in (".strings", ".stringsdict", ".xcstrings"), f"Unsupported resource: {name}")
            paths.add(path.relative_to(root).as_posix())
    for name in paths:
        if name.endswith((".strings", ".stringsdict")):
            companion = Path(name).with_suffix(".stringsdict" if name.endswith(".strings") else ".strings")
            require(str(companion) in paths or not safe_path(root, companion).exists(),
                    f"Include the companion table in the resource selection: {companion}")
    return paths if selection else set(discover(root))


def discover(root, start=None):
    def failed(error):
        raise error

    for folder, dirs, names in os.walk(start or root, onerror=failed):
        base = Path(folder)
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.endswith((".app", ".framework", ".bundle")))
        for d in dirs:
            require(not (base / d).is_symlink() or not d.endswith(".lproj"), f"Linked locale: {d}")
        for name in sorted(names):
            path = base / name
            if path.suffix in (".strings", ".stringsdict", ".xcstrings"):
                yield path.relative_to(root).as_posix()


def variant_map(source, target, locale, count_domain):
    """Match target plural categories against source siblings or their other branch."""
    result = {}
    groups = defaultdict(set)
    problems = []
    # Xcode can add device or plural selectors in a single target language.
    # A plain source feeds all those branches, never a substitution definition.
    paths = source.keys() | target.keys()
    if any(path[:1] == ("device",) for path in target):
        # Without a device fallback Xcode emits only the device-specific table.
        paths.add(("device", "other"))
    expanded = {p[:n] for p in target for n in range(0, len(p), 2)
                if p[n] in ("device", "plural") and p[:n] in source}

    def fallback(path):
        while path:
            if path in source:
                return source[path]
            if path[-2] == "substitution":
                return None
            if path[:-1] + ("other",) in source:
                return source[path[:-1] + ("other",)]
            path = path[:-2]
        return source.get(())

    for path in sorted(paths - expanded):
        if path[-2:-1] == ("plural",):
            groups[path[:-1]].add(path[-1])
        else:
            result[path] = fallback(path)
    for prefix, categories in groups.items():
        required = checks.required(locale)
        for category in required | categories:
            branch = prefix + (category,)
            if category not in required and branch not in target:
                continue
            result[branch] = fallback(branch)
        if locale in ("fr-FR", "pt-BR", "es-ES") and prefix + ("many",) not in target:
            # CLDR 49 plain integers reach many at nonzero multiples of a
            # million. A key-wide range cannot identify several counters.
            if len(groups) != 1:
                reason = "Check the range and number format for this counter separately"
            elif count_domain.get("format") == "compact":
                reason = "Check compact-number rounding and plural selection at million boundaries"
            elif count_domain.get("format") == "integer" and {"min", "max"} <= count_domain.keys():
                lo, hi = count_domain["min"], count_domain["max"]
                first = lo + (-lo % 1_000_000)
                if first == 0:
                    first = 1_000_000
                if first > hi:
                    continue
                reason = f"Check plural selection at {first} in the declared integer range {lo}…{hi}"
            else:
                reason = "Confirm the count range and output format to check million coverage"
            problems.append(("million", "warning", f"{' / '.join(prefix)}. {reason}"))
    return result, problems


def issue(category, severity, reason):
    return dict(category=category, severity=severity, reason=reason)


def legacy_variants(source, target, region, count_domain):
    """Align a plain string with a single plural that supplies the entire message."""
    to_plural = source.keys() == {()}
    plural = target if to_plural else source
    wrapper = plural[()].value
    match = re.fullmatch(r"%(?:1\$)?#@([\w.-]+)@", wrapper)
    if not match:
        raise ValueError("Mixed legacy tables need a single count-only wrapper")
    other = ("substitution", match[1], "plural", "other")
    if to_plural:
        count = checks.single_count_type(source[()].value)
        if not count:
            raise ValueError("Cannot bind the source to one numeric argument")
        # The wrapper carries no copy. Keep it intact and edit just the forms.
        original = {other: replace(source[()], value_type=count, arg_num=1)}
        return variant_map(original, {p: v for p, v in target.items() if p}, region, count_domain)
    leaf = source[other]
    if checks.single_count_type(leaf.value) != leaf.value_type:
        raise ValueError("Source plural fallback does not establish a displayed count")
    return {(): replace(leaf, value_type=None, arg_num=None)}, []


def plugin_versions():
    versions = {}
    for host in (".claude-plugin", ".codex-plugin"):
        manifest = PLUGIN / host / "plugin.json"
        if manifest.is_file():
            meta = decode(manifest.read_bytes())
            require(isinstance(meta, dict) and isinstance(meta.get("version"), str) and meta["version"],
                    f"Missing plugin version: {host}")
            versions[host] = meta["version"]
    require(versions, "Missing plugin manifest")
    return versions


def rule_hash(source_profile, locale):
    files = [f for sub in ("scripts", "references", "skills", "agents")
             for f in (PLUGIN / sub).rglob("*") if f.suffix in (".md", ".py")
             and (f.parent.name != "locales" or f.stem in (source_profile, locale))]
    # A final blank line in prose is editorial. Preserve all code and internal
    # Markdown whitespace where a change might affect the instructions.
    return digest({str(f.relative_to(PLUGIN)): digest(f.read_bytes().rstrip(b"\r\n") if f.suffix == ".md"
                                                       else f.read_bytes()) for f in files})


def linguistic_leaf(leaf):
    """A translation state is technical metadata. Staleness and exclusions remain binding."""
    if leaf:
        result = asdict(leaf)
        del result["state"]
        return result
    return None


class Inventory:
    """One read-only snapshot, optionally including proposed bytes for preflight."""

    def __init__(self, root, options, overlay=None, *, preview=False):
        self.root, self.options = root, options
        self.cfg = settings(root)
        self.versions = plugin_versions()
        self.selection = options.get("resource") or self.cfg.get("resources", [])
        self.docs, self.files, self.errors, self.rows = {}, {}, [], []
        self.evidence = {}
        self.overrides = {}
        self.skipped = 0
        self.rules, self.checked_sources = {}, set()
        overlay = overlay or {}
        languages, sources = set(), set()
        tables = defaultdict(dict)
        for name in sorted(resources(root, self.selection) | set(overlay)):
            path = safe_path(root, name)
            raw = overlay[name] if name in overlay else path.read_bytes()
            self.files[name] = digest(raw)
            try:
                # Require every edited file to be clean. Untouched catalogs
                # still report their repairable target conflicts as row findings.
                doc = apple.parse(Path(name), raw, allow_format_repairs=name not in overlay)
                if doc.source_language:
                    # In scope, report the offending rows and allow a target
                    # repair. Outside it, the conflict would escape row checks.
                    selected = options["target"] or self.cfg.get("targets")
                    for conflict in doc.format_conflicts.values():
                        if ((options["key"] and conflict.key not in options["key"]) or
                                (conflict.locale != doc.source_language and
                                 (options["mode"] == "ux-review" or selected and conflict.locale not in selected))):
                            raise conflict
            except ValueError as exc:
                details = (dict(locale=exc.locale, key=exc.key, variant=exc.variant)
                           if isinstance(exc, apple.CatalogError) else {})
                self.error(name, "parse", f"{exc}. Entire file unchecked. Repair it and rescan.", **details)
                continue
            self.docs[name] = doc
            if doc.source_language:
                sources.add(doc.source_language)
                languages.update(i[0] for i in doc.entries)
            else:
                languages.add(doc.locale)
                parent, tail = name.split(doc.locale + ".lproj/", 1)
                stem, extension = tail.rsplit(".", 1)
                tables[parent, stem][doc.locale, extension] = name
        require(self.files, "No supported Apple localization resources under this root")
        self.existing_locales = sorted(languages)
        configured = self.cfg.get("source")
        if configured and options["source"]:
            require(configured == options["source"], "Requested source conflicts with project configuration")
        src = options["source"] or configured or (next(iter(sources)) if len(sources) == 1 else None)

        def require_scope(condition, message):
            # Invalid scan arguments must leave the active journal intact.
            # Include the parser's evidence when it prevented inference.
            if not condition:
                details = "".join(f"\n{e['file']}: {e['reason']}" for e in self.errors)
                raise ValueError(message + details)

        broken_catalog = any(e["file"].endswith(".xcstrings") for e in self.errors)
        if not src and (not self.docs or (broken_catalog and not sources)):
            # A broken catalog may have been the only source-language hint.
            # Preserve the parse error even when legacy tables remain readable.
            for name in self.docs:
                self.error(name, "missing-source", "Table unchecked. Set --source or repair the catalog and rescan.")
            require_scope(preview or not self.docs, "Set one unambiguous --source.")
            self.source = None
            self.targets = [tag(t) for t in options["target"] or self.cfg.get("targets", [])]
            return
        require_scope(src and not sources - {src}, f"Set one unambiguous --source. Catalog sources: {sorted(sources)}")
        self.source = tag(src)
        self.source_profile = profile(src, self.cfg.get("regions", {}))
        targets = options["target"] or self.cfg.get("targets") or sorted(languages - {src})
        if options["mode"] == "ux-review":
            targets = [src]
        elif preview and not targets and self.errors:
            self.targets = []
            return  # Failed files may contain all target locales. Preserve their diagnostics.
        else:
            require_scope(targets and src not in targets, "Specify at least one target distinct from source")
        self.targets = sorted({tag(t) for t in targets})
        require_scope(len({t.casefold() for t in self.targets}) == len(targets), "Duplicate target locale")
        self.exceptions = defaultdict(dict)
        for rule in self.cfg.get("exceptions", []):
            self.exceptions[rule["file"], rule["locale"], rule["key"]][rule["check"]] = rule["reason"]
        for name, doc in self.docs.items():
            if doc.source_language:
                grouped = self.index(doc)
                for locale in self.targets:
                    self.table(name, name, grouped[src], grouped[locale], locale)
        for (parent, stem), paths in tables.items():
            self.legacy_table(parent, stem, paths)
        known = {r["key"] for r in self.rows} | {e["key"] for e in self.errors if "key" in e}
        if not any(e["category"] == "parse" for e in self.errors):
            for key in set(options["key"]) - known:
                self.error("", "unknown-key", f"No in-scope unit for {key}")
        if not self.rows and not self.errors:
            self.error("", "empty-inventory", "No in-scope units")

    def legacy_table(self, parent, stem, paths):
        """A logical Apple table can split its keys differently in each language."""
        src = self.source
        tables = {(lang, ext): self.index(self.docs[name])[lang]
                  for (lang, ext), name in paths.items() if lang == src or lang in self.targets}
        selected = set(self.options["key"])
        if selected:
            tables = {table: {k: entries[k] for k in entries.keys() & selected} for table, entries in tables.items()}
        if not tables or (selected and not any(tables.values())):
            return
        if not any(lang == src for lang, _ in paths):
            ext = next(iter(paths))[1]
            self.error(f"{parent}{src}.lproj/{stem}.{ext}", "missing-source", "No source table for this group")
            return
        # Foundation prefers a plural dictionary when a plain fallback for
        # the same key is also present. The caller must work with both.
        for lang in {src, *self.targets}:
            plain, plural = tables.get((lang, "strings"), {}), tables.get((lang, "stringsdict"), {})
            for key in plain.keys() & plural.keys():
                wrapper = plural[key][()].value
                reason = f'{paths[lang, "stringsdict"]} takes precedence over this plain fallback'
                flag = ("fallback", "warning", reason)
                if re.fullmatch(r"%(?:1\$)?#@[\w.-]+@", wrapper):
                    count = next(leaf.value_type for p, leaf in plural[key].items() if p)
                    if checks.single_count_type(plain[key][()].value) != count:
                        flag = ("metadata", "blocker", f"{reason}. Verify the shared %{count} argument")
                self.overrides[paths[lang, "strings"], key] = flag
        for locale in self.targets:
            for ext, alt in (("strings", "stringsdict"), ("stringsdict", "strings")):
                original = tables.get((src, ext), {})
                translated = tables.get((locale, ext), {})
                other_source = tables.get((src, alt), {})
                other_target = tables.get((locale, alt), {})
                # Prefer exact file matches. Only cross extensions for a key
                # present in exactly one file on each side.
                outgoing = (original.keys() & other_target.keys()) - translated.keys() - other_source.keys()
                incoming = (translated.keys() & other_source.keys()) - original.keys() - other_target.keys()
                if outgoing:
                    self.table(paths[src, ext], paths[locale, alt], {k: original[k] for k in outgoing},
                               {k: other_target[k] for k in outgoing}, locale)
                    original = {k: v for k, v in original.items() if k not in outgoing}
                if incoming:
                    translated = {k: v for k, v in translated.items() if k not in incoming}
                if not original and not translated:
                    continue
                dest = f"{parent}{locale}.lproj/{stem}.{ext}"
                if dest not in self.files:
                    safe_path(self.root, dest)
                    check_resource_spelling(self.root, dest, {}, allow_missing=True)
                    require(not self.selection or any(Path(dest).is_relative_to(parent) for parent in self.selection),
                            f"Target outside resource selection: {dest}. Include its owning directory or file.")
                    self.files[dest] = None
                elif dest not in self.docs:
                    continue  # a parse error already blocks this table
                origin = paths.get((src, ext)) or paths[src, alt]
                self.table(origin, dest, original, translated, locale)

    @staticmethod
    def index(doc):
        result = defaultdict(lambda: defaultdict(dict))
        for (locale, key, variant), leaf in doc.entries.items():
            result[locale][key][variant] = leaf
        return result

    def error(self, path, category, reason, **details):
        self.errors.append(dict(finding_id=digest([path, category, reason])[:24], file=path,
                                status="blocked", **issue(category, "blocker", reason), **details))

    def context(self, key, name, region):
        contexts = self.cfg.get("context", {})
        common, local = contexts.get(key, {}), contexts.get(name + "#" + key, {})
        hashes = {}
        for facts in (common, local):
            require(isinstance(facts, dict) and isinstance(facts.get("evidence", []), list), f"Invalid context for {key}")
            require(facts.get("risk", "routine") in ("routine", "high"), f"Invalid risk for {key}")
            for file in facts.get("evidence", []):
                require(isinstance(file, str) and not Path(file).is_absolute(), "Expected project-relative evidence")
                if file not in self.evidence:
                    self.evidence[file] = digest(safe_path(self.root, file).read_bytes())
                hashes[file] = self.evidence[file]
        info = common | local
        if hashes:
            info["evidence"] = list(hashes)
        if common.get("risk") == "high":
            info["risk"] = "high"
        if all(isinstance(facts.get("variables"), dict) for facts in (common, local)):
            info["variables"] = common["variables"] | local["variables"]
        checks.validate_context(info)
        for role, labels in info.get("number_roles", {}).items():
            subject = f"number_roles for {name}#{key}, role {role!r}"
            expected = {self.source_profile, region}
            unknown = labels.keys() - REGIONS.values()
            require(not unknown, f"Unsupported profiles {sorted(unknown)} in {subject}. Use {sorted(expected)}.")
            missing = expected - labels.keys()
            require(not missing, f"Missing labels for {sorted(missing)} in {subject}")
        return info, hashes

    def check_source(self, origin, key, source, context):
        """Check source-only forms too, even when no destination locale uses them."""
        catalog = origin.endswith(".xcstrings")

        def problem(path, category, reason, **extra):
            leaf = source.get(path)
            self.error(origin, category, f"{key} {path}: {reason}", key=key, locale=self.source,
                       variant=path, context=context, source=leaf.value if leaf else None,
                       current=None, proposed=None, **extra)

        if any(p[:1] == ("device",) for p in source) and ("device", "other") not in source:
            problem(("device", "other"), "source-device", "Missing device fallback")
        groups = {path[:-1] for path in source if path[-2:-1] == ("plural",)}
        references = {}
        for prefix in groups:
            missing = checks.required(self.source_profile) - {p[-1] for p in source if p[:-1] == prefix}
            if missing:
                problem(prefix, "source-plural", f"missing {sorted(missing)}", missing=sorted(missing))
            siblings = [source[p] for p in sorted(source, key=lambda p: p[-1:] != ("other",)) if p[:-1] == prefix]
            references[prefix] = next((leaf for leaf in siblings
                                       if checks.numeric_arguments(leaf.value, catalog=catalog)), None)
        for path, leaf in source.items():
            conflict = self.docs[origin].format_conflicts.get((self.source, key, path)) if catalog else None
            if path[-2:-1] != ("plural",):
                if conflict:
                    problem(path, "source-placeholder", conflict.reason)
                continue
            other = references[path[:-1]]
            findings = checks.check(leaf.value, leaf.value, self.source_profile, plural=True, catalog=catalog,
                                    source_locale=self.source_profile, context=context)
            if checks.blank(leaf.value):
                findings.append(("source-empty", "blocker", "Empty source form"))
            if leaf.value_type or leaf.arg_num:
                findings.extend(checks.check_variant(leaf.value, leaf.value_type, leaf.arg_num,
                                                     other=other.value if other else None, catalog=catalog))
            if conflict:
                if not any(reason == conflict.reason for _, _, reason in findings):
                    findings.append(("source-plural-type", "blocker", conflict.reason))
            elif other and leaf != other:
                findings.extend(checks.check_plural_source(leaf.value, other.value, leaf.arg_num, catalog=catalog))
            for category, severity, reason in findings:
                if severity == "blocker":
                    problem(path, category, reason)

    def table(self, origin, dest, original, translated, locale):
        region = profile(locale, self.cfg.get("regions", {}))
        if region not in self.rules:
            self.rules[region] = rule_hash(self.source_profile, region)
        policy = digest([self.rules[region], self.cfg.get("style"), self.cfg.get("glossary")])
        for key in sorted(original.keys() | translated.keys()):
            if self.options["key"] and key not in self.options["key"]:
                continue
            exceptions = self.exceptions.get((dest, locale, key), {})
            key_policy = digest([policy, exceptions]) if exceptions else policy
            source, current = original.get(key, {}), translated.get(key, {})
            protected = any(not leaf.translatable or leaf.stale for leaf in source.values())
            if protected:
                self.skipped += 1
                if not current:
                    continue
            context, evidence = self.context(key, origin, region)
            if (origin, key) not in self.checked_sources:
                self.check_source(origin, key, source, context)
                self.checked_sources.add((origin, key))
            terms = [t for t in self.cfg.get("glossary", []) if key not in t.get("exceptions", [])]
            mixed = bool(source and current and origin.endswith(".stringsdict") != dest.endswith(".stringsdict"))
            if mixed:
                try:
                    variants, problems = legacy_variants(source, current, region, context.get("count_domain", {}))
                except ValueError as exc:
                    self.error(dest, "mixed-table", f"{key}: {exc}", key=key, locale=locale, context=context,
                               source=source[()].value, current=current[()].value, proposed=None, variant=())
                    continue
            else:
                variants, problems = variant_map(source, current, region, context.get("count_domain", {}))
            # The wrapper and its inflected nouns are read as one sentence.
            substitution_forms = [[[p, linguistic_leaf(branch)] for p, branch in sorted(table.items())
                                   if p[:1] == ("substitution",)] for table in (source, current)]
            for variant, leaf in sorted(variants.items()):
                target = current.get(variant)
                siblings = {p[-1]: v.value for p, v in source.items() if p and (mixed or p[:-1] == variant[:-1])} \
                    if mixed or variant[-2:-1] == ("plural",) else {}
                bindings = leaf.substitution_args if leaf else None
                substitution = variant[:1] == ("substitution",)
                wrapper = source.get(()) if substitution and not mixed else None
                localized_wrapper = current.get(()) if substitution else None
                row = dict(file=dest, source_file=origin, key=key, variant=variant, locale=locale,
                           profile=region, source_locale=self.source, source_profile=self.source_profile,
                           source=leaf.value if leaf else None, current=target.value if target else None,
                           comment=leaf.comment if leaf else None, state=target.state if target else None,
                           implicit=bool(leaf and leaf.implicit), value_type=leaf.value_type if leaf else None,
                           arg_num=leaf.arg_num if leaf else None, context=context,
                           plural_siblings=siblings, source_substitutions=bindings,
                           source_wrapper=wrapper.value if wrapper else None,
                           current_wrapper=localized_wrapper.value if localized_wrapper else None,
                           target_substitutions=target.substitution_args if target else bindings,
                           terms=applicable_terms(terms, leaf.value, context.get("concepts", []),
                                                  origin.endswith(".xcstrings")) if leaf else [])
                if protected:
                    row["protected"] = True
                overrides = [self.overrides[path, key] for path in dict.fromkeys((origin, dest))
                             if (path, key) in self.overrides]
                row["id"] = unit_id(dest, key, locale, variant)
                # Keep the causes separate so a rescan can explain precisely what changed.
                row["binding"] = dict(
                    resource=digest([self.cfg.get("project_id"), row["id"], origin, self.source, self.source_profile, region]),
                    source=digest([linguistic_leaf(leaf), siblings, row["source_wrapper"],
                                   substitution_forms[0] if not variant else None]),
                    current=digest([row["current"], row["current_wrapper"]]),
                    context=digest([context, evidence, target.comment if target else
                                    (row["comment"] if dest.endswith(".xcstrings") else None),
                                    (target.value_type, target.arg_num) if target else (row["value_type"], row["arg_num"]),
                                    row["target_substitutions"], overrides, protected]),
                    rules=key_policy, plugin_version=self.versions)
                if not variant and substitution_forms[0]:
                    # Preserve the expected set even when the target is initially missing.
                    row["binding"]["substitution_ids"] = sorted(
                        unit_id(dest, key, locale, p) for p in variants if p[:1] == ("substitution",))
                if not variant and substitution_forms[1]:
                    row["binding"]["forms"] = digest(substitution_forms[1])
                row["fingerprint"] = digest(row["binding"])
                flags = list(overrides)
                if not leaf:
                    flags.append(("extra", "blocker", "No matching source key or variation"))
                elif checks.blank(leaf.value):
                    flags.append(("source-empty", "blocker", "The source has no usable text"))
                else:
                    if target is None:
                        flags.append(("missing", "blocker", "Missing target key or required variant"))
                        doc = self.docs.get(dest)
                        if ((doc and not doc.supports_insertion(key, variant)) or
                                (not doc and dest.endswith(".stringsdict"))):
                            if "missing" not in exceptions:
                                flags.append(("native-authoring", "blocker", "Create this entry in Xcode and rescan"))
                        flags.extend(checks.check(leaf.value, leaf.value, self.source_profile,
                                                  catalog=origin.endswith(".xcstrings"), context=context,
                                                  plural="plural" in variant, source_locale=self.source_profile,
                                                  source_substitutions=bindings, target_substitutions=bindings))
                    else:
                        if (target.value_type, target.arg_num) != (leaf.value_type, leaf.arg_num):
                            flags.append(("metadata", "blocker", "Substitution type or index changed"))
                        flags.extend(evaluate(row, target.value))
                        if target.state and target.state != "translated":
                            flags.append(("state", "warning", f"Check Xcode translation state {target.state}"))
                flags.extend(problems)
                problems = []
                row["checks"] = [issue(*f) for f in flags if f[0] not in exceptions
                                 and not (protected and f[0] == "identical")]
                if leaf and source.get(variant) is not leaf:
                    # Several target variants can share one source fallback.
                    for finding in row["checks"]:
                        if finding["category"].startswith("source-"):
                            finding["variant"] = next((p for p, src in source.items() if src is leaf), variant)
                if (not leaf or not target) and not any(f["severity"] == "blocker" for f in row["checks"]):
                    self.skipped += 1
                    continue
                self.rows.append(row)
