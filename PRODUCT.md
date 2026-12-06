# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Primary (confirmed): recruiters and people assessing the author's work. They need to understand what was built and judge its quality quickly, then try it.

Also relevant (from README): Razorpay AI Buildathon 2026 judges, Track 02 (AI Risk Manager); the product itself models a merchant's risk workflow.

## Product Purpose

Chargeback Shield predicts which transactions are likely to be disputed, and when a dispute is filed, assembles the evidence its reason code requires and recommends fight, concede or review.

## Positioning

Covers both halves of the dispute lifecycle (early warning and evidence response). Decisions follow a fixed, auditable policy, never an LLM guess. Every score and packet is logged and can be looked up.

## Operating Context

Single FastAPI service serving one HTML file (`src/static/dashboard.html`); deployed on Render free tier, which can take 30-60s to wake.

## Capabilities and Constraints

- Score a transaction (probability, risk band, threshold mode, guardrail, top factors).
- Build an evidence packet for a sample dispute; optional cosmetic LLM narrative.
- Look up audit records; view model metrics, batch packet results and merchant rollup.
- No backend changes for UI work. Existing tests require `/` to serve HTML containing "Chargeback Shield".

## Evidence on Hand

`reports/metrics.json`, `reports/packet_metrics.json`, `reports/merchant_rollup.json`, `reports/model_card.md`, README.md, ARCHITECTURE.md. All data is synthetic and must be labelled so. No customers, testimonials or real-world performance claims exist; do not invent any.

## Product Principles

- Honest about synthetic data and limits.
- Never fabricate evidence; the policy decides, not a language model.
- Every decision is inspectable.
- Show precision/recall tradeoffs, not one flattering number.
