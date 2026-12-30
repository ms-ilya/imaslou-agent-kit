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
- Preserve simple named tokens such as `{name}`, `{{user.id}}`, `%{file}` or
  `${price}` exactly. They can move. Complex [ICU messages](https://unicode-org.github.io/icu/userguide/format_parse/messages/)
  are outside this Apple workflow. A comma after a brace argument triggers
  `unsupported-icu`. Other unrecognized brace expressions also block. Verify
  custom interpolators and literal percent signs against their actual callers.
  The checker treats a standalone `% d` after a number as a space-flagged
  conversion and `20% off` as prose. A conversion touching a word can be
  ambiguous. Inspect the caller before accepting it. In a format string use
  `%%` for a literal percent and explicit indexes to clarify binding.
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

## Plural review

[Apple's plural format](https://developer.apple.com/documentation/xcode/localizing-strings-that-contain-plurals)
requires `other` and permits a branch to spell out a count. Our translation
quality check also requires the common cardinal branches from
[CLDR 49](https://www.unicode.org/cldr/charts/49/supplemental/language_plural_rules.html).
Check `one` in all six profiles and `few` and `many` in Russian. For French,
Spanish and Brazilian Portuguese, inspect a `million` warning against the actual
range, compact formatting and supported OS versions. An Apple `zero` override
can be intentional. Check exact-zero behavior on the target device.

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
short controls even without a warning.

Pseudo previews accent unprotected Latin vowels, bracket the text and add about
one third of its estimated width in padding. Unsupported or malformed syntax
returns the original unchanged. Never apply preview values. Test the actual
screen with real interpolated data, larger text sizes and a narrow device.
Record what was visible, clipped or unavailable.
