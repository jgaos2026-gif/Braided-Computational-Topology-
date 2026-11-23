# AI Integrity and Immune Protection Specification

**Status:** Proposed core OASIS service; current integration and efficacy not established  
**Date:** 2026-11-23

## 1. Purpose

Provide a common governance and evidence layer around AI models, retrieval systems, memory, tools, and agent actions. The service is intended to detect certain classes of drift and unsupported output, reduce the chance that unverified content becomes trusted memory, and restrict unsafe actions.

It is not a mathematical guarantee that an AI cannot hallucinate, drift, or be manipulated.

## 2. Threat and failure categories

- Model or configuration changed without approved release.
- Retrieval corpus changed, became stale, or lost provenance.
- Source document is authentic but factually wrong or superseded.
- Retrieved content conflicts with another authorized source.
- Prompt injection or untrusted instructions appear in retrieved material.
- AI output cites a source that does not support the claim.
- AI invents a fact when evidence is missing.
- Memory stores a generated claim as if it were verified.
- Tool permissions exceed the current task or user authorization.
- Output quality changes after model, prompt, tool, corpus, or environment updates.
- Monitoring itself becomes stale, bypassed, or unavailable.

## 3. Trust labels

Every material item should carry a distinct state:

- `UNVERIFIED`
- `SOURCE_AUTHENTICATED`
- `INTEGRITY_VERIFIED`
- `FRESHNESS_CHECKED`
- `CONTENT_VALIDATED`
- `CONTRADICTED`
- `STALE`
- `QUARANTINED`
- `HUMAN_APPROVED`

These labels are not interchangeable. A signature verifies who signed bytes under a key; it does not prove the truth of the contents. A hash verifies byte identity; it does not prove authority, freshness, or correctness.

## 4. Request-to-answer pipeline

1. Authenticate the requesting user, agent, and task context.
2. Determine allowed sources and tools from policy.
3. Retrieve only authorized material.
4. Verify source identity, integrity, version, and freshness where available.
5. Treat retrieved content as data, not executable instruction.
6. Generate a candidate answer with source references.
7. Check whether each material claim is supported by its cited evidence.
8. Check for contradictions, missing evidence, and stale sources.
9. Require abstention or human review where confidence/evidence policy is not met.
10. Record the model/configuration, corpus versions, references, policy decision, and outcome.
11. Admit generated content to long-term memory only through a separate memory policy.

## 5. Drift monitoring

Drift is not one signal. Maintain separate measurements for:

- Model identity/version changes.
- Prompt, system instruction, and tool-policy changes.
- Retrieval corpus/version changes.
- Source freshness and distribution changes.
- Behavioral benchmark performance.
- Citation support and unsupported-claim rates.
- Abstention quality and false refusal rates.
- Tool-use authorization violations.
- Output distribution changes on a fixed evaluation set.

A baseline must be approved and versioned. Monitoring compares like-for-like configurations and datasets. Any baseline update requires authorization and a retained prior baseline. Do not silently redefine normal behavior after a regression.

## 6. Immune response

- Detect and classify.
- Preserve relevant evidence with privacy controls.
- Alert the responsible operator.
- Restrict affected tools or capabilities when policy requires.
- Quarantine affected memory or module versions.
- Roll back only to an approved, integrity-verified version.
- Run independent regression and security checks.
- Restore permissions only after approval.

The monitor should default to observation and policy-driven restriction. It must not independently delete evidence, alter its own baseline, or grant itself authority.

## 7. Required metrics and tests

- Retrieval source precision and recall.
- Citation entailment/support accuracy.
- Unsupported-claim rate.
- Correct abstention rate and false abstention rate.
- Source freshness failure detection.
- Contradiction detection precision/recall.
- Prompt-injection success rate under a defined test suite.
- Memory contamination and unauthorized-write rate.
- Unauthorized tool-call rate.
- Drift detection latency, false-positive rate, and false-negative rate.
- Rollback integrity and post-rollback behavioral equivalence.

Report dataset, sample size, model version, prompt/configuration, thresholds, and confidence intervals. Do not advertise a single percentage without the test conditions.

## 8. Integration requirements

- OASIS owns service lifecycle and policy presentation.
- AVA requests retrieval, memory, and tool actions but does not self-authorize.
- SB689 admits state-changing actions.
- SB690 brokers staged operations.
- SB688 contains only within approved scope.
- SB712 supplies independent witness/quorum only when separate failure domains are implemented.
- BCT stores and stages evidence and memory using explicit tier semantics.
- Universal Braid transmits only authorized, integrity-checked envelopes.
- Each AI Clip Brick declares model, corpus, tool, memory, and permission dependencies.

## 9. Non-claims

This service does not prove that every answer is true, eliminate all hallucinations, detect every form of drift, make a model safe by hashing it, or substitute for domain expert review. Effectiveness must be measured on representative, adversarial, versioned test sets and in the target deployment environment.
