# A partial verifier record cannot finish a finding or replace its earlier verdict.
def recorded_verdicts:
    select(.agent == "finding-verifier") | .verdicts[]? | objects
    | select((.id | type) == "string" and
             (.verdict == "confirmed" or .verdict == "refuted" or .verdict == "uncertain"));
