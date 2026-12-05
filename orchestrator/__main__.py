import argparse
from dataclasses import replace
import hashlib
import hmac
import json
import os
from pathlib import Path
import stat
import sys
import tempfile

from .core import OfflineProvider, Policy, Task, choice, integer, run, verified_note_fields


MAX_JSON_BYTES = 64 * 1024


def read_limited(path):
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("Expected a regular JSON file")
        raw = stream.read(MAX_JSON_BYTES + 1)
    if len(raw) > MAX_JSON_BYTES:
        raise ValueError("JSON file exceeds 64 KiB")
    return raw


def unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError("Duplicate JSON field")
        value[key] = item
    return value


def parse_json(raw):
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object)
    except (UnicodeError, RecursionError, ValueError) as error:
        raise ValueError("Expected a UTF-8 JSON file with unique keys") from error


def write_new(path, contents):
    # 完成済みのファイルだけを公開し、既存のパスは上書きしない。
    published = False
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(contents)
            stream.close()
            os.link(temporary, path)
            published = True
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                if published:
                    print("warning: output was written but temporary cleanup failed", file=sys.stderr)


def render_note(report, digest):
    locale, title, lines = verified_note_fields(report)
    heading = "リリースノート" if locale == "ja" else "Release notes"
    source = "確認したレポートのSHA-256" if locale == "ja" else "Reviewed report SHA-256"
    # 入力文字列をコードブロックに入れ、リンクやHTMLとして解釈させない。
    contents = "\n".join(f"    {line}" for line in (title, *lines))
    return f"# {heading}\n\n{contents}\n\n{source}\n\n    {digest}\n"


def cli(argv=None):
    parser = argparse.ArgumentParser(description="Run a local release-note workflow.")
    commands = parser.add_subparsers(dest="command", required=True)
    runner = commands.add_parser("run")
    runner.add_argument("--task", type=Path, required=True)
    runner.add_argument("--config", type=Path, required=True)
    runner.add_argument("--out", type=Path, required=True)
    runner.add_argument("--simulate-unavailable", metavar="MODEL")
    for command in ("preview-note", "export-note"):
        note = commands.add_parser(command)
        note.add_argument("--report", type=Path, required=True)
        if command == "export-note":
            note.add_argument("--approve-sha256", required=True)
            note.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    try:
        if args.command == "run":
            task = Task.parse(parse_json(read_limited(args.task)))
            policy = Policy.parse(parse_json(read_limited(args.config)))
            limit = os.environ.get("ORCHESTRATOR_MAX_CREDITS")
            if limit is not None:
                if not limit.isascii() or not limit.isdecimal() or not 1 <= len(limit) <= 4:
                    raise ValueError("ORCHESTRATOR_MAX_CREDITS must be between 1 and 1000")
                policy = replace(policy, budget=min(policy.budget, integer(int(limit), 1000)))
            if args.simulate_unavailable is not None:
                choice(args.simulate_unavailable, {model.name for model in policy.models})
            report = run(task, policy, OfflineProvider(args.simulate_unavailable))
            data = json.dumps(report, ensure_ascii=False, indent=2) + "\n"
            write_new(args.out, data.encode("utf-8"))
            print(f'{report["status"]} ({report["reason"]}) · {report["credits_used"]}/{policy.budget} credits')
            return 0 if report["status"] == "verified" else 2

        raw = read_limited(args.report)
        digest = hashlib.sha256(raw).hexdigest()
        if args.command == "export-note" and not hmac.compare_digest(
            digest.encode("ascii"), args.approve_sha256.encode("utf-8")
        ):
            raise ValueError("Report digest differs from the approved SHA-256")
        note = render_note(parse_json(raw), digest)
        if args.command == "preview-note":
            print(note, end="")
        else:
            write_new(args.out, note.encode("utf-8"))
        return 0
    except FileExistsError:
        print("error: output already exists", file=sys.stderr)
    except (OSError, UnicodeError):
        print("error: could not read or write the requested file", file=sys.stderr)
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(cli())
