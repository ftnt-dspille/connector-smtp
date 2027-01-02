# Permissions per operation: SMTP

The connector has two very different kinds of access:

1. **The SMTP server** - the send operations authenticate with the connector
   configuration's `username`/`password` (SMTP AUTH) and deliver mail through
   the configured host. The permission there is the mail server's own relay and
   send-as policy for that account; SMTP defines no scopes or roles. SMTP
   itself is [RFC 5321](https://www.rfc-editor.org/rfc/rfc5321); the TLS
   variants are STARTTLS (`useTLS`) and implicit TLS over SSL (`useSSL`).
2. **FortiSOAR itself** - recipient, template and attachment resolution, and
   the three read operations, call the appliance's own REST API with the
   connector service's identity (`/api/3/people`, `/api/3/teams`,
   `/api/query/people`, `/api/query/teams`, `/api/3/email_templates`,
   `/api/query/email_templates`, and attachment downloads). Those need
   FortiSOAR role permissions, listed per row below.

The table is derived from the connector's code (`operations.py`,
`transport.py`); rows that only a live grant could prove are marked *inferred
from code*.

| Operation | Calls | Required permission / access | Source |
|---|---|---|---|
| Send Email (Advanced) (`send_email_new`) | SMTP session (AUTH, MAIL FROM, RCPT TO, DATA) on the configured host/port; when recipients are People/Teams pickers or `/api/3/...` IRIs, templates are applied, or attachments are passed by IRI: FortiSOAR reads `/api/query/people`, `/api/query/teams`, `/api/3/teams`, `/api/query/email_templates`, `/api/3/attachments/*` | SMTP account that may authenticate (SMTP AUTH) and relay mail for the From address (the mail server's send-as/relay policy - grant the narrowest relay scope the server offers); on the FortiSOAR side only when resolution is used: Read on People, Teams and Email Templates, Read on Attachments *inferred from code* | [RFC 5321 (SMTP)](https://www.rfc-editor.org/rfc/rfc5321); [FortiSOAR Roles (RBAC)](https://docs.fortinet.com/document/fortisoar/8.0.1/administration-guide/467614/roles) |
| Send Email (`send_email`) | Same path as `send_email_new` (legacy wrapper, unified implementation) | Same as `send_email_new` *inferred from code* | [RFC 5321 (SMTP)](https://www.rfc-editor.org/rfc/rfc5321) |
| Send Rich Text Email (Deprecated) (`send_richtext_email`) | Same path as `send_email_new` with the rich-text body type forced | Same as `send_email_new` *inferred from code* | [RFC 5321 (SMTP)](https://www.rfc-editor.org/rfc/rfc5321) |
| Get Users (`get_users`) | `GET /api/3/people?$limit=1000` (FortiSOAR internal API) | FortiSOAR: **Read** on the People module for the connector service's role *inferred from code* | [FortiSOAR Roles (RBAC)](https://docs.fortinet.com/document/fortisoar/8.0.1/administration-guide/467614/roles) |
| Get Teams (`get_teams`) | `GET /api/3/teams?$limit=1000` (FortiSOAR internal API) | FortiSOAR: **Read** on the Teams module for the connector service's role *inferred from code* | [FortiSOAR Roles (RBAC)](https://docs.fortinet.com/document/fortisoar/8.0.1/administration-guide/467614/roles) |
| Get Email Templates (`get_email_templates`) | `GET /api/3/email_templates` (FortiSOAR internal API) | FortiSOAR: **Read** on the Email Templates module for the connector service's role *inferred from code* | [FortiSOAR Roles (RBAC)](https://docs.fortinet.com/document/fortisoar/8.0.1/administration-guide/467614/roles) |

## Who grants what

- **Mail server**: create a dedicated mailbox/service account for the
  connector. Grant it permission to send (relay) only for the addresses it
  needs - typically the `Default From` domain. No read scopes exist to grant:
  the connector never reads mail.
- **FortiSOAR**: the connector runs with the appliance's service identity. If
  your playbooks resolve recipients from People/Teams pickers, apply Email
  Templates, or attach files by IRI, the service role needs Read on People,
  Teams, Email Templates and Attachments. The three read operations need the
  matching module's Read permission. See the
  [FortiSOAR Roles documentation](https://docs.fortinet.com/document/fortisoar/8.0.1/administration-guide/467614/roles).
- **In FortiSOAR**: connector actions are RBAC-governed; a Connector
  Administrator can restrict these operations to chosen roles (see the
  [FortiSOAR Connectors Guide](https://docs.fortinet.com/document/fortisoar/8.0.1/connectors-guide)).
