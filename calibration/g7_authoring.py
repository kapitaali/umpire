#!/usr/bin/env python3
"""G7 candidate authoring -- deterministic synthetic rows for the RATIFIED G7 card.

This is the authoring generator behind ``calibration/g7/<section>/<candidate>/authoring.json``.
It writes only text and gold labels; it never calls a model and never reads any artifact output
on these rows. The single-author, agent-assisted ceiling is declared in every candidate's
``independence`` / ``known_limitations`` fields.

G7-specific rules implemented here (design/W9-G7-PREREG.md, RATIFIED 2026-12-22):
  * each candidate has exactly 60 dedicated pilot rows, disjoint from its corpus rows;
  * test sets have 864 corpus rows (288 fit + 576 held-out at 1:2), fit/validation sets 432;
  * 3-label vocabularies, globally disjoint across all G7 candidates and from the support
    corpus labels {billing, other, sales, technical};
  * Q1 Option A: every candidate vocabulary has pairwise-distinct first-character initials;
  * rows are normalised-unique across the whole candidate pool (the builder re-checks);
  * difficulty regimes are varied so the F-only pilot can fill the six fit strata
    (2 fit-easy, 2 fit-mid, 2 fit-hard/mixed) and the three validation regimes
    (V-easy, V-confident-mid, V-mixed);
  * initial pool: 14 test + 9 fit + 6 validation = 29 candidates; fresh replacements are
    authored separately if a stratum is short, never edited and re-piloted.

USAGE:
    python3 calibration/g7_authoring.py            # write the candidate pool
    python3 calibration/g7_authoring.py --check    # verify only, write nothing
"""

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
G7 = ROOT / "calibration" / "g7"
SUPPORT_LABELS = {"billing", "other", "sales", "technical"}
PILOT_PER_LABEL = 20
PILOT_ROWS = 60
CORPUS_PER_LABEL = {"fit": 144, "validation": 144, "test": 288}
ROOT_SEED = 20261222

MODIFIERS = ["new", "current", "small", "urgent", "old", "pending",
            "late", "draft", "weekly", "recent", "open", "final"]
PATTERNS = [
    "{subject} {cue}",
    "Note: {subject} {cue}",
    "Hello team, {subject} {cue}",
    "Flagging that {subject} {cue}",
    "Update: {subject} {cue}",
    "Please note - {subject} {cue}",
    "I believe {subject} {cue}",
    "It appears {subject} {cue}",
    "Quick note: {subject} {cue}",
    "For review: {subject} {cue}",
    "Just so you know, {subject} {cue}",
    "Sharing that {subject} {cue}",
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
    "the details were shared in the thread",
    "someone asked about it again yesterday",
    "it is listed on the current board",
    "the owner has not replied yet",
]
CUES = [
    "should be {p}",
    "needs to be {p}",
    "is set to be {p}",
    "must be {p}",
    "might need to be {p}",
    "could be {p}",
]
DIFFICULTY = {
    "easy": {"distractor_mod": 23, "weak_mod": 29, "mixed_mod": 997,
             "mixed_all": False, "cue_slots": [0, 1]},
    "clear": {"distractor_mod": 19, "weak_mod": 17, "mixed_mod": 23, "mixed_all": False},
    "moderate": {"distractor_mod": 13, "weak_mod": 11, "mixed_mod": 13, "mixed_all": False},
    "hard": {"distractor_mod": 7, "weak_mod": 7, "mixed_mod": 7, "mixed_all": False},
    "mixed4": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 4, "mixed_all": True},
    "mixed3": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 3, "mixed_all": True},
    "mixed_indirect": {"distractor_mod": 19, "weak_mod": 17, "mixed_mod": 997,
                       "mixed_all": False, "cue_slots": [2, 3]},
    "mixed_hedged": {"distractor_mod": 19, "weak_mod": 3, "mixed_mod": 997,
                     "mixed_all": False, "cue_slots": [2, 3]},
    "mixed_hedged_light": {"distractor_mod": 19, "weak_mod": 5, "mixed_mod": 997,
                           "mixed_all": False, "cue_slots": [2, 3]},
    # Fresh replacement difficulty profiles (G7 pilot-cap amendment 2026-12-22).
    # The initial pool's clear/moderate/hard templates landed at 98-100% on qwen3-1.7b;
    # these profiles use sparse or dense conflict/hedge rows to target the missing F-only
    # screen bands without touching any screened initial candidate.
    "mixed4_sparse11": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 11,
                        "mixed_all": True},
    "mixed4_sparse10": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 10,
                        "mixed_all": True},
    "mixed4_mid5": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 5,
                    "mixed_all": True},
    "mixed3_hard": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 3,
                    "mixed_all": True},
    "mixed_hedged_dense": {"distractor_mod": 11, "weak_mod": 2, "mixed_mod": 997,
                           "mixed_all": False, "cue_slots": [2, 3]},
    # Second fresh-replacement profiles (2026-12-22, still within the owner-amended 3,000 cap).
    # Pilot band gaps after the first replacement round: fit hard_mixed (none eligible) and
    # validation mixed (val-08 1.0000 ineligible). These profiles target those missing bands
    # without editing or re-piloting any screened candidate.
    "hard_rank2_all": {"distractor_mod": 11, "weak_mod": 7, "mixed_mod": 1,
                       "mixed_all": True, "mixed_rank_only": [2]},
    "hedged_mixed_mid": {"distractor_mod": 19, "weak_mod": 2, "mixed_mod": 5,
                         "mixed_all": True, "cue_slots": [2, 3]},
    "indirect_all": {"distractor_mod": 19, "weak_mod": 997, "mixed_mod": 997,
                     "mixed_all": False, "cue_slots": [2, 3]},
    "indirect_mixed_mid": {"distractor_mod": 19, "weak_mod": 997, "mixed_mod": 5,
                           "mixed_all": True, "cue_slots": [2, 3]},
}
DIFFICULTY_NOTES = {
    "easy": "clear single-register cues from guide slots 0-1 (fit-easy target)",
    "clear": "clear cues with occasional neutral context and hedged variants",
    "moderate": "moderate regime with neutral context, hedged cues and some mixed rows",
    "hard": "harder regime with frequent neutral context, hedged cues and higher-priority mixed rows",
    "mixed4": "mixed regime with conflicting cues on a quarter of rows (V-confident-mid target)",
    "mixed3": "mixed regime with conflicting cues on a third of rows (V-confident-mid target)",
    "mixed_indirect": "mixed-regime candidate using indirect cue slots 2-3 with rare hedged fallbacks",
    "mixed_hedged": "mixed target: indirect cue slots 2-3 with frequent hedged fallbacks",
    "mixed_hedged_light": "mixed target: indirect cue slots 2-3 with lighter hedged fallbacks",
    "mixed4_sparse11": "fresh replacement: sparse conflict rows (1 per label in pilot; F-easy/V-easy target)",
    "mixed4_sparse10": "fresh replacement: sparse conflict rows (2 per label in pilot; F-easy/V-easy target)",
    "mixed4_mid5": "fresh replacement: midpoint conflict density (4 per label in pilot; F-mid target)",
    "mixed3_hard": "fresh replacement: dense conflict rows (7 per label in pilot; F-hard/mixed target)",
    "mixed_hedged_dense": "fresh replacement: dense hedged/indirect cues (V-mixed target)",
    "hard_rank2_all": "fresh replacement: all rows of the lowest-priority label carry a higher-priority conflicting cue (F-hard/mixed target)",
    "hedged_mixed_mid": "fresh replacement: hedged indirect cues with sparse conflicts (V-mixed target)",
    "indirect_all": "fresh replacement: all pilot rows use indirect cue slots with hedged cues (V-mixed target)",
    "indirect_mixed_mid": "fresh replacement: indirect cues throughout with sparse conflicts (V-mixed target)",
}


def _gen_cues(actions: dict) -> dict:
    return {lab: [tpl.format(p=phrase) for tpl in CUES] for lab, phrase in actions.items()}


def d(section, sid, topic, labels, actions, objects, priority, difficulty, cues=None):
    return {
        "section": section,
        "id": sid,
        "topic": topic,
        "labels": labels,
        "cues": cues if cues is not None else _gen_cues(actions),
        "objects": objects,
        "priority": priority,
        "difficulty": difficulty,
    }


# Explicit ambiguous cues for the mixed-target validation/fit candidates. Cue slots 0-1 are
# the guide examples; slots 2-3 indirect; slots 4-5 hedged (weak_mod selects 4-5).
MIXED_CUES = {
    "fit-09": {
        "feature": [
            "should be promoted to the front page",
            "needs to be highlighted for readers",
            "looks ready to lead the issue",
            "seems strong enough to showcase",
            "might be worth featuring prominently",
            "could be given the top slot",
        ],
        "polish": [
            "should get a final language pass",
            "needs light editing before publication",
            "looks close but could use cleanup",
            "seems fine after a quick rewrite",
            "might need a small polish first",
            "could use a tidy-up before it runs",
        ],
        "retire": [
            "should be removed from the list",
            "needs to be taken out of circulation",
            "looks past its useful life",
            "seems ready to be retired",
            "might be time to drop it",
            "could be set aside for good",
        ],
    },
    "val-03": {
        "endorse": [
            "should be accepted as written",
            "needs to be signed off without changes",
            "looks like it could go ahead as it stands",
            "seems to have enough support to stand as is",
            "might be fine to leave as it is",
            "could perhaps stay unchanged",
        ],
        "revise": [
            "should be sent back for a rewrite",
            "needs another pass before it is final",
            "looks like some parts need reworking",
            "seems to have a few points to adjust",
            "might need a small edit first",
            "could be changed in a couple of places",
        ],
        "veto": [
            "should be turned down outright",
            "needs to be stopped before it goes further",
            "looks like it should not proceed at all",
            "seems to have no path to approval",
            "might need to be rejected entirely",
            "could be dropped without further review",
        ],
    },
    "val-06": {
        "broadcast": [
            "should go out to the full audience",
            "needs to be released to everyone",
            "looks ready to share widely",
            "seems fine to send to all readers",
            "might be ready to go public",
            "could be circulated to the whole list",
        ],
        "amend": [
            "should be reworked before release",
            "needs corrections in a few places",
            "looks like it needs another edit",
            "seems to have passages to fix first",
            "might need some changes before it goes out",
            "could use a quick revision",
        ],
        "trash": [
            "should be thrown away entirely",
            "needs to be discarded without publishing",
            "looks like it is not worth keeping",
            "seems better to abandon the draft",
            "might need to be deleted for good",
            "could be scrapped without notice",
        ],
    },
}

