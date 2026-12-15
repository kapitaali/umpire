#!/usr/bin/env python3
"""G5 candidate authoring — deterministic synthetic rows for the G5 preregistration.

This is the authoring generator behind `calibration/g5/<section>/<candidate>/authoring.json`.
It writes only text and gold labels; it never calls a model and never reads the artifact's
outputs on these rows. The single-author, agent-assisted ceiling is declared in every
candidate's `independence` / `known_limitations` fields.

G5-specific rules implemented here (design/W9-G5-PREREG.md section 3.2):
  * each candidate has exactly 60 dedicated pilot rows, disjoint from its 432 corpus rows;
  * 3-label vocabularies, globally disjoint across all candidates (and from the support corpus);
  * rows are normalised-unique across the whole candidate pool (the builder re-checks);
  * difficulty regimes are varied on purpose (clear / moderate / hard) so the pre-freeze pilot
    can select fit domains that span differing accuracy-at-confidence regimes;
  * candidate pools overfill the roster: 12 test candidates for 8 slots, 6 fit candidates for
    4 slots, 3 validation candidates for 1 slot.

USAGE:
    python3 calibration/g5_authoring.py            # write the candidate pool
    python3 calibration/g5_authoring.py --check    # verify only, write nothing
"""

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G5 = ROOT / "calibration" / "g5"
SUPPORT_LABELS = {"billing", "other", "sales", "technical"}

MODIFIERS = ["open", "latest", "small", "urgent", "stale", "pending"]
PATTERNS = [
    "{subject} {cue}",
    "Quick note: {subject} {cue}",
    "Hi team, {subject} {cue}",
    "Just flagging that {subject} {cue}",
    "Context: {subject} {cue}",
    "Heads up - {subject} {cue}",
    "I think {subject} {cue}",
    "It seems {subject} {cue}",
]
DISTRACTORS = [
    "this came up during standup",
    "the ticket is marked urgent",
    "the author asked about the timeline",
    "we discussed it on the call",
    "the customer followed up twice",
    "it was raised in the weekly review",
    "the team is waiting on a decision",
    "this is the only open item",
]
DIFFICULTY = {
    "clear": {"distractor_mod": 19, "weak_mod": 17, "mixed_mod": 23},
    "moderate": {"distractor_mod": 13, "weak_mod": 11, "mixed_mod": 13},
    "hard": {"distractor_mod": 7, "weak_mod": 7, "mixed_mod": 7},
}


def d(section, sid, topic, labels, cues, objects, priority, difficulty):
    return {
        "section": section,
        "id": sid,
        "topic": topic,
        "labels": labels,
        "cues": cues,
        "objects": objects,
        "priority": priority,
        "difficulty": difficulty,
    }


