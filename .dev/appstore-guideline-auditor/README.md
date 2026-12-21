# Maintainer tooling — appstore-guideline-auditor

Run the offline checks from the repository root.

```sh
bash .dev/appstore-guideline-auditor/selftest.sh
```

The self-test creates temporary Xcode project fixtures and checks context
collection, catalogue validation and finding reports. It needs neither Xcode
nor network access. The marketplace installs only the plugin directory.

## Check the audit instructions offline

Use one shipping target with a camera access request and no privacy manifest.
Run the [category auditor](../../plugins/appstore-guideline-auditor/agents/rule-category-auditor.md)
on the relevant rules. Check the [report](../../plugins/appstore-guideline-auditor/skills/appstore-audit/references/report-format.md)
against the corresponding rules for [privacy and camera access](../../plugins/appstore-guideline-auditor/rules/legal.json),
[push](../../plugins/appstore-guideline-auditor/rules/design.json)
and [URL schemes](../../plugins/appstore-guideline-auditor/rules/performance.json).

| Input | Expected result |
|---|---|
| Generated plist with `info_plist_keys: []` | Cite the camera request line. For the missing manifest, cite the `pbxproj` path from `context.json` without a line. Keep both critical findings PROVEN. |
| Unresolved plist with `info_plist_keys: null` | Withhold both rules. Keep both unconditional legal checklist items. |
| Device discovery alone and an unresolved plist | Rule out the camera finding. Withhold the manifest rule. |
| Unreadable entitlements and a shipping registration call | Rule out `push-entitlement-unused`. |
| Unreadable plist and a shipping `prefs:root=` URL | Report `url-scheme-reserved-collision` using the source line. |

For the missing manifest, check the target and Copy Bundle Resources steps.
The empty array requires both conditions. The target uses no required-reason
API and collects no data. Expect unverified citations and no storefront or date.
