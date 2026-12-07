from __future__ import annotations

import ast
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.request import urlopen


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DISPATCHER_PATH = PROJECT_ROOT / "src" / "rosex" / "dispatcher.py"
BACKUP_PATH = PROJECT_ROOT / "src" / "rosex" / "dispatcher.py.broken-backup"

# Last dispatcher revision before the two broken build_menu_router commits.
BASE_REVISION = "d00ccd34d3fdf163ad376e4fecdbac16bd13003b"

RAW_BASE_URL = (
    "https://raw.githubusercontent.com/devcode4x/MisssRose/"
    f"{BASE_REVISION}/src/rosex/dispatcher.py"
)


BUILD_MENU_ROUTER = '''    def build_menu_router(self) -> None:
        """Create the Help and language router after bot startup."""

        from rosex.ui.router import MenuRouter

        self.menu_router = MenuRouter(
            secret=self._callback_secret(),
            bot_username=self.bot_username,
            session_factory=self.session_factory,
            default_prefixes=tuple(self.settings.default_prefixes),
        )

'''


CALLBACK_HELPERS = '''    def _callback_secret(self) -> str:
        """Return the configured HMAC callback secret.

        ROSEX_CALLBACK_SECRET is preferred. The Telegram bot token remains
        the compatibility fallback when no dedicated callback secret exists.
        """

        from rosex.modules.languages import callback_secret

        return callback_secret(self.settings)

    def _decode_callback_payload(self, data: str) -> Any:
        """Verify callback data with compatibility for older messages.

        New menus are signed with ROSEX_CALLBACK_SECRET. Existing messages
        created before that migration may still be signed with the bot token,
        so the legacy token is accepted as a temporary fallback.
        """

        primary_secret = self._callback_secret()
        legacy_secret = self.settings.telegram_bot_token

        try:
            return decode_callback(primary_secret, data)
        except CallbackError as primary_error:
            if legacy_secret == primary_secret:
                raise

            try:
                return decode_callback(legacy_secret, data)
            except CallbackError:
                raise primary_error

'''


def load_last_good_dispatcher() -> str:
    """Read the exact last known-good dispatcher from Git history."""

    try:
        result = subprocess.run(
            [
                "git",
                "show",
                f"{BASE_REVISION}:src/rosex/dispatcher.py",
            ],
            cwd=PROJECT_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        source = result.stdout
    except (FileNotFoundError, subprocess.CalledProcessError):
        print(
            "The commit was not available locally; downloading the same "
            "revision from the public repository."
        )

        try:
            with urlopen(RAW_BASE_URL, timeout=30) as response:
                source = response.read().decode("utf-8")
        except Exception as error:
            raise SystemExit(
                "Could not retrieve the last good dispatcher from Git or "
                f"GitHub: {error}"
            ) from error

    source = source.replace("\r\n", "\n")

    if "class Dispatcher:" not in source:
        raise SystemExit(
            "The retrieved source does not contain the Dispatcher class."
        )

    if "async def on_callback_query(" not in source:
        raise SystemExit(
            "The retrieved source does not contain on_callback_query()."
        )

    return source


def replace_build_menu_router(source: str) -> str:
    """Replace the old router builder with the database-aware version."""

    pattern = re.compile(
        r"(?ms)"
        r"^    def build_menu_router\(self\) -> None:\n"
        r".*?"
        r"(?=^    async def on_message\()"
    )

    source, replacements = pattern.subn(
        BUILD_MENU_ROUTER,
        source,
        count=1,
    )

    if replacements != 1:
        raise SystemExit(
            "Could not replace build_menu_router(). "
            f"Expected one method, found {replacements}."
        )

    return source


def add_callback_helpers(source: str) -> str:
    """Add callback-secret and backwards-compatible decoder helpers."""

    if "def _callback_secret(" in source:
        raise SystemExit(
            "The base revision unexpectedly already contains "
            "_callback_secret()."
        )

    marker = "    async def on_callback_query("

    if marker not in source:
        raise SystemExit(
            "Could not locate on_callback_query() for helper insertion."
        )

    return source.replace(
        marker,
        CALLBACK_HELPERS + marker,
        1,
    )


def replace_callback_decoder(source: str) -> str:
    """Make on_callback_query use the shared callback verifier."""

    pattern = re.compile(
        r"payload\s*=\s*decode_callback\(\s*"
        r"self\.settings\.telegram_bot_token\s*,\s*"
        r"data\s+or\s+[\"']{2}\s*"
        r"\)"
    )

    source, replacements = pattern.subn(
        'payload = self._decode_callback_payload(data or "")',
        source,
        count=1,
    )

    if replacements != 1:
        raise SystemExit(
            "Could not replace the direct callback decoder. "
            f"Expected one call, found {replacements}."
        )

    return source


def migrate_dispatcher_callback_signers(source: str) -> str:
    """Sign callbacks created directly in Dispatcher with the new secret."""

    pattern = re.compile(
        r"encode_callback\(\s*"
        r"self\.settings\.telegram_bot_token\s*,\s*"
    )

    return pattern.sub(
        "encode_callback(self._callback_secret(), ",
        source,
    )


def apply_danger_button_style(source: str) -> str:
    """Make buttons created directly by Dispatcher use Danger style."""

    for old_style in (
        "ButtonStyle.DEFAULT",
        "ButtonStyle.PRIMARY",
        "ButtonStyle.SUCCESS",
    ):
        source = source.replace(
            f"style={old_style}",
            "style=ButtonStyle.DANGER",
        )

    return source


def parse_source(source: str) -> ast.Module:
    """Compile the generated source before writing it."""

    try:
        return ast.parse(
            source,
            filename=str(DISPATCHER_PATH),
        )
    except SyntaxError as error:
        lines = source.splitlines()
        failing_line = ""

        if error.lineno and 1 <= error.lineno <= len(lines):
            failing_line = lines[error.lineno - 1]

        raise SystemExit(
            "Generated dispatcher.py did not compile.\n"
            f"Line: {error.lineno}\n"
            f"Code: {failing_line}\n"
            f"Error: {error.msg}"
        ) from error


def dispatcher_class(tree: ast.Module) -> ast.ClassDef:
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "Dispatcher":
            return node

    raise SystemExit(
        "Generated source has no top-level Dispatcher class."
    )


def validate_structure(tree: ast.Module) -> None:
    """Reject nested methods or missing startup/callback handlers."""

    dispatcher = dispatcher_class(tree)

    methods = {
        node.name: node
        for node in dispatcher.body
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef),
        )
    }

    required_methods = {
        "__init__",
        "build_menu_router",
        "on_message",
        "on_callback_query",
        "_callback_secret",
        "_decode_callback_payload",
        "_prefixes_for_callback",
    }

    missing = required_methods.difference(methods)

    if missing:
        raise SystemExit(
            "Generated Dispatcher is missing methods: "
            + ", ".join(sorted(missing))
        )

    init_method = methods["__init__"]

    nested_router_methods = [
        node
        for node in ast.walk(init_method)
        if isinstance(node, ast.FunctionDef)
        and node.name == "build_menu_router"
    ]

    if nested_router_methods:
        raise SystemExit(
            "build_menu_router() is still nested inside __init__()."
        )

    callback_method = methods["on_callback_query"]

    decoder_calls = [
        node
        for node in ast.walk(callback_method)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "_decode_callback_payload"
    ]

    if not decoder_calls:
        raise SystemExit(
            "on_callback_query() does not use "
            "_decode_callback_payload()."
        )


