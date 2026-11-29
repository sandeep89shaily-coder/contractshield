# ContractShield launch preparation

Baseline: c7020c9014e16f7219578d82f67adaaa9ffffa54 (150 automated tests passed, Docker smoke passed).
Feature freeze: defects, security, accuracy, payment and deployment only.

## Product
Ontario-first commercial contract screening; no customer account or subscription.
Proposed introductory CAD 2.99 / regular CAD 4.99 per review, pending measured unit economics.
Do not claim legal certification, exhaustive review, guaranteed savings or confidentiality without evidence.

## Release gates
- [ ] Reject unsupported/incomplete document structures before processing.
- [ ] Consistent amendment release gates and export integrity tests.
- [ ] Verify live review success and measured provider token costs.
- [ ] Qualified Ontario legal review of product scope, claims, rules and suggested wording.
- [ ] Verify provider processing, retention, privacy notice and customer consent.
- [ ] Hosted test-mode checkout with server-side payment verification, atomic one-time entitlement, recovery/refunds and usage cap.
- [ ] Production dependency/security checks, TLS, secret management, resource limits and operational monitoring.
- [ ] Verify full customer journey, mobile, downloads, failure recovery and Word acceptance/rejection.
- [ ] Approve live pricing, policies, support and rollback before enabling payments.

## Release stages
1. Restricted synthetic preview (current).
2. Controlled beta: synthetic/nonconfidential samples only, no charges until checkout tested.
3. Paid pilot: only after all applicable legal, privacy, payment and operational gates pass.
4. Public rollout after pilot evidence.

Public website, recovered enterprise branch and benchmark branch stay unchanged until release authorization. Never publish provider credentials or real customer documents. No automatic transition to live payments.
