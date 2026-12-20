# Spot-check sheets: filled by a model, not a human

These 11 sheets were filled by Claude (Opus 5.5) in a claude.ai chat session, separate from the grading runs.
They were **not** checked by a human.

**This replaces the planned human (H1) check.** Record it as a freeze amendment before recomputing.

## Wording for the report

> Spot checks were performed by a second Claude session (same model family as the grader), not by a human. Results are AI-graded with a same-family cross-check and are not human-verified.

## Notes for the recompute

- Use the same pass rules as before:
  - aliases and paraphrases: at least 14 of 15 in agreement;
  - labels: at least 18 of 20 in agreement.
- Aster's aliases are checked against the corpus generator, which defines every codename. Ground truth is known there.
- The checker is the same model family as the grader, so its agreement is weaker evidence than an independent check.
- Every "no" has a reason in its note.
