"""
End-to-end proof for the use-case playbook collection "Sample - SMTP (Next-Gen) - <version>".

Runs the playbooks on a live FortiSOAR whose default "smtp_ng" configuration points at an SMTP server
the box can reach, then checks each run's summary and the structured send results the connector
returned. Recipients are test addresses in the example.com domain only.

Failure paths: the playbooks bind to the connector's default configuration (FortiSOAR pins the
box's default configuration into a playbook's connector steps when the playbook is saved, so the
steps need no config argument). To prove the send-failure branch, the harness temporarily points
that configuration at a closed port for those cases only and restores its original values in a
finally block. No other configuration is created or touched.

A case passes when the run ended in the state the playbook is designed for. A run that ends
"finished with error" is expected when a send failed and the playbook carried on (ignore_errors);
the failing step is named in the check.

Usage:
    python tests/live/test_use_cases_e2e.py --fsr-alias <pyfsr registry alias> \
        [--config "Lab SMTP (Next-Gen)"] [--only "Notify: Send Email and Verify Result,..."]

--config is the default configuration that must already exist and point at a reachable SMTP server
(the connector's own health check must pass against it).

The file is named test_ so the e2e test signal finds it (scripts/populate_test_signals.py
hints on test_* under tests/). It stays a script, not a pytest case: it needs a live box,
so it skips itself under pytest and only runs when invoked directly.
"""

import argparse
import sys
import time
import warnings
from contextlib import contextmanager

warnings.filterwarnings("ignore")

if __name__ != "__main__":  # collected by pytest offline -> skip, never import pyfsr
    import pytest

    pytest.skip("live harness: run directly against a FortiSOAR box", allow_module_level=True)

from pyfsr.instances import InstanceRegistry  # noqa: E402

COLLECTION_PREFIX = "Sample - SMTP (Next-Gen)"
CONNECTOR = "smtp_ng"
CLOSED_PORT = 1
OK_TO = "soar-e2e-notify@example.com"
OK_CC = "soar-e2e-cc@example.com"
OK_A = "soar-e2e-a@example.com"
OK_B = "soar-e2e-b@example.com"
OUTSIDE_DOMAIN = "someone@example.org"

NOTIFY = "Notify: Send Email and Verify Result"
PREFLIGHT = "Preflight: Validate Message Then Send"
BULK = "Bulk: Send Notice to Each Recipient"


def check(cond, msg):
    if not cond:
        raise AssertionError(msg)


def text_of(steps):
    out = []
    for s in steps.values():
        res = s.get("result") if isinstance(s, dict) else None
        if isinstance(res, dict) and isinstance(res.get("summary"), str):
            out.append(res["summary"])
    return "\n".join(out)


def sent_data(steps, key):
    """The connector's structured send result for a step, or None when the step did not send."""
    res = (steps.get(key) or {}).get("result") or {}
    data = res.get("data") if isinstance(res, dict) else None
    return data if isinstance(data, dict) and data.get("status") == "sent" else None


def status_of(steps, key):
    return str((steps.get(key) or {}).get("status", "absent")).lower()


def run_ok_or_expected_error(r, steps, expected_error_steps):
    """Accept 'finished', or 'finished with error' only when every failing step is an expected ignored one."""
    if r.status == "finished":
        return
    expected = {expected_error_steps} if isinstance(expected_error_steps, str) else set(expected_error_steps)
    failed = [k for k, v in steps.items() if "error" in str(v.get("status", "")).lower()]
    check(
        r.status == "finished with error" and failed and set(failed) <= expected,
        f"run {r.pk} ended {r.status}; failed steps {failed}",
    )


class Ctx:
    def __init__(self, a, fsr):
        self.a, self.fsr = a, fsr
        self.uuids = {}
        self.default_name = a.config

    def run(self, name, **env):
        r = self.fsr.playbooks.run_and_wait(playbook_uuid=self.uuids[name], env=env, timeout=self.a.timeout)
        # Step records are written after the run reports finished, and not all at once. Read until the
        # snapshot holds the End step and a summary, and stops changing between two reads.
        steps, previous = {}, None
        for _ in range(40):
            e = self.fsr.playbooks.run_env(r.pk)
            steps = {k: {"status": v.status, "result": v.result} for k, v in (e.steps or {}).items()}
            snapshot = repr(sorted((k, repr(v)) for k, v in steps.items()))
            if "End" in steps and text_of(steps) and snapshot == previous:
                break
            previous = snapshot
            time.sleep(3)
        return r, steps

    @contextmanager
    def unreachable_default(self):
        """Point the default configuration at a closed port, for failure-path cases.

        The playbooks' connector steps bind to the default configuration (pinned at save
        time by FortiSOAR), so switching which configuration is the default has no effect
        once one exists. Rewriting the configuration's own values exercises the same
        failure branch: the send hits a closed port and the playbook reports the refusal.
        """
        fsr = self.fsr
        cfg = next(c for c in fsr.connectors.list_configurations(connector=CONNECTOR, name=self.default_name))
        original = dict(cfg.config)
        broken = dict(original, port=CLOSED_PORT)
        try:
            fsr.connectors.update_configuration(CONNECTOR, cfg.config_id, broken, name=cfg.name, default=True)
            yield
        finally:
            fsr.connectors.update_configuration(
                CONNECTOR, cfg.config_id, original, name=cfg.name, default=True
            )


