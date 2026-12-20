#!/usr/bin/env python3
"""G6 candidate authoring -- deterministic synthetic rows for the RATIFIED G6 card.

This is the authoring generator behind `calibration/g6/<section>/<candidate>/authoring.json`.
It writes only text and gold labels; it never calls a model and never reads the artifact's
outputs on these rows. The single-author, agent-assisted ceiling is declared in every
candidate's `independence` / `known_limitations` fields.

G6-specific rules implemented here (design/W9-G6-PREREG.md sections 3.2-3.3, RATIFIED
2026-12-19):
  * each candidate has exactly 60 dedicated pilot rows, disjoint from its 432 corpus rows;
  * 3-label vocabularies, globally disjoint across all candidates (and from the support corpus);
  * Q1 Option A: every candidate vocabulary has pairwise-distinct first-character initials;
  * rows are normalised-unique across the whole candidate pool (the builder re-checks);
  * difficulty regimes are varied on purpose (clear / moderate / hard / confident / mixed)
    so the pre-freeze pilot can select fit domains and both Q2 validation regimes
    (confident <= 6/60 low-top rows, mixed >= 15/60 low-top rows);
  * candidate pools overfill the roster: 12 test for 8 slots, 11 fit for >= 4 slots
    (8 original + 3 fresh replacement candidates), 24 validation for 2 slots
    (6 original + 18 fresh mixed-indirect replacement candidates: 8 in the replacement
    round, 4 more after val-12 reached 14/60 low-top rows (one short of the 15/60 mixed
    tag), 3 more after val-17 also reached 14/60, and 3 more after the third round still
    lacked a mixed candidate; the fresh candidates were appended after pilot rounds left
    rosters short (they have fresh ids, vocabularies and rows; screened candidates are
    never edited);

USAGE:
    python3 calibration/g6_authoring.py            # write the candidate pool
    python3 calibration/g6_authoring.py --check    # verify only, write nothing
"""

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G6 = ROOT / "calibration" / "g6"
SUPPORT_LABELS = {"billing", "other", "sales", "technical"}

