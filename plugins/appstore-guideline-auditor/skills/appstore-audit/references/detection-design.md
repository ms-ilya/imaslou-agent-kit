# ABOUTME: Detection guidance and non-compliant/compliant pairs for the design rule category (Apple section 4).

Use the rule's `guidance` slug to find the relevant section. Read
`login-service-equivalent-option-absent` before reporting a login issue.

## Contents

- Login: `login-service-equivalent-option-absent`
- Minimum functionality: `minimum-functionality-web-wrapper`
- Push notifications: `push-entitlement-unused`, `push-required-to-function`,
  `push-marketing-without-optin`
- Identity: `apple-trademark-in-bundle-id`
- Submission-time (MANUAL): `spam-duplicate-bundle-ids`,
  `age-rating-questionnaire-unanswered`, `age-rating-social-descriptor`,
  `streaming-game-catalogue-rules`

## login-service-equivalent-option-absent

**Two of the four upstream sources state this rule wrongly, and the wrong
version generates false positives against compliant apps.**

What Apple's text actually says: an app using a third-party or social login must
*also offer as an equivalent option* another login service that

1. limits data collection to the user's name and email address,
2. allows the user to keep the email address private, and
3. does not collect interactions with the app for advertising without consent.

Sign in with Apple meets all three. So can an email-and-password login. So can
several others. The requirement is the three criteria — not the brand.

**Therefore: the absence of `ASAuthorizationAppleIDProvider` is not a finding.**
It is one input. Before emitting, establish that no *other* login meeting the
three criteria exists. Look for email sign-in, magic links, phone sign-in, and
read what they collect.

```swift
// Non-compliant — social login is the only option
Button("Continue with Google") { GIDSignIn.sharedInstance.signIn() }

// Compliant — no Sign in with Apple anywhere, and no finding
Button("Continue with email") { EmailAuth.signIn(collecting: [.name, .email]) }
Button("Continue with Google") { GIDSignIn.sharedInstance.signIn() }
```

Grade PROBABLE and state in `unconfirmed` what you could not verify about the
alternative login's data collection. When a compliant alternative exists, emit
nothing at all.

## minimum-functionality-web-wrapper

The rejection shape is a `WKWebView` loading a remote URL **as the app's root
interface**. A web view for one screen — help, checkout, a terms page — is
normal and must not fire.

Confirm what the root actually presents: the `App` scene's root view, or the
window's `rootViewController`. If you cannot establish that the web view is the
root, that is exactly what `unconfirmed` is for.

**Do not fire when** the app has native navigation, native screens and local
data, with web content inside one of them.

## push-entitlement-unused

Check the target's entitlements file for `aps-environment`. Confirm that
the shipping sources have no `registerForRemoteNotifications` call. Cite
the entitlement line. Give both alternatives.

- If the app does not use push, remove the entitlement and Push Notifications capability.
- If the app uses push, call `registerForRemoteNotifications` and implement the delegate callbacks.

Print both. Choosing one silently is the defect this rule exists to demonstrate.

**Do not fire when** the value is `development` and the target is not being
prepared for distribution — though say so rather than staying silent, since
`aps-environment: development` in a release build is its own problem.

## push-required-to-function

Onboarding that will not continue until push permission is granted. The pattern
is a `requestAuthorization` completion whose non-granted branch returns, exits or
dismisses instead of proceeding.

```swift
// Non-compliant — the app is unusable if the user declines
center.requestAuthorization(options: [.alert]) { granted, _ in
    guard granted else { return }   // nothing else happens, ever
    self.showMainScreen()
}

// Compliant — permission changes what happens, not whether it happens
center.requestAuthorization(options: [.alert]) { _, _ in
    self.showMainScreen()
}
```

## push-marketing-without-optin

Promotional push with no in-app opt-out separate from transactional messages.
Look for campaign or marketing vocabulary in notification code, and for the
absence of a notification-preferences surface.

Grade PROBABLE — whether a notification is promotional is a judgement about
content, and the symbol name is a proxy for it.

## apple-trademark-in-bundle-id

An Apple mark as a **component** of the bundle identifier or display name.

Match component boundaries, not substrings. `com.pineapple.notes` contains
"apple" and is fine. `com.example.iphonetools` is a component containing
"iphone" and is not.

## spam-duplicate-bundle-ids

Always include this MANUAL check. Ask whether the account ships near-identical
apps. A single repository cannot establish the account's other submissions.

## age-rating-questionnaire-unanswered

Always include this MANUAL check. Ask about the updated questionnaire,
including Time Allowances. Omit `found_because`. Keep `guideline: null`.
Copy the effective date from the rule and give the policy source state.
Retrieving a page does not verify the date.

## age-rating-social-descriptor

Include this separate MANUAL check only for a matching user-to-user feature.
Check the full symbol in context. Record the match in `found_because`.

- Check symbols such as `sendMessage`, `followUser` and `postComment`.
- Exclude transport, diagnostics and geometry. Examples include WebRTC
  signalling, `errorMessage` and `followDistance`.

## streaming-game-catalogue-rules

MANUAL. Mini apps, mini games, chatbots, plug-ins and emulators may be offered
only under 4.7's conditions, and whether the remote catalogue meets them depends
on what it serves at review time.

Show it when the scan found emulator, mini-app or plug-in vocabulary, and name
what it found. The developer needs to know which symbol triggered it, because
the answer is often "that is not what this is".
