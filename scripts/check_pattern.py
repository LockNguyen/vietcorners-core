"""
What it does:   Checks that every folder in the repo follows its pattern, and that markdown links resolve.
Concept:        Each check is a pure function that reads the repo and returns a list of problems.
Why this design: Plain functions with plain lists are easy to read and to test. main() only prints and exits.
Inputs/Outputs: Input is the repo root (the parent of scripts/). Output is one problem per line,
                exit code 1 if there are any, otherwise "Pattern check passed." and exit code 0.
Common pitfalls: A new pattern rule must also be written in services/CLAUDE.md or web/CLAUDE.md,
                and get a test in scripts/test_check_pattern.py.
"""

import re
import sys
from pathlib import Path

# The root CLAUDE.md only routes to other files, so it must stay short.
ROOT_ROUTER_MAX_LINES = 60

# Folders starting with these characters are caches or private helpers, not services or features.
IGNORED_FOLDER_PREFIXES = (".", "_")

# Files every service folder must have.
SERVICE_FILES = ("CLAUDE.md", "Dockerfile", "requirements.txt", "config.py", "app.py")

# Files every web feature folder must have.
WEB_FEATURE_FILES = ("CLAUDE.md", "index.ts")

# Headings every contract (a folder's CLAUDE.md) must have.
CONTRACT_HEADINGS = (
    "## What it does",
    "## Inputs and outputs",
    "## How to test",
    "## Pitfalls",
)

# Folders outside the contract rule's reach that still have a contract if the file exists.
# demo/ is the example app, not a service or a feature, so it is listed by hand.
EXTRA_CONTRACT_FILES = ("scripts/CLAUDE.md", "deploy/CLAUDE.md", "demo/CLAUDE.md")

# Folders that hold generated or third-party files, never our documentation.
IGNORED_MARKDOWN_FOLDERS = {".git", "node_modules", ".venv", "__pycache__", ".next"}

# Links starting with these point outside the repo or inside the same page, so we do not check them.
EXTERNAL_LINK_PREFIXES = ("http://", "https://", "mailto:", "#")

# Matches the target of an inline markdown link: [text](target)
INLINE_LINK_PATTERN = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")

# A line starting with this opens or closes a fenced code block.
CODE_FENCE = "```"


def relative_path(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def list_child_folders(parent: Path) -> list[Path]:
    """Direct child folders of `parent`, without cache folders. Empty if `parent` does not exist."""
    if not parent.is_dir():
        return []
    folders = [
        child
        for child in parent.iterdir()
        if child.is_dir() and not child.name.startswith(IGNORED_FOLDER_PREFIXES)
    ]
    return sorted(folders)


def check_root_router(root: Path) -> list[str]:
    router = root / "CLAUDE.md"
    if not router.is_file():
        return ["CLAUDE.md: missing"]
    line_count = len(router.read_text(encoding="utf-8").splitlines())
    if line_count > ROOT_ROUTER_MAX_LINES:
        return [f"CLAUDE.md: has {line_count} lines, the limit is {ROOT_ROUTER_MAX_LINES}"]
    return []


def check_services(root: Path) -> list[str]:
    problems = []
    for service in list_child_folders(root / "services"):
        for file_name in SERVICE_FILES:
            if not (service / file_name).is_file():
                problems.append(f"{relative_path(service, root)}: missing {file_name}")
        if not list((service / "tests").glob("test_*.py")):
            problems.append(f"{relative_path(service, root)}: missing tests/test_*.py")
    return problems


def check_web_features(root: Path) -> list[str]:
    problems = []
    for feature in list_child_folders(root / "web"):
        for file_name in WEB_FEATURE_FILES:
            if not (feature / file_name).is_file():
                problems.append(f"{relative_path(feature, root)}: missing {file_name}")
        # .tsx too: a test that renders a component is written in JSX.
        if not list(feature.glob("*.test.ts")) and not list(feature.glob("*.test.tsx")):
            problems.append(f"{relative_path(feature, root)}: missing *.test.ts or *.test.tsx")
    return problems


def check_contracts(root: Path) -> list[str]:
    contract_files = [
        folder / "CLAUDE.md"
        for parent in ("services", "web")
        for folder in list_child_folders(root / parent)
    ]
    contract_files += [root / name for name in EXTRA_CONTRACT_FILES]

    problems = []
    for contract in contract_files:
        if not contract.is_file():
            continue
        lines = contract.read_text(encoding="utf-8").splitlines()
        for heading in CONTRACT_HEADINGS:
            if heading not in lines:
                problems.append(f"{relative_path(contract, root)}: missing heading '{heading}'")
    return problems


def find_markdown_files(root: Path) -> list[Path]:
    return sorted(
        path
        for path in root.rglob("*.md")
        if not IGNORED_MARKDOWN_FOLDERS.intersection(path.relative_to(root).parts)
    )


def find_links_outside_code(markdown: str) -> list[str]:
    """Link targets in the text, skipping fenced code blocks (they hold examples, not real links)."""
    targets = []
    inside_code_block = False
    for line in markdown.splitlines():
        if line.lstrip().startswith(CODE_FENCE):
            inside_code_block = not inside_code_block
        elif not inside_code_block:
            targets += INLINE_LINK_PATTERN.findall(line)
    return targets


def check_links(root: Path) -> list[str]:
    problems = []
    for markdown_file in find_markdown_files(root):
        text = markdown_file.read_text(encoding="utf-8")
        for target in find_links_outside_code(text):
            if target.startswith(EXTERNAL_LINK_PREFIXES):
                continue
            path_part = target.split("#", maxsplit=1)[0]
            if not (markdown_file.parent / path_part).exists():
                problems.append(f"{relative_path(markdown_file, root)}: broken link '{target}'")
    return problems


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    problems = (
        check_root_router(root)
        + check_services(root)
        + check_web_features(root)
        + check_contracts(root)
        + check_links(root)
    )
    for problem in problems:
        print(problem)
    if problems:
        sys.exit(1)
    print("Pattern check passed.")


if __name__ == "__main__":
    main()
