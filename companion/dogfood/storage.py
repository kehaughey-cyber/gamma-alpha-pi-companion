"""Single-writer, local transaction storage. All personal IO stays under a private root.

A complete flushed JSONL transaction is the commit point. Immutable genesis plus
the transaction history rebuild snapshots and record/event views. This is local
process coordination, not a distributed lock across synchronized computers.
"""

from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import socket
import subprocess
import time
import zipfile
from uuid import UUID, uuid4, uuid5

from .catalog import PACKAGE_ROOT, REPO_ROOT
from .models import ValidationError, new_state, validate_state, validate_transaction

WINDOWS_REPLACE_RETRY = os.name == "nt"
REPLACE_DELAYS = (0.025, 0.05, 0.1, 0.2)

class StorageError(ValueError):
    pass


class LockedError(StorageError):
    pass


class RecoveryRequired(StorageError):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


def decode(data):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise StorageError("Duplicate JSON key in stored data")
            result[key] = value
        return result
    try:
        return json.loads(data, object_pairs_hook=pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(StorageError("Non-finite JSON number")))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise StorageError("Invalid stored JSON; original bytes retained") from exc


def safe_relative(name):
    if not isinstance(name, str) or not name or any(c in name for c in '\\:<>"|?*') or any(ord(c) < 32 for c in name):
        raise StorageError("Invalid private relative path")
    path = PurePosixPath(name)
    if path.is_absolute() or path.as_posix() != name or any(
        part in {".", ".."} or part.endswith((".", " ")) or
        re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part)
        for part in path.parts
    ):
        raise StorageError("Unsafe private relative path")
    return path


def _links(path):
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def verify_root(root):
    root = Path(root).expanduser()
    if not root.is_absolute():
        raise StorageError("State directory must be absolute")
    for ancestor in (root, *root.parents):
        if _links(ancestor):
            raise StorageError("State directory must not traverse a symlink or junction")
    root = root.resolve()
    if root.exists() and not root.is_dir():
        raise StorageError("State directory is not a directory")
    if root == REPO_ROOT or root in REPO_ROOT.parents:
        raise StorageError("State directory cannot contain the public repository")
    if root.is_relative_to(REPO_ROOT):
        rel = root.relative_to(REPO_ROOT).as_posix()
        try:
            ignored = subprocess.run(["git", "check-ignore", "-q", "--", f"{rel}/privacy-probe"],
                                     cwd=REPO_ROOT, capture_output=True, check=False)
            tracked = subprocess.run(["git", "ls-files", "-z", "--", rel], cwd=REPO_ROOT,
                                     capture_output=True, check=True)
        except (OSError, subprocess.CalledProcessError) as exc:
            raise StorageError("Cannot verify private directory Git protection") from exc
        if ignored.returncode != 0 or tracked.stdout:
            raise StorageError("State directory must be ignored and contain no tracked files")
    return root


def resolve_root(explicit=None):
    if explicit is not None:
        selected = explicit
    elif "GAP_STATE_DIR" in os.environ:
        selected = os.environ["GAP_STATE_DIR"]
    else:
        selected = str(PACKAGE_ROOT / "state")
    if not isinstance(selected, (str, Path)) or not str(selected).strip():
        raise StorageError("Configured state directory is empty")
    return verify_root(selected)


def process_alive(pid):
    """Conservative: permission/inspection failures mean unknown, never proven dead."""
    if type(pid) is not int or pid < 1:
        return None
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        kernel.CloseHandle.argtypes = [wintypes.HANDLE]
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return False if ctypes.get_last_error() == 87 else None
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                return None
            return code.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return None


