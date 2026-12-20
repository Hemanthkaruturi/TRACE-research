---
id: 007-deferred-blind-domains
rfc: RFC-0006
title: "Deferred: blind-question labelling and scoring for Wikinews, SEC, LegalBench-RAG and SciFact"
status: approved
created: 2026-12-20
author: Claude Opus 5.5, drafted for Hemanth
requested_by: Hemanth
owner: Hemanth
implemented_by: []
support: []
extends: []
depends_on: [005-cross-domain-confirmation]
builds_against: []
amends: []
approved_by: [karuturihemanth@gmail.com]
---

# Spec: Deferred blind-question domains

> **Deferred — not done.** This spec holds work moved out of 005-cross-domain-confirmation so that spec can close. Nothing here has been labelled, scored or reported. It is not scheduled; Hemanth decides when, or whether, it starts, and it needs its own approval, plan and tasks then.

## 1. Problem
RFC-0006 planned blind questions for five domains. Only EnterpriseRAG-Bench 20M was labelled and scored. English Wikinews and SEC EDGAR 10-K filings have only blind questions, so they were not scored at all. LegalBench-RAG and SciFact were scored on their original and paraphrase questions only. Labelling stopped to stay within the Claude plan's usage (Wikinews 3 of 40, LegalBench-RAG 14 of 30, SEC and SciFact none).

## 2. Users and context
Hemanth, when deciding whether the provisional default (S7, from 006-efficiency-round) holds on news, financial filings and the blind sets of legal and science text. Roles and grading are as 005 §2.

## 3. User stories
- **US-1**: As Hemanth, I want the Wikinews and SEC domains scored, so the default is checked on news and filings, not only the domains 005 scored.
- **US-2**: As Hemanth, I want the LegalBench-RAG and SciFact blind sets scored, so those domains are checked on questions written without the documents.

## 4. Functional requirements
- **FR-1**: The blind sets are the ones 005 froze: `config/questions/english-wikinews--blind-pool.jsonl`, `sec-edgar-10-k-filings--blind-pool.jsonl`, `legalbench-rag--blind-pool.jsonl` and `beir-scifact--blind-pool.jsonl`, with the hashes in `config/frozen.json`. No question is rewritten or added.
- **FR-2**: Labelling, pooling, H1 spot checks and the unanswerable-in-pool rule are as 005 FR-7. The labels already made (Wikinews 3, LegalBench-RAG 14) are kept if their sessions' records pass 005's isolation check; otherwise they are redone.
- **FR-3**: Scoring and statistics are as 005 FR-8 and FR-9, on the systems of 006 FR-7, at the freeze in force when the work starts.
- **FR-4**: The report states, per domain, whether S7 loses clearly to BM25, and records SEC's alias-graph G1 failure (005's G1 records) beside its results.

## 5. Non-functional requirements
- **NFR-1**: As 005 NFR-4 for any further EDGAR download.

## 6. Acceptance criteria
- **AC-1**: Given the frozen blind files, when the work starts, their hashes match `config/frozen.json`, or the run refuses. (FR-1)
- **AC-2**: Given a labelled blind domain, when it is scored, its candidates carry no system names, its sessions pass 005's isolation check, and the report gives S7 against BM25 with SEC's G1 record beside it. (FR-2, FR-3, FR-4)

## 7. Failure behaviour
As 005 §7.

## 8. Manual test
1. Confirm the four blind files' hashes against `config/frozen.json`.

## 9. Out of scope
Changing the default rule; new domains; new question sets.

## Changes
- 2026-12-20: Created from 005-cross-domain-confirmation's FR-5 and FR-7 scope, deferred and not done (Hemanth)