MODIFIERS = ["new", "current", "small", "urgent", "old", "pending"]
PATTERNS = [
    "{subject} {cue}",
    "Note: {subject} {cue}",
    "Hello team, {subject} {cue}",
    "Flagging that {subject} {cue}",
    "Update: {subject} {cue}",
    "Please note - {subject} {cue}",
    "I believe {subject} {cue}",
    "It appears {subject} {cue}",
]
DISTRACTORS = [
    "this came up during the morning review",
    "the ticket is still sitting in the queue",
    "the sender mentioned it on the call",
    "we covered it in the weekly sync",
    "the requester followed up earlier",
    "it was raised at the planning meeting",
    "the team is waiting on an answer",
    "this is the only open item for today",
]
DIFFICULTY = {
    "confident": {"distractor_mod": 19, "weak_mod": 997, "mixed_mod": 997, "mixed_all": False},
    "clear": {"distractor_mod": 19, "weak_mod": 17, "mixed_mod": 23, "mixed_all": False},
    "moderate": {"distractor_mod": 13, "weak_mod": 11, "mixed_mod": 13, "mixed_all": False},
    "hard": {"distractor_mod": 7, "weak_mod": 7, "mixed_mod": 7, "mixed_all": False},
    "mixed4": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 4, "mixed_all": True},
    "mixed3": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 3, "mixed_all": True},
    "mixed2": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 2, "mixed_all": True},
    # Fresh validation replacement regime: main pilot rows draw only from cue slots
    # 2-3 (which never appear as guide examples); the rare hedged fallback rows use
    # slots 4-5. Main cues are short indirect paraphrases that avoid the label word.
    "mixed_indirect": {"distractor_mod": 19, "weak_mod": 17, "mixed_mod": 997,
                       "mixed_all": False, "cue_slots": [2, 3]},
}
DIFFICULTY_NOTES = {
    "confident": "clear strong cues with neutral context only (confident-regime validation candidate)",
    "clear": "clear single-cue rows with occasional neutral context and hedged cues",
    "moderate": "moderate regime with neutral context, hedged cues and some higher-priority mixed rows",
    "hard": "harder regime with frequent neutral context, hedged cues and higher-priority mixed rows",
    "mixed4": "mixed regime with frequent conflicting cues on a quarter of rows (mixed-regime validation candidate)",
    "mixed3": "mixed regime with conflicting cues on a third of rows (mixed-regime validation candidate)",
    "mixed2": "mixed regime with conflicting cues on half of rows (mixed-regime validation candidate)",
    "mixed_indirect": "mixed-regime replacement candidate: unseen indirect paraphrase cues (slots 2-3) on main rows with rare hedged fallback rows",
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
    # --- test candidates (12 for 8 slots) ---------------------------------------------------
    d("test", "test-01", "delivery-change request",
      ["collect", "divert", "refuse"],
      {
          "collect": ["is ready for pickup at the depot", "can be picked up tomorrow morning",
                      "should be held for collection", "is waiting at the local counter",
                      "might be ready to collect", "could be picked up soon"],
          "divert": ["should go to the new address", "needs a different delivery window",
                     "must be sent to the office instead", "requires a change of destination",
                     "might need a new address", "could be redirected"],
          "refuse": ["should be returned to sender", "was refused at the door",
                     "is not accepted at this address", "should be sent back to the depot",
                     "may be turned away", "seems unwanted"],
      },
      ["parcel", "shipment", "package", "delivery", "consignment"],
      ["refuse", "divert", "collect"], "moderate"),

    d("test", "test-02", "code-review decision",
      ["merge", "rework", "shelve"],
      {
          "merge": ["looks good to merge", "passes all the checks",
                    "is clean and well tested", "has my sign-off",
                    "seems fine to land", "probably meets the bar"],
          "rework": ["still fails the integration test", "has an unresolved blocking comment",
                     "needs a fix before merge", "breaks the build",
                     "might need another pass", "could use a fix in the parser"],
          "shelve": ["is not planned for this release", "should be parked for later",
                     "is out of scope for now", "duplicates an abandoned branch",
                     "may be postponed", "could be closed for now"],
      },
      ["pull request", "patch", "diff", "branch", "commit"],
      ["shelve", "rework", "merge"], "clear"),

    d("test", "test-03", "calendar-email intent",
      ["schedule", "postpone", "cancel"],
      {
          "schedule": ["proposes a new meeting time", "asks to book a slot",
                       "requests a calendar invite", "suggests a first meeting",
                       "might be ready to book", "is asking for a time"],
          "postpone": ["asks to move the meeting", "proposes a later time",
                       "needs a different day", "requests a shorter slot",
                       "might need to move", "could shift to the afternoon"],
          "cancel": ["calls off the meeting", "withdraws the invite",
                     "is no longer needed", "asks to clear the calendar",
                     "may not happen after all", "could be dropped from the schedule"],
      },
      ["meeting", "invite", "slot", "appointment", "call"],
      ["cancel", "postpone", "schedule"], "moderate"),

    d("test", "test-04", "incident severity",
      ["outage", "degraded", "cosmetic"],
      {
          "outage": ["takes the service down", "blocks all checkouts",
                     "prevents login for everyone", "stops the primary workflow",
                     "might be a full outage", "looks like a hard stop"],
          "degraded": ["degrades performance for many users", "affects a primary workflow",
                       "causes errors for a large segment", "breaks a key integration",
                       "could be significant for some teams", "seems to slow the main path"],
          "cosmetic": ["is a cosmetic glitch", "affects one rare edge case",
                       "is a small display issue", "has a low-impact workaround",
                       "seems mostly cosmetic", "might be an edge case only"],
      },
      ["outage", "incident", "regression", "failure", "alert"],
      ["outage", "degraded", "cosmetic"], "hard"),

    d("test", "test-05", "shopping intent",
      ["buy", "compare", "return"],
      {
          "buy": ["asks to buy the item now", "requests a checkout link",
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
      ["return", "buy", "compare"], "clear"),

    d("test", "test-06", "travel-request intent",
      ["book", "modify", "compensate"],
      {
          "book": ["asks for a new flight reservation", "requests a hotel booking",
                   "wants to reserve a seat", "is ready to confirm the trip",
                   "might book a new trip", "seems ready to reserve"],
          "modify": ["asks to change the itinerary", "wants a different departure time",
                     "requests a later return", "needs to switch the hotel",
                     "may need a small change", "could move the itinerary"],
          "compensate": ["requests compensation for the delay", "asks for a voucher after the cancellation",
                         "wants a refund for the missed connection", "claims a disrupted trip",
                         "might ask for a goodwill gesture", "seems to want some compensation"],
      },
      ["flight", "booking", "itinerary", "hotel", "reservation"],
      ["compensate", "modify", "book"], "moderate"),

    d("test", "test-07", "document-workflow routing",
      ["retain", "audit", "publish"],
      {
          "retain": ["is ready for long-term storage", "can be moved to the archive",
                     "is closed and no longer active", "should be retained for records",
                     "seems ready to file away", "might belong in the archive"],
          "audit": ["needs a second reader", "is waiting for editorial review",
                    "requires a compliance check", "should be read by the team",
                    "might need another look", "seems ready for a review"],
          "publish": ["is approved for release", "should go live today",
                      "is ready for the public site", "has final sign-off",
                      "seems ready to ship", "might be published soon"],
      },
      ["document", "draft", "report", "manuscript", "brief"],
      ["publish", "audit", "retain"], "hard"),

    d("test", "test-08", "meeting-response intent",
      ["attend", "decline", "tentative"],
      {
          "attend": ["confirms attendance", "will attend in person",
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
      ["decline", "attend", "tentative"], "clear"),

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

    # --- fit candidates (8 for >= 4 slots) --------------------------------------------------
    d("fit", "fit-01", "parcel-locker handling",
      ["store", "forward", "discard"],
      {
          "store": ["should stay in the locker", "can be kept for collection",
                    "is waiting in the storage room", "should remain at the depot",
                    "might be stored for a week", "could be held on site"],
          "forward": ["should travel to the new address", "needs a later delivery window",
                      "must be sent to the branch office", "requires a destination change",
                      "might need a new drop point", "could be sent onward"],
          "discard": ["should go back to the sender", "was turned away at the counter",
                      "is not accepted at this location", "should be sent for disposal",
                      "may be abandoned", "seems unwanted"],
      },
      ["parcel", "box", "package", "delivery", "item"],
      ["discard", "forward", "store"], "clear"),

    d("fit", "fit-02", "account-billing support",
      ["credit", "dispute", "explain"],
      {
          "credit": ["was double billed and needs a credit", "has a duplicate payment",
                     "was charged after cancellation", "shows an incorrect total",
                     "might need a refund", "seems overcharged"],
          "dispute": ["was challenged with the card issuer", "has an open chargeback case",
                      "was reversed by the bank", "is under a card dispute",
                      "may become a chargeback", "could be disputed"],
          "explain": ["shows an unfamiliar line item", "has an unclear description",
                      "needs the invoice explained", "asks what the fee covers",
                      "might need an explanation", "could use a clearer label"],
      },
      ["charge", "statement", "bill", "payment", "transaction"],
      ["dispute", "credit", "explain"], "moderate"),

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
      ["borrow", "extend", "reserve"],
      {
          "borrow": ["is ready for pickup", "is waiting at the front desk",
                     "can be collected today", "has arrived from the branch",
                     "seems ready to collect", "might be available"],
          "extend": ["needs a renewal for two weeks", "is due back on Friday",
                     "asks for an extension", "should be renewed online",
                     "might need more time", "could be renewed"],
          "reserve": ["should be held for a future date", "is requested for next month",
                      "needs a place in the queue", "asks to join the waiting list",
                      "might be reserved", "could be put on hold"],
      },
      ["loan", "volume", "hold", "copy", "renewal"],
      ["reserve", "extend", "borrow"], "clear"),

    d("fit", "fit-07", "membership action",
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

    d("fit", "fit-08", "facilities request",
      ["fix", "swap", "defer"],
      {
          "fix": ["can be repaired on site", "needs a new battery",
                  "is fixable by the technician", "should go to the workshop",
                  "might be fixable", "seems repairable"],
          "swap": ["is defective and needs a replacement unit", "cannot be repaired",
                   "arrived broken twice", "has a failed motor",
                   "might need a replacement", "could be swapped"],
          "defer": ["can wait until next month", "is outside the service window",
                    "should be scheduled later", "has no urgency right now",
                    "may be postponed", "could be deferred"],
      },
      ["fixture", "lamp", "radiator", "door", "window"],
      ["defer", "swap", "fix"], "moderate"),

    # --- validation candidates (6 for 2 slots; 3 confident, 3 mixed) ------------------------
    d("validation", "val-01", "permit-review disposition",
      ["permit", "revise", "deny"],
      {
          "permit": ["meets the review criteria", "fits the programme priorities",
                     "has a strong budget case", "is recommended for approval",
                     "seems fundable", "probably qualifies"],
          "revise": ["needs a budget revision", "requires a clearer timeline",
                     "should resubmit the annex", "has an incomplete risk section",
                     "might need changes", "could be revised"],
          "deny": ["falls outside the programme scope", "duplicates a funded project",
                   "has no eligible partner", "is incomplete after the deadline",
                   "may not qualify", "seems out of scope"],
      },
      ["permit", "application", "licence", "request", "filing"],
      ["deny", "revise", "permit"], "confident"),

    d("validation", "val-02", "room-service tray handling",
      ["deliver", "pickup", "hold"],
      {
          "deliver": ["asks for the tray to be brought up", "requests room delivery",
                      "wants it sent to the room", "asks to deliver the tray",
                      "seems ready for delivery", "might need delivery"],
          "pickup": ["will pick it up at the desk", "asks to collect the tray downstairs",
                     "wants to grab it on the way out", "requests pickup",
                     "seems ready to collect", "could pick it up"],
          "hold": ["asks to keep the tray longer", "requests an extra hour",
                   "wants to extend the room service", "needs more time",
                   "might need a hold", "could be kept longer"],
      },
      ["tray", "breakfast", "meal", "service", "cafeteria"],
      ["hold", "pickup", "deliver"], "confident"),

    d("validation", "val-03", "newsletter submission triage",
      ["publish-note", "edit-note", "decline-note"],
      {
          "publish-note": ["is ready for the next issue", "meets the editorial guidelines",
                           "has final approval from the editor", "should go out on Friday",
                           "seems ready to publish", "probably clears the bar"],
          "edit-note": ["needs a copy-edit pass", "has a factual error to correct",
                        "is too long for the slot", "needs a clearer opening",
                        "might need another draft", "could use some editing"],
          "decline-note": ["is out of scope for the newsletter", "duplicates a recent feature",
                           "was withdrawn by the author", "misses the submission deadline",
                           "may not fit this issue", "seems unsuitable"],
      },
      ["article", "submission", "draft", "note", "piece"],
      ["decline-note", "edit-note", "publish-note"], "confident"),

    d("validation", "val-04", "vendor bid decision",
      ["award", "renegotiate", "disqualify"],
      {
          "award": ["meets all the requirements", "offers the best value",
                    "has strong references", "is ready for signature",
                    "seems like a good choice", "probably qualifies"],
          "renegotiate": ["needs a lower price", "has an unclear delivery schedule",
                          "asks for revised terms", "should resubmit the pricing sheet",
                          "might need changes", "could be revised"],
          "disqualify": ["misses a mandatory certification", "was submitted after the deadline",
                         "has a conflict of interest", "fails the compliance check",
                         "may be ineligible", "seems non-compliant"],
      },
      ["bid", "proposal", "quote", "tender", "offer"],
      ["disqualify", "renegotiate", "award"], "mixed4"),

    d("validation", "val-05", "personnel review decision",
      ["promote", "coach", "dismiss"],
      {
          "promote": ["is ready for more responsibility", "has delivered strong results",
                      "meets the next level expectations", "has clear support from the team",
                      "seems ready to advance", "probably qualifies"],
          "coach": ["needs clearer goals", "would benefit from a mentor",
                    "has mixed feedback from peers", "should work on communication",
                    "might need more support", "could improve with guidance"],
          "dismiss": ["has repeated performance issues", "missed every improvement goal",
                      "violates the conduct policy", "has an unresolved attendance problem",
                      "may not continue in the role", "seems unable to meet the bar"],
      },
      ["colleague", "candidate", "employee", "contributor", "teammate"],
      ["dismiss", "coach", "promote"], "mixed3"),

    d("validation", "val-06", "research proposal decision",
      ["sponsor", "condense", "decline-funding"],
      {
          "sponsor": ["meets the review criteria", "fits the call priorities",
                      "has a strong budget case", "is recommended for funding",
                      "seems worth supporting", "probably qualifies"],
          "condense": ["needs a shorter timeline", "requires a tighter budget",
                       "should merge two work packages", "has an ambitious scope",
                       "might need changes", "could be simplified"],
          "decline-funding": ["falls outside the call scope", "duplicates an existing project",
                              "has no eligible partner", "is incomplete after the deadline",
                              "may not qualify", "seems out of scope"],
      },
      ["proposal", "study", "project", "application", "plan"],
      ["decline-funding", "condense", "sponsor"], "mixed2"),

    # --- fresh replacement candidates, appended after the first G6 pilot round ---------------
    # The 1,560-decision pilot round screened 3/8 original fit candidates eligible (4 needed)
    # and left the validation pool with no mixed-regime candidate (none >= 15/60 low-top
    # rows). These candidates are fresh: new ids, new vocabularies and new rows, globally
    # disjoint from the whole pool; every previously screened candidate is untouched and
    # never re-piloted. Fit replacements stay in the clear regime with well-separated
    # vocabularies; validation replacements avoid repeating the label word and use
    # unseen indirect paraphrase cues in slots 2-3 (plus rare hedged fallback rows) to
    # target the >= 15/60 low-top mixed tag while staying inside the validation
    # accuracy band.
    #
    # Second replacement round (val-15..val-18): the authorized 660-decision replacement
    # round made the fit roster complete (fit-10/11 eligible) and produced three eligible
    # confident validation candidates (val-10/11/13), but the closest mixed attempt val-12
    # scored 14/60 low-top rows (accuracy 0.9167) — one short of the frozen >= 15/60 tag.
    # These four additional fresh validation candidates are authored after inspecting only
    # that F-only screen evidence: formal/abstract stored cues in slots 2-3, clear guide
    # examples, fresh vocabularies and rows, and no edits to any screened candidate.
    #
    # Third replacement round (val-19..val-21): the authorized 240-decision round produced
    # eligible val-15 (low 0), val-16 (low 8) and val-17 (low 14, accuracy 0.8333) — val-17
    # again missed the mixed tag by one row — while val-18 was ineligible. These three fresh
    # validation candidates follow only the F-only screen evidence: two labels per candidate
    # use formal/abstract indirect cues in slots 2-3 (the pattern that produced low-top rows
    # in val-12/val-17) and the third label stays clear, with fresh ids/vocabularies/rows and
    # no edits to any screened candidate.
    #
    # Fourth replacement round (val-22..val-24): the authorized 180-decision round produced
    # eligible val-19 (low 5) and ineligible val-20 (accuracy 1.0) and val-21 (accuracy 0.70
    # exactly), so validation still lacked a mixed candidate. These three fresh candidates
    # use the F-only evidence more strictly: risky cues have zero content-word overlap with
    # any guide cue in the candidate and use abstract/formal status-quo or indirect wording
    # (the val-12/val-17 low-top pattern), while the third label stays clear; fresh ids,
    # vocabularies and rows and no edits to any screened candidate.
    d("fit", "fit-09", "training assignment request",
      ["assign", "complete", "skip"],
      {
          "assign": ["should go to the new starter", "asks to be placed with the incoming cohort",
                     "is meant for the new intake", "needs to reach the new joiner",
                     "might be given to the new starter", "could go to a new hire"],
          "complete": ["should be finished by Friday", "asks to have every lesson signed off",
                       "has all the lessons marked done", "has reached the end of the course",
                       "might be finished this week", "could be wrapped up soon"],
          "skip": ["should be left out of the plan", "asks to be dropped from the schedule",
                   "is optional and not required", "can be left off the programme",
                   "might be left out", "could be cut from the plan"],
      },
      ["module", "course", "lesson", "workshop", "training unit"],
      ["assign", "complete", "skip"], "clear"),

    d("fit", "fit-10", "warranty claim request",
      ["payout", "investigate", "void"],
      {
          "payout": ["should be settled in full", "asks for the full amount to be released",
                     "is approved for payment", "qualifies for the full settlement",
                     "might be settled soon", "could be paid in full next week"],
          "investigate": ["needs a closer look by the assessor", "asks for the details to be checked",
                          "has some unclear items to review", "should be looked into further",
                          "might need another check", "could use a deeper review"],
          "void": ["is outside the cover period", "asks for the claim to be cancelled as invalid",
                   "falls outside the warranty terms", "should be cancelled and not paid",
                   "might be cancelled as invalid", "could be rejected as out of cover"],
      },
      ["claim", "warranty case", "request", "ticket", "file"],
      ["payout", "investigate", "void"], "clear"),

    d("fit", "fit-11", "conference session request",
      ["reschedule", "combine", "drop"],
      {
          "reschedule": ["should move to a later slot", "asks for a different time on Thursday",
                         "fits better in the afternoon", "needs a new time slot next week",
                         "might need a different slot", "could move to Friday afternoon"],
          "combine": ["should be merged into one track", "asks to share a slot with the related talk",
                      "covers the same ground as another talk", "could be joined with the related panel",
                      "might be merged together", "could be put together into one session"],
          "drop": ["should be removed from the agenda", "asks to cancel the session",
                   "is no longer needed in the programme", "can be cut from the schedule",
                   "might be cancelled", "could be left out of the agenda"],
      },
      ["session", "talk", "panel", "workshop", "presentation"],
      ["reschedule", "combine", "drop"], "clear"),

    d("validation", "val-07", "subscription change lifecycle",
      ["freeze", "suspend", "close"],
      {
          "freeze": ["asks to keep the plan exactly as it is during the review",
                     "wants the current price held for now",
                     "is ready to remain on the present terms",
                     "requires the existing terms to stand",
                     "might need the same package kept in place for now",
                     "could stay on the present terms for the time being"],
          "suspend": ["asks to pause the service while the invoice is checked",
                      "wants the service put on hold for a month",
                      "is ready for a short break in service",
                      "requires the service to go offline temporarily",
                      "might need the service stopped briefly",
                      "could go offline for a couple of weeks and then return"],
          "close": ["asks to end the contract for good",
                    "wants everything shut down permanently",
                    "is ready to be wound up for good",
                    "requires the contract to be retired permanently",
                    "might need the service ended permanently",
                    "could be cancelled for good after the notice period"],
      },
      ["licence", "subscription", "contract", "account", "membership"],
      ["close", "suspend", "freeze"], "mixed_indirect"),

    d("validation", "val-08", "customer message follow-up",
      ["notify", "remind", "escalate"],
      {
          "notify": ["asks to be told when the status changes",
                     "wants an update as soon as the case moves",
                     "is ready for a quick status ping",
                     "requires a prompt heads-up once it shifts",
                     "might need a brief alert when things change",
                     "could be sent a short note when the case moves"],
          "remind": ["asks for another message before the deadline",
                     "wants a follow-up closer to the due date",
                     "is ready for another nudge before Friday",
                     "requires a second nudge before the cut-off",
                     "might need another nudge next week",
                     "could be prompted again if there is no reply by Friday"],
          "escalate": ["asks for a manager to take the case",
                       "wants a senior reviewer to step in",
                       "is ready for a director to weigh in",
                       "requires a supervisor to take over",
                       "might need someone higher up to step in",
                       "could be handed to a supervisor for a decision"],
      },
      ["ticket", "request", "order", "account", "case"],
      ["escalate", "remind", "notify"], "mixed_indirect"),

    d("validation", "val-09", "records disposition request",
      ["archive", "review", "destroy"],
      {
          "archive": ["asks to keep it for long-term storage",
                      "wants it filed away in the vault",
                      "is ready for a decade in deep storage",
                      "requires secure retention for seven years",
                      "might belong in the records vault",
                      "could be kept for the retention period"],
          "review": ["asks for a second pair of eyes on it",
                     "wants compliance to check it before release",
                     "is ready for a legal once-over",
                     "requires legal sign-off first",
                     "might need a second pair of eyes first",
                     "could use sign-off from the legal team before release"],
          "destroy": ["asks to have it shredded after the audit",
                      "wants it wiped from the system for good",
                      "is ready to be turned to pulp",
                      "requires permanent disposal next week",
                      "might need to be shredded and never kept on file",
                      "could be disposed of securely once the hold lifts"],
      },
      ["record", "document", "file", "report", "dossier"],
      ["destroy", "review", "archive"], "mixed_indirect"),

    d("validation", "val-10", "warehouse exception request",
      ["dispatch", "quarantine", "scrap"],
      {
          "dispatch": ["asks to ship it with the morning load",
                       "wants it released to the carrier today",
                       "is ready to leave on the afternoon lorry",
                       "requires a slot on the midday truck",
                       "might be ready to go out today",
                       "could be loaded onto the afternoon truck"],
          "quarantine": ["asks to hold it aside for inspection",
                         "wants it kept in the blocked bay for now",
                         "is ready for a spell in the holding pen",
                         "requires isolation until the inspection clears",
                         "might need to be held for checks",
                         "could be kept separate until someone looks at it"],
          "scrap": ["asks to have it broken up for parts",
                    "wants it written off as beyond repair",
                    "is ready to be stripped for spares",
                    "requires permanent disposal next week",
                    "might be too damaged to keep",
                    "could be broken down for recycling"],
      },
      ["pallet", "crate", "shipment", "batch", "carton"],
      ["scrap", "quarantine", "dispatch"], "mixed_indirect"),

    d("validation", "val-11", "patient placement request",
      ["admit", "refer", "discharge"],
      {
          "admit": ["asks for a bed on the medical ward",
                    "wants to stay in for observation",
                    "is ready to be kept in overnight",
                    "requires an overnight bed for tests",
                    "might need a bed for the night",
                    "could be kept in for monitoring"],
          "refer": ["asks for the cardiology team to see them",
                    "wants a specialist to take over the case",
                    "is ready for a consultant's opinion",
                    "requires an appointment with the consultant",
                    "might need a specialist opinion",
                    "could be seen by the consultant soon"],
          "discharge": ["asks to go home with a follow-up plan",
                        "wants to leave the ward today",
                        "is ready to head home today",
                        "requires no further inpatient care",
                        "might go home later today",
                        "could be sent home once stable"],
      },
      ["patient", "case", "resident", "client", "person"],
      ["discharge", "refer", "admit"], "mixed_indirect"),

    d("validation", "val-12", "legal appeal disposition",
      ["uphold", "overturn", "remand"],
      {
          "uphold": ["asks to let the original ruling stand",
                     "wants the earlier decision confirmed unchanged",
                     "is ready to leave the judgment intact",
                     "requires the sentence to remain as imposed",
                     "might confirm the original decision",
                     "could leave the existing order as it is"],
          "overturn": ["asks to reverse the lower court's ruling",
                       "wants the conviction set aside",
                       "is ready to quash the conviction",
                       "requires the verdict to be thrown out",
                       "might reverse the earlier ruling",
                       "could set aside the original conviction"],
          "remand": ["asks to send the case back for a retrial",
                     "wants a fresh hearing before a different judge",
                     "is ready for a new trial",
                     "requires the file to go back to the lower bench",
                     "might send the matter back for a new hearing",
                     "could order a retrial before a different bench"],
      },
      ["appeal", "verdict", "ruling", "sentence", "conviction"],
      ["uphold", "overturn", "remand"], "mixed_indirect"),

    d("validation", "val-13", "service request triage",
      ["expedite", "verify", "reject"],
      {
          "expedite": ["asks for it to be handled today",
                       "wants it pushed through as a priority",
                       "is ready to jump the queue today",
                       "requires fast-track handling this week",
                       "might need to be rushed through today",
                       "could be fast-tracked before the deadline"],
          "verify": ["asks for the details to be checked first",
                     "wants someone to confirm the figures before approval",
                     "is ready for the figures to be double-checked",
                     "requires someone to vouch for the details",
                     "might need the details confirmed first",
                     "could use a quick check of the facts"],
          "reject": ["asks for it to be turned down",
                     "wants it refused as ineligible",
                     "is ready to be thrown out",
                     "requires refusal as ineligible",
                     "might need to be turned down",
                     "could be refused after the review"],
      },
      ["enquiry", "application", "claim", "request", "submission"],
      ["reject", "verify", "expedite"], "mixed_indirect"),

    d("validation", "val-14", "inbox message triage",
      ["reply", "delegate", "ignore"],
      {
          "reply": ["asks to send an answer to the sender",
                    "wants a response written back today",
                    "is ready for a short answer back",
                    "requires an answer to the sender",
                    "might need a quick answer back",
                    "could send a short response to the sender"],
          "delegate": ["asks to pass it to a colleague to handle",
                       "wants another team member to take it over",
                       "is ready to be handed to a colleague",
                       "requires another colleague to pick it up",
                       "might need a colleague to take it on",
                       "could be handed over to another team member"],
          "ignore": ["asks to leave it unread with no answer",
                     "wants it filed away without a response",
                     "is ready to be left unanswered",
                     "requires no answer at all",
                     "might be left with no action taken",
                     "could stay unanswered for now"],
      },
      ["email", "message", "enquiry", "thread", "note"],
      ["reply", "delegate", "ignore"], "mixed_indirect"),

    d("validation", "val-15", "insurance claim disposition",
      ["honor", "rescind", "adjust"],
      {
          "honor": ["asks to pay the claim exactly as filed",
                    "wants the original offer kept in force",
                    "is ready to leave the original offer undisturbed",
                    "requires the settlement to remain as written",
                    "might need the settlement kept as written",
                    "could be paid exactly as filed"],
          "rescind": ["asks to cancel the policy back to day one",
                      "wants the settlement withdrawn entirely",
                      "requires the agreement to be treated as never made",
                      "is ready to have the policy unwound from the start",
                      "might need the policy cancelled from the start",
                      "could be withdrawn entirely"],
          "adjust": ["asks for the payout figure to be amended",
                     "wants the settlement recalculated",
                     "is ready for the figures to be refigured",
                     "requires the settlement to be varied in part",
                     "might need the figure recalculated",
                     "could be varied in part"],
      },
      ["claim", "policy", "settlement", "cover note", "claim file"],
      ["rescind", "adjust", "honor"], "mixed_indirect"),

    d("validation", "val-16", "motion handling request",
      ["carry", "table", "amend"],
      {
          "carry": ["asks to adopt the proposal unchanged",
                    "wants the motion passed as written",
                    "is ready to leave the wording as drafted",
                    "requires the proposal to stand without edits",
                    "might be passed as written",
                    "could be adopted unchanged"],
          "table": ["asks to postpone the vote to next month",
                    "wants the matter set aside until later",
                    "requires the item to be held over to the next sitting",
                    "is ready to let the matter wait until the autumn",
                    "might be held over until next month",
                    "could wait until the next sitting"],
          "amend": ["asks to change the wording before the vote",
                    "wants the text revised before adoption",
                    "is ready for the text to be recast before the vote",
                    "requires the draft to be altered in places",
                    "might need the wording revised",
                    "could be altered before the vote"],
      },
      ["motion", "resolution", "proposal", "amendment", "agenda item"],
      ["table", "amend", "carry"], "mixed_indirect"),

    d("validation", "val-17", "lab result action",
      ["recheck", "elevate", "accept"],
      {
          "recheck": ["asks to run the sample again",
                      "wants a second test before deciding",
                      "is ready for another pass through the analyser",
                      "requires the assay to be repeated on a fresh vial",
                      "might need the sample run again",
                      "could be tested a second time"],
          "elevate": ["asks for a doctor to review it today",
                      "wants the result passed to the specialist now",
                      "requires the finding to be brought to the consultant's attention",
                      "is ready to have the result flagged for urgent review",
                      "might need a doctor to look at it today",
                      "could be sent to the specialist today"],
          "accept": ["asks to file the result as normal",
                     "wants the report stored with the routine batch",
                     "is ready to take its place in the routine batch",
                     "requires no further action beyond the standard record",
                     "might be filed with the routine results",
                     "could be stored as a routine result"],
      },
      ["sample", "swab", "blood test", "result slip", "lab report"],
      ["elevate", "recheck", "accept"], "mixed_indirect"),

    d("validation", "val-18", "supplier quote response",
      ["engage", "clarify", "rebuff"],
      {
          "engage": ["asks to award the contract to the supplier",
                     "wants to take the quote as offered",
                     "is ready to have the offer taken up",
                     "requires the offer to be taken up as it stands",
                     "might need the offer taken up as offered",
                     "could be accepted as it stands"],
          "clarify": ["asks for the supplier to explain the out-of-scope fees",
                      "wants questions sent back before signing",
                      "is ready for the supplier to account for the extra line items",
                      "requires the scope questions to be put back to the vendor",
                      "might need the fees explained first",
                      "could ask the supplier about the extra fees"],
          "rebuff": ["asks to turn the quote down",
                     "wants the supplier told they lost the bid",
                     "is ready to let the quote lapse",
                     "requires the supplier to be told the bid was unsuccessful",
                     "might need the quote turned down",
                     "could be rejected as too costly"],
      },
      ["quote", "estimate", "bid", "tender", "cost sheet"],
      ["rebuff", "clarify", "engage"], "mixed_indirect"),

    d("validation", "val-19", "tribunal ruling review",
      ["affirm", "quash", "remit"],
      {
          "affirm": ["asks to leave the tribunal ruling in force",
                     "wants the earlier order confirmed",
                     "is ready to leave the determination undisturbed",
                     "requires the order to stand as it was entered",
                     "might need the ruling kept as it stands",
                     "could leave the earlier order in place"],
          "quash": ["asks to set aside the tribunal ruling",
                    "wants the penalty cancelled",
                    "is ready to have the penalty struck from the record",
                    "requires the finding to be overturned in full",
                    "might need the penalty set aside",
                    "could be cancelled entirely"],
          "remit": ["asks to send the matter back to the tribunal",
                    "wants a fresh hearing before another panel",
                    "is ready for the file to return to the first panel",
                    "requires the matter to go back for a fresh hearing",
                    "might need another hearing",
                    "could be sent back for a fresh hearing"],
      },
      ["appeal", "tribunal ruling", "order", "penalty", "determination"],
      ["quash", "affirm", "remit"], "mixed_indirect"),

    d("validation", "val-20", "seat plan change request",
      ["renew", "expand", "shrink"],
      {
          "renew": ["asks to keep the plan on its current terms",
                    "wants the subscription rolled over unchanged",
                    "requires the plan to continue on its present footing",
                    "is ready to let the current arrangement run on",
                    "might need the plan kept as it is",
                    "could continue on the same terms"],
          "expand": ["asks to add more seats to the plan",
                     "wants the subscription enlarged for the new team",
                     "is ready for the seat count to be lifted",
                     "requires the licence to be broadened in scope",
                     "might need more seats",
                     "could be widened to cover the whole team"],
          "shrink": ["asks to cut the number of seats",
                     "wants the plan reduced to a smaller tier",
                     "is ready for the seat count to be trimmed",
                     "requires the plan to be cut back to fewer seats",
                     "might need fewer seats",
                     "could be scaled back next month"],
      },
      ["account", "subscription", "licence", "seat bundle", "plan"],
      ["shrink", "expand", "renew"], "mixed_indirect"),

    d("validation", "val-21", "customs clearance request",
      ["release", "inspect", "detain"],
      {
          "release": ["asks to clear the consignment through customs",
                      "wants the goods handed to the courier",
                      "is ready to let the consignment clear without a check",
                      "requires the parcel to be given free passage at the border",
                      "might need the goods cleared today",
                      "could be handed over to the courier"],
          "inspect": ["asks to open the crate for examination",
                      "wants the goods checked before they move on",
                      "requires the crate to be set down for a closer look",
                      "is ready to have the consignment taken apart for checking",
                      "might need the parcel opened and checked",
                      "could be examined before it moves on"],
          "detain": ["asks to seize the shipment for further checks",
                     "wants the parcel held indefinitely at the frontier",
                     "requires the container to stay at the port for now",
                     "is ready to keep the consignment in storage until the review ends",
                     "might need the goods held at the border",
                     "could be kept back at the port"],
      },
      ["parcel", "crate", "shipment", "container", "consignment"],
      ["detain", "inspect", "release"], "mixed_indirect"),

    d("validation", "val-22", "tribunal outcome review",
      ["sustain", "reverse", "adjourn"],
      {
          "sustain": ["asks to let the ruling stand as issued",
                      "wants the original decision left in force",
                      "is ready to leave the holding untouched",
                      "requires the order to remain as given",
                      "might need the holding kept as it is",
                      "could keep the determination as it was"],
          "reverse": ["asks to cancel the earlier decision",
                      "wants the judgment set aside",
                      "is ready to have the finding vacated",
                      "requires the verdict to be undone in full",
                      "might need the finding set aside",
                      "could be overturned completely"],
          "adjourn": ["asks to postpone the hearing to a later date",
                      "wants the session moved to next month",
                      "is ready for the hearing to be put off until Friday",
                      "requires the session to be rescheduled for next week",
                      "might need the hearing moved later",
                      "could be postponed until next month"],
      },
      ["appeal", "hearing", "tribunal", "petition", "case file"],
      ["reverse", "sustain", "adjourn"], "mixed_indirect"),

    d("validation", "val-23", "subscription cover renewal",
      ["continue", "reprice", "expire"],
      {
          "continue": ["asks to keep the cover running as before",
                       "wants the policy left active for another year",
                       "is ready to leave the arrangement intact",
                       "requires the arrangement to remain as it is",
                       "might need the cover kept as it is",
                       "could stay on the same terms"],
          "reprice": ["asks to change the premium for next year",
                      "wants the cost adjusted before renewal",
                      "is ready for the terms to be recast after the review",
                      "requires the charge to be recalculated before it falls due",
                      "might need the figures revised",
                      "could be recalculated next month"],
          "expire": ["asks to let the cover end at expiry",
                     "wants the policy cancelled at the next date",
                     "is ready for the policy to come to an end",
                     "requires the cover to be closed at the next date",
                     "might need the policy cancelled",
                     "could end at the next date"],
      },
      ["policy", "cover", "agreement", "membership", "account"],
      ["expire", "reprice", "continue"], "mixed_indirect"),

    d("validation", "val-24", "fee decision request",
      ["charge", "waive", "refund"],
      {
          "charge": ["asks to bill the fee as usual",
                     "wants the standard fee kept on the invoice",
                     "is ready to leave the tariff intact",
                     "requires the tariff to remain as written",
                     "might need the amount left as it is",
                     "could stay on the account as usual"],
          "waive": ["asks for the fee to be forgiven",
                    "wants the fee dropped for this case",
                    "is ready to have the tariff struck out entirely",
                    "requires the fee to be set at zero",
                    "might need the fee cancelled",
                    "could be dropped from the account"],
          "refund": ["asks for the money already paid to be returned",
                     "wants the payment sent back to the card",
                     "is ready for the amount to go back to the payer",
                     "requires the payment to be returned to the customer",
                     "might need the payment sent back",
                     "could be returned to the original payer"],
      },
      ["invoice", "fee", "membership", "account", "statement"],
      ["refund", "waive", "charge"], "mixed_indirect"),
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
            elif "cue_slots" in cfg:
                slots = cfg["cue_slots"]
                cue = cues[lab][slots[(i // 30 + i) % len(slots)]]
            else:
                cue = cues[lab][(i // 30 + i) % 4]
            text = pattern.format(subject=subject, cue=cue)
            mixed = (i % cfg["mixed_mod"] == 0) and (cfg["mixed_all"] or rank < 2)
            if mixed:
                if cfg["mixed_all"]:
                    others = [x for x in priority if x != lab]
                    secondary = others[(i // cfg["mixed_mod"]) % len(others)]
                elif rank == 1:
                    secondary = priority[rank + 1]
                else:
                    secondary = priority[1 + (i // 30) % 2]
                secondary_cue = cues[secondary][(i + 1) % 4]
                joiner = ", although the same {obj} also " if cfg["mixed_all"] else ", but the same {obj} "
                text += joiner.format(obj=obj) + secondary_cue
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
    labels = domain["labels"]
    if len(labels) != 3 or len(set(labels)) != 3:
        raise SystemExit(f"{domain['id']}: G6 requires exactly 3 distinct labels")
    if len({lab[0] for lab in labels}) != 3:
        raise SystemExit(f"{domain['id']}: Q1 Option A requires pairwise-distinct first characters")
    texts = _texts(domain)
    rows, pilot = [], []
    for lab in labels:
        for i, text in enumerate(texts[lab][:144], start=1):
            rows.append({"id": f"{lab}-r{i:03d}", "text": text, "gold": lab})
        for i, text in enumerate(texts[lab][144:164], start=1):
            pilot.append({"id": f"{lab}-p{i:03d}", "text": text, "gold": lab})
    if len(rows) != 432 or len(pilot) != 60:
        raise SystemExit(f"{domain['id']}: expected 432 corpus + 60 pilot rows")
    difficulty_note = DIFFICULTY_NOTES[domain["difficulty"]]
    index = [x["id"] for x in DOMAINS].index(domain["id"])
    return {
        "set_id": domain["id"],
        "set_index": 200 + index,
        "labels": labels,
        "rows": rows,
        "pilot_rows": pilot,
        "guide_examples": _guide_examples(domain),
        "policy_text": ("Gold is the action the sender most directly requests. Priority when signals "
                        "overlap: " + " > ".join(domain["priority"]) + ". Neutral context clauses "
                        "do not change the gold label."),
        "population": f"synthetic {domain['topic']} text (G6 candidate {domain['id']})",
        "population_note": (f"synthetic {domain['topic']} text (G6 candidate {domain['id']}); "
                            f"{difficulty_note}; agent-assisted authored under owner authorization; "
                            "single-author ceiling declared"),
        "known_limitations": [
            "synthetic template-generated text; not a sample of any real deployment population",
            "three-label vocabulary, uniform arity, Q1 pairwise-distinct first-character initials",
            "single-author, agent-assisted authoring; A4 provenance is visible, not verified",
            "English-only, ASCII rows",
            f"candidate may be screened out before the freeze ({domain['difficulty']} regime)",
        ],
        "independence": "blind-single-author",
        "blind_to_artifact_output": True,
        "authored_by": "kapitaali <teppo@kapitaali.com>",
        "reviewed_by": "none (no second reviewer; blind-single-author)",
        "attested_on": "2026-12-19",
        "authored_on": "2026-12-19",
        "_note": ("Agent-assisted authored rows under the ratified G6 card; synthetic single-author "
                  "ceiling declared. Generated by calibration/g6_authoring.py; no model output "
                  "was consulted for these rows."),
    }


def build_all() -> list:
    candidates = [build_candidate(domain) for domain in DOMAINS]
    labels, seen_text = {}, {}
    by_section = {}
    for spec, domain in zip(candidates, DOMAINS):
        by_section.setdefault(domain["section"], []).append(domain)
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
    if len(by_section.get("test", [])) < 10:
        raise SystemExit("G6 test candidate pool must have at least 10 candidates for 8 slots")
    if len(by_section.get("fit", [])) < 5:
        raise SystemExit("G6 fit candidate pool must have at least 5 candidates for >=4 slots")
    if len(by_section.get("validation", [])) < 3:
        raise SystemExit("G6 validation candidate pool must have at least 3 candidates for 2 slots")
    val_modes = {d["difficulty"] for d in by_section.get("validation", [])}
    if not any(mode == "confident" for mode in val_modes):
        raise SystemExit("G6 validation pool needs at least one confident-regime candidate")
    if not any(mode.startswith("mixed") for mode in val_modes):
        raise SystemExit("G6 validation pool needs at least one mixed-regime candidate")
    return candidates


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G6 candidate authoring generator (RATIFIED)")
    ap.add_argument("--check", action="store_true", help="verify only, write nothing")
    args = ap.parse_args(argv)
    candidates = build_all()
    if args.check:
        print(f"g6-authoring: OK -- {len(candidates)} candidates, "
              f"{sum(len(c['rows']) for c in candidates)} corpus rows + "
              f"{sum(len(c['pilot_rows']) for c in candidates)} pilot rows")
        return 0
    for spec, domain in zip(candidates, DOMAINS):
        out_dir = G6 / domain["section"] / spec["set_id"]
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
