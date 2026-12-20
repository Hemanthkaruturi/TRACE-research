---
id: 007-deferred-blind-domains
spec: spec.md
spec_version: 4ca7e251c7ae95a0bcc55421113542b6f1a2b2be99843977531b1c0dda20f1f6
created: 2026-12-20
---

# Plan: Deferred blind-question domains

> **Deferred — not done.** No plan is made until Hemanth starts this work. It would reuse the 005 labelling, pooling and grading code and the 006 runner, with no new code expected.

## 1. Approach
Deferred. Reuse 005's pooling, labelling and grading and 006's runner on the frozen blind files.

## 2. Affected modules and files
None expected; decided when the work starts.

## 3. Data model and migrations
None.

## 4. Interfaces and contracts
None new.

## 5. Failure modes and edge cases
A changed blind file fails the hash check (AC-1).

## 6. Test strategy
E1 and E2, when the work starts.

## 7. Rollout and rollback
Not applicable while deferred.
