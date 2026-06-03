import json
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
FILE_LIST = ROOT / "FILE_LIST.json"


def tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.splitlines()


class FileListManifestTest(unittest.TestCase):
    def test_file_list_matches_git_tracked_files(self) -> None:
        payload = json.loads(FILE_LIST.read_text(encoding="utf-8"))
        files = payload.get("files")

        self.assertIsInstance(files, list)
        self.assertEqual(payload.get("count"), len(files))
        self.assertEqual(files, tracked_files())


if __name__ == "__main__":
    unittest.main()
