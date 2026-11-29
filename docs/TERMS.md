# Terms of Use

> SOFTWARE PROVIDED AS-IS. These terms are not a substitute for legal review by the operator.
> Nexus Data is open-source software (MIT, see `LICENSE`); this document describes expected use,
> not a service-level agreement for any hosted offering.

## Nature

Nexus Data is a **local-first data analysis tool**. You run it yourself. There is no hosted
multi-tenant SaaS in this release. No warranty, no uptime guarantee, no support SLA.

## Your responsibilities

- You are responsible for the data you import/analyze and for ensuring you have the right to
  process it. Do not upload data you are not authorized to use; respect third-party licenses.
- You are responsible for access control on your deployment, secrets, backups, and legal
  compliance (privacy, retention, jurisdiction). 
- Notebook cells execute restricted server-side Python; run untrusted notebooks only in isolated
  environments (see `docs/REMAINING_WORK.md`). SQL is read-only; uploads are validated; but you
  must not expose a Nexus Data instance to untrusted users without additional hardening.
- The AI Analyst is **not** a source of truth; outputs are computed + optional LLM narration;
  verify numbers. **Statistical significance ≠ practical significance. Correlation ≠ causation.**
  No model output is guaranteed correct.

## No certification

We do **not** claim GDPR, ISO, SOC2, HIPAA, or other certification.

## Warranty / liability

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND (see `LICENSE`). Operators bear
all risk. Nothing here is legal, financial, medical, or statistical advice.

## Changes

These terms may change; see `CHANGELOG.md` / release notes. Continued use = acceptance.