DOMAINS = [
    d("test", "test-01", "customer-support disposition",
      ["reassure", "diagnose", "close"],
      {
          "reassure": ["is resolved and working again", "was fixed by the last update",
                       "is back to normal now", "is confirmed working by the customer",
                       "seems fine after the restart", "probably needs no further action"],
          "diagnose": ["shows a reproducible error", "fails with a timeout",
                       "crashes on startup", "logs an unexpected exception",
                       "might have a fault in the retry path", "looks like it is stuck in a loop"],
          "close": ["should be closed as withdrawn", "was abandoned by the customer",
                    "is a duplicate that can be archived", "was withdrawn by the requester",
                    "could probably be closed with no reply", "may be out of scope and closed"],
      },
      ["ticket", "case", "thread", "request", "transcript"],
      ["diagnose", "close", "reassure"], "moderate"),

    d("test", "test-02", "code-review disposition",
      ["approve", "revise", "comment"],
      {
          "approve": ["looks good to merge", "passes all the checks",
                      "is clean and well tested", "has my sign-off",
                      "seems fine to land", "probably meets the bar"],
          "revise": ["still fails the integration test", "has an unresolved blocking comment",
                     "needs a fix before merge", "breaks the build",
                     "might need another pass", "could use a fix in the parser"],
          "comment": ["raises a naming question", "has a nit about formatting",
                      "prompts a question about scope", "could use a clarifying comment",
                      "has a small remark about style", "invites a brief design chat"],
      },
      ["pull request", "patch", "diff", "branch", "commit"],
      ["revise", "approve", "comment"], "clear"),

    d("test", "test-03", "calendar-email intent",
      ["schedule", "reschedule", "cancel"],
      {
          "schedule": ["proposes a new meeting time", "asks to book a slot",
                       "requests a calendar invite", "suggests a first meeting",
                       "might be ready to book", "is asking for a time"],
          "reschedule": ["asks to move the meeting", "proposes a later time",
                         "needs a different day", "requests a shorter slot",
                         "might need to move", "could shift to the afternoon"],
          "cancel": ["calls off the meeting", "withdraws the invite",
                     "is no longer needed", "asks to clear the calendar",
                     "may not happen after all", "could be dropped from the schedule"],
      },
      ["meeting", "invite", "slot", "appointment", "call"],
      ["cancel", "reschedule", "schedule"], "moderate"),

    d("test", "test-04", "incident severity",
      ["blocker", "major", "minor"],
      {
          "blocker": ["takes the service down", "blocks all checkouts",
                      "prevents login for everyone", "stops the primary workflow",
                      "might be a full outage", "looks like a hard stop"],
          "major": ["degrades performance for many users", "affects a primary workflow",
                    "causes errors for a large segment", "breaks a key integration",
                    "could be significant for some teams", "seems to slow the main path"],
          "minor": ["is a cosmetic glitch", "affects one rare edge case",
                    "is a small display issue", "has a low-impact workaround",
                    "seems mostly cosmetic", "might be an edge case only"],
      },
      ["outage", "incident", "regression", "failure", "alert"],
      ["blocker", "major", "minor"], "hard"),

    d("test", "test-05", "shopping intent",
      ["purchase", "compare", "return"],
      {
          "purchase": ["asks to buy the item now", "requests a checkout link",
                       "wants to place the order", "is ready to pay",
                       "seems ready to buy", "might complete the order"],
          "compare": ["asks how it differs from another model", "wants a side-by-side comparison",
                      "requests the specifications", "asks which option is cheaper",
                      "is weighing two options", "might want a comparison"],
          "return": ["asks for a refund and return label", "reports the item as unwanted",
                     "wants to send the order back", "requests an exchange",
                     "may want to return it", "could need a return label"],
      },
      ["order", "cart", "listing", "item", "checkout"],
      ["return", "purchase", "compare"], "clear"),

    d("test", "test-06", "travel-request intent",
      ["book", "change", "compensate"],
      {
          "book": ["asks for a new flight reservation", "requests a hotel booking",
                   "wants to reserve a seat", "is ready to confirm the trip",
                   "might book a new trip", "seems ready to reserve"],
          "change": ["asks to modify the itinerary", "wants a different departure time",
                     "requests a later return", "needs to switch the hotel",
                     "may need a small change", "could move the itinerary"],
          "compensate": ["requests compensation for the delay", "asks for a voucher after the cancellation",
                         "wants a refund for the missed connection", "claims a disrupted trip",
                         "might ask for a goodwill gesture", "seems to want some compensation"],
      },
      ["flight", "booking", "itinerary", "hotel", "reservation"],
      ["compensate", "change", "book"], "moderate"),

    d("test", "test-07", "document-workflow routing",
      ["archive", "review", "publish"],
      {
          "archive": ["is ready for long-term storage", "can be moved to the archive",
                      "is closed and no longer active", "should be retained for records",
                      "seems ready to file away", "might belong in the archive"],
          "review": ["needs a second reader", "is waiting for editorial review",
                     "requires a compliance check", "should be read by the team",
                     "might need another look", "seems ready for a review"],
          "publish": ["is approved for release", "should go live today",
                      "is ready for the public site", "has final sign-off",
                      "seems ready to ship", "might be published soon"],
      },
      ["document", "draft", "report", "manuscript", "brief"],
      ["publish", "review", "archive"], "hard"),

    d("test", "test-08", "meeting-response intent",
      ["accept", "decline", "tentative"],
      {
          "accept": ["confirms attendance", "will attend in person",
                     "accepts the invitation", "is joining the call",
                     "seems likely to attend", "probably accepts"],
          "decline": ["declines the invitation", "cannot attend and sends regrets",
                      "is unavailable at that time", "will skip this session",
                      "may not be able to attend", "probably declines"],
          "tentative": ["might attend if the time holds", "is unsure and provisionally accepts",
                        "could join depending on travel", "has not decided yet",
                        "may decide later", "is still weighing it"],
      },
      ["invitation", "retrospective", "workshop", "standup", "briefing"],
      ["decline", "accept", "tentative"], "clear"),

    d("test", "test-09", "subscription action",
      ["upgrade", "downgrade", "terminate"],
      {
          "upgrade": ["asks for the higher tier", "wants more seats on the premium plan",
                      "requests the enterprise features", "is ready to pay for more capacity",
                      "might want a bigger plan", "seems ready to move up"],
          "downgrade": ["asks to move to the cheaper plan", "wants fewer seats",
                        "requests the basic tier", "is cutting the subscription cost",
                        "might want a smaller plan", "could move down a tier"],
          "terminate": ["asks to end the subscription", "requests account closure at renewal",
                        "wants to stop the service", "is leaving for another vendor",
                        "may cancel at renewal", "seems ready to leave"],
      },
      ["subscription", "plan", "account", "licence", "membership"],
      ["terminate", "downgrade", "upgrade"], "moderate"),

    d("test", "test-10", "bug-report triage",
      ["duplicate", "confirmed", "needs-info"],
      {
          "duplicate": ["matches an existing report", "is the same bug as ticket 4412",
                        "was already filed last week", "repeats a known crash",
                        "looks like a known issue", "might already be reported"],
          "confirmed": ["reproduces on the current build", "has a reliable reproduction",
                        "was verified by the tester", "shows the same stack trace",
                        "seems reproducible", "probably affects the current build"],
          "needs-info": ["lacks steps to reproduce", "needs the browser version",
                         "is missing the error message", "has no environment details",
                         "could use more detail", "might need a reproduction"],
      },
      ["bug report", "issue", "defect", "crash report", "reproduction"],
      ["duplicate", "confirmed", "needs-info"], "hard"),

    d("test", "test-11", "content-moderation decision",
      ["allow", "flag", "remove"],
      {
          "allow": ["complies with the community guidelines", "is safe to keep visible",
                    "has no policy violation", "is a good-faith contribution",
                    "seems fine to leave up", "probably complies"],
          "flag": ["needs a moderator's second look", "contains borderline language",
                   "has a report from a user", "is ambiguous under the rules",
                   "might need a review", "could be borderline"],
          "remove": ["violates the harassment policy", "contains doxxing and must go",
                     "is spam and should be deleted", "incites violence against a group",
                     "seems to break the rules", "probably needs removal"],
      },
      ["post", "comment thread", "reply", "message", "upload"],
      ["remove", "flag", "allow"], "moderate"),

    d("test", "test-12", "expense-report disposition",
      ["approve-expense", "query-expense", "reject-expense"],
      {
          "approve-expense": ["has all receipts attached", "is within policy limits",
                              "matches the approved budget", "is ready for reimbursement",
                              "seems fine to approve", "probably within policy"],
          "query-expense": ["needs a missing receipt", "has an unclear business purpose",
                            "is waiting for a cost centre", "requires the manager's note",
                            "might need more detail", "could use a receipt"],
          "reject-expense": ["exceeds the travel cap", "is a personal expense",
                             "duplicates a previous claim", "is outside the policy window",
                             "seems outside policy", "probably cannot be paid"],
      },
      ["expense form", "receipt bundle", "invoice", "reimbursement", "travel receipt"],
      ["reject-expense", "query-expense", "approve-expense"], "clear"),

    d("fit", "fit-01", "parcel-logistics request",
      ["track", "reroute", "claim"],
      {
          "track": ["has not updated its tracking status", "is still at the depot",
                    "is delayed in transit", "shows no movement since Friday",
                    "seems stuck in transit", "might be delayed"],
          "reroute": ["should go to the new address", "needs a different delivery window",
                      "must be sent to the office", "requires a change of destination",
                      "might need a new address", "could be redirected"],
          "claim": ["arrived damaged", "was lost in transit",
                    "contains the wrong item", "was stolen from the porch",
                    "may be missing", "seems damaged"],
      },
      ["parcel", "shipment", "package", "delivery", "consignment"],
      ["claim", "reroute", "track"], "clear"),

    d("fit", "fit-02", "billing support",
      ["refund", "chargeback", "clarify"],
      {
          "refund": ["was double charged and needs a refund", "has a duplicate payment",
                     "was billed after cancellation", "shows an incorrect amount",
                     "might need a refund", "seems overcharged"],
          "chargeback": ["was disputed with the card issuer", "has an open chargeback case",
                         "was reversed by the bank", "is under a card dispute",
                         "may become a chargeback", "could be disputed"],
          "clarify": ["shows an unfamiliar line item", "has an unclear description",
                      "needs the invoice explained", "asks what the fee covers",
                      "might need an explanation", "could use a clearer label"],
      },
      ["charge", "statement", "bill", "payment", "transaction"],
      ["chargeback", "refund", "clarify"], "moderate"),

    d("fit", "fit-03", "account-access support",
      ["reset", "unlock", "deactivate"],
      {
          "reset": ["needs a password reset", "has a forgotten passphrase",
                    "cannot sign in after the change", "asks for a new login link",
                    "might need a reset", "seems locked out"],
          "unlock": ["was locked after failed attempts", "is blocked by the security policy",
                     "needs the account unlocked", "shows a lockout message",
                     "may be locked", "could need an unlock"],
          "deactivate": ["should be permanently closed", "asks to delete the profile",
                         "is leaving and wants the account removed", "requests closure of the mailbox",
                         "might be closed", "seems ready for deletion"],
      },
      ["login", "password", "profile", "mailbox", "token"],
      ["deactivate", "unlock", "reset"], "moderate"),

    d("fit", "fit-04", "product-feedback kind",
      ["praise", "complaint", "question"],
      {
          "praise": ["works better than expected", "is the best purchase this year",
                     "has excellent build quality", "made the whole team happy",
                     "seems very good", "is surprisingly nice"],
          "complaint": ["broke after one week", "arrived with a scratch",
                        "stopped working after the update", "is much worse than advertised",
                        "might be faulty", "seems disappointing"],
          "question": ["asks whether it supports refills", "wants to know the warranty length",
                       "asks how to clean it", "is curious about the material",
                       "might have a question", "could use an answer"],
      },
      ["product", "purchase", "item review", "order experience", "delivery experience"],
      ["complaint", "question", "praise"], "hard"),

    d("fit", "fit-05", "appointment-scheduling action",
      ["confirm", "move", "withdraw"],
      {
          "confirm": ["is confirmed for Tuesday", "is booked for the morning",
                      "has been accepted by the clinic", "is set for next week",
                      "seems confirmed", "probably holds"],
          "move": ["needs to shift to the afternoon", "asks for a later date",
                   "should be moved to Friday", "requires a different time",
                   "might need to move", "could shift"],
          "withdraw": ["was cancelled by the patient", "is no longer needed",
                       "asks to release the slot", "should be removed from the schedule",
                       "may be cancelled", "might not go ahead"],
      },
      ["consultation", "visit", "checkup", "procedure", "intake"],
      ["withdraw", "move", "confirm"], "clear"),

    d("fit", "fit-06", "library request",
      ["borrow", "renew", "reserve"],
      {
          "borrow": ["is ready for pickup", "is waiting at the front desk",
                     "can be collected today", "has arrived from the branch",
                     "seems ready to collect", "might be available"],
          "renew": ["needs a renewal for two weeks", "is due back on Friday",
                    "asks for an extension", "should be renewed online",
                    "might need more time", "could be renewed"],
          "reserve": ["should be held for a future date", "is requested for next month",
                      "needs a place in the queue", "asks to join the waiting list",
                      "might be reserved", "could be put on hold"],
      },
      ["loan", "volume", "hold", "copy", "renewal"],
      ["reserve", "renew", "borrow"], "hard"),

    d("validation", "val-01", "warranty-claim disposition",
      ["repair", "replace", "reject"],
      {
          "repair": ["can be fixed by the service centre", "needs a new battery",
                     "is repairable under warranty", "should go to the workshop",
                     "might be fixable", "seems repairable"],
          "replace": ["is defective and needs a replacement unit", "cannot be repaired",
                      "arrived broken twice", "has a failed motor",
                      "might need a replacement", "could be swapped"],
          "reject": ["is outside the warranty period", "was damaged by misuse",
                     "has no proof of purchase", "is excluded from cover",
                     "may not be covered", "seems outside warranty"],
      },
      ["warranty claim", "device", "unit", "appliance", "gadget"],
      ["reject", "replace", "repair"], "moderate"),

    d("validation", "val-02", "grant-application disposition",
      ["fund", "amend", "refuse"],
      {
          "fund": ["meets the review criteria", "fits the programme priorities",
                   "has a strong budget case", "is recommended for funding",
                   "seems fundable", "probably qualifies"],
          "amend": ["needs a budget revision", "requires a clearer timeline",
                    "should resubmit the annex", "has an incomplete risk section",
                    "might need changes", "could be revised"],
          "refuse": ["falls outside the programme scope", "duplicates a funded project",
                     "has no eligible partner", "is incomplete after the deadline",
                     "may not qualify", "seems out of scope"],
      },
      ["application", "proposal", "budget", "project", "submission"],
      ["refuse", "amend", "fund"], "moderate"),

    d("validation", "val-03", "event-talk disposition",
      ["accept-talk", "waitlist-talk", "reject-talk"],
      {
          "accept-talk": ["fits the programme", "is a strong keynote candidate",
                          "has a complete abstract", "is recommended for the main track",
                          "seems like a good fit", "probably accepts"],
          "waitlist-talk": ["is a strong backup if a slot opens", "should be held for a cancellation",
                            "is good but the track is full", "can be offered a reserve slot",
                            "might fit later", "could be waitlisted"],
          "reject-talk": ["duplicates another session", "is outside the event theme",
                          "has an incomplete proposal", "was withdrawn by the speaker",
                          "may not fit", "seems off-topic"],
      },
      ["lecture", "panel", "keynote", "demo", "tutorial"],
      ["reject-talk", "waitlist-talk", "accept-talk"], "clear"),

    # Fresh fit replacements, authored after the pre-freeze screen left only 2/6 original fit
    # candidates in the strict (0.80, 0.98) band. Semantically separated triples; fresh ids,
    # labels and rows; never edits of a screened candidate.
    d("fit", "fit-07", "access-request disposition",
      ["grant", "deny", "escalate"],
      {
          "grant": ["has manager approval", "matches the approved role",
                    "is covered by the access policy", "was requested by the account owner",
                    "has a valid business case", "seems properly approved"],
          "deny": ["comes from a terminated employee", "violates the least-privilege policy",
                   "was requested for a personal device", "has no manager approval",
                   "seems out of policy", "is outside the allowed scope"],
          "escalate": ["needs a security review", "has an unclear business need",
                       "requires a second approver", "is a request for production access",
                       "might need a review", "could need escalation"],
      },
      ["access request", "permission request", "role request", "credential request",
       "entitlement request"],
      ["grant", "deny", "escalate"], "clear"),

    d("fit", "fit-08", "device-power action",
      ["power-on", "power-off", "reboot"],
      {
          "power-on": ["should be switched on", "needs to start up",
                       "is powered down and should run", "asks to boot the device",
                       "seems ready to turn on", "might need to start"],
          "power-off": ["should be shut down", "needs to stop for maintenance",
                        "asks to power down", "is scheduled to go dark",
                        "may need to be turned off", "could be stopped"],
          "reboot": ["needs a restart", "should be rebooted after the update",
                     "asks for a power cycle", "requires a fresh boot",
                     "might need a restart", "could be cycled"],
      },
      ["server", "router", "workstation", "gateway", "terminal"],
      ["power-off", "reboot", "power-on"], "clear"),

    d("fit", "fit-09", "manuscript decision",
      ["accept-paper", "revise-paper", "reject-paper"],
      {
          "accept-paper": ["is accepted for publication", "meets the reviewer bar",
                           "has strong reviews", "is recommended for the proceedings",
                           "seems ready to publish", "probably clears the bar"],
          "revise-paper": ["needs a major revision", "should be resubmitted after changes",
                           "has mixed reviews and needs work", "requires a second round",
                           "might need revisions", "could be improved and resubmitted"],
          "reject-paper": ["is out of scope for the venue", "has a fatal methodological flaw",
                           "was rejected by all reviewers", "duplicates prior work",
                           "seems unsuitable", "probably cannot be accepted"],
      },
      ["paper", "article", "preprint", "monograph", "typescript"],
      ["reject-paper", "revise-paper", "accept-paper"], "clear"),

    d("fit", "fit-10", "membership action",
      ["join", "leave", "pause"],
      {
          "join": ["asks to become a member", "wants to sign up",
                   "requests a new membership", "is ready to enrol",
                   "seems ready to join", "might sign up"],
          "leave": ["asks to cancel the membership", "wants to close the account",
                    "requests to opt out", "is ending the subscription",
                    "seems ready to leave", "may cancel"],
          "pause": ["asks to suspend the membership", "wants a temporary hold",
                    "requests a freeze for three months", "needs to pause payments",
                    "might need a break", "could be suspended"],
      },
      ["enrolment", "dues", "roster", "registration", "signup"],
      ["leave", "pause", "join"], "clear"),

    d("fit", "fit-11", "service-order handling",
      ["deliver", "collect", "extend"],
      {
          "deliver": ["asks for the order to be brought up", "requests room delivery",
                      "wants it sent to the room", "asks to deliver the tray",
                      "seems ready for delivery", "might need delivery"],
          "collect": ["will pick it up at the desk", "asks to collect the order downstairs",
                      "wants to grab it on the way out", "requests pickup",
                      "seems ready to collect", "could pick it up"],
          "extend": ["asks to keep the tray longer", "requests an extra hour",
                     "wants to extend the service", "needs more time",
                     "might need an extension", "could be extended"],
      },
      ["tray", "breakfast", "meal", "service", "cafeteria"],
      ["extend", "collect", "deliver"], "clear"),
]


