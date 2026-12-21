# ABOUTME: Detection guidance and non-compliant/compliant pairs for the legal rule category (Apple section 5).

Use the rule's `guidance` slug to find the relevant section.

## Contents

- Privacy manifests: `privacy-manifest-absent`,
  `privacy-manifest-extension-missing`, `required-reason-api-undeclared`,
  `third-party-sdk-privacy-manifest-missing`
- Usage descriptions and tracking: `usage-description-missing`,
  `usage-description-vague`, `att-usage-description-missing`,
  `att-prompt-at-launch`
- Accounts and stored data: `account-deletion-absent`,
  `siwa-token-revocation-missing`, `sensitive-data-in-userdefaults`,
  `data-collection-without-consent`
- Transport and export: `app-transport-security-disabled`,
  `export-compliance-undeclared`
- Submission-time (MANUAL): `privacy-policy-url-absent`,
  `privacy-nutrition-labels-match-build`

## privacy-manifest-absent

Use `privacy_manifest_source` for the manifest clause. A `file` rules out
absence. The collector does not verify Copy Bundle Resources membership.
For `unattributed`, name the candidate paths from `all_privacy_manifests`
in the withheld reason.

Only `none-in-project` establishes absence. This rule also requires a target
plist. Check `info_plist_source`, including generated plists. If the plist
is unresolved, withhold the rule. For confirmed absence, cite the actual
plist or the project file that declares the generated plist. Set
`absence: true` and omit the line number.

## privacy-manifest-extension-missing

Check `product_type` against the rule's exact value. Several product types
share `kind: app-extension`. Apply the same manifest states to the matching
extension. This rule has no plist clause. If only the app has an
associated manifest, withhold the extension rule and identify the candidate
files to check in the extension's Copy Bundle Resources.

## required-reason-api-undeclared

Five categories, each with approved reason codes:

| API surface | Category | Common reason |
|---|---|---|
| `UserDefaults` | `NSPrivacyAccessedAPICategoryUserDefaults` | `CA92.1`, or `1C8F.1` via App Groups |
| `mach_absolute_time`, `systemUptime` | `NSPrivacyAccessedAPICategorySystemBootTime` | `35F9.1` |
| `volumeAvailableCapacity` | `NSPrivacyAccessedAPICategoryDiskSpace` | `E174.1` |
| `contentModificationDate`, `creationDate` | `NSPrivacyAccessedAPICategoryFileTimestamp` | `C617.1` |
| `activeInputModes` | `NSPrivacyAccessedAPICategoryActiveKeyboards` | `3EC4.1` |

Exclude `identifierForVendor`. Do not invent a `DeviceID` category.

The catalogue caps this rule at PROBABLE. Quote the API call. Check the
associated manifest for the category. A call alone cannot establish that
the declaration is missing. State what remains unconfirmed.

If the manifest covers the call, omit the finding. A dependency name alone
cannot establish a symbol match. Check the separate SDK rule.

## usage-description-missing

Confirm a protected operation in Swift. Check the corresponding key in the
target's `info_plist_keys`. An empty list confirms absence. If the list is
`null` and the operation matches, withhold the rule.

`PROJECT_FILE` lists sources for the whole project. Apply the category
auditor's multi-target limit. Do not flag a widget for a call in the app.

