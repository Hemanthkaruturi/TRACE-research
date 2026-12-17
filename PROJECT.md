# memondemand — Project

> Business context, not technical detail. Written for a new teammate, a stakeholder, or an
> agent that needs to know *why* this exists. Technical shape lives in ARCHITECTURE.md.
> Never guess a fact here: ask the user.

## What this is
This repository is for a CPU-only pilot of the accompanying low-cost context retrieval research plan. The pilot measures how well retrieval methods find evidence in public sample data, how long queries take, and what they cost.

## Who it is for
The requester will use the results to decide which retrieval approaches warrant further evaluation for MEMONDEMAND.

## Why now / what success looks like
A report gives measured retrieval quality and latency, estimated cost, stage recommendations, and the pass criteria that the pilot could assess.

## Scope
**In scope:** A local pilot on public data samples using the laptop CPU.
**Explicitly out of scope:** The full benchmark protocol, GPU execution, hosted model APIs, and production implementation.

## Who works on what
| Person | Role | Owns / ask them about | Contact (email / chat handle) |
| --- | --- | --- | --- |
| Hemanth | Requester, owner, approver | Pilot scope and decisions | karuturihemanth@gmail.com |

## Stakeholders and decision makers
Hemanth approves the research scope and decides how to use the results.

## Repositories in this product
- `memondemand` holds the local pilot and its report. Hemanth owns it.

## Glossary
- **Evidence unit** means a span of a source document that the system can retrieve and cite.
- **Routing card** means a short record used to guide search toward source evidence.
- **Teacher** means the large open model proposed by the research plan as a reference.
