# Module Dependencies

- M01 foundation has no business module dependencies.
- M02 identity/profile depends on M01.
- M03 public collection/normalization depends on M01 and source permission.
- M04 eligibility/matching/gaps depends on M02 and M03.
- M05 resume/approval depends on M04.
- M06 handoff/tracking depends on M05.
- M07 desktop prototype depends on M01 and the desktop OS decision.
- M08 later features require separate approved designs.

M03 public ingestion must not depend on private candidate repositories.
