# storage/credentials.py
import sys
import json
import os
import tempfile
import hashlib
import threading
import logging
import fcntl
from pathlib import Path
from typing import Optional, Tuple

# Singleton guard: prevent weird re-imports in some reloaders
if "storage.credentials" in sys.modules and sys.modules["storage.credentials"] is not globals().get("__name__"):
    # Not strictly necessary, but prevents weird re-imports in some reloaders
    pass  # keep canonical import path only

logger = logging.getLogger("vtop_mcp.credentials")

def _lock_file(path: str):
    """Create and lock a file for race-proof operations."""
    f = open(path, "a+", encoding="utf-8")
    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
    return f

def _unlock_and_cleanup_file(f, path: str):
    """Unlock and cleanup a lockfile."""
    try:
        fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        f.close()
        # Remove the lockfile after unlocking
        if os.path.exists(path):
            os.unlink(path)
    except Exception as e:
        logger.warning(f"Error cleaning up lockfile {path}: {e}")

def default_data_dir() -> Path:
    """Get the default data directory for credential storage.

    Resolution order (first match wins):
    1) Explicit `MCP_DATA_DIR` env var
    2) Docker-friendly `/data` path when present or in container
    3) macOS-style app support dir under user's home
    """
    # 1) Explicit override
    if (p := os.environ.get("MCP_DATA_DIR")):
        path = Path(p).expanduser()
        logger.info(f"Using MCP_DATA_DIR override: {path}")
        return path

    # 2) Prefer /data inside containers or when available
    try:
        in_docker = Path("/.dockerenv").exists() or os.environ.get("IN_DOCKER") == "1"
    except Exception:
        in_docker = False

    data_path = Path("/data")
    if in_docker or data_path.exists():
        data_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"Using container data directory: {data_path}")
        return data_path

    # 3) Fallback: macOS app support dir (works cross‑platform too)
    base = Path.home() / "Library" / "Application Support" / "vtop-mcp"
    base.mkdir(parents=True, exist_ok=True)
    logger.info(f"Using default data directory: {base}")
    return base

class CredentialStore:
    """Thread-safe singleton credential store with atomic file operations."""

    _instance = None
    _lock = threading.Lock()

    def __init__(self, path: Path):
        self._path = path
        self._mem = None  # type: Optional[dict]
        self._mem_loaded = False
        self._rw_lock = threading.Lock()
        logger.info(f"CredentialStore initialized with path: {path}")

    @classmethod
    def instance(cls):
        """Get the singleton instance."""
        with cls._lock:
            if cls._instance is None:
                data_dir = default_data_dir()
                cls._instance = cls(data_dir / "credentials.json")
            return cls._instance

    def load(self) -> None:
        """Load credentials from file (lazy, idempotent with file locking)."""
        with self._rw_lock:
            if self._mem_loaded:
                logger.debug(f"Credentials already loaded (store_id={id(self)})")
                return

            logger.info(f"Loading credentials from {self._path} (store_id={id(self)})")

            # Ensure parent directory exists
            self._path.parent.mkdir(parents=True, exist_ok=True)

            # Lock a sidecar lockfile to prevent race conditions
            lockf = _lock_file(str(self._path) + ".lock")
            try:
                if self._path.exists():
                    try:
                        with self._path.open("r", encoding="utf-8") as f:
                            self._mem = json.load(f)
                        logger.info(f"Successfully loaded credentials from file")
                    except Exception as e:
                        logger.error(f"Failed to load credentials: {e}")
                        self._mem = {}
                else:
                    logger.info(f"No credentials file found, initializing empty store")
                    self._mem = {}

                self._mem_loaded = True

            finally:
                # Release file lock and cleanup
                _unlock_and_cleanup_file(lockf, str(self._path) + ".lock")

    def save(self) -> None:
        """Save credentials to file (atomic write with file locking)."""
        with self._rw_lock:
            if self._mem is None:
                logger.warning("Attempted to save before loading, loading first")
                self.load()

            logger.info(f"Saving credentials to {self._path} (store_id={id(self)})")

            try:
                # Ensure parent directory exists
                self._path.parent.mkdir(parents=True, exist_ok=True)

                # Lock a sidecar lockfile to prevent race conditions
                lockf = _lock_file(str(self._path) + ".lock")
                try:
                    # Atomic write using tempfile + os.replace
                    tmp = None
                    with tempfile.NamedTemporaryFile(
                        "w",
                        delete=False,
                        dir=self._path.parent,
                        encoding="utf-8"
                    ) as tf:
                        tmp = tf.name
                        json.dump(self._mem or {}, tf, indent=2)
                        tf.flush()
                        os.fsync(tf.fileno())

                    # Atomic replace
                    os.replace(tmp, self._path)

                    # Set secure permissions (0o600)
                    os.chmod(self._path, 0o600)

                    # Verify permissions
                    actual_mode = oct(self._path.stat().st_mode)[-3:]
                    if actual_mode != "600":
                        logger.warning(f"File permissions are {actual_mode}, expected 600")
                    else:
                        logger.info(f"File saved with secure permissions (600)")

                    logger.info(f"✅ Credentials saved successfully to {self._path}")

                finally:
                    # Release file lock and cleanup
                    _unlock_and_cleanup_file(lockf, str(self._path) + ".lock")

            except Exception as e:
                logger.error(f"❌ Failed to save credentials to {self._path}: {e}")
                if 'tmp' in locals() and tmp and os.path.exists(tmp):
                    try:
                        os.unlink(tmp)
                    except:
                        pass
                raise

    def set(self, username: str, password: str) -> None:
        """Set credentials in memory."""
        logger.info(f"Setting credentials for user: {username[:3]}*** (store_id={id(self)})")
        self.load()
        self._mem["username"] = username
        self._mem["password"] = password

    def get(self) -> Optional[Tuple[str, str]]:
        """Get credentials from memory."""
        logger.debug(f"Getting credentials (store_id={id(self)})")
        self.load()
        u = (self._mem or {}).get("username")
        p = (self._mem or {}).get("password")
        if u and p:
            logger.debug(f"Credentials found for user: {u[:3]}***")
            return u, p
        logger.debug("No credentials found in store")
        return None

    def status(self) -> dict:
        """Get status information for debugging."""
        self.load()
        u = (self._mem or {}).get("username", "")
        uhash = hashlib.sha256(u.encode()).hexdigest() if u else None

        status = {
            "in_memory": bool(self._mem),
            "file_exists": self._path.exists(),
            "file_path": str(self._path),
            "username_sha256": uhash,
            "store_object_id": id(self),
        }

        logger.info(f"Credential status: {status}")
        return status

# Module-level singleton instance - import this everywhere
shared_store = CredentialStore.instance()