class Store:
    def __init__(self, root=None):
        self.root = resolve_root(root)

    def path(self, name):
        relative = safe_relative(name)
        target = self.root.joinpath(*relative.parts)
        for part in (target, *target.parents):
            if part == self.root.parent:
                break
            if _links(part):
                raise StorageError("Private path traverses a symlink or junction")
        if not target.resolve().is_relative_to(self.root):
            raise StorageError("Private path escapes state root")
        return target

    def atomic_write(self, name, data):
        target = self.path(name)
        if target.is_file() and target.read_bytes() == data:
            return  # Reopening an already current view must not rewrite every record.
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary_name = f"{name}.{uuid4()}.tmp"
        temporary = self.path(temporary_name)
        try:
            with temporary.open("xb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            for attempt in range(len(REPLACE_DELAYS) + 1):
                try:
                    self.path(name)
                    os.replace(temporary, target)
                    break
                except PermissionError as exc:
                    if (not WINDOWS_REPLACE_RETRY or getattr(exc, "winerror", None) not in {5, 32, 33}
                            or attempt == len(REPLACE_DELAYS)):
                        raise
                    time.sleep(REPLACE_DELAYS[attempt])
        finally:
            temporary.unlink(missing_ok=True)

    @contextmanager
    def writer(self):
        verify_root(self.root)
        self.root.mkdir(parents=True, exist_ok=True)
        lock = self.path(".writer.lock")
        owner = {"pid": os.getpid(), "host": socket.gethostname(), "token": str(uuid4()), "created_at": utc_now()}
        try:
            with lock.open("xb") as stream:
                stream.write(encoded(owner))
                stream.flush()
                os.fsync(stream.fileno())
        except FileExistsError as exc:
            raise LockedError("Another writer or stale lock exists; run doctor") from exc
        try:
            yield
        finally:
            if lock.exists() and decode(lock.read_bytes()).get("token") == owner["token"]:
                lock.unlink()

    def release_dead_lock(self, token):
        lock = self.path(".writer.lock")
        owner = decode(lock.read_bytes())
        if (owner.get("token") != token or owner.get("host") != socket.gethostname()
                or process_alive(owner.get("pid")) is not False):
            raise LockedError("Cannot prove this lock belongs to a terminated local process")
        if decode(lock.read_bytes()) != owner:
            raise LockedError("Lock changed during inspection")
        lock.unlink()

    def _history(self, allow_tail=False, allow_restore=False):
        if self.path("restore-pending.zip").exists() and not allow_restore:
            raise RecoveryRequired("Interrupted restore: use recover --finish-restore")
        genesis_path = self.path("genesis.json")
        if not genesis_path.exists():
            raise StorageError("Instance is not initialized; run init")
        log = self.path("transactions.jsonl")
        if not log.exists():
            raise RecoveryRequired("Transaction history missing; do not recreate it from a snapshot")
        history = self._replay(genesis_path.read_bytes(), log.read_bytes(), allow_tail)
        snapshot_path = self.path("state.json")
        if snapshot_path.exists():
            try:
                snapshot = decode(snapshot_path.read_bytes())
            except StorageError:
                snapshot = None  # A corrupt derived view can be rebuilt from history.
            if isinstance(snapshot, dict):
                if "schema_version" in snapshot and snapshot["schema_version"] != history[0]["schema_version"]:
                    raise StorageError("Snapshot schema version differs; explicit migration/restore required")
                try:
                    validate_state(snapshot)
                except ValidationError:
                    snapshot = None
                if snapshot is not None and (snapshot["revision"] > history[0]["revision"]
                                              or snapshot["instance_id"] != history[0]["instance_id"]):
                    raise RecoveryRequired("Snapshot is ahead of or belongs to different history; inspect a backup")
        return history

    @staticmethod
    def _replay(genesis_bytes, data, allow_tail=False):
        state = validate_state(decode(genesis_bytes))
        if state["revision"] != 0 or state["records"]:
            raise StorageError("Genesis must be an empty revision-zero state")
        end = data.rfind(b"\n") + 1
        tail = data[end:]
        if tail and not allow_tail:
            raise RecoveryRequired("Incomplete trailing transaction; use recover --discard-tail")
        transactions, commands, event_ids, tx_ids, record_contents = [], set(), set(), set(), {}
        for line in data[:end].splitlines():
            tx = validate_transaction(decode(line))
            if tx["expected_revision"] != state["revision"] or tx["instance_id"] != state["instance_id"]:
                raise StorageError("Committed history has a broken revision/instance chain")
            if tx["command_id"] in commands or tx["id"] in tx_ids:
                raise StorageError("Duplicate committed command or transaction")
            for event in tx["events"]:
                if event["id"] in event_ids:
                    raise StorageError("Duplicate committed event")
                event_ids.add(event["id"])
            before = {record["id"]: record for record in state["records"]}
            after = {record["id"]: record for record in tx["state_after"]["records"]}
            paths = [record["path"].casefold() for record in after.values()]
            if len(paths) != len(set(paths)):
                raise StorageError("Record paths collide on Windows")
            for record in after.values():
                safe_relative(record["path"])
            if any(after.get(key) != descriptor for key, descriptor in before.items()):
                raise StorageError("Record descriptors are immutable; append an amendment instead")
            created = {record["id"]: record for record in tx["records"]}
            if set(created) != set(after) - set(before):
                raise StorageError("New record references must have recoverable transaction content")
            for ident, record in created.items():
                record_contents[ident] = record
            state = tx["state_after"]
            transactions.append(tx)
            commands.add(tx["command_id"])
            tx_ids.add(tx["id"])
        return state, transactions, record_contents, data[:end], tail

    def _materialize(self, state, transactions, records):
        for record in records.values():
            self.atomic_write(record["path"], record["markdown"].encode("utf-8"))
        events = [event for tx in transactions for event in tx["events"]]
        self.atomic_write("events.jsonl", b"".join(encoded(event) for event in events))
        # Inbox derivation is added in step 5.1; do not erase an existing later-format inbox.
        if not self.path("inbox.jsonl").exists():
            self.atomic_write("inbox.jsonl", b"")
        if not self.path("bigbrother-inbox.md").exists():
            self.atomic_write("bigbrother-inbox.md", b"# Big Brother inbox\n\nNo notices yet.\n")
        self.atomic_write("state.json", encoded(state))

    def initialize(self):
        with self.writer():
            if self.path("genesis.json").exists():
                state, txs, records, _, _ = self._history()
            else:
                if self.path("transactions.jsonl").exists() or self.path("state.json").exists():
                    raise StorageError("Existing state without genesis; explicit recovery required")
                state, txs, records = new_state(), [], {}
                self.atomic_write("genesis.json", encoded(state))
                self.atomic_write("transactions.jsonl", b"")
            self._materialize(state, txs, records)
            return self.summary(state)

    @staticmethod
    def summary(state):
        return {"instance_id": state["instance_id"], "revision": state["revision"],
                "aspect_count": len(state["segments"]),
                "discovered": sum(s["discovery"] is not None for s in state["segments"]),
                "active_session_id": state["active_session"]["id"] if state["active_session"] else None}

    def load(self):
        # Startup repair obtains the same lock as mutations; readers cannot race a writer.
        if not self.root.exists():
            raise StorageError("Instance is not initialized; run init")
        with self.writer():
            state, txs, records, _, _ = self._history()
            self._materialize(state, txs, records)
            return deepcopy(state)

    def commit(self, transaction):
        tx = deepcopy(transaction)
        validate_transaction(tx)
        with self.writer():
            state, txs, records, _, _ = self._history()
            return self._commit_locked(tx, state, txs, records)

    def _commit_locked(self, tx, state, txs, records):
        validate_transaction(tx)
        existing = next((item for item in txs if item["command_id"] == tx["command_id"]), None)
        if existing is not None:
            if existing != tx:
                raise StorageError("Command ID reused with different content")
            self._materialize(state, txs, records)
            return {"applied": False, **self.summary(state)}
        if tx["expected_revision"] != state["revision"]:
            raise StorageError("Stale expected revision; reload before changing state")
        # Validate the full candidate chain before committing anything.
        if tx["instance_id"] != state["instance_id"]:
            raise StorageError("Wrong instance")
        if tx["id"] in {item["id"] for item in txs} or any(
            event["id"] in {old["id"] for item in txs for old in item["events"]} for event in tx["events"]
        ):
            raise StorageError("Duplicate transaction/event ID")
        before = {r["id"]: r for r in state["records"]}
        after = {r["id"]: r for r in tx["state_after"]["records"]}
        paths = [record["path"].casefold() for record in after.values()]
        if len(paths) != len(set(paths)):
            raise StorageError("Record paths collide on Windows")
        if any(after.get(key) != value for key, value in before.items()):
            raise StorageError("Record descriptors are immutable")
        if {r["id"] for r in tx["records"]} != set(after) - set(before):
            raise StorageError("New records require transaction content")
        for record in tx["records"]:
            self.path(record["path"])
        # os.fsync success precedes acknowledging a committed transaction.
        with self.path("transactions.jsonl").open("ab") as stream:
            stream.write(encoded(tx))
            stream.flush()
            os.fsync(stream.fileno())
        records.update({r["id"]: r for r in tx["records"]})
        try:
            self._materialize(tx["state_after"], txs + [tx], records)
        except OSError as exc:
            raise RecoveryRequired("Transaction committed; derived files need recovery. Retry same command ID") from exc
        return {"applied": True, **self.summary(tx["state_after"])}

    def execute_request(self, request, build):
        """Run a validated command under one lock and retain its exact private input.

        Retried requests return the original result without re-running new code or
        generating new timestamps. This survives later provider and runtime changes.
        The builder is pure: (state copy, timestamp) -> transaction.
        """
        request = deepcopy(request)
        request_id = str(uuid5(UUID(request["command_id"]), "request"))
        canonical_request = encoded(request).decode("utf-8")
        with self.writer():
            state, txs, records, _, _ = self._history()
            existing = next((tx for tx in txs if tx["command_id"] == request["command_id"]), None)
            if existing is not None:
                original = next((r for r in existing["records"] if r["id"] == request_id), None)
                if original is None or original["markdown"] != canonical_request:
                    raise StorageError("Command ID reused with different or legacy input")
                self._materialize(state, txs, records)
                return ({"applied": False, **self.summary(state)}, deepcopy(existing), deepcopy(state))
            if request["expected_revision"] != state["revision"]:
                raise StorageError("Stale expected revision; reload before changing state")
            # Corpus builders inspect immutable reflection views. Repair missing or
            # stale derived records from authoritative history before that read.
            self._materialize(state, txs, records)
            stamp = utc_now()
            tx = build(deepcopy(state), stamp)
            if any(tx[key] != request[key] for key in ("command_id", "expected_revision", "producer")):
                raise StorageError("Built transaction differs from command envelope")
            descriptor = {"id": request_id, "path": f"records/{request_id}.md", "created_at": stamp}
            tx["state_after"]["records"].append(descriptor)
            tx["records"].append({**descriptor, "markdown": canonical_request})
            result = self._commit_locked(tx, state, txs, records)
            return result, deepcopy(tx), deepcopy(tx["state_after"])

    def write_view(self, name, build):
        """Build one private derived artifact from a locked, repaired snapshot."""
        with self.writer():
            state, txs, records, _, _ = self._history()
            self._materialize(state, txs, records)
            data, metadata = build(deepcopy(state))
            self.atomic_write(name, data)
            return {**metadata, "artifact": name, "revision": state["revision"]}


    def doctor(self):
        result = {"initialized": self.path("genesis.json").exists(), "locked": False}
        lock = self.path(".writer.lock")
        if lock.exists():
            owner = decode(lock.read_bytes())
            result.update(locked=True, lock_token=owner.get("token"),
                          local_process_alive=process_alive(owner.get("pid")) if owner.get("host") == socket.gethostname() else None)
            return result
        if not result["initialized"]:
            orphaned = self.path("state.json").exists() or self.path("transactions.jsonl").exists()
            result.update(recovery_needed=orphaned)
            if orphaned:
                result["error"] = "Existing state without genesis; inspect a backup"
            return result
        try:
            state, txs, records, _, tail = self._history(allow_tail=True)
            snapshot = self.path("state.json")
            try:
                snapshot_matches = snapshot.exists() and decode(snapshot.read_bytes()) == state
            except StorageError:
                snapshot_matches = False
            result.update(self.summary(state), incomplete_tail_bytes=len(tail), snapshot_matches=snapshot_matches,
                          record_count=len(records), recovery_needed=bool(tail) or not snapshot_matches)
            events = self.path("events.jsonl")
            expected = b"".join(encoded(event) for tx in txs for event in tx["events"])
            views_match = events.exists() and events.read_bytes() == expected and all(
                self.path(record["path"]).exists() and self.path(record["path"]).read_bytes() == record["markdown"].encode("utf-8")
                for record in records.values())
            result.update(views_match=views_match, recovery_needed=result["recovery_needed"] or not views_match)
        except (StorageError, ValidationError) as exc:
            result.update(error=str(exc), recovery_needed=True)
        return result

    def recover(self, discard_tail=False, finish_restore=False):
        with self.writer():
            if self.path("restore-pending.zip").exists():
                if not finish_restore:
                    raise RecoveryRequired("Use recover --finish-restore to resume the staged restore")
                return self._finish_restore()
            if finish_restore:
                raise StorageError("No staged restore exists")
            # An initialization interrupted after genesis but before the empty log
            # can be completed explicitly. Never replace a missing established log.
            if (self.path("genesis.json").exists() and not self.path("transactions.jsonl").exists()
                    and not self.path("state.json").exists() and not self.path("records").exists()):
                genesis = validate_state(decode(self.path("genesis.json").read_bytes()))
                if genesis["revision"] != 0 or genesis["records"]:
                    raise StorageError("Cannot recover incomplete initialization")
                self.atomic_write("transactions.jsonl", b"")
            state, txs, records, committed, tail = self._history(allow_tail=True)
            preserved = None
            if tail:
                if not discard_tail:
                    raise RecoveryRequired("Tail retained; explicitly request --discard-tail")
                preserved = f"backups/incomplete-tail-{uuid4()}.bin"
                self.atomic_write(preserved, tail)
                self.atomic_write("transactions.jsonl", committed)
            self._materialize(state, txs, records)
            return {**self.summary(state), "preserved_tail": preserved}

    def _backup_locked(self):
        state, txs, records, _, _ = self._history()
        self._materialize(state, txs, records)
        files = {}
        for item in self.root.rglob("*"):
            name = item.relative_to(self.root).as_posix()
            if name.startswith("backups/") or name == ".writer.lock" or name.endswith(".tmp"):
                continue
            self.path(name)
            if item.is_file():
                files[name] = item.read_bytes()
        manifest = {"backup_version": "1.0", "instance_id": state["instance_id"], "revision": state["revision"],
                    "files": {name: sha256(data).hexdigest() for name, data in files.items()}}
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
            archive.writestr("backup-manifest.json", encoded(manifest))
        name = f"backups/backup-{uuid4()}.zip"
        self.atomic_write(name, buffer.getvalue())
        return {"backup": name, **self.summary(state)}

    def backup(self):
        with self.writer():
            return self._backup_locked()

    @staticmethod
    def _archive_files(data):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = archive.namelist()
                if len(names) != len(set(names)) or "backup-manifest.json" not in names:
                    raise StorageError("Invalid backup member list")
                manifest = decode(archive.read("backup-manifest.json"))
                if manifest.get("backup_version") != "1.0" or not isinstance(manifest.get("files"), dict):
                    raise StorageError("Unsupported backup manifest")
                if set(names) != set(manifest["files"]) | {"backup-manifest.json"}:
                    raise StorageError("Backup manifest member mismatch")
                if len({name.casefold() for name in names}) != len(names):
                    raise StorageError("Backup paths collide on Windows")
                files = {}
                for name, expected in manifest["files"].items():
                    safe_relative(name)
                    if safe_relative(name).parts[0].casefold() in {".writer.lock", "restore-pending.zip", "backups"}:
                        raise StorageError("Backup contains reserved path")
                    content = archive.read(name)
                    if sha256(content).hexdigest() != expected:
                        raise StorageError("Backup checksum mismatch")
                    files[name] = content
                if not {"genesis.json", "state.json", "events.jsonl"}.issubset(files):
                    raise StorageError("Backup lacks required state files")
                validate_state(decode(files["genesis.json"]))
                snapshot = validate_state(decode(files["state.json"]))
                if snapshot["instance_id"] != manifest["instance_id"] or snapshot["revision"] != manifest["revision"]:
                    raise StorageError("Backup manifest state mismatch")
                replayed, _, _, _, _ = Store._replay(files["genesis.json"], files.get("transactions.jsonl", b""))
                if replayed != snapshot:
                    raise StorageError("Backup snapshot does not match authoritative history")
                return files
        except (zipfile.BadZipFile, KeyError, TypeError, AttributeError, RuntimeError) as exc:
            raise StorageError("Invalid backup archive") from exc

    def _finish_restore(self):
        files = self._archive_files(self.path("restore-pending.zip").read_bytes())
        for name, data in files.items():
            self.atomic_write(name, data)
        if "transactions.jsonl" not in files:
            self.atomic_write("transactions.jsonl", b"")
        state, txs, records, _, _ = self._history(allow_restore=True)
        if decode(files["state.json"]) != state:
            raise StorageError("Backup snapshot does not match authoritative history; staged restore retained")
        self._materialize(state, txs, records)
        self.path("restore-pending.zip").unlink()
        return self.summary(state)

    def restore(self, archive_path, replace_live=False):
        archive_path = Path(archive_path)
        if not archive_path.is_absolute():
            raise StorageError("Backup source must be an absolute path")
        data = archive_path.read_bytes()
        self._archive_files(data)
        with self.writer():
            if self.path("restore-pending.zip").exists():
                raise RecoveryRequired("Finish existing staged restore first")
            initialized = self.path("genesis.json").exists()
            if initialized and not replace_live:
                raise StorageError("Target initialized; use an empty target or explicitly --replace-live")
            if not initialized and any(p.name != ".writer.lock" for p in self.root.iterdir()):
                raise StorageError("Restore target must be empty")
            pre_restore = self._backup_locked()["backup"] if initialized else None
            self.atomic_write("restore-pending.zip", data)
            return {**self._finish_restore(), "pre_restore_backup": pre_restore}
