# Functional Design Plan — UNIT-1: Foundation

## Question Category Assessment

| Category | Status | Rationale |
|---|---|---|
| Business Logic Modeling | 2 questions | Password policy and registration role restriction are genuinely unspecified |
| Domain Model | N/A | 3 entities fully defined in requirements + application design |
| Business Rules | N/A (mostly) | Standard auth rules; covered by the 2 questions above |
| Data Flow | N/A | Login/register flows are standard and clear |
| Integration Points | N/A | JWT + bcrypt — standard libraries, no ambiguity |
| Error Handling | N/A | Standard HTTP codes (401 bad credentials, 409 duplicate username) |
| Business Scenarios | N/A | Standard edge cases for auth |
| Frontend Components | N/A | Backend service only |

---

## Clarifying Questions

Please answer each question by filling in the letter choice after the `[Answer]:` tag.

---

## Question 1
Should there be a minimum password length or complexity requirement for registration?

A) Minimum 8 characters only (no complexity rules — simple internal tool)
B) Minimum 8 characters + at least one uppercase, one digit (moderate complexity)
C) No validation — accept any non-empty password
D) Other (please describe after [Answer]: tag below)

[Answer]: D. Defer to SD Elements guidance on password strength.

---

## Question 2
Should the `/auth/register` endpoint allow registering as a `support_agent`, or should it only create `employee` accounts?

A) Any role allowed — the endpoint accepts `employee` or `support_agent` as the caller specifies (suitable for internal tool where all users are trusted)
B) `employee` only — `support_agent` accounts can only be created via seed data or a separate admin endpoint (more secure; prevents privilege escalation via self-registration)
C) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Plan Checklist

- [x] Assess question categories
- [x] Collect answers to questions above
- [x] Generate domain-entities.md
- [x] Generate business-logic-model.md
- [x] Generate business-rules.md (includes PBT property identification per PBT-01)
- [x] Validate design completeness
