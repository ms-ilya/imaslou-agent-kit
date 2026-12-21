# ABOUTME: Detection guidance and non-compliant/compliant pairs for the business rule category (Apple section 3).

Use the rule's `guidance` slug to find the relevant section.
For payment rules, check whether the purchase is digital or physical.
A payment SDK alone cannot establish what the app sells.

## Contents

- Payments and purchases: `digital-goods-outside-iap`,
  `hardcoded-price-string`, `external-purchase-link-unentitled`,
  `receipt-validated-on-device-only`
- Subscriptions and restore: `subscription-terms-not-disclosed`,
  `restore-purchases-absent`
- Randomised items: `loot-box-odds-undisclosed`
- Submission-time (MANUAL): `iap-products-approved`
- Regional and dated (MANUAL): `brazil-alternative-payment-terms`,
  `eu-core-technology-commission`, `korea-grac-rating-override`

## digital-goods-outside-iap

A third-party payment SDK together with digital-purchase vocabulary.

**Do not fire on the SDK alone.** Stripe, PayPal, Braintree, Adyen and Square are
all legitimate and expected in apps selling physical goods or real-world
services. Ride-hailing, delivery, ticketing and marketplace apps all carry one.

Before emitting, look for what is actually charged for. Digital signals:
`subscription`, `premium`, `unlockFeature`, `proVersion`, `removeAds`, `credits`,
`coins`, `tokens`. Physical signals: `shipping`, `address`, `delivery`, `cart`,
`booking`, `reservation`.

```swift
// Non-compliant — a digital unlock through a third-party processor
StripeAPI.charge(amount: 999) { PremiumFeatures.unlock() }

// Compliant — a real-world service, correctly outside IAP
StripeAPI.charge(amount: 1450) { DeliveryOrder.confirm(to: shippingAddress) }
```

State in `unconfirmed` that you could not confirm whether the charge covers a
digital or a physical good. That sentence is what stops this finding being an
accusation.

## hardcoded-price-string

A currency literal in a UI string, in a file that also uses StoreKit. Grades
PROVEN — the literal is at a line.

A hardcoded price is wrong in every storefront but one, and wrong everywhere
after a price change.

```swift
// Non-compliant
Text("$9.99 / month")

// Compliant — the price StoreKit returns, localized
Text(product.displayPrice)
```

**Do not fire on** a currency literal in a comment, a test, or a string that is
plainly not a price (`"$0 balance"` in a placeholder is worth a second look, not
a finding).

## subscription-terms-not-disclosed

An auto-renewable subscription paywall must show price, period, what is
included, and links to terms of service and privacy policy — **on the paywall**,
not only in settings.

Detect subscription APIs together with the absence of terms and privacy
vocabulary. Grade PROBABLE: the links may be built from a constant elsewhere, or
rendered by a paywall SDK.

## restore-purchases-absent

StoreKit purchase code with no `restoreCompletedTransactions`, `AppStore.sync`
or `currentEntitlements`.

Reviewers look for the control specifically. Even where entitlements resolve
automatically from `currentEntitlements` on launch, a visible Restore Purchases
button is what gets tested, so recommend it rather than treating automatic
resolution as sufficient.

**Do not fire when** the app sells only consumables — those are not restorable.

## external-purchase-link-unentitled

Confirm the outbound purchase link. Check the target's entitlements file
for `com.apple.developer.storekit.external-purchase-link`. If the link
matches and the key state is unknown, withhold the rule.

Give both alternatives. Apply for and add the entitlement, or remove the
link and use In-App Purchase. For US-only distribution, include the
catalogue's check under 3.1.1(a) before relying on the allowance.

## receipt-validated-on-device-only

`appStoreReceiptURL` read with no server verification nearby. A **suggestion**,
not a rejection: Apple does not reject for this, but on-device-only validation is
trivially bypassed.

Prefer recommending StoreKit 2's verified transaction result over receipt-file
parsing, which is the older shape this pattern usually indicates.

## loot-box-odds-undisclosed

Randomised purchasable items with no odds vocabulary. Apple requires the odds of
each item type be disclosed before purchase.

**Do not fire when** the randomised item is earned rather than bought. Confirm a
purchase path reaches it; a daily free reward wheel is not a loot box.

## iap-products-approved

MANUAL. Product state lives in App Store Connect. A product identifier in source
proves the app asks for it, not that it exists or is attached to this version.

Show it whenever StoreKit product loading is present, and **list the product
identifiers the scan found**. A list to check beats a reminder to check.

## brazil-alternative-payment-terms

Include this MANUAL check only when the rule's payment pattern matches.
Record the match in `found_because`. Copy the Brazilian storefront and
effective date from `applies_to`. Use the policy state for Brazil from
`CITATION_STATE`. A payment match alone cannot establish distribution.

## eu-core-technology-commission

Always include this MANUAL check with its EU scope, effective date and
policy source state. Ask which business terms the account uses and whether
the commission applies. The project cannot establish the account's terms.

## korea-grac-rating-override

Always include this MANUAL check with its Korean scope, effective date and
policy source state. Before distributing a game there, obtain the GRAC
classification number and enter it in App Store Connect.
