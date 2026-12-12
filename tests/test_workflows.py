"""The steps of the workflows whose failure nothing else would show: a command chained to another
one, the checks of the packages, and the two steps of the release job, which only a tag runs —
run here by bash, with a stand-in for ``gh``.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import textwrap
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / ".github" / "workflows"

#: The shell of the steps: ``shell: bash`` is ``bash --noprofile --norc -eo pipefail``.
BASH = "bash"
#: The release job runs on Linux, and its steps are written for the bash and the tools of Linux.
on_linux = pytest.mark.skipif(sys.platform != "linux", reason="steps of a Linux job")

#: What the APK must hold for the application to encode, and to say what it embeds.
IN_THE_APK = {
    "lib/arm64-v8a/libffmpeg.so",
    "lib/arm64-v8a/libffprobe.so",
    "assets/ffmpeg/README.txt",
    "assets/licences/README.txt",
}

#: ``gh``, for the step that attaches the packages: it notes what it is asked, and answers the
#: list of the releases as ``GH_RELEASES`` says — their tags, or the API out of order.
FAKE_GH = """\
#!/usr/bin/env bash
echo "$*" >> "$GH_CALLS"
if [ "$1" = "api" ]; then
  if [ "$GH_RELEASES" = "out of order" ]; then
    echo "gh: Bad Gateway (HTTP 502)" >&2
    exit 1
  fi
  printf '%s' "$GH_RELEASES"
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


@pytest.mark.parametrize("workflow", sorted(path.name for path in WORKFLOWS.glob("*.yml")))
def test_no_command_of_a_workflow_is_chained_to_another(workflow: str) -> None:
    """Under errexit the first half of ``a && b`` may fail without stopping its step, unless the
    chain is the last line of it: no step is written that way.
    """
    chained = []
    for line in (WORKFLOWS / workflow).read_text(encoding="utf-8").splitlines():
        if re.match(r"\s*(#|(- )?(if|name):)", line):  # a comment, a condition or a name of GitHub
            continue
        command = re.sub(r"\$\{\{.*?\}\}|\[\[.*?\]\]", "", line)  # an expression, a test of bash
        if "&&" in command:
            chained.append(line.strip())
    assert not chained, 'two commands go on two lines, not "a && b": the failure of "a" is lost'


def test_the_check_of_the_portable_zip_fails_for_a_damaged_file(tmp_path: Path) -> None:
    """``python -m zipfile -t`` names a damaged file, then ends with code 0. The line of the
    workflow is run here as its step runs it: the code that it gives is what the step looks at.
    """
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    assert "zipfile -t" not in text.replace('"python -m zipfile -t"', "")  # but in the comment
    line = re.search(
        r'^ +python -c "([^"\n]+)" \(Get-Item packages\\\*-portable\.zip\)\.FullName\n +(.+)$',
        text,
        re.MULTILINE,
    )
    assert line, "the check of the portable zip is no longer the line that this test runs"
    # PowerShell goes on after a program that failed: the next line is what stops the step.
    assert line[2] == "if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }"
    sound, damaged = tmp_path / "sound.zip", tmp_path / "damaged.zip"
    with zipfile.ZipFile(sound, "w") as archive:
        archive.writestr("BDStyler/BDStyler.exe", b"an application " * 64)
    content = bytearray(sound.read_bytes())
    content[content.index(b"an application") + 5] ^= 0xFF
    damaged.write_bytes(content)

    def code(*archives: Path) -> int:
        asked = [sys.executable, "-c", line[1], *map(str, archives)]
        return subprocess.run(asked, capture_output=True, check=False).returncode

    assert code(sound) == 0
    assert code(damaged) == 1
    assert code() == 1  # no zip at all
    assert code(sound, damaged) == 1  # more than the one that is expected
    assert code(sound, sound) == 1


