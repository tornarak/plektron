"""Nothing git tracks names a directory of the machine it was written on. The repository is
public, and a generated record takes whatever path it was handed (`layout.recorded`)."""
import subprocess

from harness.layout import repo_root

#: A home directory, or a person's own folder spelled from it. `/home/x/` is the tests' own
#: invented one; a program's standard folder (`~/.claude/projects`) names nobody.
MACHINE_PATH = r"/(home|Users)/(?!x/)[A-Za-z]|~/(Documents|Downloads|Desktop|Projects)\b"


def test_no_tracked_file_names_a_home_directory():
    got = subprocess.run(["git", "grep", "-IlP", MACHINE_PATH], cwd=repo_root(),
                         capture_output=True, text=True, check=False)
    assert got.returncode in (0, 1), got.stderr
    files = got.stdout.splitlines()
    assert not files, (f"{len(files)} tracked files name a directory of this machine, "
                       f"{files[:5]} first: spell the path from the repository or the text")
