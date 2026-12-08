### 1.0.3

Adds a sample use-case playbook collection, "Sample - SMTP (Next-Gen) - 1.0.3"
(playbooks/playbooks.yaml, compiled to playbooks/playbooks.json). It has three playbooks:
Notify: Send Email and Verify Result (sends and checks the structured send result), Preflight:
Validate Message Then Send (checks every address, the subject and the body before anything is sent),
and Bulk: Send Notice to Each Recipient (one send per recipient with a per-address result; the whole
batch is refused when an address is outside the allowed domain). No connector operation changed.