def test_the_check_of_the_apk_wants_each_of_its_files() -> None:
    """``unzip -l`` with several names is content with one of them: an APK without ffprobe
    passed. ``unzip -t`` fails for each name that is missing.
    """
    text = (WORKFLOWS / "ci.yml").read_text(encoding="utf-8")
    tested = re.search(r'^ +unzip -tq? "\$package" ((?:.|\\\n)*?[^\\])\n', text, re.MULTILINE)
    assert tested, 'no "unzip -t" of the APK on a line of its own'
    assert set(tested[1].replace("\\\n", " ").split()) == IN_THE_APK


@on_linux
@pytest.mark.parametrize(
    ("releases", "code", "asked"),
    [
        ("v9.9.8\nv9.9.9\nv9.9.7\n", 0, ["api", "release upload"]),
        # No release yet; neither a longer tag nor a shorter one is taken for this one.
        ("v9.9.90\nv9.9.9rc1\nv9.9\n", 0, ["api", "release create", "release upload"]),
        ("", 0, ["api", "release create", "release upload"]),
        ("out of order", 1, ["api"]),
    ],
)
def test_a_draft_is_made_for_the_tag_only_when_it_has_no_release(
    tmp_path: Path, releases: str, code: int, asked: list[str]
) -> None:
    """A lookup that failed (the API, the network) was read as "no release yet": a second draft
    was made for the tag, and the packages went to it. The list of the releases decides, and a
    list that cannot be had stops the step.
    """
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text(FAKE_GH, encoding="utf-8", newline="\n")
    (tools / "gh").chmod(0o755)
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / "BDStyler-9.9.9-android-arm64.apk").write_bytes(b"apk")
    noted = tmp_path / "calls.txt"
    done = run_step(
        step_script("ci.yml", "Attach the packages to the release of the tag"),
        tmp_path,
        PATH=f"{tools}{os.pathsep}{os.environ['PATH']}",
        GH_CALLS=str(noted),
        GH_RELEASES=releases,
        TAG="v9.9.9",
        GITHUB_REPOSITORY="someone/BDStyler",
    )
    assert done.returncode == code, done.stdout + done.stderr
    calls = noted.read_text().splitlines()
    assert calls[0] == "api repos/someone/BDStyler/releases --paginate --jq .[].tag_name"
    assert [" ".join(call.split()[:2]) for call in calls[1:]] == asked[1:]
    if code:
        assert "HTTP 502" in done.stderr  # the reason is shown
        return
    assert calls[-1].startswith("release upload v9.9.9 packages/BDStyler-9.9.9-android-arm64.apk ")
    for call in calls:
        if call.startswith("release create"):  # a draft, of a tag that exists: never published here
            assert call.startswith("release create v9.9.9 ")
            assert {"--draft", "--verify-tag"} <= set(call.split())


@on_linux
@pytest.mark.parametrize(
    ("tag", "prerelease"),
    [
        ("v9.9.9", False),
        ("v10.0.0", False),
        ("v9.9.9a1", True),
        ("v9.9.9b1", True),
        ("v9.9.9rc12", True),
    ],
)
def test_a_beta_or_a_release_candidate_is_made_a_pre_release(
    tmp_path: Path, tag: str, prerelease: bool
) -> None:
    """A pre-release never takes the place of the latest version of the releases page."""
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "gh").write_text(FAKE_GH, encoding="utf-8", newline="\n")
    (tools / "gh").chmod(0o755)
    (tmp_path / "packages").mkdir()
    (tmp_path / "packages" / f"BDStyler-{tag[1:]}-android-arm64.apk").write_bytes(b"apk")
    noted = tmp_path / "calls.txt"
    done = run_step(
        step_script("ci.yml", "Attach the packages to the release of the tag"),
        tmp_path,
        PATH=f"{tools}{os.pathsep}{os.environ['PATH']}",
        GH_CALLS=str(noted),
        GH_RELEASES="v9.9.8\n",
        TAG=tag,
        GITHUB_REPOSITORY="someone/BDStyler",
    )
    assert done.returncode == 0, done.stdout + done.stderr
    (created,) = [c for c in noted.read_text().splitlines() if c.startswith("release create")]
    assert ("--prerelease" in created.split()) == prerelease
    assert {"--draft", "--verify-tag"} <= set(created.split())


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
