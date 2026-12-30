"""Seed the flawed-proposal library for a self-hosted install (M2->M3).

Idempotent — re-running skips proposals already registered with
identical content. Seeds the synthetic benchmark pack
(``benchmarks/corpus.py``) plus the pilot library (``srv/library.py``);
every artifact is tagged ``ResultTag.SYNTHETIC`` per
docs/evaluation/EVALUATION_METHODOLOGY.md.
Real production libraries register via ``POST /v1/proposals`` with a
platform-scope key — this script exists so a fresh install has a usable
library out of the box.

    python -m srv.seed_library --dsn "postgresql://..."
"""
import argparse
import os
from datetime import UTC, datetime

from benchmarks.corpus import proposals as corpus_proposals
from srv.library import proposals as library_proposals


def main() -> None:
    parser = argparse.ArgumentParser(description="seed the proposal library")
    parser.add_argument(
        "--dsn",
        default=os.environ.get("REDLINE_DSN"),
        help="Postgres DSN (env: REDLINE_DSN)",
    )
    args = parser.parse_args()
    if not args.dsn:
        parser.error("--dsn or REDLINE_DSN is required")

    # psycopg-gated imports: this module only runs on the postgres path
    from src.engine import Engine
    from srv.pgstore import connect

    store = connect(args.dsn)
    state = store.load_state()
    engine = Engine()
    engine.hydrate(
        proposals=state.proposals,
        assessments=state.assessments,
        submissions=state.submissions,
        reports=state.reports,
        audit_events=state.audit_events,
    )

    at = datetime.now(UTC).isoformat()
    seeded = 0
    for prop in (*corpus_proposals(), *library_proposals()):
        if prop.id in engine.proposals:
            continue
        since = len(engine.audit)
        engine.register_proposal(prop, at=at, actor="install.seed")
        store.append_audit(tuple(list(engine.audit)[since:]))
        store.put_proposal(prop)
        seeded += 1
        print(f"seeded {prop.id} — {prop.title}")
    print(f"done — {seeded} new, "
          f"{len(engine.proposals)} proposals in library")


if __name__ == "__main__":
    main()
