"""caselens sync | fetch | pack | serve | mcp | ask"""

import argparse
import json
import logging

from . import config


def main() -> None:
    p = argparse.ArgumentParser(prog="caselens", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync", help="fetch new and changed merger cases from GOV.UK")
    s.add_argument("--from", dest="opened_from", default="2024-01-01", help="cases opened on or after this date")
    s.add_argument("--limit", type=int)
    sub.add_parser("fetch", help="download the published index")
    k = sub.add_parser("pack", help="check the index and compress it for publishing")
    k.add_argument("--cases-before", type=int, default=0)
    sub.add_parser("model", help="download the embedding model")
    v = sub.add_parser("serve", help="web app, JSON API and MCP over HTTP")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8000)
    sub.add_parser("mcp", help="MCP server over stdio, for Claude Desktop or Claude Code")
    a = sub.add_parser("ask", help="ask one question from the terminal")
    a.add_argument("question")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)

    if args.cmd == "sync":
        from . import store
        from .govuk import GovUk
        from .ingest import sync

        stats = sync(store.connect(config.DB_PATH), GovUk(), args.opened_from, args.limit)
        print(json.dumps(stats, indent=2))
        if stats["seen"] == 0:
            raise SystemExit("GOV.UK returned no cases; the index was left as it was")
    elif args.cmd == "fetch":
        from .release import fetch

        fetch()
    elif args.cmd == "pack":
        from .release import check, pack

        check(config.DB_PATH, args.cases_before)
        print(pack())
    elif args.cmd == "model":
        from .embed import download

        download()
    elif args.cmd == "serve":
        import uvicorn

        uvicorn.run("caselens.api:app", host=args.host, port=args.port, proxy_headers=True)
    elif args.cmd == "mcp":
        from .mcp_server import mcp

        logging.getLogger().setLevel(logging.WARNING)
        mcp.run("stdio")
    elif args.cmd == "ask":
        from .answer import answer
        from .search import Index

        print(json.dumps(answer(Index(), args.question), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