Use the API names below to locate candidates. Trace the concrete operation that
requests permission or accesses protected data and cite its call site. For camera
access, `AVCaptureDevice.requestAccess(for: .video)` or creating an
`AVCaptureDeviceInput` for video provides that evidence. A call to
`AVCaptureDevice.default(for: .video)` alone locates a device. Follow its uses
before reporting a missing usage description. [Apple’s capture authorization documentation](https://developer.apple.com/documentation/avfoundation/requesting-authorization-to-capture-and-save-media)

| API | Key |
|---|---|
| `AVCaptureDevice`, `AVCaptureSession` | `NSCameraUsageDescription` |
| `AVAudioRecorder`, `requestRecordPermission` | `NSMicrophoneUsageDescription` |
| `PHPhotoLibrary`, `PHAsset` | `NSPhotoLibraryUsageDescription` |
| `CLLocationManager` (whenInUse) | `NSLocationWhenInUseUsageDescription` |
| `CLLocationManager` (always) | `NSLocationAlwaysAndWhenInUseUsageDescription` |
| `CNContactStore` | `NSContactsUsageDescription` |
| `EKEventStore` | `NSCalendarsFullAccessUsageDescription` (iOS 17+) |
| `CBCentralManager` | `NSBluetoothAlwaysUsageDescription` |
| `CMMotionManager`, `CMPedometer` | `NSMotionUsageDescription` |
| `SFSpeechRecognizer` | `NSSpeechRecognitionUsageDescription` |
| `HKHealthStore` (read) | `NSHealthShareUsageDescription` |
| `HKHealthStore` (write) | `NSHealthUpdateUsageDescription` |
| `LAContext` with biometrics | `NSFaceIDUsageDescription` |
| `ATTrackingManager` | `NSUserTrackingUsageDescription` |
| `NFCTagReaderSession` | `NFCReaderUsageDescription` |
| `MPMediaLibrary` | `NSAppleMusicUsageDescription` |
| `NWBrowser`, Bonjour | `NSLocalNetworkUsageDescription` |

**Do not fire when** the call is inside `#if DEBUG`, in a test target, or in a
file `PROJECT_FILE`'s `sources` list does not contain.

## usage-description-vague

Apple rejects strings that restate the permission instead of naming the feature.

```swift
// Non-compliant — says nothing the dialog title did not already say
<key>NSCameraUsageDescription</key>
<string>This app needs camera access</string>

// Compliant — names the feature and what breaks without it
<key>NSCameraUsageDescription</key>
<string>Scan a receipt to attach it to an expense you are filing.</string>
```

Two signals: under roughly 25 characters, or opening with "we need" / "this app
needs" / "required for". Both are heuristics — grade PROBABLE and quote the
string, so the reader can disagree in one glance.

## att-usage-description-missing

Trace the `ATTrackingManager` call. Check `NSUserTrackingUsageDescription`
using the same key and target checks as `usage-description-missing`.

## att-prompt-at-launch

The request must come after the user has seen enough to answer it. The pattern
that fails is a request inside `application(_:didFinishLaunchingWithOptions:)`
or a root `.task` that runs before any screen renders.

Match on **proximity within a method body**, not co-occurrence in a file. A file
containing both a launch method and a tracking request elsewhere is normal.

**Do not fire when** the request follows an onboarding completion check.

## account-deletion-absent

Account creation present, deletion absent. Deletion must be reachable in-app;
a mailto: link or a website form does not satisfy it.

Grade PROBABLE. The absence of a `deleteAccount` symbol does not prove the app
has no deletion path — it may be spelled differently, or live behind a web view
— and saying so in `unconfirmed` is the difference between a finding and an
accusation.

**Do not fire when** the app only authenticates against accounts created
elsewhere. Confirm a sign-up path exists first.

## siwa-token-revocation-missing

Sign in with Apple plus a deletion flow, with no call to Apple's revocation
endpoint. Deleting the local record while leaving the Apple credential live is
treated as incomplete deletion.

The refresh token is needed to revoke, so an app that never stored one cannot
comply without a change at sign-in time as well. Say that in the resolution when
you see no token storage.

## sensitive-data-in-userdefaults

Match the **key name**, not the value: `UserDefaults` within a short distance of
`password`, `token`, `secret`, `apiKey`, `credential`.

**Do not fire when** the key is a count, a flag or a timestamp about a secret
rather than the secret — `hasStoredToken`, `tokenRefreshCount`. Quote the key so
this is checkable.

## third-party-sdk-privacy-manifest-missing

Apple publishes a list of commonly-used SDKs that must each ship a privacy
manifest and a signature. Match the dependency name in the package manifest.

Grade PROBABLE always: the package manifest names the dependency, not its
version's manifest contents. Say in `unconfirmed` that the SDK version's own
`PrivacyInfo.xcprivacy` was not inspected.

## privacy-policy-url-absent

Always include this MANUAL check. A URL in source cannot establish the URL
in App Store Connect or its reachability.

## privacy-nutrition-labels-match-build

Always include this MANUAL check. Name any SDKs found. Ask the developer
to check the declarations in App Store Connect.

## export-compliance-undeclared

Confirm a target plist and check its keys for `ITSAppUsesNonExemptEncryption`.
If the keys are unknown, withhold the rule. For confirmed absence, cite the
plist or the project file that generates it. Keep `guideline: null`.

## app-transport-security-disabled

`NSAllowsArbitraryLoads` true. Grades PROVEN.

```xml
<!-- Non-compliant — every connection, for one legacy host -->
<key>NSAppTransportSecurity</key>
<dict><key>NSAllowsArbitraryLoads</key><true/></dict>

<!-- Compliant — scoped to the host that needs it -->
<key>NSAppTransportSecurity</key>
<dict><key>NSExceptionDomains</key><dict>
  <key>legacy.example.com</key>
  <dict><key>NSExceptionAllowsInsecureHTTPLoads</key><true/></dict>
</dict></dict>
```

`NSAllowsArbitraryLoadsInWebContent` is a different key and is legitimate for an
app that loads arbitrary user-supplied web pages. Do not fire on it.

## data-collection-without-consent

Analytics or advertising SDK initialised inside the launch path, before any
consent gate. Match proximity within the launch method.

**Do not fire when** the SDK is configured in a mode that buffers without
transmitting, or when a consent check precedes it in the same method. Both are
common and both are compliant.
