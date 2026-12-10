"""
What it does:   Tests every check in check_pattern.py against small fake repositories.
Concept:        Build a tiny repo in tmp_path, run one check, compare the list of problems.
Why this design: One test per behavior, so a failing test name says what broke.
Inputs/Outputs: No inputs. Run with `python -m pytest scripts -q`.
Common pitfalls: Keep the fake repos minimal. The last test checks the real repository.
"""

from pathlib import Path

import check_pattern

REAL_REPO_ROOT = Path(__file__).resolve().parent.parent

CONTRACT_TEXT = "\n".join(check_pattern.CONTRACT_HEADINGS) + "\n"


def write_file(root: Path, relative: str, text: str = "") -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_service(root: Path, name: str = "gateway") -> None:
    base = f"services/{name}"
    write_file(root, f"{base}/CLAUDE.md", CONTRACT_TEXT)
    for file_name in ("Dockerfile", "requirements.txt", "config.py", "app.py"):
        write_file(root, f"{base}/{file_name}")
    write_file(root, f"{base}/tests/test_app.py")


def make_web_feature(root: Path, name: str = "shell") -> None:
    base = f"web/{name}"
    write_file(root, f"{base}/CLAUDE.md", CONTRACT_TEXT)
    write_file(root, f"{base}/index.ts")
    write_file(root, f"{base}/{name}.test.ts")


def test_complete_service_passes(tmp_path):
    make_service(tmp_path)

    assert check_pattern.check_services(tmp_path) == []


def test_each_missing_service_file_is_reported(tmp_path):
    for file_name in ("CLAUDE.md", "Dockerfile", "requirements.txt", "config.py", "app.py"):
        make_service(tmp_path)
        (tmp_path / "services/gateway" / file_name).unlink()

        problems = check_pattern.check_services(tmp_path)

        assert problems == [f"services/gateway: missing {file_name}"]


def test_service_without_test_file_is_reported(tmp_path):
    make_service(tmp_path)
    (tmp_path / "services/gateway/tests/test_app.py").unlink()

    problems = check_pattern.check_services(tmp_path)

    assert problems == ["services/gateway: missing tests/test_*.py"]


def test_missing_services_folder_passes(tmp_path):
    assert check_pattern.check_services(tmp_path) == []


def test_empty_services_folder_passes(tmp_path):
    (tmp_path / "services").mkdir()

    assert check_pattern.check_services(tmp_path) == []


def test_cache_folders_under_services_are_skipped(tmp_path):
    (tmp_path / "services/__pycache__").mkdir(parents=True)
    (tmp_path / "services/.pytest_cache").mkdir()

    assert check_pattern.check_services(tmp_path) == []


def test_complete_web_feature_passes(tmp_path):
    make_web_feature(tmp_path)

    assert check_pattern.check_web_features(tmp_path) == []


def test_web_feature_without_test_file_is_reported(tmp_path):
    make_web_feature(tmp_path)
    (tmp_path / "web/shell/shell.test.ts").unlink()

    problems = check_pattern.check_web_features(tmp_path)

    assert problems == ["web/shell: missing *.test.ts or *.test.tsx"]


def test_web_feature_with_tsx_test_file_passes(tmp_path):
    make_web_feature(tmp_path)
    (tmp_path / "web/shell/shell.test.ts").rename(tmp_path / "web/shell/shell.test.tsx")

    assert check_pattern.check_web_features(tmp_path) == []


def test_web_feature_without_index_is_reported(tmp_path):
    make_web_feature(tmp_path)
    (tmp_path / "web/shell/index.ts").unlink()

    problems = check_pattern.check_web_features(tmp_path)

    assert problems == ["web/shell: missing index.ts"]


def test_web_feature_without_contract_is_reported(tmp_path):
    make_web_feature(tmp_path)
    (tmp_path / "web/shell/CLAUDE.md").unlink()

    problems = check_pattern.check_web_features(tmp_path)

    assert problems == ["web/shell: missing CLAUDE.md"]


def test_missing_web_folder_passes(tmp_path):
    assert check_pattern.check_web_features(tmp_path) == []


def test_empty_web_folder_passes(tmp_path):
    (tmp_path / "web").mkdir()

    assert check_pattern.check_web_features(tmp_path) == []


def test_complete_contract_passes(tmp_path):
    make_service(tmp_path)
    write_file(tmp_path, "scripts/CLAUDE.md", CONTRACT_TEXT)

    assert check_pattern.check_contracts(tmp_path) == []