# ---------------------------------------------------------------------------------------
# Notify
# ---------------------------------------------------------------------------------------


def c_notify_ok(c):
    r, s = c.run(NOTIFY, to=OK_TO, cc=OK_CC, subject="SOAR e2e notify", body="<p>e2e notify</p>")
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    t = text_of(s)
    d = sent_data(s, "Send Notification")
    check(d is not None, f"no sent result from the connector: {(s.get('Send Notification') or {})}")
    check(d["accepted_count"] == 2 and d["message_id"], f"accepted_count/message_id wrong: {d}")
    check(
        d["recipients"]["to"] == [OK_TO] and d["recipients"]["cc"] == [OK_CC],
        f"recipients: {d['recipients']}",
    )
    check(
        "Server accepted 2 recipient(s)" in t and "Verification: the SMTP server accepted" in t,
        f"summary: {t[:300]}",
    )
    return "sent to 2 test addresses; server accepted 2, message ID returned"


def c_notify_no_recipient(c):
    r, s = c.run(NOTIFY, to="", cc="", subject="SOAR e2e empty", body="<p>x</p>")
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    check(status_of(s, "Send Notification") in ("skipped", "absent"), "send ran with no recipient")
    check("No To address was given" in text_of(s), f"summary: {text_of(s)[:300]}")
    return "no To address: nothing sent, reported"


def c_notify_unreachable(c):
    with c.unreachable_default():
        r, s = c.run(NOTIFY, to=OK_TO, cc="", subject="SOAR e2e unreachable", body="<p>x</p>")
    run_ok_or_expected_error(r, s, "Send Notification")
    check("did not accept the message" in text_of(s), f"summary: {text_of(s)[:300]}")
    check(sent_data(s, "Send Notification") is None, "an unreachable send was reported as sent")
    return "server unreachable: failure branch taken, not reported as sent"


# ---------------------------------------------------------------------------------------
# Preflight
# ---------------------------------------------------------------------------------------


def c_preflight_ok(c):
    r, s = c.run(PREFLIGHT, to=OK_TO, subject="SOAR e2e preflight", body="<p>e2e preflight</p>")
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    d = sent_data(s, "Send Notification")
    check(d is not None and d["accepted_count"] == 1, f"send result: {d}")
    check("Preflight passed" in text_of(s), f"summary: {text_of(s)[:300]}")
    return "preflight passed, sent, server accepted 1"


def c_preflight_blocks(c):
    r, s = c.run(PREFLIGHT, to="not-an-address", subject="", body="")
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    check(status_of(s, "Send Notification") in ("skipped", "absent"), "send ran although preflight failed")
    t = text_of(s)
    check(
        "invalid address(es): not-an-address" in t and "empty subject" in t and "empty body" in t,
        f"preflight problems not listed: {t[:300]}",
    )
    return "preflight blocked the send and listed 3 problems"


def c_preflight_unreachable(c):
    with c.unreachable_default():
        r, s = c.run(PREFLIGHT, to=OK_TO, subject="SOAR e2e preflight unreachable", body="<p>x</p>")
    run_ok_or_expected_error(r, s, "Send Notification")
    check("did not accept the message" in text_of(s), f"summary: {text_of(s)[:300]}")
    return "preflight passed, server unreachable: failure branch taken"


# ---------------------------------------------------------------------------------------
# Bulk
# ---------------------------------------------------------------------------------------


def c_bulk_ok(c):
    r, s = c.run(
        BULK,
        recipients=f"{OK_A}, {OK_B}",
        domain="example.com",
        subject="SOAR e2e bulk",
        body="<p>e2e bulk</p>",
    )
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    for step, addr in [("Send Recipient 1", OK_A), ("Send Recipient 2", OK_B)]:
        d = sent_data(s, step)
        check(d is not None and d["recipients"]["to"] == [addr], f"{step} did not send to {addr}: {d}")
    check(status_of(s, "Send Recipient 3") in ("skipped", "absent"), "a third send ran for two recipients")
    t = text_of(s)
    check("2 sent, 0 failed, of 2 recipient(s)" in t, f"summary: {t[:300]}")
    return "2 per-recipient sends, both accepted, each addressed to its own recipient"


