import copy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from update import update


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        source = Path('bucket/kosh.json')
        self.file = Path(temp.name) / source.name
        self.file.write_bytes(source.read_bytes())
        self.sums = b""
        self.data = dict(tagName="v999.0.0", isPrerelease=False, isDraft=False, assets=[])
        for suffix in ["universal.dmg", "x86_64-windows.zip", "aarch64-windows.zip"]:
            name = "Kosh-999.0.0-" + suffix
            digest = sha256(name.encode()).hexdigest()
            self.data["assets"].append(dict(name=name, digest="sha256:" + digest))
            self.sums += f"{digest}  {name}\n".encode()
        self.data["assets"].append(dict(name="SHA256SUMS.txt", digest="sha256:" + sha256(self.sums).hexdigest()))

    def test_update_and_repeat(self):
        update(self.data, self.sums, self.file)
        text = self.file.read_text()
        self.assertIn("999.0.0", text)
        if self.file.suffix == ".json":
            self.assertEqual(json.loads(text)["version"], "999.0.0")
        update(self.data, self.sums, self.file)
        self.assertEqual(text, self.file.read_text())

    def test_reject_before_writing(self):
        previous = self.file.read_bytes()
        for key, value in [("isDraft", True), ("isPrerelease", True), ("tagName", "v1.2.3/bad")]:
            with self.assertRaises(ValueError):
                update({**self.data, key: value}, self.sums, self.file)
        data = copy.deepcopy(self.data)
        data["assets"][0]["digest"] = "sha256:" + "0"*64
        with self.assertRaises(ValueError):
            update(data, self.sums, self.file)
        with self.assertRaises(ValueError):
            update(self.data, self.sums + b"\n", self.file)
        self.assertEqual(previous, self.file.read_bytes())


if __name__ == "__main__":
    unittest.main()
