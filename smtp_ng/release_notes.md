### 1.0.5

The sample playbooks join the shipped package, and the live proof is recorded.

- The sample use-case collection ("Sample - SMTP (Next-Gen) - 1.0.5") now ships inside the
  connector package (playbooks/playbooks.json), so installing the connector installs the
  playbooks with it. It was authored in 1.0.3 but never reached the published package.
- The collection was recompiled against a live FortiSOAR 8.0.1 box (fsrpb with the box-warmed
  catalog), so every connector step resolves against the shipped 1.0.5 manifest, and every
  playbook was run on that box against a local SMTP sink: the send path, the no-recipient,
  bad-address, outside-domain, over-the-cap and server-unreachable branches.
- Offline coverage of the package rises past 80%: connector.py's dispatch (execute routing,
  unknown-operation refusal, check_health delegation) is now covered by tests.
- The live harness moves to tests/live/test_use_cases_e2e.py so the packaged test signal
  finds it (it skips itself under pytest and still runs as a script).

### 1.0.4

Manifest and documentation pass. No change to what the operations send.

- Every operation declares an `output_schema` that matches what it returns: the three send
  operations describe the structured send result (lists are shown with one element), and the
  Get Users, Get Teams and Get Email Templates operations declare their list output.
- Operation and parameter tooltips rewritten for SMTP. The Send Email To, CC and BCC help
  text had been carried over from another connector, and the legacy parameters now say what
  they do (including that Content Type is accepted but not used).
- Help link added to the connector listing (the project README).
- Test suite adds a manifest contract test: every output schema has the send-result shape,
  the info.json version matches pyproject.toml, and the shipped sources are ASCII.
- Em dashes removed from the package sources so they load cleanly on the appliance.

### 1.0.3

Adds a sample use-case playbook collection, "Sample - SMTP (Next-Gen) - 1.0.3"
(playbooks/playbooks.yaml, compiled to playbooks/playbooks.json). It has three playbooks:
Notify: Send Email and Verify Result (sends and checks the structured send result), Preflight:
Validate Message Then Send (checks every address, the subject and the body before anything is sent),
and Bulk: Send Notice to Each Recipient (one send per recipient with a per-address result; the whole
batch is refused when an address is outside the allowed domain). No connector operation changed.