DOMAINS = [
    # --- test candidates (14 for 10 slots) ---------------------------------------------------
    d("test", "test-01", "shipment routing",
      ["forward", "hold", "return"],
      {"forward": "sent onward to the next hub",
       "hold": "kept at the depot for now",
       "return": "sent back to the original sender"},
      ["parcel", "shipment", "carton", "package", "consignment"],
      ["return", "hold", "forward"], "moderate"),

    d("test", "test-02", "ticket triage",
      ["escalate", "resolve", "defer"],
      {"escalate": "passed to the senior queue",
       "resolve": "closed with a direct answer",
       "defer": "left open for a later shift"},
      ["ticket", "issue", "request", "case", "report"],
      ["escalate", "resolve", "defer"], "clear"),

    d("test", "test-03", "expense review",
      ["approve", "query", "reject"],
      {"approve": "cleared for reimbursement",
       "query": "sent back with a question",
       "reject": "turned down as ineligible"},
      ["invoice", "receipt", "claim", "expense", "voucher"],
      ["reject", "query", "approve"], "moderate"),

    d("test", "test-04", "document action",
      ["publish", "edit", "archive"],
      {"publish": "released to the public channel",
       "edit": "returned for a wording pass",
       "archive": "moved to the closed store"},
      ["document", "memo", "notice", "file", "brief"],
      ["archive", "edit", "publish"], "hard"),

    d("test", "test-05", "access request",
      ["grant", "revoke", "audit"],
      {"grant": "approved with the requested scope",
       "revoke": "removed from the active directory",
       "audit": "queued for a security check"},
      ["account", "login", "badge", "credential", "session"],
      ["revoke", "audit", "grant"], "clear"),

    d("test", "test-06", "inventory move",
      ["restock", "transfer", "discard"],
      {"restock": "returned to the active shelf",
       "transfer": "moved to another warehouse",
       "discard": "written off as damaged"},
      ["stock", "item", "crate", "pallet", "bin"],
      ["discard", "transfer", "restock"], "moderate"),

    d("test", "test-07", "meeting decision",
      ["confirm", "reschedule", "decline"],
      {"confirm": "kept on the original calendar",
       "reschedule": "moved to a later date",
       "decline": "cancelled from the invite list"},
      ["meeting", "invite", "agenda", "calendar", "call"],
      ["decline", "reschedule", "confirm"], "hard"),

    d("test", "test-08", "contract step",
      ["sign", "negotiate", "terminate"],
      {"sign": "approved for signature",
       "negotiate": "opened for further terms",
       "terminate": "ended before the effective date"},
      ["contract", "agreement", "clause", "proposal", "deal"],
      ["terminate", "negotiate", "sign"], "clear"),

    d("test", "test-09", "loan request",
      ["lend", "reserve", "deny"],
      {"lend": "released as an approved advance",
       "reserve": "held for a future draw",
       "deny": "refused for insufficient cover"},
      ["loan", "advance", "credit", "installment", "bond"],
      ["deny", "reserve", "lend"], "moderate"),

    d("test", "test-10", "maintenance job",
      ["fix", "swap", "ignore"],
      {"fix": "repaired on site today",
       "swap": "replaced with a spare unit",
       "ignore": "logged without further action"},
      ["machine", "motor", "valve", "pump", "compressor"],
      ["ignore", "swap", "fix"], "hard"),

    d("test", "test-11", "moderation post",
      ["allow", "flag", "remove"],
      {"allow": "left visible to readers",
       "flag": "marked for moderator review",
       "remove": "taken down from the feed"},
      ["post", "thread", "comment", "reply", "message"],
      ["remove", "flag", "allow"], "moderate"),

    d("test", "test-12", "delivery slot",
      ["dispatch", "pause", "cancel"],
      {"dispatch": "sent out on the current route",
       "pause": "held until the next window",
       "cancel": "dropped from today's schedule"},
      ["van", "driver", "courier", "shift", "run"],
      ["cancel", "pause", "dispatch"], "clear"),

    d("test", "test-13", "application screen",
      ["shortlist", "waitlist", "dismiss"],
      {"shortlist": "advanced to the interview stage",
       "waitlist": "kept in reserve for later",
       "dismiss": "closed without progression"},
      ["candidate", "application", "profile", "submission", "portfolio"],
      ["dismiss", "waitlist", "shortlist"], "hard"),

    d("test", "test-14", "data request",
      ["export", "anonymize", "refuse"],
      {"export": "copied to the requester's folder",
       "anonymize": "stripped of identifying fields",
       "refuse": "declined under the access policy"},
      ["dataset", "table", "record", "feed", "dump"],
      ["refuse", "anonymize", "export"], "moderate"),

    # --- fit candidates (9 for 6 slots: 3 per stratum) -------------------------------------
    d("fit", "fit-01", "membership tier",
      ["upgrade", "renew", "downgrade"],
      {"upgrade": "moved to a higher tier",
       "renew": "extended for another term",
       "downgrade": "moved to a lower tier"},
      ["membership", "plan", "subscription", "tier", "pass"],
      ["downgrade", "renew", "upgrade"], "clear"),

    d("fit", "fit-02", "service window",
      ["schedule", "extend", "close"],
      {"schedule": "placed in the next free window",
       "extend": "stretched by another hour",
       "close": "ended at the current cutoff"},
      ["appointment", "booking", "visit", "timeslot", "reservation"],
      ["close", "extend", "schedule"], "easy"),

    d("fit", "fit-03", "warranty claim",
      ["honor", "inspect", "void"],
      {"honor": "accepted for repair or replacement",
       "inspect": "sent to a technician first",
       "void": "declined as out of coverage"},
      ["warranty", "device", "appliance", "gadget", "unit"],
      ["void", "inspect", "honor"], "clear"),

    d("fit", "fit-04", "newsletter action",
      ["send", "draft", "omit"],
      {"send": "queued for the morning mailing",
       "draft": "saved for an editor to finish",
       "omit": "left out of this issue"},
      ["bulletin", "update", "digest", "circular", "note"],
      ["omit", "draft", "send"], "moderate"),

    d("fit", "fit-05", "invoice routing",
      ["pay", "dispute", "withhold"],
      {"pay": "settled in the next run",
       "dispute": "challenged with the vendor",
       "withhold": "frozen until the review ends"},
      ["bill", "statement", "balance", "ledger", "fee"],
      ["withhold", "dispute", "pay"], "moderate"),

    d("fit", "fit-06", "project task",
      ["start", "halt", "finish"],
      {"start": "moved into active work",
       "halt": "paused pending a decision",
       "finish": "marked complete for this sprint"},
      ["task", "assignment", "milestone", "deliverable", "action"],
      ["halt", "finish", "start"], "moderate"),

    d("fit", "fit-07", "account alert",
      ["notify", "mute", "expire"],
      {"notify": "sent to the on-call contact",
       "mute": "silenced for the next hour",
       "expire": "cleared after the timeout"},
      ["alert", "warning", "ping", "signal", "event"],
      ["expire", "mute", "notify"], "hard"),

    d("fit", "fit-08", "supplier offer",
      ["accept", "counter", "drop"],
      {"accept": "confirmed at the stated price",
       "counter": "answered with a lower figure",
       "drop": "set aside without a reply"},
      ["quote", "bid", "tender", "estimate", "offer"],
      ["drop", "counter", "accept"], "hard"),

    d("fit", "fit-09", "content review",
      ["feature", "polish", "retire"],
      None,
      ["article", "essay", "chapter", "manuscript", "paper"],
      ["retire", "polish", "feature"], "mixed_hedged_light",
      cues=MIXED_CUES["fit-09"]),

    # --- validation candidates (6 for 3 slots: 2 per regime) -------------------------------
    d("validation", "val-01", "fee treatment",
      ["charge", "waive", "refund"],
      {"charge": "billed at the standard rate",
       "waive": "removed from the invoice",
       "refund": "paid back to the customer"},
      ["surcharge", "penalty", "tariff", "levy", "assessment"],
      ["refund", "waive", "charge"], "clear"),

    d("validation", "val-02", "schedule change",
      ["keep", "move", "scrap"],
      {"keep": "left on the agreed date",
       "move": "shifted to a new time",
       "scrap": "dropped from the plan"},
      ["date", "timing", "window", "period", "deadline"],
      ["scrap", "move", "keep"], "mixed4"),

    d("validation", "val-03", "quote response",
      ["endorse", "revise", "veto"],
      None,
      ["quotation", "pitch", "budget", "figure", "price"],
      ["veto", "revise", "endorse"], "mixed_hedged",
      cues=MIXED_CUES["val-03"]),

    d("validation", "val-04", "seat request",
      ["book", "slot", "release"],
      {"book": "reserved under the requester's name",
       "slot": "assigned to a specific time",
       "release": "given back to the pool"},
      ["seat", "chair", "spot", "place", "position"],
      ["release", "slot", "book"], "clear"),

    d("validation", "val-05", "alert handling",
      ["acknowledge", "snooze", "delete"],
      {"acknowledge": "marked as seen by the operator",
       "snooze": "postponed for fifteen minutes",
       "delete": "erased from the inbox"},
      ["notification", "alarm", "siren", "buzz", "nudge"],
      ["delete", "snooze", "acknowledge"], "mixed3"),

    d("validation", "val-06", "draft decision",
      ["broadcast", "amend", "trash"],
      None,
      ["text", "paragraph", "copy", "section", "passage"],
      ["trash", "amend", "broadcast"], "mixed_hedged_light",
      cues=MIXED_CUES["val-06"]),
]