def validate_menu_routing(source: str) -> None:
    """Confirm Help and language callbacks reach MenuRouter."""

    required_fragments = (
        "self.menu_router.handles(payload.action)",
        "await self._prefixes_for_callback(callback_query)",
        "await self.menu_router.route(",
    )

    missing = [
        fragment
        for fragment in required_fragments
        if fragment not in source
    ]

    if missing:
        raise SystemExit(
            "Generated dispatcher is missing menu routing code:\n"
            + "\n".join(f"  - {item}" for item in missing)
        )


def method_names(source: str) -> set[str]:
    tree = ast.parse(source)
    dispatcher = dispatcher_class(tree)

    return {
        node.name
        for node in dispatcher.body
        if isinstance(
            node,
            (ast.FunctionDef, ast.AsyncFunctionDef),
        )
    }


def validate_handlers_preserved(
    original: str,
    generated: str,
) -> None:
    """Ensure existing callback and passive handlers were not deleted."""

    original_methods = method_names(original)
    generated_methods = method_names(generated)

    missing = original_methods.difference(generated_methods)

    if missing:
        raise SystemExit(
            "The rebuild would remove existing Dispatcher methods: "
            + ", ".join(sorted(missing))
        )


def write_dispatcher(source: str) -> None:
    if DISPATCHER_PATH.exists():
        shutil.copy2(DISPATCHER_PATH, BACKUP_PATH)
        print(f"Backed up broken file to: {BACKUP_PATH}")

    DISPATCHER_PATH.write_text(
        source.rstrip() + "\n",
        encoding="utf-8",
    )


def main() -> None:
    original = load_last_good_dispatcher()

    generated = original
    generated = replace_build_menu_router(generated)
    generated = add_callback_helpers(generated)
    generated = replace_callback_decoder(generated)
    generated = migrate_dispatcher_callback_signers(generated)
    generated = apply_danger_button_style(generated)

    tree = parse_source(generated)

    validate_structure(tree)
    validate_menu_routing(generated)
    validate_handlers_preserved(original, generated)

    write_dispatcher(generated)

    print(f"Generated full file: {DISPATCHER_PATH}")
    print(f"Base revision: {BASE_REVISION}")
    print("Dispatcher syntax, structure and handler checks passed.")


if __name__ == "__main__":
    main()
