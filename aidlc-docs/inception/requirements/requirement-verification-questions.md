# Requirements Clarification Questions — Support Ticket API

Please answer each question by filling in the letter choice after the `[Answer]:` tag.
If none of the options match your needs, choose the last option (Other/X) and describe your preference.
Let me know when you're done.

---

## Question 1
What programming language and framework should the backend service use?

A) Python with FastAPI
B) Python with Django REST Framework
C) Node.js with Express / Fastify
D) Java with Spring Boot
E) Go (standard library or Gin/Echo)
X) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question 2
What authentication mechanism should be used?

A) JWT (JSON Web Tokens) — stateless, token-based auth
B) Session-based authentication with cookies
C) OAuth 2.0 / OpenID Connect (e.g., integrate with an identity provider)
X) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question 3
Which relational database should be used?

A) PostgreSQL
B) MySQL / MariaDB
C) SQLite (simple local development, no separate server needed)
X) Other (please describe after [Answer]: tag below)

[Answer]: C

---

## Question 4
How should the service be run locally for development?

A) Docker Compose (containerized app + database, single `docker-compose up`)
B) Direct local execution (run app natively, developer manages database separately)
C) Both — provide Docker Compose for convenience AND direct local run instructions
X) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question 5
What is the expected deployment target for this service?

A) Local / development only (no production deployment planned right now)
B) Cloud (AWS, GCP, or Azure) — production deployment
C) On-premises server
X) Other (please describe after [Answer]: tag below)

[Answer]: C

---

## Question 6
Should the API include rate limiting?

A) Yes — enforce rate limits per user/IP to protect against abuse
B) No — skip rate limiting for now (internal tool, trusted users)
X) Other (please describe after [Answer]: tag below)

[Answer]: A

---

## Question 7: Security Extensions
Should security extension rules be enforced for this project?

**Note**: You have already specified that SD Elements will be used as the security requirements
source INSTEAD of AIDLC's built-in security NFRs. Selecting "No" here means the AIDLC
security baseline extension will NOT be enforced — SD Elements countermeasures will serve
as the security specification instead.

A) Yes — enforce AIDLC SECURITY baseline rules IN ADDITION to SD Elements requirements
B) No — skip AIDLC security baseline; use SD Elements as the sole security specification (recommended given your instructions)
X) Other (please describe after [Answer]: tag below)

[Answer]: B

---

## Question 8: Property-Based Testing Extension
Should property-based testing (PBT) rules be enforced for this project?

A) Yes — enforce all PBT rules as blocking constraints (recommended for projects with business logic, data transformations, or stateful components)
B) Partial — enforce PBT rules only for pure functions and serialization round-trips
C) No — skip all PBT rules (suitable for a focused CRUD/REST API project)
X) Other (please describe after [Answer]: tag below)

[Answer]: A

---
