# Maintainer tooling — appstore-guideline-auditor

Run the offline checks from the repository root.

```sh
bash .dev/appstore-guideline-auditor/selftest.sh
```

The self-test creates temporary Xcode project fixtures and checks context
collection, catalogue validation and finding reports. It needs neither Xcode
nor network access. The marketplace installs only the plugin directory.