def c_bulk_outside_domain(c):
    r, s = c.run(
        BULK,
        recipients=f"{OK_A}, {OUTSIDE_DOMAIN}",
        domain="example.com",
        subject="SOAR e2e refuse",
        body="<p>x</p>",
    )
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    check(
        status_of(s, "Send Recipient 1") in ("skipped", "absent"),
        "a send ran although a recipient was outside the domain",
    )
    check(OUTSIDE_DOMAIN in text_of(s) and "Nothing sent" in text_of(s), f"summary: {text_of(s)[:300]}")
    return "outside-domain address refused the whole batch; nothing sent"


def c_bulk_too_many(c):
    six = ", ".join(f"soar-e2e-{i}@example.com" for i in range(1, 7))
    r, s = c.run(BULK, recipients=six, domain="example.com", subject="SOAR e2e many", body="<p>x</p>")
    check(r.status == "finished", f"run {r.pk} ended {r.status}")
    check(status_of(s, "Send Recipient 1") in ("skipped", "absent"), "a send ran for a list over the cap")
    check("has 6 addresses; one run sends to at most five" in text_of(s), f"summary: {text_of(s)[:300]}")
    return "six addresses refused as over the per-run cap; nothing sent"


def c_bulk_unreachable(c):
    with c.unreachable_default():
        r, s = c.run(
            BULK,
            recipients=f"{OK_A}, {OK_B}",
            domain="example.com",
            subject="SOAR e2e bulk unreachable",
            body="<p>x</p>",
        )
    run_ok_or_expected_error(r, s, {"Send Recipient 1", "Send Recipient 2"})
    t = text_of(s)
    check("0 sent, 2 failed, of 2 recipient(s)" in t, f"summary: {t[:300]}")
    check(f"{OK_A}: NOT sent" in t and f"{OK_B}: NOT sent" in t, f"per-recipient lines: {t[:400]}")
    return "server unreachable: each address reported NOT sent, one failure did not stop the other"


CASES = [
    (NOTIFY, c_notify_ok),
    (NOTIFY + " (no recipient)", c_notify_no_recipient),
    (NOTIFY + " (server unreachable)", c_notify_unreachable),
    (PREFLIGHT, c_preflight_ok),
    (PREFLIGHT + " (blocked)", c_preflight_blocks),
    (PREFLIGHT + " (server unreachable)", c_preflight_unreachable),
    (BULK, c_bulk_ok),
    (BULK + " (outside domain)", c_bulk_outside_domain),
    (BULK + " (over five)", c_bulk_too_many),
    (BULK + " (server unreachable)", c_bulk_unreachable),
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--fsr-alias", required=True)
    p.add_argument("--config", default="Lab SMTP (Next-Gen)")
    p.add_argument("--only")
    p.add_argument("--timeout", type=int, default=240)
    a = p.parse_args()
    fsr = InstanceRegistry.load().client(a.fsr_alias)
    c = Ctx(a, fsr)
    cols = fsr.get("/api/3/workflow_collections", params={"name$like": f"{COLLECTION_PREFIX}%", "$limit": 10})
    newest = sorted(cols["hydra:member"], key=lambda x: x["name"])
    check(newest, "sample collection not installed")
    wfs = fsr.get(
        "/api/3/workflows",
        params={"collection": newest[-1]["@id"], "$limit": 100, "$export": "false", "$fields": "name,uuid"},
    )
    c.uuids = {w["name"]: w["uuid"] for w in wfs["hydra:member"]}
    configs = fsr.connectors.list_configurations(connector=CONNECTOR, active=None)
    defaults = [x.name for x in configs if x.default]
    check(defaults == [a.config], f"default configuration is {defaults}, expected [{a.config}]")
    print(f"collection {newest[-1]['name']}: {len(c.uuids)} playbooks; default config {a.config}", flush=True)
    only = {x.strip() for x in a.only.split(",")} if a.only else None
    results = []
    fsr.system_settings.set_playbook_debug_logging(True)
    try:
        for name, fn in CASES:
            if only and name not in only and name.split(" (")[0] not in only:
                continue
            t0 = time.time()
            try:
                ev = fn(c)
                results.append((name, "PASS", f"{ev} [{time.time() - t0:.0f}s]"))
            except Exception as e:  # noqa: BLE001
                results.append((name, "FAIL", f"{type(e).__name__}: {e}"[:500]))
            print(f"{results[-1][1]:<5} {name}: {results[-1][2]}", flush=True)
    finally:
        fsr.system_settings.set_playbook_debug_logging(False)
    fails = [r for r in results if r[1] == "FAIL"]
    print(f"\n{sum(r[1] == 'PASS' for r in results)} passed, {len(fails)} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
