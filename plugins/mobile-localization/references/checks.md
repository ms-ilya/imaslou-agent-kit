# Reading technical results

Use the [format guide](formats.md) for parsing and write limits. Run the same
checks against both the existing locale and each exact proposed replacement.
Resolve every blocker before applying that change. Record what you verified for
each warning. A clean string comparison leaves wording, caller behavior, layout
and any unsupported syntax unverified.

## Arguments and structure

- Compare decoded values. A `source-` prefix identifies a problem in the original.
  Recheck the call site and real argument types. When changing word order, number
  every argument consistently. For example, `%@ has %lld files` can become
  `%2$lld Dateien gehören %1$@`. The checker binds sequential arguments, explicit
  indexes, dynamic widths and precisions, then compares occurrences, types,
  formatting and escaped percent signs. In a catalog, `%#@name@` binds to
  the substitution's `argNum` when supplied. An explicit index must match it.
  With `count` bound to argument 2, `%@ with %#@count@` can become
  `%#@count@ für %1$@`. The object still needs its index after moving.
  See [Apple format specifiers](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/Strings/Articles/formatSpecifiers.html).
- In a [string catalog](formats.md#named-catalog-arguments), preserve each
  parameter name and its caller position. For `Из %(total)lld выбрано %(first)lld`,
  use `%2$(first)lld of %1$(total)lld selected`. Omitting the indexes reverses
  the two amounts. The type alone cannot distinguish them. Check the original
  token, position and use count in any `placeholder` finding.
- Preserve simple named tokens such as `{name}`, `{{user.id}}`, `%{file}` or
  `${price}` exactly. They can move. Complex [ICU messages](https://unicode-org.github.io/icu/userguide/format_parse/messages/)
  are outside this Apple workflow. A comma after a brace argument triggers
  `unsupported-icu`. Other unrecognized brace expressions also block. Verify
  custom interpolators and literal percent signs against their actual callers.
  Keep the single percent signs in static text such as `From 40% to 20%`,
  `De 40 % a 20 %`, `20% off` and `20 % d’économie`. The two percentages
  establish a range. A URL escape such as `%02d` next to another catalog
  argument can consume a parameter and shift the positions that follow it.
  The checker still binds `%to` and the space-flagged `% d` in `Sensor 1 % d °C`.
  For `percent-context` or `format-context`, inspect the generated signature,
  actual caller and argument list. A generated static property can still be
  passed to a formatter. In a printf call use `%%` for a literal percent,
  as in `%lld%%`.
  Correct syntax errors first and rescan. Failed argument parsing prevents
  comparisons that depend on separating format syntax from displayed values.
- Keep the order and spelling of inline tags and their attributes. The parser
  checks XML-style nesting, accepts bare `<br>` and `<hr>` and compares character
  references. For Markdown it tracks paired inline emphasis, code, inline links
  and images, including balanced parentheses and Apple inflection destinations.
  Review the scope of emphasis and the label paired with each destination.
  Complex HTML, templating, block Markdown, reference links and full CommonMark
  delimiter rules require separate checks.
- Review any difference in escapes, newlines, tabs, direction controls, URLs,
  email addresses, currency signs or codes, technical tokens and literal numbers.
  Numeric comparison uses the assigned profiles' decimal separators and supports
  grouped digits, including nonbreaking spaces, and leading fractions such as
  `.99 USD` in en-US and `0,99 USD` in de-DE. Inspect dates, versions, units,
  signs and which value belongs to which noun. URL boundaries and identifiers
  such as `ERR_42`, `AB-123` and `com.example.app` are lexical heuristics.
  Add product-specific protected names to the glossary.
- Empty checks include invisible formatting and combining marks on their own.
  Compare the label for each link and the visible text inside markup. Verify
  literal URL escapes with the caller. A standalone format like `/%02d`
  can consume an argument even though its first three characters look like
  a URI escape.
- Check qualified currencies such as `US$` and `R$`, negative sums, percent
  signs and each adjacent number or argument. Unambiguous rebindings block.
  Inspect detached symbols and ambiguous boundaries manually. Roles still
  matter when both numbers carry the same currency. For example, swapping
  the initial and renewal prices can preserve both amounts.
- Numeric calendar dates with a four-digit year are compared as month/day/year
  in en-US, day.month.year in de-DE and ru-RU, and day/month/year in the
  other profiles. Confirm any date-like version, abbreviated date, time,
  timezone and custom formatter against the caller.

## Values and line breaks

Offsets start at zero in the decoded text. Inspect both fragments. For
`Первая ступень` → `Level 1`, verify the meaning of the ordinal with the
reviewer. A digit changed to a word, or vice versa, still blocks writing.
Check the sign separately. A reward of `+9` can carry information lost in `9`.

Swapping `Цена 9. Приз 10.` to `Price 10. Prize 9.` keeps both values.
Without confirmed labels, a change in the order of distinct literal numbers
raises a `number-role` warning. Check roles even if only the nouns moved.
Where callers establish stable labels, include the following facts on the
relevant key in [project context](project.md).

```json
{
  "number_roles": {
    "price": {"ru-RU": "Цена", "en-US": "Price"},
    "prize": {"ru-RU": "Приз", "en-US": "Prize"}
  },
  "line_breaks": {"kind": "required", "purpose": "Separate the title from its description"}
}
```

Provide a label for each applicable profile, including the source. It must
immediately precede exactly one number or argument. A colon or `=`, a plus
or minus and a currency may intervene. Matching ignores case. A missing, ambiguous or
reassigned value blocks approval. Whole labeled phrases may move together.
Use these constraints only where they hold across the key's variants.

Changed controls block by default. A documented `line_breaks.kind` of `layout`
with a specific `purpose` makes a change confined to line feeds a warning
for UI inspection. Other escapes and mixed controls stay strict. Compare
empty lines and placement relative to values. Review the intended break in
prose manually when no matching value anchors it.

## Plural review

[Apple's plural format](https://developer.apple.com/documentation/xcode/localizing-strings-that-contain-plurals)
requires `other` and permits a branch to spell out a count. Our translation
quality check also requires the common cardinal branches from
[CLDR 49](https://www.unicode.org/cldr/charts/49/supplemental/language_plural_rules.html).
Check `one` in all six profiles and `few` and `many` in Russian. For French,
Spanish and Brazilian Portuguese, inspect a `million` warning against the actual
range, compact formatting and supported OS versions. For a single counter
displaying whole numbers from 0 to 366, add
`"count_domain": {"min": 0, "max": 366, "format": "integer"}` in key
context. This range excludes nonzero multiples of a million. Retain
the warning for uncertain ranges, compact output or multiple counters.
Never add `many` on this signal alone. An Apple `zero` override can be
intentional. Check exact-zero behavior on the target device.

For substitutions, the declared `argNum` or the surrounding format determines
the first implicit argument inside each form. In `Folder %d: %#@count@`,
the count is argument 2. In its forms `%d` and `%2$d` show that count,
while `%1$d` shows the folder number. An ambiguous reference to the same
name at multiple positions requires clarification in Xcode. Where both source siblings
show numbers, `check_plural_source` compares their numeric arguments using
`other` when possible, otherwise a numeric sibling. A translation may display a count spelled out in the original only
when the source `other` branch establishes its type, position, formatting and
multiplicity. Missing evidence blocks adding a count. An allowed change between
a single displayed and spelled-out count produces a `plural-count` warning.
Test whether one fixed word can really cover that category. Russian `one`
also covers 21, 31 and 101. A change to the count's type or index, a missing
name or an unresolved multi-argument mismatch blocks the change.

## Layout risk

The `overflow` warning prioritizes strings whose visible estimate reaches at
least 14 units and 150% of the original. This estimate ignores whitespace,
combining marks and protected spans, and counts wide characters twice. Check
short controls even without a warning. Add an explicit `layout_risk` and
short and long `samples` in key context. The `layout_risks` list in the
JSON report keeps those cases alongside predicted expansion. Try a narrow
screen with large type and check whether punctuation, a currency or a unit
wraps onto its own line. Keep the forecast separate from a width measurement
and from [observations on the device](ux.md#check-the-result-on-a-device-when-available).

Pseudo previews preserve format tokens, accent unprotected Latin vowels,
bracket the text and add about one third of its estimated width in padding.
Unsupported or malformed syntax returns the original unchanged.
Never apply preview values. Test the actual
screen with real interpolated data, larger text sizes and a narrow device.
Record what was visible, clipped or unavailable.
