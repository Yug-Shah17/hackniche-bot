pass
OPS and T2a · [Run evidence](TRD.md#operator-controls) separates the read-only dashboard, independent replay, worker verdict and human or coordinator signoff. Only the archive supplies facts for the 5.0 preview.

## Previous design

T1 · [Design](TRD.md#t1--whatsapp-group-decisions) covers admission, immutable references, one transaction, no-claim answers, rejection and delivery recovery. [Acceptance](../03_verification/ACCEPTANCE.md#t1--whatsapp-group) defines runtime evidence. This verdict covers design only.

# Earlier demo
Design review mapped P1–P4 to lookup and evidence, P5 to transactional tickets, and P6 to the local transport boundary. Runtime acceptance remains separate.
P7 uses the GDG schedule and the existing guest-scoped message log.
P8–P10 use optional local retrieval, guest-scoped state and a separate decision record.
P11–P12 use a separate preview database and shared text decisions. Platform guidance and dated facts keep their own sources.
P13 uses sender-specific SQLite admission shared by both entry points. Review remains local.