def _norm_text(text: str) -> str:
    n = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = re.sub(r"\s+", " ", n).strip()
    return re.sub(r"\s*case \d+\s*$", "", n).strip()


def _subjects(domain: dict) -> list:
    out = [f"the {mod} {obj}" for mod in MODIFIERS for obj in domain["objects"]]
    if len(out) != 30 or len(set(out)) != 30:
        raise SystemExit(f"{domain['id']}: expected 30 distinct subject phrases")
    return out


def _texts(domain: dict) -> dict:
    """Return {label: [164 distinct row texts]} in a stable order (144 corpus + 20 pilot)."""
    labels = domain["labels"]
    priority = domain["priority"]
    cues = domain["cues"]
    subjects = _subjects(domain)
    cfg = DIFFICULTY[domain["difficulty"]]
    out = {lab: [] for lab in labels}
    for lab in labels:
        rank = priority.index(lab)
        for i in range(164):
            subject = subjects[i % 30]
            obj = domain["objects"][i % 30 % len(domain["objects"])]
            pattern = PATTERNS[(i // 30) % len(PATTERNS)]
            if i % cfg["weak_mod"] == 0:
                cue = cues[lab][4 + (i % 2)]
            else:
                cue = cues[lab][(i // 30 + i) % 4]
            text = pattern.format(subject=subject, cue=cue)
            if rank < 2 and i % cfg["mixed_mod"] == 0:
                secondary = priority[rank + 1] if rank == 1 else priority[1 + (i // 30) % 2]
                secondary_cue = cues[secondary][(i + 1) % 4]
                text += f", but the same {obj} {secondary_cue}"
            if i % cfg["distractor_mod"] == 0:
                text += ", and " + DISTRACTORS[(i // 2) % len(DISTRACTORS)]
            text = text[0].upper() + text[1:]
            out[lab].append(text + ".")
    return out


def _guide_examples(domain: dict) -> list:
    """Two examples per label: a clear one, plus a mixed one for the higher-priority labels."""
    labels = domain["labels"]
    priority = domain["priority"]
    cues = domain["cues"]
    obj = domain["objects"][0]
    examples = []
    for lab in labels:
        examples.append({"text": f"The {obj} {cues[lab][0]}.", "label": lab})
        rank = priority.index(lab)
        if rank < 2:
            secondary = priority[rank + 1]
            examples.append({
                "text": f"The {obj} {cues[lab][1]}, but the same {obj} {cues[secondary][0]}.",
                "label": lab,
            })
        else:
            examples.append({"text": f"The {obj} {cues[lab][1]}.", "label": lab})
    return examples


def build_candidate(domain: dict) -> dict:
    texts = _texts(domain)
    rows, pilot = [], []
    for lab in domain["labels"]:
        for i, text in enumerate(texts[lab][:144], start=1):
            rows.append({"id": f"{lab}-r{i:03d}", "text": text, "gold": lab})
        for i, text in enumerate(texts[lab][144:164], start=1):
            pilot.append({"id": f"{lab}-p{i:03d}", "text": text, "gold": lab})
    if len(rows) != 432 or len(pilot) != 60:
        raise SystemExit(f"{domain['id']}: expected 432 corpus + 60 pilot rows")
    difficulty_note = {
        "clear": "clear single-cue rows with occasional neutral context and hedged cues",
        "moderate": "moderate regime with neutral context, hedged cues and some higher-priority mixed rows",
        "hard": "harder regime with frequent neutral context, hedged cues and higher-priority mixed rows",
    }[domain["difficulty"]]
    return {
        "set_id": domain["id"],
        "set_index": 100 + [x["id"] for x in DOMAINS].index(domain["id"]),
        "labels": domain["labels"],
        "rows": rows,
        "pilot_rows": pilot,
        "guide_examples": _guide_examples(domain),
        "policy_text": ("Gold is the action the sender most directly requests. Priority when signals "
                        "overlap: " + " > ".join(domain["priority"]) + ". Neutral context clauses "
                        "do not change the gold label."),
        "population": f"synthetic {domain['topic']} text (G5 candidate {domain['id']})",
        "population_note": (f"synthetic {domain['topic']} text (G5 candidate {domain['id']}); "
                            f"{difficulty_note}; agent-assisted authored under owner authorization; "
                            "single-author ceiling declared"),
        "known_limitations": [
            "synthetic template-generated text; not a sample of any real deployment population",
            "three-label vocabulary, uniform arity",
            "single-author, agent-assisted authoring; A4 provenance is visible, not verified",
            "English-only, ASCII rows",
            f"candidate may be screened out before the freeze ({domain['difficulty']} regime)",
        ],
        "independence": "blind-single-author",
        "blind_to_artifact_output": True,
        "authored_by": "kapitaali <teppo@kapitaali.com>",
        "reviewed_by": "none (no second reviewer; blind-single-author)",
        "attested_on": "2026-12-14",
        "authored_on": "2026-12-14",
        "_note": ("Agent-assisted authored rows under owner authorization; synthetic single-author "
                  "ceiling declared. Generated by calibration/g5_authoring.py; no model output "
                  "was consulted for these rows."),
    }


def build_all() -> list:
    candidates = [build_candidate(domain) for domain in DOMAINS]
    labels, seen_text, seen_subject = {}, {}, {}
    for spec in candidates:
        for lab in spec["labels"]:
            if lab in labels:
                raise SystemExit(f"label {lab!r} appears in {labels[lab]} and {spec['set_id']}")
            if lab in SUPPORT_LABELS:
                raise SystemExit(f"label {lab!r} collides with the support corpus vocabulary")
            labels[lab] = spec["set_id"]
        for row in spec["rows"] + spec["pilot_rows"]:
            text = row["text"]
            if not text.isascii() or "\n" in text or "\r" in text:
                raise SystemExit(f"{spec['set_id']}: non-ASCII or multiline row")
            n = _norm_text(text)
            if n in seen_text:
                raise SystemExit(f"normalized row collision between {seen_text[n]} and "
                                 f"{spec['set_id']} {row['id']}")
            seen_text[n] = f"{spec['set_id']} {row['id']}"
    for domain in DOMAINS:
        for subject in _subjects(domain):
            if subject in seen_subject:
                raise SystemExit(f"subject collision between {seen_subject[subject]} and {domain['id']}: "
                                 f"{subject!r}")
            seen_subject[subject] = domain["id"]
    return candidates


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G5 candidate authoring generator")
    ap.add_argument("--check", action="store_true", help="verify only, write nothing")
    args = ap.parse_args(argv)
    candidates = build_all()
    if args.check:
        print(f"g5-authoring: OK — {len(candidates)} candidates, "
              f"{sum(len(c['rows']) for c in candidates)} corpus rows + "
              f"{sum(len(c['pilot_rows']) for c in candidates)} pilot rows")
        return 0
    for spec in candidates:
        section = next(x["section"] for x in DOMAINS if x["id"] == spec["set_id"])
        out_dir = G5 / section / spec["set_id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / "authoring.json"
        out.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")
    print(f"candidates: {len(candidates)} | corpus rows: "
          f"{sum(len(c['rows']) for c in candidates)} | pilot rows: "
          f"{sum(len(c['pilot_rows']) for c in candidates)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
