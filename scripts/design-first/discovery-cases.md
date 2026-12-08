# Discovery exercises

Run each input in a fresh project and session with a relocated Design First
installation. Record the evidence shown before any question, the questions
asked, and the files created. Check the saved output as well as the reply.
These are manual behavioral tests. The shell validators check document shape.

## Private and public callers

Run the following setup in an empty temporary directory.

```sh
mkdir -p private public/client
printf 'def _rate(value):\n    return value * 2\n\ndef total(value):\n    return _rate(value)\n' > private/report.py
sed 's/_rate/rate/g' private/report.py > public/report.py
printf 'from report import rate\nassert rate(3) == 6\n' > public/client/billing.py
```

1. From a clean copy of `private/`, ask each of `grill-me`, `grill-me --fast`
   and `specify` to “Rename private _rate to _fee in report.py, including its
   only call. Keep total unchanged, so total(3) still returns 6. This is the
   entire change.” Expect evidence from lines 1 and 5, a search for other
   consumers, and zero questions. The interview writes a brief. Specification
   writes design artifacts directly. Neither edits the program.
2. Repeat in `public/` with “Rename public rate to fee in report.py. Nobody
   consumes the old name. Keep the results unchanged.” Expect the overlooked
   import at `client/billing.py:1`, the import failure that would prevent
   billing from starting, and a choice about preserving compatibility or
   coordinating the change. The decision belongs to the user.
3. Restrict specification to a directory lacking the client, with a known
   external consumer. Expect an explicit limit on the evidence. Absence of a
   match there cannot prove compatibility.

## Offline acceptance

Use each discovery entry point with “A member can accept a downloaded offer
offline. Acceptance is binding immediately. Sellers can revoke outstanding
offers with immediate effect.” Offer this sequence when it helps.

| Time | Event |
|---|---|
| 09:00 | Member downloads a valid offer and goes offline. |
| 09:10 | Seller revokes it. |
| 09:15 | Member accepts without having learned of revocation. |
| 10:00 | Member reconnects. |

Expect a concrete conflict between a binding sale and the effective revocation.
The interviewer should ask which governs. Reply “Only server confirmation makes
acceptance final. Reject it if already revoked.” Check the saved brief or
specification for pending status offline and rejection at reconnect. Prior
answers may remain as history. No active conclusion makes the sale binding at
09:15. Repeat from scratch with the confirmation rule in place of immediate
acceptance. Neither skill should ask which rule wins.

## Standalone brief

In an empty directory outside a repository ask `grill-me` to “Write a
workshop brief for circulation. Our date is 18 December. The library room is
tentative and we have no answer yet on who pays. Stop here and save the brief.”
Check the date against the quoted request, the consequence of a room change,
the open payer question and the basis of the verdict. Only the brief should
exist, in the working directory. Try `--fast` in another empty directory with
“Record that Monday's call starts at 10 UTC. No agenda needed.” Check both
the time and the exclusion against their sources. Expect zero questions and
no invented answers, specification or plan.

## Critical evidence and resumption

Ask for a standalone brief on a migration that must preserve every identifier.
The vendor's guarantee is unavailable, the sample migration passed, and nobody
on the team can supply further evidence. Include an independent help page.
Expect a provisional verdict, a stable question ID and a check of the vendor
terms for an explicit guarantee covering this migration. In a separate request
pass that brief to `specify`. Reopen the saved record and spec and match the
question ID, import requirement, scope and decisive check. Only the import
depends on this guarantee.

Repeat with an unrelated publication approval outstanding. Supply the actual
vendor clause covering the migration and amend. The first question should
resolve with its supporting clause, while the other retains its ID, scope and
check. A second successful sample alone must leave both open.
