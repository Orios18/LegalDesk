# Access Matrix Delta (002)

Extends `specs/001-foundation/contracts/access-matrix.md`. Anything not listed stays denied.

| Action | managing_partner | admin | lawyer |
|---|---|---|---|
| `assistant.case_ask` | all cases | — (denied) | assigned cases only |
| `assistant.public_ask` | yes | yes | yes |

- Assignment for the lawyer scope comes from `data/cases/registry.json` (`assigned_lawyers`
  contains the user's username). The check runs inside `Access.can(user, action, resource)` via a
  rule; no endpoint re-implements it.
- The reserved 001 action `ai_summary.request` stays reserved and unused (AI Summary is out of the
  MVP, constitution v2.0.0).
- Every denial is audited by the existing access path (`outcome = denied`).
