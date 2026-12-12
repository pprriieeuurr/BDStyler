"""The steps of the workflows whose failure nothing else would show: a command chained to another
one, and the two steps of the release job, which only a tag runs — run here by bash, with a
stand-in for ``gh``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

#: The shell of the steps: ``shell: bash`` is ``bash --noprofile --norc -eo pipefail``.
BASH = "bash"
#: The release job runs on Linux, and its steps are written for the bash and the tools of Linux.
on_linux = pytest.mark.skipif(sys.platform != "linux", reason="steps of a Linux job")

#: ``gh``, for the step that attaches the packages: it notes what it is asked and answers a lookup
#: as ``GH_ANSWER`` says — a release, none, or the API out of order.
FAKE_GH = """\
#!/usr/bin/env bash
echo "$*" >> "$GH_CALLS"
if [ "$1 $2" = "release view" ]; then
  case "$GH_ANSWER" in
    found) echo '{"tagName":"v9.9.9"}' ;;
    none) echo "release not found" >&2; exit 1 ;;
    *) echo "HTTP 502: Bad Gateway (https://api.github.com/graphql)" >&2; exit 1 ;;
  esac
fi
"""


def step_script(workflow: str, name: str) -> str:
    """The ``run`` block of the step of that name, as its shell receives it."""
    lines = (WORKFLOWS / workflow).read_text(encoding="utf-8").splitlines()
    start = next(index for index, line in enumerate(lines) if line.strip() == f"- name: {name}")
    run = next(index for index in range(start, len(lines)) if lines[index].strip() == "run: |")
    assert not any(line.lstrip().startswith("- ") for line in lines[start + 1 : run]), name
    indent = len(lines[run]) - len(lines[run].lstrip())
    block = []
    for line in lines[run + 1 :]:
        if line.strip() and len(line) - len(line.lstrip()) <= indent:
            break
        block.append(line)
    return textwrap.dedent("\n".join(block)) + "\n"


def run_step(script: str, folder: Path, **variables: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [BASH, "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
        cwd=folder,
        env={**os.environ, **variables},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize("workflow", ["ci.yml", "latest.yml"])
def test_no_command_of_a_workflow_is_chained_to_another(workflow: str) -> None:
    """Under errexit the first half of ``a && b`` may fail without stopping its step, unless the
    chain is the last line of it: no step is written that way.
    """
    text = (WORKFLOWS / workflow).read_text(encoding="utf-8")
    commands = [
        re.sub(r"\$\{\{.*?\}\}", "", line).strip()  # an expression of GitHub is not a command
        for line in text.splitlines()
        if not line.lstrip().startswith("#")
    ]
    assert [line for line in commands if "&&" in line] == []


def test_the_checks_of_the_packages_can_fail() -> None:
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    # "python -m zipfile -t" names a damaged file, then ends with code 0.
    assert "zipfile -t" not in text.replace('"python -m zipfile -t"', "")
    assert ".testzip()" in text
    # "unzip -l" with several names is content with one of them; "unzip -t" is not.
    listed = re.search(r'unzip -l "\$package" ((?:.|\\\n)*?[^\\])\n', text)
    tested = re.search(r'unzip -tq "\$package" ((?:.|\\\n)*?[^\\])\n', text)
    assert listed and tested and tested[1] == listed[1]
    assert {name.rsplit("/", 1)[-1] for name in tested[1].replace("\\\n", " ").split()} >= {
        "libffmpeg.so",
        "libffprobe.so",
    }


@on_linux
@pytest.mark.parametrize(
    ("answer", "code", "asked"),
    [
        ("found", 0, ["release view", "release upload"]),
        ("none", 0, ["release view", "release create", "release upload"]),
        ("out of order", 1, ["release view"]),
    ],
)
def test_a_draft_is_made_for_the_tag_only_when_it_has_no_release(
    tmp_path: Path, answer: str, code: int, asked: list[str]
) -> None:
    """A lookup that fails for another reason than "release not found" (the API, the network) was
    read as "no release yet": a second draft was made for the tag, and the packages went to it.
    """
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text(FAKE_GH, encoding="utf-8", newline="\n")
    (tools / "gh").chmod(0o755)
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "BDStyler-9.9.9-android-arm64.apk").write_bytes(b"apk")
    calls = tmp_path / "calls.txt"
    done = run_step(
        step_script("ci.yml", "Attach the packages to the release of the tag"),
        tmp_path,
        PATH=f"{tools}{os.pathsep}{os.environ['PATH']}",
        GH_CALLS=str(calls),
        GH_ANSWER=answer,
        TAG="v9.9.9",
        GITHUB_REPOSITORY="someone/BDStyler",
    )
    assert done.returncode == code, done.stdout + done.stderr
    assert [" ".join(line.split()[:2]) for line in calls.read_text().splitlines()] == asked
    if code:
        assert "HTTP 502" in done.stdout  # the reason is shown, not thrown away
    else:
        assert "v9.9.9 packages/BDStyler-9.9.9-android-arm64.apk" in calls.read_text()


@on_linux
def test_the_sums_are_those_of_the_packages_of_the_tag(tmp_path: Path) -> None:
    script = step_script("ci.yml", "SHA-256 sums")
    (tmp_path / "BDStyler-9.9.9-android-arm64.apk").write_bytes(b"apk")
    (tmp_path / "bdstyler_9.9.9~rc1_amd64.deb").write_bytes(b"deb")
    # A tag on the commit of another version: nothing is summed, nothing goes on to the release.
    other = run_step(script, tmp_path, GITHUB_REF_NAME="v9.9.8")
    assert other.returncode == 1 and "are not those of v9.9.8" in other.stdout
    assert not (tmp_path / "SHA256SUMS.txt").exists()
    done = run_step(script, tmp_path, GITHUB_REF_NAME="v9.9.9")
    assert done.returncode == 0, done.stdout + done.stderr
    sums = (tmp_path / "SHA256SUMS.txt").read_text().splitlines()
    assert sorted(line.split()[1].lstrip("*") for line in sums) == [
        "BDStyler-9.9.9-android-arm64.apk",
        "bdstyler_9.9.9.rc1_amd64.deb",  # GitHub would have renamed it: the sums name it so
    ]
    assert done.stdout.splitlines() == sums