def test_contract_missing_heading_is_reported(tmp_path):
    make_service(tmp_path)
    write_file(tmp_path, "services/gateway/CLAUDE.md", "## What it does\n## How to test\n## Pitfalls\n")

    problems = check_pattern.check_contracts(tmp_path)

    assert problems == ["services/gateway/CLAUDE.md: missing heading '## Inputs and outputs'"]


def test_deploy_contract_missing_heading_is_reported(tmp_path):
    write_file(tmp_path, "deploy/CLAUDE.md", "## What it does\n")

    problems = check_pattern.check_contracts(tmp_path)

    assert len(problems) == 3
    assert all(problem.startswith("deploy/CLAUDE.md: missing heading") for problem in problems)


def test_demo_contract_missing_heading_is_reported(tmp_path):
    write_file(tmp_path, "demo/CLAUDE.md", "## What it does\n")

    problems = check_pattern.check_contracts(tmp_path)

    assert len(problems) == 3
    assert all(problem.startswith("demo/CLAUDE.md: missing heading") for problem in problems)


def test_root_router_of_60_lines_passes(tmp_path):
    write_file(tmp_path, "CLAUDE.md", "line\n" * 60)

    assert check_pattern.check_root_router(tmp_path) == []


def test_root_router_of_61_lines_is_reported(tmp_path):
    write_file(tmp_path, "CLAUDE.md", "line\n" * 61)

    problems = check_pattern.check_root_router(tmp_path)

    assert problems == ["CLAUDE.md: has 61 lines, the limit is 60"]


def test_missing_root_router_is_reported(tmp_path):
    assert check_pattern.check_root_router(tmp_path) == ["CLAUDE.md: missing"]


def test_link_to_existing_file_passes(tmp_path):
    write_file(tmp_path, "docs/guide.md", "[other](other.md)")
    write_file(tmp_path, "docs/other.md")

    assert check_pattern.check_links(tmp_path) == []


def test_link_to_existing_folder_passes(tmp_path):
    write_file(tmp_path, "README.md", "[docs](docs/)")
    (tmp_path / "docs").mkdir()

    assert check_pattern.check_links(tmp_path) == []


def test_broken_relative_link_is_reported(tmp_path):
    write_file(tmp_path, "README.md", "See [the guide](docs/missing.md).")

    problems = check_pattern.check_links(tmp_path)

    assert problems == ["README.md: broken link 'docs/missing.md'"]


def test_http_links_are_ignored(tmp_path):
    write_file(tmp_path, "README.md", "[a](http://example.com/x) [b](https://example.com/y) [c](mailto:a@b.c)")

    assert check_pattern.check_links(tmp_path) == []


def test_same_page_anchor_links_are_ignored(tmp_path):
    write_file(tmp_path, "README.md", "[top](#top)")

    assert check_pattern.check_links(tmp_path) == []


def test_links_inside_code_fences_are_ignored(tmp_path):
    write_file(tmp_path, "README.md", "```\n[example](nowhere.md)\n```\n")

    assert check_pattern.check_links(tmp_path) == []


def test_link_after_a_code_fence_is_checked(tmp_path):
    write_file(tmp_path, "README.md", "```\ncode\n```\n[broken](nowhere.md)\n")

    problems = check_pattern.check_links(tmp_path)

    assert problems == ["README.md: broken link 'nowhere.md'"]


def test_link_with_fragment_to_existing_file_passes(tmp_path):
    write_file(tmp_path, "README.md", "[section](docs/guide.md#install)")
    write_file(tmp_path, "docs/guide.md")

    assert check_pattern.check_links(tmp_path) == []


def test_link_with_fragment_to_missing_file_is_reported(tmp_path):
    write_file(tmp_path, "README.md", "[section](docs/guide.md#install)")

    problems = check_pattern.check_links(tmp_path)

    assert problems == ["README.md: broken link 'docs/guide.md#install'"]


def test_markdown_in_ignored_folders_is_not_checked(tmp_path):
    write_file(tmp_path, "node_modules/pkg/README.md", "[broken](nowhere.md)")

    assert check_pattern.check_links(tmp_path) == []


def test_real_repository_has_no_problems():
    problems = (
        check_pattern.check_root_router(REAL_REPO_ROOT)
        + check_pattern.check_services(REAL_REPO_ROOT)
        + check_pattern.check_web_features(REAL_REPO_ROOT)
        + check_pattern.check_contracts(REAL_REPO_ROOT)
        + check_pattern.check_links(REAL_REPO_ROOT)
    )

    assert problems == []
