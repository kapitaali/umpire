#!/usr/bin/env bash
# tools/run-ci.sh — local mirror of .github/workflows/ci.yml (same steps, same order).
#
# umpire's gates are all offline: no model, no llama-server, no network beyond the
# package installs the CI would do. The LIVE gates (harness/test_m1.py against the pinned
# server, the M2 live gate) are deliberately NOT here — they need a running llama-server and
# belong to a capture session, not to CI.
#
# Usage: bash tools/run-ci.sh
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PY="${UMPIRE_PY:-python3}"
log() { printf '[umpire-ci] %s\n' "$*"; }

log "gate 1/3: ledger conformance — fixtures"
"$PY" spec/validate_ledger.py \
  fixtures/intent-router.ledger.jsonl fixtures/intent-router.records.jsonl \
  fixtures/support-triage.ledger.jsonl fixtures/support-triage.records.jsonl \
  fixtures/ab-demo.ledger.jsonl fixtures/ab-demo.records.jsonl \
  fixtures/live-demo.ledger.jsonl fixtures/live-demo.records.jsonl

log "gate 1/3: page-table roundtrip — every fixture baseline"
for n in ab-demo intent-router live-demo support-triage; do
  "$PY" spec/validate_ledger.py --replay "fixtures/$n.ledger.jsonl" \
    "fixtures/$n.records.jsonl" "fixtures/$n.page-table.json" >/dev/null
  printf '  roundtrip %-15s BYTE-IDENTICAL\n' "$n"
done

log "gate 1/3: calibration corpora (v2 + v3, raw and calibrated records)"
"$PY" spec/validate_ledger.py calibration/corpus.ledger.jsonl calibration/corpus.records.jsonl >/dev/null
"$PY" spec/validate_ledger.py calibration/corpus.ledger.jsonl calibration/corpus.calibrated.records.jsonl >/dev/null
"$PY" spec/validate_ledger.py calibration/corpus-v3.ledger.jsonl calibration/corpus-v3.records.jsonl >/dev/null
"$PY" spec/validate_ledger.py calibration/corpus-v3.ledger.jsonl calibration/corpus-v3.calibrated.records.jsonl >/dev/null
printf '  corpora: v2 raw+calibrated, v3 raw+calibrated — PASS\n'

log "gate 1/3: calibration checksums"
# the checksum files list repo-root-relative paths — verify from the root
sha256sum -c calibration/checksums.sha256 >/dev/null
sha256sum -c calibration/checksums-v2.sha256 >/dev/null
sha256sum -c calibration/checksums-v3.sha256 >/dev/null
printf '  checksums: v1 + v2 + v3 families OK\n'

log "gate 2/3: unit suites"
"$PY" -m unittest mcp_server_test.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_calibration.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_make_corpus_g3.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_make_corpus_g4.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g5_screen.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g5_roster.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g5_authoring.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_make_corpus_g5.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g6_screen.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g6_roster.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g6_authoring.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_make_corpus_g6.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g7_offline_bakeoff.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g7_screen.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g7_roster.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_g7_authoring.py 2>&1 | tail -3
"$PY" -m unittest calibration/test_make_corpus_g7.py 2>&1 | tail -3
"$PY" -m unittest discover -s spec -p 'test_g3_eval.py' 2>&1 | tail -3
"$PY" -m unittest discover -s spec -p 'test_g4_eval.py' 2>&1 | tail -3
"$PY" -m unittest discover -s spec -p 'test_g5_eval.py' 2>&1 | tail -3
"$PY" -m unittest discover -s spec -p 'test_g6_eval.py' 2>&1 | tail -3
"$PY" -m unittest discover -s spec -p 'test_g7_eval.py' 2>&1 | tail -3
"$PY" -m unittest harness/test_replay_audit.py 2>&1 | tail -3
"$PY" -m unittest tools/install_pins_test.py 2>&1 | tail -3

log "gate 2/3: page-table determinism (committed hash table, this environment)"
"$PY" spec/determinism.py check 2>&1 | tail -2

log "gate 2/3: calibration precision (absolute ECE/Brier with bootstrap CIs)"
"$PY" spec/calibration_ci.py check calibration/cal-precision-v3.json 2>&1 | tail -1

log "gate 2/3: transfer verdict (W9 label-set arms, drift-checked)"
"$PY" spec/transfer_eval.py check calibration/transfer/verdict.json 2>&1 | tail -1
if [ -f calibration/g3/verdict.json ]; then
  "$PY" spec/g3_eval.py check calibration/g3/verdict.json 2>&1 | tail -1
else
  echo "g3 verdict: not run yet - skipped"
fi
if [ -f calibration/g4/verdict.json ]; then
  "$PY" spec/g4_eval.py check calibration/g4/verdict.json 2>&1 | tail -1
else
  echo "g4 verdict: not run yet - skipped"
fi
if [ -f calibration/g5/verdict.json ]; then
  "$PY" spec/g5_eval.py check calibration/g5/verdict.json 2>&1 | tail -1
else
  echo "g5 verdict: not run yet - skipped"
fi
if [ -f calibration/g5/roster.json ]; then
  "$PY" calibration/g5_roster.py check calibration/g5/roster.json 2>&1 | tail -1
else
  echo "g5 roster: not selected yet - skipped"
fi
if [ -f calibration/g6/verdict.json ]; then
  "$PY" spec/g6_eval.py check calibration/g6/verdict.json 2>&1 | tail -1
else
  echo "g6 verdict: not run yet - skipped"
fi
if [ -f calibration/g6/roster.json ]; then
  "$PY" calibration/g6_roster.py check calibration/g6/roster.json 2>&1 | tail -1
else
  echo "g6 roster: not selected yet - skipped"
fi
if [ -f calibration/g7/verdict.json ]; then
  "$PY" spec/g7_eval.py check calibration/g7/verdict.json 2>&1 | tail -1
else
  echo "g7 verdict: not run yet - skipped"
fi
if [ -f calibration/g7/roster.json ]; then
  "$PY" calibration/g7_roster.py check calibration/g7/roster.json 2>&1 | tail -1
else
  echo "g7 roster: not selected yet - skipped"
fi

log "gate 2/3: packaging invariants (stdlib-only offline gates)"
"$PY" spec/test_packaging.py 2>&1 | tail -3

log "gate 3/3: hub regen byte-identity"
bash spec/build_hub.sh check 2>&1 | tail -1

log "ALL GATES GREEN"
