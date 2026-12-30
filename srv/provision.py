"""Provision tenant/platform API keys against Postgres (M2->M3).

The plaintext key is printed exactly once — only its SHA-256 hash is
stored. There is no HTTP endpoint for key creation; provisioning is an
ops action done against the database directly.

Usage:
    python -m srv.provision --dsn "postgresql://..." \
        --tenant demo-tenant --label "pilot integration"
    python -m srv.provision --dsn "postgresql://..." \
        --scope platform --label "proposal admin"
    python -m srv.provision --dsn "postgresql://..." --revoke key_abc123
"""
import argparse
import os
from datetime import UTC, datetime
from pathlib import Path

from src.schemas import Tenant
from srv.users import mint_user, valid_username


def main() -> None:
    parser = argparse.ArgumentParser(description="redline API key provisioning")
    parser.add_argument(
        "--dsn",
        default=os.environ.get("REDLINE_DSN"),
        help="Postgres DSN (env: REDLINE_DSN)",
    )
    parser.add_argument("--tenant", help="tenant id the key is bound to")
    parser.add_argument("--label", default="", help="human-readable key label")
    parser.add_argument(
        "--scope",
        choices=["tenant", "platform"],
        default="tenant",
    )
    parser.add_argument(
        "--revoke",
        metavar="KEY_ID",
        help="revoke an existing key by id instead of minting",
    )
    parser.add_argument(
        "--init-db",
        action="store_true",
        help="apply db/schema.sql (idempotent) before provisioning",
    )
    parser.add_argument(
        "--user",
        metavar="USERNAME",
        help="also create a recruiter account (needs --tenant,"
        " --display-name, --password)",
    )
    parser.add_argument("--display-name", default="", help="for --user")
    parser.add_argument("--password", default="", help="for --user")
    args = parser.parse_args()
    if not args.dsn:
        parser.error("--dsn or REDLINE_DSN is required")

    # psycopg-gated imports: this module only runs on the postgres path
    from srv.auth import mint_api_key
    from srv.pgstore import connect

    store = connect(args.dsn)
    if args.init_db:
        schema = (
            Path(__file__).resolve().parent.parent / "db" / "schema.sql"
        )
        store.apply_schema(schema.read_text())

    if args.revoke:
        ok = store.revoke_api_key(
            args.revoke, datetime.now(UTC).isoformat()
        )
        print(f"revoked {args.revoke}" if ok
              else f"no active key {args.revoke}")
        return

    if args.scope == "tenant" and not args.tenant:
        parser.error("--tenant is required for tenant-scope keys")

    if args.scope == "tenant":
        # the api_keys FK needs the org row — create it idempotently
        slug = "".join(
            c.lower() if c.isalnum() else "-" for c in args.tenant
        ).strip("-")
        store.put_tenant(
            Tenant(
                id=args.tenant,
                slug=slug or args.tenant,
                display_name=args.tenant,
                created_at=datetime.now(UTC).isoformat(),
            )
        )

    plaintext, key = mint_api_key(
        tenant_id=args.tenant or "",
        label=args.label or f"{args.scope} key",
        created_at=datetime.now(UTC).isoformat(),
        scope=args.scope,
    )
    store.put_api_key(key)
    print(f"provisioned {key.scope} key {key.id}"
          f" (tenant: {key.tenant_id or '-'})")
    print(f"key: {plaintext}")
    print("store this now — only the hash is persisted")

    if args.user:
        if args.scope != "tenant":
            parser.error("--user needs a tenant-scope key/tenant")
        if not valid_username(args.user):
            parser.error(f"invalid username {args.user!r}")
        if len(args.password) < 10:
            parser.error("--password must be at least 10 chars")
        if store.get_user(args.user) is not None:
            print(f"user {args.user} already exists — skipped")
        else:
            store.put_user(
                mint_user(
                    args.tenant,
                    args.user,
                    args.display_name or args.user,
                    args.password,
                    datetime.now(UTC).isoformat(),
                )
            )
            print(f"created recruiter user {args.user}"
                  f" (tenant: {args.tenant})")


if __name__ == "__main__":
    main()
