# Apple resource coverage

Use the project's source tables, before compilation. Confirm the owning target, table and development language in Xcode. A new locale in a resource does not register that language with an app target. Leave configuration, source code and generated products alone.

| Input | Read and compare | Permitted edits after approval |
|---|---|---|
| UTF-8 `.xcstrings` version 1.0 | Catalog language, key, comment, translation and extraction states, device and plural variations, named plural substitutions with type and argument number when declared | Replace selected values or add localizations and variants to existing keys. New units get `machine_translated`. |
| Quoted `.strings` in `.lproj` | Table path, key, leading comments, escaped value | Replace values, append missing translations or populate a new target table with authorized source keys. |
| XML plist `.strings` in `.lproj` | Top-level string dictionary | Replace existing values. |
| XML plist `.stringsdict` in `.lproj` | Format string, named variables, numeric types and plural categories | Replace existing values or add categories under existing variables. Create missing tables, keys and variable definitions in Xcode. |

The reader rejects duplicate keys, malformed documents and unsupported structures. The writer patches original token ranges, reparses the result and checks the requested values and untouched entries. It preserves comments, ordering, existing states, unrelated metadata, line endings and byte order marks. A replacement may spell escapes differently inside the edited value. An unchanged value retains its original spelling.

## Catalog decisions

- Compare catalog keys under Unicode canonical equivalence. Xcode can collapse two spellings of the same key into one compiled entry. Keep the original spelling of each unique key. NUL characters in catalog keys or values are unsupported.
- A missing source localization means the key is the implicit source value. Confirm that meaning from the caller before translating an identifier like `checkout.submit`. Hold it if no default text can be verified. Never rewrite a key as source copy.
- Keep `shouldTranslate: false` and stale extraction entries out of translation and write-back. Xcode can still compile existing translations, so they receive technical checks. Resolve their blockers in Xcode. Investigate `new`, `needs_review` and machine translations there too. A reviewed candidate does not silently upgrade existing platform state.
- Read a variant as alternating dimension and case, for example `device / iphone / plural / few`. A specific device can vary by count. The adapter recognizes `iphone`, `ipad`, `ipod`, `mac`, `appletv`, `applewatch`, `applevision` and `other`. Require the general device value `other` even if only one specific device is listed. Plural cases and this fallback must be terminal values. Inspect unfamiliar selectors or unmatched branches in Xcode. Never delete an unmatched variant.
- Include `other` when adding a plural group. A worded singular can omit the displayed count. Check that its meaning holds for every number that selects that case. Xcode needs a numeric argument in at least one branch, a matching explicit source value with a numeric argument, or a numeric `formatSpecifier` on a named substitution. A numeric placeholder in the key alone cannot supply this information.
- For inferred counts, keep one numeric format. Xcode rejects competing specifiers such as `%d` and `%lld`. Dynamic width or precision, a space flag, `#`, an apostrophe or a precision point without digits can prevent count inference. The adapter stops on ambiguous positions such as `%1$d` and `%2$d` in a single branch. Xcode can compile this case with a warning. Resolve the binding with a named substitution in Xcode.
- The adapter accepts bare numeric types such as `lld` in explicit `formatSpecifier` metadata. Displayed placeholders can include formatting. Verify metadata with embedded formatting such as `02d` separately in Xcode.
- For a new substitution, provide the wrapper and related branches together. Keep the name, position and type. The path `substitution / photos / plural / other` identifies the fallback. With `argNum` 2, Xcode compiles `%#@photos@ von %1$@` as `%2$#@photos@ von %1$@`. The checker reads the binding while the writer preserves the wrapper spelling. The adapter supports named plural substitutions on a plain localization. Inspect combinations of device variations and named substitutions separately in Xcode.

## Legacy tables

Match the same parent, relative table name and key across language folders. A plain `.strings` value can correspond to a plural `.stringsdict` value in another language. This requires a single numeric argument and a wrapper consisting solely of the plural reference, such as `%#@count@`. Check the forms individually. In the reverse direction compare the plain translation with the source `other` and inspect all source siblings. More complex mixed templates require review in Xcode. Existing same-extension matches take precedence. No automatic file conversion occurs.

If both files define a key in the same locale, Foundation prefers the plural dictionary. Review the plain fallback separately. A conflicting argument for a single count blocks acceptance. Verify compound wrappers against the caller.

Resolve `Base.lproj` explicitly. Legacy readers support UTF-8 and BOM-marked UTF-16 in either byte order. Quoted tables support block and line comments, common escaped characters, ASCII octal escapes and UTF-16 `\Uhhhh` sequences. Unicode line and paragraph separators end a line comment. Keep nonbreaking spaces inside quoted strings. Unsupported inputs include unquoted assignments, binary plists, custom XML entities, comments inside XML values, and nonplural `.stringsdict` rules.

In a plural dictionary, `other` is structurally required. Additional language coverage matters even where Apple can fall back. Keep an intentional `zero` message and check regional counts with the language profile. Avoid replacing a localized count with a literal digit.

## Verification limits

The offline checks inspect resource semantics within this subset. They cannot establish actual argument types at callers, target membership, device layout or successful compilation. For an authorized release check on a Mac use a selected Xcode installation and an empty disposable output directory. Capture command failures and inspect the compiled table. Keep generated files out of the project.

```sh
xcrun xcstringstool compile "$catalog" --output-directory "$scratch"
plutil -lint "$legacy_table"
```

If unavailable, retain the local check results and report the Apple checks as unverified. Android XML, Flutter ARB, React Native JSON, arbitrary JSON, ICU MessageFormat, storyboards and XLIFF import or export are outside this adapter. Never infer successful coverage from discovery of an Apple file in a mixed project.

Apple describes [catalog variants and source context](https://developer.apple.com/documentation/xcode/localizing-and-varying-text-with-a-string-catalog), [agent-produced translation states](https://developer.apple.com/documentation/xcode/localizing-your-app-using-agents), [legacy string resources](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/LoadingResources/Strings/Strings.html) and [plural dictionary requirements](https://developer.apple.com/documentation/xcode/localizing-strings-that-contain-plurals).
