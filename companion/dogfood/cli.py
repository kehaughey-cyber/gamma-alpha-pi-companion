"""Provider-neutral local CLI. Personal text is never printed by storage commands."""

import argparse
import json
import sys

from . import __version__
from .catalog import CatalogError, load_catalog
from .assessment import execute_file, read_assessment
from .models import ValidationError
from .render import render_coin, open_coin
from .runtime import context_info, RuntimeContractError
from .storage import Store, StorageError, decode
from .progression import corpus_info


def parser():
    result = argparse.ArgumentParser(description="GAP companion alpha: shared local tools")
    result.add_argument("--version", action="version", version=__version__)
    result.add_argument("--state-dir", help="absolute private directory; overrides GAP_STATE_DIR")
    commands = result.add_subparsers(dest="command", required=True)
    catalog = commands.add_parser("catalog")
    catalog.add_argument("--aspect", help="canonical aspect ID; prints that trait's NTI 1-to-10 ladder")
    for name in ("init", "status", "doctor", "backup"):
        commands.add_parser(name)
    context = commands.add_parser("context", help="shared capabilities and minimal resume context")
    context.add_argument("--no-state", action="store_true", help="check installed instructions without opening personal state")
    recover = commands.add_parser("recover")
    recover.add_argument("--discard-tail", action="store_true", help="preserve incomplete tail privately, then remove it from the log")
    recover.add_argument("--release-lock", metavar="TOKEN", help="release only a proven-dead local owner's lock")
    recover.add_argument("--finish-restore", action="store_true")
    restore = commands.add_parser("restore")
    restore.add_argument("--from", dest="source", required=True, help="absolute backup ZIP path")
    restore.add_argument("--to", dest="target", help="absolute empty private target directory")
    restore.add_argument("--replace-live", action="store_true", help="back up and overlay the selected initialized target")
    coin = commands.add_parser("coin")
    coin_actions = coin.add_subparsers(dest="operation", required=True)
    coin_actions.add_parser("render", help="render a private offline coin snapshot")
    coin_actions.add_parser("open", help="open the last rendered coin in the default browser")
    corpus = commands.add_parser('corpus')
    operations = corpus.add_subparsers(dest='operation', required=True)
    operations.add_parser('next', help='read-only current section and source review report')
    read = operations.add_parser('read', help='explicit source and relevant saved reflection read')
    read.add_argument('--section', help='stable section ID; defaults to next saved section')
    for name in ('checkpoint', 'complete', 'authorize'):
        operations.add_parser(name).add_argument('--input', required=True)
    devnote = commands.add_parser("dev-note", help="private developer feedback; never touches brother state")
    devnote_ops = devnote.add_subparsers(dest="operation", required=True)
    devnote_ops.add_parser("list", help="read the private feedback log for review")
    devnote_ops.add_parser("add", help="capture one private dev note").add_argument("--input", required=True)
    devnote_ops.add_parser("publish", help="append a sanitized observation to committed DEVLOG.md").add_argument("--input", required=True)
    anchor = commands.add_parser("anchor", help="record an I AM statement privately, in his own words")
    anchor_ops = anchor.add_subparsers(dest="operation", required=True)
    anchor_ops.add_parser("list", help="list anchor metadata; statement text stays in iam/i-am.md")
    anchor_ops.add_parser("save", help="record one I AM statement to the private iam/i-am.md").add_argument("--input", required=True)
    handoff = commands.add_parser("handoff", help="write the private resume digest and next-session launch prompt")
    handoff_ops = handoff.add_subparsers(dest="operation", required=True)
    handoff_ops.add_parser("status", help="digest/checkpoint metadata; never prints thread text")
    handoff_ops.add_parser("write", help="write handoff/latest.md and a dated copy from saved state and the thread").add_argument("--input", required=True)
    cadence = commands.add_parser("cadence", help="read-only movement report: contact, rhythm, what landed, stalls")
    cadence_ops = cadence.add_subparsers(dest="operation", required=True)
    cadence_ops.add_parser("read", help="compute the movement report from the event log").add_argument("--now", help="override the reference time (ISO-8601 Z); for testing")
    for family, actions in (("session", ("open", "resume", "close")),
                            ("assessment", ("save", "read")), ("discovery", ("confirm",))):
        group = commands.add_parser(family)
        subcommands = group.add_subparsers(dest="operation", required=True)
        for action in actions:
            command = subcommands.add_parser(action)
            if action == "read":
                command.add_argument("--aspect", required=True, help="canonical aspect ID; explicitly returns personal answers")
            else:
                command.add_argument("--input", required=True, help="private relative pending/*.json request")
    return result


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "catalog":
            if args.aspect:
                from .catalog import aspect_ladder
                print(json.dumps(aspect_ladder(args.aspect), ensure_ascii=True, sort_keys=True))
                return 0
            for aspect in load_catalog()["aspects"]:
                aliases = aspect.get("aliases") or []
                alias_text = f" | aliases: {', '.join(aliases)}" if aliases else ""
                print(f"{aspect['id']} | {aspect['tenet']} | {aspect['subject']} | {aspect['label']}{alias_text}")
            return 0
        if args.command == "context" and args.no_state:
            print(json.dumps(context_info(), ensure_ascii=True, sort_keys=True))
            return 0
        store = Store(args.target if args.command == "restore" and args.target else args.state_dir)
        if args.command == "init":
            output = store.initialize()
        elif args.command == "status":
            output = store.summary(store.load())
        elif args.command == "doctor":
            output = store.doctor()
        elif args.command == "backup":
            output = store.backup()
        elif args.command == "restore":
            output = store.restore(args.source, replace_live=args.replace_live)
        elif args.command == "coin":
            output = render_coin(store) if args.operation == "render" else open_coin(store)
        elif args.command == "context":
            output = context_info(store.load())
        elif args.command == 'corpus' and args.operation in ('next', 'read'):
            output = corpus_info(store, getattr(args, 'section', None), args.operation == 'read')
        elif args.command in ("session", "assessment", "discovery", "corpus"):
            if args.command == "assessment" and args.operation == "read":
                output = read_assessment(store, args.aspect)
            else:
                output = execute_file(store, f"{args.command}.{args.operation}", args.input)
        elif args.command == "dev-note":
            from .feedback import capture, publish, entries
            if args.operation == "list":
                output = entries(store)
            else:
                target = store.path(args.input)
                if not args.input.startswith("pending/") or target.suffix.lower() != ".json":
                    raise StorageError("Command input must be a relative pending/*.json file")
                raw = decode(target.read_bytes())
                output = capture(store, raw) if args.operation == "add" else publish(raw)
        elif args.command == "anchor":
            from .anchor import save, anchors
            if args.operation == "list":
                output = anchors(store)
            else:
                target = store.path(args.input)
                if not args.input.startswith("pending/") or target.suffix.lower() != ".json":
                    raise StorageError("Command input must be a relative pending/*.json file")
                output = save(store, decode(target.read_bytes()))
        elif args.command == "handoff":
            from .handoff import write, status
            if args.operation == "status":
                output = status(store)
            else:
                target = store.path(args.input)
                if not args.input.startswith("pending/") or target.suffix.lower() != ".json":
                    raise StorageError("Command input must be a relative pending/*.json file")
                output = write(store, decode(target.read_bytes()))
        elif args.command == "cadence":
            from .cadence import read as cadence_read
            output = cadence_read(store, getattr(args, "now", None))
        else:
            if args.release_lock:
                store.release_dead_lock(args.release_lock)
                output = {"lock_released": True}
                if args.discard_tail or args.finish_restore:
                    output.update(store.recover(args.discard_tail, args.finish_restore))
            else:
                output = store.recover(args.discard_tail, args.finish_restore)
        # JSON escapes preserve Unicode on Windows pipes regardless of console codepage.
        print(json.dumps(output, ensure_ascii=True, sort_keys=True))
        return 1 if output.get("error") or output.get("recovery_needed") or output.get("locked") else 0
    except (StorageError, ValidationError, CatalogError, RuntimeContractError) as exc:
        # Contract/storage exceptions are deliberately written without personal values.
        print(f"Companion: {exc}", file=sys.stderr)
        return 2
    except OSError:
        print("Companion: filesystem operation failed; inspect private paths and permissions", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