# Fresh replacement candidates (pilot-cap amendment 2026-12-22). These are authored only after
# the initial screens left roster gaps; they use new ids, new globally-disjoint 3-label
# vocabularies and new row texts, and never edit or re-pilot a screened candidate.
REPLACEMENT_CUES = {
    "val-08": {
        "adopt": [
            "should be accepted for release",
            "needs to be approved as submitted",
            "looks likely to be accepted",
            "seems to have a fair case for moving ahead",
            "might be ready to carry forward",
            "could be accepted after another look",
        ],
        "rework": [
            "should be sent back for changes",
            "needs another editing pass",
            "looks like it needs a rewrite",
            "seems to need a second pass first",
            "might need some rework before release",
            "could be tightened in a few places",
        ],
        "shelve": [
            "should be set aside for now",
            "needs to be taken off the agenda",
            "looks likely to be dropped",
            "seems to have run out of steam",
            "might be shelved for a later cycle",
            "could be laid aside without a date",
        ],
    },
    "val-09": {
        "fund": [
            "should be approved for the full amount",
            "needs to be given the requested grant",
            "looks like it has a strong case for support",
            "seems likely to get the money it asked for",
            "might well deserve the award",
            "could be the one worth backing",
        ],
        "table": [
            "should be put off until the next cycle",
            "needs to wait for a later review",
            "looks like it could be left for another round",
            "seems to be in no rush to go ahead",
            "might be better kept for later",
            "could wait until a future meeting",
        ],
        "kill": [
            "should be turned down completely",
            "needs to be rejected outright",
            "looks like it has no route to approval",
            "seems to have no case for going ahead",
            "might need to be turned away",
            "could end up being refused",
        ],
    },
    "val-10": {
        "sell": [
            "should be sold off to a buyer",
            "needs to be disposed of at market",
            "looks like its place may be outside the current group before long",
            "seems like someone else might be better placed to take it on",
            "could be on its way to a different owner soon",
            "might end up being handed over to an outside party",
        ],
        "merge": [
            "should be folded into the other unit",
            "needs to be combined with the main group",
            "looks like it might belong alongside the rest of the group",
            "seems like it could work better as part of a larger whole",
            "could sit more naturally with the sibling unit",
            "might fit more closely with the neighbouring division",
        ],
        "trim": [
            "should be cut back to a smaller size",
            "needs to be reduced to save costs",
            "looks like it may be carrying more than it really needs",
            "seems like there could be a bit of excess to remove",
            "could be made lighter without losing the essentials",
            "might benefit from a smaller footprint",
        ],
    },
    "val-11": {
        "cool": [
            "should be cooled down right away",
            "needs to be chilled to a lower temperature",
            "looks like it is still too warm and should be cooled down",
            "seems like it needs to lose a little heat",
            "might need to be cooled down a bit more",
            "could be chilled slightly to take the warmth out",
        ],
        "heat": [
            "should be heated up to the required level",
            "needs to be brought up to a higher temperature",
            "looks like it is not hot enough and could do with more warmth",
            "seems like it needs to be heated up past warm",
            "might need to be brought to a proper heat",
            "could do with being made hotter than merely warm",
        ],
        "warm": [
            "should be brought gently to room temperature",
            "needs to be taken off the chill",
            "looks like it is a little too cool and should be warmed to room temperature",
            "seems like it should be taken off the chill and brought to a mild warmth",
            "might be better once it is warmed gently around room temperature",
            "could be left to come up from cool to a mild warmth, not hot",
        ],
    },
    "fit-17": {
        "attach": [
            "should be clipped to the main folder",
            "needs to be fastened to the main file",
            "looks like it should go with the main folder, though it could also sit in a bundle",
            "seems like it belongs in the main file, even if it might join a bundle too",
            "might need to be clipped into the main folder rather than tied up",
            "could be fastened to the main file, more than bundled on its own",
        ],
        "bind": [
            "should be tied together in one bundle",
            "needs to be fastened into a single bundle",
            "looks like it should be held in one bundle, though it could also go in the main folder",
            "seems like it belongs in a single bundle, even if it might slip into the main file",
            "might need to be tied into one bundle rather than clipped to the folder",
            "could be gathered into a bundle, more than fixed to the main file",
        ],
        "post": [
            "should be pinned to the notice board",
            "needs to be put up on the board for everyone",
            "looks like it should be shown on the notice board, though it could also be filed away",
            "seems like it belongs where the team can see it, rather than in a folder",
            "might need to be pinned up on the board instead of clipped away",
            "could be put up on the notice board for everyone to read",
        ],
    },
    "fit-18": {
        "wash": [
            "should be washed with soap and water",
            "needs to be scrubbed clean",
            "looks like it needs a good wash with soap, though a rinse might do at a push",
            "seems like it has picked up grime that needs scrubbing, not just a rinse",
            "might need a soapy wash rather than a quick rinse",
            "could do with being scrubbed with soap before it is rinsed",
        ],
        "rinse": [
            "should be rinsed under clear water",
            "needs to have the soap washed off",
            "looks like it needs a rinse under clear water, though a soapy wash could help too",
            "seems like it still has soap on it that a good rinse should take off",
            "might need a quick rinse rather than another wash",
            "could be given a rinse under the tap after washing",
        ],
        "dry": [
            "should be left out to air",
            "needs to be dried off completely",
            "looks like it should be hung up to air, though it is still a little damp",
            "seems like it could do with some air time before being put away",
            "might need to be left out to dry for a while",
            "could be hung up until all the dampness is gone",
        ],
    },
    "fit-19": {
        "mark": [
            "should be marked with a highlighter",
            "needs to be highlighted for the file",
            "looks like it should be marked in yellow, though it could also be given a red tag",
            "seems like it belongs with the marked items, even if it might also take a tag",
            "might need to be highlighted rather than tagged up",
            "could be marked with a colour pen, more than tagged on the corner",
        ],
        "tag": [
            "should be tagged on the corner",
            "needs to be given a small label",
            "looks like it should have a tag on it, though it could also be highlighted in yellow",
            "seems like it belongs with the tagged items, even if it might also be marked later",
            "might need to be tagged up rather than highlighted with a pen",
            "could be given a tag on the corner, more than marked in colour",
        ],
        "print": [
            "should be printed out on paper",
            "needs to be run off on the office printer",
            "looks like it should be printed for the meeting, though it could also be tagged for follow-up",
            "seems like it belongs in the printed pack, even if it might also be marked later",
            "might need to be printed out rather than tagged on the corner",
            "could be run off on paper, more than held back for marking",
        ],
    },
    "val-12": {
        "note": [
            "should be written up on the case file",
            "needs to be noted in the record",
            "looks like it should be noted in the file, though it could also be stamped for the record",
            "seems like it belongs in the notes, even if a stamp might also be added",
            "might need to be noted down rather than stamped",
            "could be written up in the file, more than stamped on the cover",
        ],
        "stamp": [
            "should be stamped with the date",
            "needs to be marked with the office stamp",
            "looks like it should be stamped on the cover, though a note could be added too",
            "seems like it belongs with the stamped papers, even if it might be noted in the file",
            "might need to be stamped for the record rather than noted in writing",
            "could be given a date stamp, more than written up in the notes",
        ],
        "copy": [
            "should be copied for the team",
            "needs to be duplicated for the file",
            "looks like it should be copied for everyone, and a note could go with it",
            "seems like it belongs with the copied papers, though a stamp might follow later",
            "might need to be copied for the group",
            "could be duplicated for the file",
        ],
    },
    "fit-20": {
        "clip": [
            "should be clipped to the top corner",
            "needs to be held with a paper clip",
            "looks like it should be clipped at the corner, though it could also be pinned up",
            "seems like it belongs in the clipped stack, even if it might be taped down too",
            "might need to be held with a clip rather than pinned to the board",
            "could be clipped to the top, more than stuck down with tape",
        ],
        "pin": [
            "should be pinned to the board",
            "needs to be fixed with a push pin",
            "looks like it should be pinned to the board, though it could also be clipped at the corner",
            "seems like it belongs with the pinned sheets, even if it might be taped up too",
            "might need to be fixed with a pin rather than taped along the edge",
            "could be pinned to the board, more than held with a clip",
        ],
        "tape": [
            "should be taped along the edge",
            "needs to be stuck down with tape",
            "looks like it should be taped along the edge, though it could also be pinned up",
            "seems like it belongs with the taped pages, even if it might be clipped at the corner",
            "might need to be stuck down with tape rather than pinned to the board",
            "could be taped down along the edge, more than held with a clip",
        ],
    },
    "val-13": {
        "record": [
            "should be written up in the record",
            "needs to be set down in the minutes",
            "looks like it should be written in the record, though it could also be labeled for the file",
            "seems like it belongs in the written record, even if a label might also be added",
            "might need to be recorded in writing rather than labeled on the cover",
            "could be set down in the record, more than labeled on the file",
        ],
        "label": [
            "should be labeled on the cover",
            "needs to have a label fixed to it",
            "looks like it should be labeled on the file, though a record could be written too",
            "seems like it belongs with the labeled folders, even if it might be recorded in the register",
            "might need to be given a label rather than recorded in writing",
            "could have a label stuck on the cover, more than written up in the record",
        ],
        "sort": [
            "should be sorted into the right pile",
            "needs to be placed in its correct group",
            "looks like it should be sorted into the usual pile, and a record could be kept",
            "seems like it belongs in the sorted stack, though a label might follow later",
            "might need to be sorted into the right tray",
            "could be placed in the correct group",
        ],
    },
    "fit-21": {
        "join": [
            "should be joined to the main folder",
            "needs to be fastened to the main file",
            "looks like it should go with the main folder, though it could also sit in a pouch",
            "seems like it belongs in the main file, even if it might slip into a pouch too",
            "might need to be joined up with the main folder rather than tied off",
            "could be fastened to the main file, more than bundled on its own",
        ],
        "tie": [
            "should be tied together in one bundle",
            "needs to be fastened into a single bundle",
            "looks like it should be held in one bundle, though it could also go in the main folder",
            "seems like it belongs in a single bundle, even if it might slip into the main file",
            "might need to be tied into one bundle rather than joined to the folder",
            "could be gathered into a bundle, more than fixed to the main file",
        ],
        "show": [
            "should be shown on the notice board",
            "needs to be put up on the board for everyone",
            "looks like it should be shown on the notice board, though it could also be filed away",
            "seems like it belongs where the team can see it, rather than in a folder",
            "might need to be put up on the board instead of joined to the folder",
            "could be displayed on the notice board for everyone to read",
        ],
    },
    "val-14": {
        "log": [
            "should be written up in the log book",
            "needs to be noted down in the register",
            "looks like it should be entered in the log book",
            "seems like it belongs in the written record",
            "might need to be logged in the register",
            "could be noted down in the log",
        ],
        "seal": [
            "should be sealed on the cover",
            "needs to have the office seal pressed on it",
            "looks like it should be sealed on the cover, though a log entry or code could be added too",
            "seems like it belongs with the sealed papers, even if it might be logged or coded in the file",
            "might need to be sealed for the file, though a log entry could go with it",
            "could be given an office seal, more than written up in the log",
        ],
        "code": [
            "should be given a reference code",
            "needs to have a code assigned to it",
            "looks like it should be coded for the file",
            "seems like it belongs with the coded papers",
            "might need to be coded for the group",
            "could be assigned a reference code",
        ],
    },
    "fit-22": {
        "connect": [
            "should be connected to the main folder",
            "needs to be fastened to the main file",
            "looks like it should be connected to the main folder",
            "seems like it should be connected up to the main file",
            "might need to be connected to the main folder",
            "could be fastened on to the main file",
        ],
        "bundle": [
            "should be bundled together in one pack",
            "needs to be gathered into a single pack",
            "looks like it should be bundled in one pack, though a connect mark or display note could be added too",
            "seems like it belongs with the bundled papers, even if it might be connected or displayed in the file",
            "might need to be bundled for the file, though a connect mark could go with it",
            "could be given a bundle mark, more than connected or displayed",
        ],
        "display": [
            "should be displayed on the notice board",
            "needs to be shown on the board for everyone",
            "looks like it should be displayed on the notice board",
            "seems like it should be shown on the board for everyone",
            "might need to be displayed on the notice board",
            "could be shown on the board for everyone",
        ],
    },
    "val-15": {
        "register": [
            "should be written up in the register",
            "needs to be noted down in the record",
            "looks like it should be entered in the register",
            "seems like it belongs in the written record",
            "might need to be registered in the book",
            "could be noted down in the register",
        ],
        "press": [
            "should be pressed with the office stamp",
            "needs to have the office stamp pressed on it",
            "looks like it should be pressed on the cover, though a register entry could be added too",
            "seems like it belongs with the pressed papers, even if it might be entered in the register",
            "might need to be pressed for the file, though a register entry could go with it",
            "could be given an office press mark, more than written up in the register",
        ],
        "index": [
            "should be given a reference index",
            "needs to be listed under a reference index",
            "looks like it should be indexed for the file",
            "seems like it belongs with the indexed papers",
            "might need to be indexed for the group",
            "could be assigned a reference index",
        ],
    },
    "fit-23": {
        "wrap": [
            "should be wrapped in brown paper",
            "needs to be wrapped up in brown paper",
            "looks like it should be wrapped in brown paper",
            "seems like it should be wrapped up in brown paper",
            "might need to be wrapped in brown paper",
            "could be wrapped up in brown paper",
        ],
        "load": [
            "should be loaded into the delivery van",
            "needs to be loaded into the van for dispatch",
            "looks like it should be wrapped in brown paper, even though it might also need to be loaded into the delivery van",
            "seems like it should be wrapped up in brown paper, even if it might be loaded later",
            "might need to be loaded into the delivery van for dispatch",
            "could be wrapped in brown paper rather than loaded into the delivery van",
        ],
        "fold": [
            "should be folded flat for filing",
            "needs to be folded down for storage",
            "looks like it should be folded flat for filing",
            "seems like it should be folded down for storage",
            "might need to be folded flat for filing",
            "could be folded down for storage",
        ],
    },
    "val-16": {
        "journal": [
            "should be written up in the journal",
            "needs to be noted down in the journal",
            "looks like it should be written up in the journal, though an imprint could be added too",
            "seems like it belongs in the written journal, even if an imprint might also be added",
            "might need to be entered in the journal rather than imprinted",
            "could be written up in the journal, more than imprinted on the cover",
        ],
        "imprint": [
            "should be imprinted on the cover",
            "needs to have an imprint pressed on the cover",
            "looks like it should be imprinted on the cover, though a journal entry could be added too",
            "seems like it belongs with the imprinted papers, even if it might be entered in the journal",
            "might need to be imprinted on the cover, though a journal note could go with it",
            "could be given an imprint on the cover, more than written up in the journal",
        ],
        "list": [
            "should be added to the list",
            "needs to be included on the list",
            "looks like it should be listed for the file",
            "seems like it belongs with the listed papers",
            "might need to be listed for the group",
            "could be added to the list",
        ],
    },
    "val-17": {
        "diary": [
            "should be written up in the diary",
            "needs to be noted down in the diary",
            "looks like it should be written up in the diary",
            "seems like it could be noted down in the written diary",
            "might need to be entered in the diary",
            "could be written up in the diary",
        ],
        "emboss": [
            "should be embossed on the cover",
            "needs to have an embossed mark on the cover",
            "looks like it should be embossed on the cover, though a diary entry could be added too",
            "seems like it belongs with the embossed papers, even if it might be entered in the diary",
            "might need to be embossed on the cover, though a diary note could go with it",
            "could be given an embossed mark on the cover, more than written up in the diary",
        ],
        "ledger": [
            "should be entered in the ledger",
            "needs to be recorded in the ledger",
            "looks like it should be entered in the ledger",
            "seems like it could be recorded in the ledger, though an embossed mark might also go on the cover",
            "might need to be entered in the ledger",
            "could be recorded in the ledger",
        ],
    },
    "val-18": {
        "memo": [
            "should be written up in the memo",
            "needs to be noted down in the memo",
            "looks like it should be written up in the memo, though a brand could be added too",
            "seems like it belongs in the written record, even if a brand might also be added",
            "might need to be entered in the memo rather than branded",
            "could be written up in the memo, more than branded on the cover",
        ],
        "brand": [
            "should be branded on the cover",
            "needs to have the office brand pressed on the cover",
            "looks like it should be branded on the cover, though a memo entry could be added too",
            "seems like it belongs with the branded papers, even if it might be entered in the memo",
            "might need to be branded on the cover, though a memo note could go with it",
            "could be given an office brand on the cover, more than written up in the memo",
        ],
        "roll": [
            "should be added to the roll",
            "needs to be included on the roll",
            "looks like it should be added to the roll",
            "seems like it should be entered on the roll",
            "might need to be added to the roll",
            "could be included on the roll",
        ],
    },
    "val-19": {
        "brief": [
            "should be written up in the brief",
            "needs to be noted down in the brief",
            "looks like it belongs in the written record, even if an engraved mark might also be added",
            "seems like it belongs with the noted papers, even if a mark might also be engraved",
            "might need to be set down in the record rather than engraved on the cover",
            "could be recorded in the written papers, more than engraved on the cover",
        ],
        "engrave": [
            "should be engraved on the cover",
            "needs to have the office mark engraved on the cover",
            "looks like it should be engraved on the cover, though a brief entry could be added too",
            "seems like it belongs in the written record, even if it might be engraved on the cover",
            "might need to be engraved on the cover, though a brief note could go with it",
            "could be recorded in the written brief, more than engraved on the cover",
        ],
        "roster": [
            "should be added to the roster",
            "needs to be included on the roster",
            "looks like it should be added to the roster",
            "seems like it should be entered on the roster",
            "might need to be added to the roster",
            "could be included on the roster",
        ],
    },
    "val-20": {
        "minutes": [
            "should be written up in the minutes",
            "needs to be noted down in the minutes",
            "looks like it belongs with the written papers, even if an etched mark might also be added",
            "seems like it belongs with the noted papers, even if a mark might also be etched",
            "might need to be set down with the written papers, rather than etched on the cover",
            "could be recorded with the noted papers, more than etched on the cover",
        ],
        "etch": [
            "should be etched on the cover",
            "needs to have a mark etched on the cover",
            "looks like it should be etched on the cover, though a minutes entry could be added too",
            "seems like it belongs with the etched papers, even if it might be entered in the minutes",
            "might need to be etched on the cover, though a minutes note could go with it",
            "could be recorded in the written minutes, more than etched on the cover",
        ],
        "agenda": [
            "should be added to the agenda",
            "needs to be included on the agenda",
            "looks like it should be added to the agenda",
            "seems like it should be entered on the agenda",
            "might need to be added to the agenda",
            "could be included on the agenda",
        ],
    },
    "val-21": {
        "summary": [
            "should be written up in the summary",
            "needs to be noted down in the summary",
            "seems like it belongs in the written record, even if a carved mark might also be added",
            "seems like it belongs in the written record, even though a carved mark might also be added",
            "seems like it belongs in the written record, while a carved mark might also be added",
            "seems like it belongs in the written record, even if a mark might also be carved",
        ],
        "carve": [
            "should be carved on the cover",
            "needs to have a mark carved on the cover",
            "looks like it should be carved on the cover, though a summary entry could be added too",
            "seems like it belongs in the written record, even if it might be carved on the cover",
            "might need to be carved on the cover, though a summary note could go with it",
            "could be recorded in the written summary, more than carved on the cover",
        ],
        "program": [
            "should be added to the program",
            "needs to be included on the program",
            "looks like it should be added to the program",
            "seems like it should be entered on the program",
            "might need to be added to the program",
            "could be included on the program",
        ],
    },
    "val-22": {
        "notes": [
            "should be written up in the notes",
            "needs to be noted down in the notes",
            "seems like it belongs in the written record, even if a mark might also be scratched",
            "seems like it belongs in the written record, even if a mark might also be scratched",
            "seems like it belongs in the written record, even if a mark might also be scratched",
            "seems like it belongs in the written record, even if a mark might also be scratched",
        ],
        "scratch": [
            "should be scratched on the cover",
            "needs to have a mark scratched on the cover",
            "looks like it should be scratched on the cover, though a notes entry could be added too",
            "seems like it belongs in the written record, even if it might be scratched on the cover",
            "might need to be scratched on the cover, though a notes note could go with it",
            "could be recorded in the written notes, more than scratched on the cover",
        ],
        "directory": [
            "should be added to the directory",
            "needs to be included on the directory",
            "looks like it should be added to the directory",
            "seems like it should be entered on the directory",
            "might need to be added to the directory",
            "could be included on the directory",
        ],
    },
    "val-23": {
        "transcript": [
            "should be written up in the transcript",
            "needs to be noted down in the transcript",
            "seems like it might perhaps belong in the written record, even if a mark could maybe also be scribed",
            "seems like it could perhaps belong in the written record, even if a mark might maybe also be scribed",
            "seems like it might maybe belong in the written record, even if a mark could also perhaps be scribed",
            "seems like it could maybe belong in the written record, even if a mark might also perhaps be scribed",
        ],
        "scribe": [
            "should be scribed on the cover",
            "needs to have a mark scribed on the cover",
            "looks like it should be scribed on the cover, though a transcript entry could be added too",
            "seems like it belongs in the written record, even if it might be scribed on the cover",
            "might need to be scribed on the cover, though a transcript note could go with it",
            "could be recorded in the written transcript, more than scribed on the cover",
        ],
        "calendar": [
            "should be added to the calendar",
            "needs to be included on the calendar",
            "looks like it should be added to the calendar",
            "seems like it should be entered on the calendar",
            "might need to be added to the calendar",
            "could be included on the calendar",
        ],
    },
    "val-24": {
        "notebook": [
            "should be written up in the notebook",
            "needs to be noted down in the notebook",
            "seems like it belongs in the written record, even if a mark might also be scored",
            "seems like it belongs in the written record, even if a mark might also be scored",
            "seems like it belongs in the written record, even if a mark might also be scored",
            "seems like it belongs in the written record, even if a mark might also be scored",
        ],
        "score": [
            "should be scored on the cover",
            "needs to have a mark scored on the cover",
            "looks like it should be scored on the cover, though a notebook entry could be added too",
            "seems like it belongs in the written record, even if it might be scored on the cover",
            "might need to be scored on the cover, though a notebook note could go with it",
            "could be recorded in the written notebook, more than scored on the cover",
        ],
        "listing": [
            "should be added to the listing",
            "needs to be included on the listing",
            "looks like it should be added to the listing",
            "seems like it should be entered on the listing",
            "might need to be added to the listing",
            "could be included on the listing",
        ],
    },
    "val-25": {
        "notepad": [
            "should be written up in the notepad",
            "needs to be noted down in the notepad",
            "seems like it belongs in the written record, even if a mark might also be chiseled",
            "seems like it belongs in the written record, even if a mark might also be chiseled",
            "seems like it belongs in the written record, even if a mark might also be chiseled",
            "seems like it belongs in the written record, even if a mark might also be chiseled",
        ],
        "chisel": [
            "should be chiseled on the cover",
            "needs to have a mark chiseled on the cover",
            "looks like it should be chiseled on the cover, though a notepad entry could be added too",
            "seems like it belongs in the written record, even if it might be chiseled on the cover",
            "might need to be chiseled on the cover, though a notepad note could go with it",
            "could be recorded in the written notepad, more than chiseled on the cover",
        ],
        "queue": [
            "should be added to the queue",
            "needs to be included on the queue",
            "looks like it should be added to the queue",
            "seems like it should be entered on the queue",
            "might need to be added to the queue",
            "could be included on the queue",
        ],
    },
    "val-26": {
        "digest": [
            "should be written up in the digest",
            "needs to be noted down in the digest",
            "seems like it belongs in the written record, even if a notched mark might also be added",
            "seems like it belongs in the written record, even though a notched mark might also be added",
            "seems like it belongs in the written record, while a notched mark might also be added",
            "seems like it belongs in the written record, even if a mark might also be notched",
        ],
        "notch": [
            "should be notched on the cover",
            "needs to have a mark notched on the cover",
            "looks like it should be notched on the cover",
            "seems like it should be notched on the cover",
            "might need to be notched on the cover",
            "could be notched on the cover",
        ],
        "inventory": [
            "should be added to the inventory",
            "needs to be included on the inventory",
            "looks like it should be added to the inventory",
            "seems like it should be entered on the inventory",
            "might need to be added to the inventory",
            "could be included on the inventory",
        ],
    },
    "val-27": {
        "recap": [
            "should be written up in the recap",
            "needs to be noted down in the recap",
            "seems like it belongs in the written record, even if an indented mark might also be added",
            "seems like it belongs in the written record, even though an indented mark might also be added",
            "seems like it belongs in the written record, while an indented mark might also be added",
            "seems like it belongs in the written record, even if a mark might also be indented",
        ],
        "indent": [
            "should be indented on the cover",
            "needs to have a mark indented on the cover",
            "looks like it should be indented on the cover",
            "seems like it should be indented on the cover",
            "might need to be indented on the cover",
            "could be indented on the cover",
        ],
        "timetable": [
            "should be added to the timetable",
            "needs to be included on the timetable",
            "looks like it should be added to the timetable",
            "seems like it should be entered on the timetable",
            "might need to be added to the timetable",
            "could be included on the timetable",
        ],
    },
    "val-28": {
        "synopsis": [
            "should be written up in the synopsis",
            "needs to be noted down in the synopsis",
            "seems like it belongs in the written record, even if an incised mark might also be added",
            "seems like it belongs in the written record, even though an incised mark might also be added",
            "seems like it belongs in the written record, while an incised mark might also be added",
            "seems like it belongs in the written record, even if a mark might also be incised",
        ],
        "incise": [
            "should be incised on the cover",
            "needs to have a mark incised on the cover",
            "looks like it should be incised on the cover",
            "seems like it should be incised on the cover",
            "might need to be incised on the cover",
            "could be incised on the cover",
        ],
        "menu": [
            "should be added to the menu",
            "needs to be included on the menu",
            "looks like it should be added to the menu",
            "seems like it should be entered on the menu",
            "might need to be added to the menu",
            "could be included on the menu",
        ],
    },
    "val-29": {
        "scrapbook": [
            "should be written up in the scrapbook",
            "needs to be noted down in the scrapbook",
            "seems like it belongs in the written record, even if a gouged mark might also be added",
            "seems like it belongs in the written record, even though a gouged mark might also be added",
            "seems like it belongs in the written record, while a gouged mark might also be added",
            "looks like it should be written up in the scrapbook",
        ],
        "gouge": [
            "should be gouged on the cover",
            "needs to have a mark gouged on the cover",
            "looks like it should be gouged on the cover",
            "seems like it should be gouged on the cover",
            "might need to be gouged on the cover",
            "could be gouged on the cover",
        ],
        "manifest": [
            "should be added to the manifest",
            "needs to be included on the manifest",
            "looks like it should be added to the manifest",
            "seems like it should be entered on the manifest",
            "might need to be added to the manifest",
            "could be included on the manifest",
        ],
    },
    "val-30": {
        "compendium": [
            "should be written up in the compendium",
            "needs to be noted down in the compendium",
            "seems like it belongs in the written record, even if an inscribed mark might also be added",
            "seems like it belongs in the written record, even though an inscribed mark might also be added",
            "seems like it belongs in the written record, while an inscribed mark might also be added",
            "looks like it should be written up in the compendium",
        ],
        "inscribe": [
            "should be inscribed on the cover",
            "needs to have a mark inscribed on the cover",
            "looks like it should be inscribed on the cover",
            "seems like it should be inscribed on the cover",
            "might need to be inscribed on the cover",
            "could be inscribed on the cover",
        ],
        "rota": [
            "should be added to the rota",
            "needs to be included on the rota",
            "looks like it should be added to the rota",
            "seems like it should be entered on the rota",
            "might need to be added to the rota",
            "could be included on the rota",
        ],
    },
    "val-31": {
        "album": [
            "should be written up in the album",
            "needs to be noted down in the album",
            "seems like it belongs in the written record, even if a mark might also be graded",
            "seems like it belongs in the written record, even if a mark might also be graded",
            "seems like it belongs in the written record, even if a mark might also be graded",
            "seems like it belongs in the written record, even if a mark might also be graded",
        ],
        "grade": [
            "should be graded on the cover",
            "needs to have a mark graded on the cover",
            "looks like it should be graded on the cover",
            "seems like it should be graded on the cover",
            "might need to be graded on the cover",
            "could be graded on the cover",
        ],
        "docket": [
            "should be added to the docket",
            "needs to be included on the docket",
            "looks like it should be added to the docket",
            "seems like it should be entered on the docket",
            "might need to be added to the docket",
            "could be included on the docket",
        ],
    },
    "val-32": {
        "marginalia": [
            "should be written up in the marginalia",
            "needs to be noted down in the marginalia",
            "seems like it belongs in the written record, even if a stenciled mark might also be added",
            "seems like it belongs in the written record, even though a stenciled mark might also be added",
            "seems like it belongs in the written record, while a stenciled mark might also be added",
            "looks like it should be written up in the marginalia",
        ],
        "stencil": [
            "should be stenciled on the cover",
            "needs to have a mark stenciled on the cover",
            "looks like it should be stenciled on the cover",
            "seems like it should be stenciled on the cover",
            "might need to be stenciled on the cover",
            "could be stenciled on the cover",
        ],
        "chart": [
            "should be added to the chart",
            "needs to be included on the chart",
            "looks like it should be added to the chart",
            "seems like it should be entered on the chart",
            "might need to be added to the chart",
            "could be included on the chart",
        ],
    },
    "val-33": {
        "rundown": [
            "should be written up in the rundown",
            "needs to be noted down in the rundown",
            "seems like it belongs in the written record, even if a stippled mark might also be added",
            "seems like it belongs in the written record, even though a stippled mark might also be added",
            "seems like it belongs in the written record, while a stippled mark might also be added",
            "looks like it should be written up in the rundown",
        ],
        "stipple": [
            "should be stippled on the cover",
            "needs to have a mark stippled on the cover",
            "looks like it should be stippled on the cover",
            "seems like it should be stippled on the cover",
            "might need to be stippled on the cover",
            "could be stippled on the cover",
        ],
        "tally": [
            "should be added to the tally",
            "needs to be included on the tally",
            "looks like it should be added to the tally",
            "seems like it should be entered on the tally",
            "might need to be added to the tally",
            "could be included on the tally",
        ],
    },
    "val-34": {
        "abstract": [
            "should be written up in the abstract",
            "needs to be noted down in the abstract",
            "seems like it belongs in the written record, even if a pricked mark might also be added",
            "seems like it belongs in the written record, even though a pricked mark might also be added",
            "seems like it belongs in the written record, while a pricked mark might also be added",
            "looks like it should be written up in the abstract",
        ],
        "prick": [
            "should be pricked on the cover",
            "needs to have a mark pricked on the cover",
            "looks like it should be pricked on the cover",
            "seems like it should be pricked on the cover",
            "might need to be pricked on the cover",
            "could be pricked on the cover",
        ],
        "slate": [
            "should be added to the slate",
            "needs to be included on the slate",
            "looks like it should be added to the slate",
            "seems like it should be entered on the slate",
            "might need to be added to the slate",
            "could be included on the slate",
        ],
    },
    "val-35": {
        "overview": [
            "should be written up in the overview",
            "needs to be noted down in the overview",
            "seems like it belongs in the written record, even if a nicked mark might also be added",
            "seems like it belongs in the written record, even though a nicked mark might also be added",
            "seems like it belongs in the written record, while a nicked mark might also be added",
            "looks like it should be written up in the overview",
        ],
        "nick": [
            "should be nicked on the cover",
            "needs to have a mark nicked on the cover",
            "seems like it belongs with the nicked papers, even if it might be entered in the overview",
            "looks like it belongs with the nicked papers, even if it might be entered in the overview",
            "seems like it belongs with the nicked papers, even though it might be written in the overview",
            "looks like it belongs with the nicked papers, even if it might be noted in the overview",
        ],
        "panel": [
            "should be added to the panel",
            "needs to be included on the panel",
            "looks like it should be added to the panel",
            "seems like it should be entered on the panel",
            "might need to be added to the panel",
            "could be included on the panel",
        ],
    },
    "val-36": {
        "dossier": [
            "should be written up in the dossier",
            "needs to be noted down in the dossier",
            "seems like it belongs in the written record, even if a punched mark might also be added",
            "seems like it belongs in the written record, even though a punched mark might also be added",
            "seems like it belongs in the written record, while a punched mark might also be added",
            "looks like it should be written up in the dossier",
        ],
        "punch": [
            "should be punched on the cover",
            "needs to have a mark punched on the cover",
            "looks like it should be punched on the cover",
            "seems like it belongs with the punched papers, even if it might be entered in the dossier",
            "looks like it belongs with the punched papers, even if it might be noted in the dossier",
            "seems like it belongs with the punched papers, even though it might be written in the dossier",
        ],
        "board": [
            "should be added to the board",
            "needs to be included on the board",
            "looks like it should be added to the board",
            "seems like it should be entered on the board",
            "might need to be added to the board",
            "could be included on the board",
        ],
    },
    "val-37": {
        "entry": [
            "should be written up in the entry",
            "needs to be noted down in the entry",
            "seems like it belongs in the written record, even if a struck mark might also be added",
            "seems like it belongs in the written record, even though a struck mark might also be added",
            "seems like it belongs in the written record, while a struck mark might also be added",
            "looks like it should be written up in the entry",
        ],
        "strike": [
            "should be struck on the cover",
            "needs to have a mark struck on the cover",
            "looks like it should be struck on the cover, though an entry could be added too",
            "seems like it belongs in the written record, even if it might be struck on the cover",
            "might need to be struck on the cover, though an entry note could go with it",
            "could be recorded in the written entry, more than struck on the cover",
        ],
        "bill": [
            "should be added to the bill",
            "needs to be included on the bill",
            "looks like it should be added to the bill",
            "seems like it should be entered on the bill",
            "might need to be added to the bill",
            "could be included on the bill",
        ],
    },
    "val-38": {
        "folder": [
            "should be written up in the folder",
            "needs to be noted down in the folder",
            "seems like it belongs in the written record, even if a riveted mark might also be added",
            "seems like it belongs in the written record, even though a riveted mark might also be added",
            "seems like it belongs in the written record, while a riveted mark might also be added",
            "looks like it should be written up in the folder",
        ],
        "rivet": [
            "should be riveted on the cover",
            "needs to have a mark riveted on the cover",
            "looks like it should be riveted on the cover, though a folder could be added too",
            "seems like it belongs in the written record, even if it might be riveted on the cover",
            "might need to be riveted on the cover, though a folder note could go with it",
            "could be recorded in the written folder, more than riveted on the cover",
        ],
        "portfolio": [
            "should be added to the portfolio",
            "needs to be included on the portfolio",
            "looks like it should be added to the portfolio",
            "seems like it should be entered on the portfolio",
            "might need to be added to the portfolio",
            "could be included on the portfolio",
        ],
    },
    "val-39": {
        "document": [
            "should be written up in the document",
            "needs to be noted down in the document",
            "seems like it belongs in the written record, even if a pierced mark might also be added",
            "seems like it belongs in the written record, even though a pierced mark might also be added",
            "seems like it belongs in the written record, while a pierced mark might also be added",
            "looks like it should be written up in the document",
        ],
        "pierce": [
            "should be pierced on the cover",
            "needs to have a mark pierced on the cover",
            "looks like it should be pierced on the cover, though a document could be added too",
            "seems like it belongs in the written record, even if it might be pierced on the cover",
            "might need to be pierced on the cover, though a document note could go with it",
            "could be recorded in the written document, more than pierced on the cover",
        ],
        "sheet": [
            "should be added to the sheet",
            "needs to be included on the sheet",
            "looks like it should be added to the sheet",
            "seems like it should be entered on the sheet",
            "might need to be added to the sheet",
            "could be included on the sheet",
        ],
    },
    "val-40": {
        "outline": [
            "should be written up in the outline",
            "needs to be noted down in the outline",
            "seems like it belongs in the written record, even if a grooved mark might also be added",
            "seems like it belongs in the written record, even though a grooved mark might also be added",
            "seems like it belongs in the written record, while a grooved mark might also be added",
            "seems like it belongs in the written record, even if a mark might also be grooved",
        ],
        "groove": [
            "should be grooved on the cover",
            "needs to have a mark grooved on the cover",
            "looks like it should be grooved on the cover",
            "seems like it should be grooved on the cover",
            "might need to be grooved on the cover",
            "could be grooved on the cover",
        ],
        "lineup": [
            "should be added to the lineup",
            "needs to be included on the lineup",
            "looks like it should be added to the lineup",
            "seems like it should be entered on the lineup",
            "might need to be added to the lineup",
            "could be included on the lineup",
        ],
    },
    "val-41": {
        "briefing": [
            "should be written up in the briefing",
            "needs to be noted down in the briefing",
            "seems like it belongs in the written record, even if a chased mark might also be added",
            "seems like it belongs in the written record, even though a chased mark might also be added",
            "seems like it belongs in the written record, while a chased mark might also be added",
            "seems like it belongs in the written record, even if a mark might also be chased",
        ],
        "chase": [
            "should be chased on the cover",
            "needs to have a mark chased on the cover",
            "looks like it should be chased on the cover",
            "seems like it should be chased on the cover",
            "might need to be chased on the cover",
            "could be chased on the cover",
        ],
        "stack": [
            "should be added to the stack",
            "needs to be included on the stack",
            "looks like it should be added to the stack",
            "seems like it should be entered on the stack",
            "might need to be added to the stack",
            "could be included on the stack",
        ],
    },
}

