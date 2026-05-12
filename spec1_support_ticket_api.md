# Spec 1: Support Ticket API

## Overview
Build a backend service for an internal support ticket system used by employees and support agents.

## Requirements

### Authentication & Users
- The system should support user authentication.
- There are two roles:
  - `employee`
  - `support_agent`

### Ticket Management
Employees should be able to:
- Create a ticket with:
  - title
  - description
  - severity (low, medium, high)
- View a list of tickets they created
- View a specific ticket
- Add comments to their tickets

Support agents should be able to:
- View all tickets
- Update ticket status (`open`, `in_progress`, `resolved`, `closed`)
- Assign tickets to themselves
- Add comments to any ticket
- Add internal notes

### Comments
Each comment should include:
- author
- body
- timestamp
- flag indicating whether it is an internal note or user-visible

### Visibility Rules
- Employees can only access tickets they created
- Support agents can access all tickets
- Internal notes are visible only to support agents
- User-visible comments are visible to both employees and agents

### API Requirements
- Expose REST endpoints for all operations
- Use JSON for request/response bodies

### Data Model
Each ticket should include:
- id
- title
- description
- severity
- status
- creator
- assignee
- created_at
- updated_at

### Implementation Constraints
- Use a relational database
- Include schema definition or migrations
- Provide basic seed data
- Include instructions to run the service locally