REPLACEMENT_DOMAINS = [
    d("fit", "fit-10", "correspondence handling",
      ["answer", "redirect", "shred"],
      {"answer": "answered with a direct reply",
       "redirect": "passed to the right team",
       "shred": "destroyed as confidential waste"},
      ["envelope", "postcard", "fax", "missive", "printout"],
      ["shred", "redirect", "answer"], "mixed4_sparse11"),
    d("fit", "fit-11", "floor maintenance",
      ["mop", "sweep", "replace"],
      {"mop": "cleaned with a wet mop",
       "sweep": "cleared with a broom",
       "replace": "fitted with a new panel"},
      ["floor", "hallway", "tile", "landing", "corridor"],
      ["replace", "sweep", "mop"], "mixed4_sparse10"),
    d("fit", "fit-12", "library collection",
      ["borrow", "catalog", "withdraw"],
      {"borrow": "checked out to a member",
       "catalog": "added to the shelf list",
       "withdraw": "removed from the collection"},
      ["volume", "journal", "manual", "atlas", "directory"],
      ["withdraw", "catalog", "borrow"], "mixed4_mid5"),
    d("fit", "fit-13", "garden bed care",
      ["plant", "water", "mow"],
      {"plant": "placed into the soil",
       "water": "given a full soaking",
       "mow": "cut down to a short height"},
      ["bed", "lawn", "verge", "turf", "planter"],
      ["mow", "water", "plant"], "mixed3_hard"),
    d("fit", "fit-14", "food storage",
      ["store", "reheat", "consume"],
      {"store": "placed in the cold room",
       "reheat": "warmed before serving",
       "consume": "used for today's meal"},
      ["soup", "stew", "meal", "portion", "dish"],
      ["consume", "reheat", "store"], "mixed3_hard"),
    d("validation", "val-07", "container pickup",
      ["collect", "donate", "recycle"],
      {"collect": "gathered from the depot",
       "donate": "given to the charity bin",
       "recycle": "sent to the sorting plant"},
      ["bag", "bundle", "sack", "tote", "container"],
      ["recycle", "donate", "collect"], "mixed4_sparse11"),
    d("validation", "val-08", "proposal review",
      ["adopt", "rework", "shelve"],
      None,
      ["briefing", "outline", "dossier", "deck", "submission"],
      ["shelve", "rework", "adopt"], "mixed_hedged_dense",
      cues=REPLACEMENT_CUES["val-08"]),
    d("test", "test-15", "literature review",
      ["compose", "review", "erase"],
      {"compose": "drafted as a fresh opening",
       "review": "checked by two readers",
       "erase": "removed from the draft"},
      ["draft", "manuscript", "chapter", "section", "passage"],
      ["erase", "review", "compose"], "hard"),
    d("test", "test-16", "permit handling",
      ["advance", "reduce", "freeze"],
      {"advance": "moved to the next approval stage",
       "reduce": "cut to a lower amount",
       "freeze": "held at the current level"},
      ["permit", "license", "application", "request", "filing"],
      ["freeze", "reduce", "advance"], "hard"),
    d("test", "test-17", "equipment repair",
      ["install", "report", "abandon"],
      {"install": "fitted into the rack",
       "report": "logged with the service desk",
       "abandon": "left out of the replacement plan"},
      ["unit", "module", "sensor", "switch", "cable"],
      ["abandon", "report", "install"], "hard"),
    d("test", "test-18", "policy draft",
      ["compile", "examine", "ban"],
      {"compile": "assembled into the final document",
       "examine": "sent for legal reading",
       "ban": "excluded from publication"},
      ["policy", "guideline", "memo", "notice", "brief"],
      ["ban", "examine", "compile"], "hard"),
    d("test", "test-19", "budget request",
      ["allocate", "suspend", "forbid"],
      {"allocate": "assigned to the current quarter",
       "suspend": "paused until the next review",
       "forbid": "denied under the spending rules"},
      ["budget", "fund", "allocation", "line", "request"],
      ["forbid", "suspend", "allocate"], "hard"),
    d("fit", "fit-15", "folder archive",
      ["file", "loan", "scan"],
      {"file": "placed in the long-term cabinet",
       "loan": "signed out to another office",
       "scan": "digitized into the shared drive"},
      ["folder", "binder", "ledger", "album", "journal"],
      ["file", "loan", "scan"], "hard_rank2_all"),
    d("fit", "fit-16", "tender decision",
      ["award", "bid", "vet"],
      {"award": "given to the highest scorer",
       "bid": "opened for competitive offers",
       "vet": "blocked by the review panel"},
      ["contract", "tender", "proposal", "offer", "deal"],
      ["award", "bid", "vet"], "hard_rank2_all"),
    d("validation", "val-09", "funding decision",
      ["fund", "table", "kill"], None,
      ["grant", "application", "proposal", "request", "bid"],
      ["kill", "table", "fund"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-09"]),
    d("validation", "val-10", "asset review",
      ["trim", "merge", "sell"], None,
      ["asset", "business", "division", "unit", "holding"],
      ["sell", "merge", "trim"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-10"]),
    d("validation", "val-11", "temperature adjustment",
      ["cool", "heat", "warm"], None,
      ["room", "tank", "sample", "liquid", "surface"],
      ["cool", "heat", "warm"], "indirect_all",
      cues=REPLACEMENT_CUES["val-11"]),
    d("fit", "fit-17", "document routing",
      ["attach", "bind", "post"], None,
      ["notice", "memo", "sheet", "card", "form"],
      ["attach", "bind", "post"], "mixed_hedged",
      cues=REPLACEMENT_CUES["fit-17"]),
    d("fit", "fit-18", "surface care",
      ["wash", "rinse", "dry"], None,
      ["counter", "bench", "floor", "surface", "sink"],
      ["wash", "rinse", "dry"], "mixed_hedged",
      cues=REPLACEMENT_CUES["fit-18"]),
    d("test", "test-20", "order fulfillment",
      ["build", "check", "pack"],
      {"build": "assembled into a complete unit",
       "check": "inspected before it leaves the bench",
       "pack": "wrapped and boxed for shipping"},
      ["kit", "order", "unit", "part", "set"],
      ["build", "check", "pack"], "mixed3_hard"),
    d("test", "test-21", "surface finishing",
      ["paint", "strip", "coat"],
      {"paint": "covered with a fresh layer of colour",
       "strip": "taken back to the bare surface",
       "coat": "given a protective finish"},
      ["wall", "door", "panel", "board", "frame"],
      ["paint", "strip", "coat"], "mixed4_mid5"),
    d("fit", "fit-19", "document marking",
      ["mark", "tag", "print"], None,
      ["notice", "memo", "sheet", "card", "form"],
      ["mark", "tag", "print"], "mixed_hedged",
      cues=REPLACEMENT_CUES["fit-19"]),
    d("validation", "val-12", "record action",
      ["note", "stamp", "copy"], None,
      ["record", "file", "page", "form", "dossier"],
      ["note", "stamp", "copy"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-12"]),
    d("fit", "fit-20", "notice fixing",
      ["clip", "pin", "tape"], None,
      ["notice", "memo", "sheet", "card", "form"],
      ["clip", "pin", "tape"], "mixed_hedged",
      cues=REPLACEMENT_CUES["fit-20"]),
    d("validation", "val-13", "filing action",
      ["record", "label", "sort"], None,
      ["folder", "binder", "page", "form", "card"],
      ["record", "label", "sort"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-13"]),
    d("fit", "fit-21", "paper handling",
      ["join", "tie", "show"], None,
      ["packet", "sleeve", "folder", "pouch", "binder"],
      ["join", "tie", "show"], "mixed_hedged",
      cues=REPLACEMENT_CUES["fit-21"]),
    d("validation", "val-14", "record handling",
      ["log", "seal", "code"], None,
      ["dossier", "folder", "page", "form", "card"],
      ["log", "seal", "code"], "indirect_all",
      cues=REPLACEMENT_CUES["val-14"]),
    d("fit", "fit-22", "file assembly",
      ["connect", "bundle", "display"], None,
      ["packet", "sleeve", "folder", "pouch", "binder"],
      ["connect", "bundle", "display"], "indirect_all",
      cues=REPLACEMENT_CUES["fit-22"]),
    d("validation", "val-15", "register action",
      ["register", "press", "index"], None,
      ["binder", "sheet", "packet", "envelope", "sleeve"],
      ["register", "press", "index"], "indirect_all",
      cues=REPLACEMENT_CUES["val-15"]),
    d("fit", "fit-23", "delivery handling",
      ["wrap", "load", "fold"], None,
      ["carton", "parcel", "crate", "box", "bale"],
      ["wrap", "load", "fold"], "mixed_hedged",
      cues=REPLACEMENT_CUES["fit-23"]),
    d("validation", "val-16", "document record",
      ["journal", "imprint", "list"], None,
      ["ledger", "binder", "dossier", "folder", "card"],
      ["journal", "imprint", "list"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-16"]),
    d("validation", "val-17", "bound record",
      ["diary", "emboss", "ledger"], None,
      ["memo", "folder", "page", "form", "card"],
      ["diary", "emboss", "ledger"], "indirect_all",
      cues=REPLACEMENT_CUES["val-17"]),
    d("validation", "val-18", "office record",
      ["memo", "brand", "roll"], None,
      ["folder", "dossier", "page", "form", "card"],
      ["memo", "brand", "roll"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-18"]),
    d("validation", "val-19", "office record",
      ["brief", "engrave", "roster"], None,
      ["file", "folder", "sheet", "card", "form"],
      ["brief", "engrave", "roster"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-19"]),
    d("validation", "val-20", "office record",
      ["minutes", "etch", "agenda"], None,
      ["dossier", "folder", "sheet", "card", "form"],
      ["minutes", "etch", "agenda"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-20"]),
    d("validation", "val-21", "office record",
      ["summary", "carve", "program"], None,
      ["binder", "folder", "sheet", "card", "form"],
      ["summary", "carve", "program"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-21"]),
    d("validation", "val-22", "office record",
      ["notes", "scratch", "directory"], None,
      ["dossier", "pouch", "envelope", "packet", "sleeve"],
      ["notes", "scratch", "directory"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-22"]),
    d("validation", "val-23", "office record",
      ["transcript", "scribe", "calendar"], None,
      ["folder", "binder", "page", "form", "card"],
      ["transcript", "scribe", "calendar"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-23"]),
    d("validation", "val-24", "office record",
      ["notebook", "score", "listing"], None,
      ["folder", "binder", "page", "form", "card"],
      ["notebook", "score", "listing"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-24"]),
    d("validation", "val-25", "office record",
      ["notepad", "chisel", "queue"], None,
      ["folder", "binder", "page", "form", "card"],
      ["notepad", "chisel", "queue"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-25"]),
    d("validation", "val-26", "office record",
      ["digest", "notch", "inventory"], None,
      ["folder", "binder", "page", "form", "card"],
      ["digest", "notch", "inventory"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-26"]),
    d("validation", "val-27", "office record",
      ["recap", "indent", "timetable"], None,
      ["folder", "binder", "page", "form", "card"],
      ["recap", "indent", "timetable"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-27"]),
    d("validation", "val-28", "office record",
      ["synopsis", "incise", "menu"], None,
      ["folder", "binder", "page", "form", "card"],
      ["synopsis", "incise", "menu"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-28"]),
    d("validation", "val-29", "office record",
      ["scrapbook", "gouge", "manifest"], None,
      ["folder", "binder", "page", "form", "card"],
      ["scrapbook", "gouge", "manifest"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-29"]),
    d("validation", "val-30", "office record",
      ["compendium", "inscribe", "rota"], None,
      ["folder", "binder", "page", "form", "card"],
      ["compendium", "inscribe", "rota"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-30"]),
    d("validation", "val-31", "office record",
      ["album", "grade", "docket"], None,
      ["folder", "binder", "page", "form", "card"],
      ["album", "grade", "docket"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-31"]),
    d("validation", "val-32", "office record",
      ["marginalia", "stencil", "chart"], None,
      ["folder", "binder", "page", "form", "card"],
      ["marginalia", "stencil", "chart"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-32"]),
    d("validation", "val-33", "office record",
      ["rundown", "stipple", "tally"], None,
      ["folder", "binder", "page", "form", "card"],
      ["rundown", "stipple", "tally"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-33"]),
    d("validation", "val-34", "office record",
      ["abstract", "prick", "slate"], None,
      ["folder", "binder", "page", "form", "card"],
      ["abstract", "prick", "slate"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-34"]),
    d("validation", "val-35", "office record",
      ["overview", "nick", "panel"], None,
      ["folder", "binder", "page", "form", "card"],
      ["overview", "nick", "panel"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-35"]),
    d("validation", "val-36", "office record",
      ["dossier", "punch", "board"], None,
      ["folder", "binder", "page", "form", "card"],
      ["dossier", "punch", "board"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-36"]),
    d("validation", "val-37", "office record",
      ["entry", "strike", "bill"], None,
      ["folder", "binder", "page", "form", "card"],
      ["entry", "strike", "bill"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-37"]),
    d("validation", "val-38", "office record",
      ["folder", "rivet", "portfolio"], None,
      ["folder", "binder", "page", "form", "card"],
      ["folder", "rivet", "portfolio"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-38"]),
    d("validation", "val-39", "office record",
      ["document", "pierce", "sheet"], None,
      ["folder", "binder", "page", "form", "card"],
      ["document", "pierce", "sheet"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-39"]),
    d("validation", "val-40", "office record",
      ["outline", "groove", "lineup"], None,
      ["folder", "binder", "page", "form", "card"],
      ["outline", "groove", "lineup"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-40"]),
    d("validation", "val-41", "office record",
      ["briefing", "chase", "stack"], None,
      ["folder", "binder", "page", "form", "card"],
      ["briefing", "chase", "stack"], "mixed_hedged",
      cues=REPLACEMENT_CUES["val-41"]),
]


def _norm_text(text: str) -> str:
    n = re.sub(r"[^a-z0-9 ]+", " ", text.lower())
    n = re.sub(r"\s+", " ", n).strip()
    return re.sub(r"\s*case \d+\s*$", "", n).strip()


def _subjects(domain: dict) -> list:
    out = [f"the {mod} {obj}" for mod in MODIFIERS for obj in domain["objects"]]
    if len(out) != len(MODIFIERS) * len(domain["objects"]) or len(set(out)) != len(out):
        raise SystemExit(f"{domain['id']}: subject phrases are not distinct")
    return out


def _texts(domain: dict) -> dict:
    """Return {label: [corpus_per_label + pilot_per_label distinct row texts]}."""
    labels = domain["labels"]
    priority = domain["priority"]
    cues = domain["cues"]
    subjects = _subjects(domain)
    cfg = DIFFICULTY[domain["difficulty"]]
    corpus_per_label = CORPUS_PER_LABEL[domain["section"]]
    total = corpus_per_label + PILOT_PER_LABEL
    out = {lab: [] for lab in labels}
    for lab in labels:
        rank = priority.index(lab)
        for i in range(total):
            subject = subjects[i % len(subjects)]
            obj = domain["objects"][i % len(domain["objects"])]
            pattern = PATTERNS[(i // len(subjects)) % len(PATTERNS)]
            if i % cfg["weak_mod"] == 0:
                cue = cues[lab][4 + (i % 2)]
            elif "cue_slots" in cfg:
                slots = cfg["cue_slots"]
                cue = cues[lab][slots[(i // len(subjects) + i) % len(slots)]]
            else:
                cue = cues[lab][(i // len(subjects) + i) % 4]
            text = pattern.format(subject=subject, cue=cue)
            if "mixed_rank_only" in cfg:
                mixed = ((i % cfg["mixed_mod"] == 0)
                         and rank in cfg["mixed_rank_only"])
            else:
                mixed = (i % cfg["mixed_mod"] == 0) and (cfg["mixed_all"] or rank < 2)
            if mixed:
                if cfg["mixed_all"]:
                    others = [x for x in priority if x != lab]
                    secondary = others[(i // cfg["mixed_mod"]) % len(others)]
                elif rank == 1:
                    secondary = priority[rank + 1]
                else:
                    secondary = priority[1 + (i // len(subjects)) % 2]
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
        raise SystemExit(f"{domain['id']}: G7 requires exactly 3 distinct labels")
    if len({lab[0] for lab in labels}) != 3:
        raise SystemExit(f"{domain['id']}: Q1 Option A requires pairwise-distinct first characters")
    texts = _texts(domain)
    corpus_per_label = CORPUS_PER_LABEL[domain["section"]]
    rows, pilot = [], []
    for lab in labels:
        for i, text in enumerate(texts[lab][:corpus_per_label], start=1):
            rows.append({"id": f"{lab}-r{i:03d}", "text": text, "gold": lab})
        for i, text in enumerate(texts[lab][corpus_per_label:corpus_per_label + PILOT_PER_LABEL], start=1):
            pilot.append({"id": f"{lab}-p{i:03d}", "text": text, "gold": lab})
    if len(rows) != 3 * corpus_per_label or len(pilot) != PILOT_ROWS:
        raise SystemExit(f"{domain['id']}: expected {3 * corpus_per_label} corpus + {PILOT_ROWS} pilot rows")
    difficulty_note = DIFFICULTY_NOTES[domain["difficulty"]]
    if "set_index" in domain:
        index = domain["set_index"] - 300
    else:
        index = [x["id"] for x in DOMAINS].index(domain["id"])
    return {
        "set_id": domain["id"],
        "set_index": 300 + index,
        "labels": labels,
        "rows": rows,
        "pilot_rows": pilot,
        "guide_examples": _guide_examples(domain),
        "policy_text": ("Gold is the action the sender most directly requests. Priority when signals "
                        "overlap: " + " > ".join(domain["priority"]) + ". Neutral context clauses "
                        "do not change the gold label."),
        "population": f"synthetic {domain['topic']} text (G7 candidate {domain['id']})",
        "population_note": (f"synthetic {domain['topic']} text (G7 candidate {domain['id']}); "
                            f"{difficulty_note}; agent-assisted authored under owner ratification; "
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
        "attested_on": "2026-12-22",
        "authored_on": "2026-12-22",
        "_note": ("Agent-assisted authored rows under the ratified G7 card; synthetic single-author "
                  "ceiling declared. Generated by calibration/g7_authoring.py; no model output "
                  "was consulted for these rows."),
    }


def _validate_pool(specs: list, domains: list, *, initial: bool) -> None:
    labels, seen_text = {}, {}
    by_section = {}
    for spec, domain in zip(specs, domains):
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
    if initial:
        if len(by_section.get("test", [])) < 14:
            raise SystemExit("G7 test candidate pool must have at least 14 candidates for 10 slots")
        if len(by_section.get("fit", [])) < 9:
            raise SystemExit("G7 fit candidate pool must have at least 9 candidates for 6 slots")
        if len(by_section.get("validation", [])) < 6:
            raise SystemExit("G7 validation candidate pool needs at least 6 candidates for 3 slots")
        fit_modes = {d["difficulty"] for d in by_section.get("fit", [])}
        for needed in ("easy", "clear", "moderate", "hard"):
            if needed not in fit_modes:
                raise SystemExit(f"G7 fit pool lacks a {needed!r} candidate")
        val_modes = {d["difficulty"] for d in by_section.get("validation", [])}
        if "clear" not in val_modes:
            raise SystemExit("G7 validation pool needs at least one V-easy target (clear)")
        if not any(m.startswith("mixed4") or m.startswith("mixed3") for m in val_modes):
            raise SystemExit("G7 validation pool needs at least one V-confident-mid target")
        if not any(m.startswith("mixed_hedged") or m == "mixed_indirect" for m in val_modes):
            raise SystemExit("G7 validation pool needs at least one V-mixed target")


def build_all() -> list:
    candidates = [build_candidate(domain) for domain in DOMAINS]
    _validate_pool(candidates, DOMAINS, initial=True)
    return candidates


def build_replacements() -> list:
    """Fresh replacement candidates, globally disjoint from the initial pool and each other."""
    fresh_domains = []
    for i, domain in enumerate(REPLACEMENT_DOMAINS):
        enriched = dict(domain, set_index=400 + i)
        fresh_domains.append(enriched)
    candidates = [build_candidate(domain) for domain in fresh_domains]
    initial = build_all()
    for spec in initial + candidates:
        for lab in spec["labels"]:
            if lab in SUPPORT_LABELS:
                raise SystemExit(f"label {lab!r} collides with the support corpus vocabulary")
    all_specs = initial + candidates
    all_domains = list(DOMAINS) + fresh_domains
    _validate_pool(all_specs, all_domains, initial=False)
    return candidates


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="G7 candidate authoring generator (RATIFIED)")
    ap.add_argument("--check", action="store_true", help="verify only, write nothing")
    ap.add_argument("--replacements", action="store_true",
                    help="write/verify fresh replacement candidates instead of the initial pool")
    args = ap.parse_args(argv)
    if args.replacements:
        candidates = build_replacements()
        domains = [dict(domain, set_index=400 + i)
                   for i, domain in enumerate(REPLACEMENT_DOMAINS)]
        label = "replacements"
    else:
        candidates = build_all()
        domains = list(DOMAINS)
        label = "initial"
    if args.check:
        print(f"g7-authoring: OK -- {len(candidates)} {label} candidates, "
              f"{sum(len(c['rows']) for c in candidates)} corpus rows + "
              f"{sum(len(c['pilot_rows']) for c in candidates)} pilot rows")
        return 0
    for spec, domain in zip(candidates, domains):
        out_dir = G7 / domain["section"] / spec["set_id"]
        out_dir.mkdir(parents=True, exist_ok=True)
        out = out_dir / "authoring.json"
        out.write_text(json.dumps(spec, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")
    print(f"{label} candidates: {len(candidates)} | corpus rows: "
          f"{sum(len(c['rows']) for c in candidates)} | pilot rows: "
          f"{sum(len(c['pilot_rows']) for c in candidates)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
