import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from extra_import_check import audit, declared, main


def project():
    return {"name": "demo", "dependencies": ["numpy", "scikit-learn"],
            "optional-dependencies": {"datasets": ["torch", "torchvision"],
                                      "all": ["demo[datasets]"]}}


class ExtraImportCheckTests(unittest.TestCase):
    def test_base(self):
        self.assertEqual(declared(project(), []), {"numpy", "scikit-learn"})

    def test_named_extra(self):
        self.assertEqual(declared(project(), ["datasets"]), {"numpy", "scikit-learn", "torch", "torchvision"})

    def test_recursive_extra(self):
        self.assertEqual(declared(project(), ["all"]), declared(project(), ["datasets"]))

    def test_unknown(self):
        with self.assertRaises(ValueError):
            declared(project(), ["missing"])

    def test_cycle(self):
        p = {"name": "x", "optional-dependencies": {"a": ["x[b]", "numpy"], "b": ["x[a]", "scipy"]}}
        self.assertEqual(declared(p, ["a"]), {"numpy", "scipy"})

    def test_markers(self):
        p = {"name":"x", "dependencies":["numpy; python_version >= '3.0'", "old; python_version < '3.0'"],
             "optional-dependencies": {"a": ["scipy; extra == 'a'", "other; extra == 'b'"]}}
        self.assertEqual(declared(p, ["a"]), {"numpy", "scipy"})

    def test_distribution_mapping_and_missing(self):
        src = "import numpy\nfrom sklearn.preprocessing import StandardScaler\nfrom keras.datasets import mnist"
        rows = audit(src,"mnist.py",declared(project(),["datasets"]),{"sklearn":"scikit-learn"},set())
        self.assertEqual([(r.line,r.module,r.distribution) for r in rows],[(3,"keras","keras")])

    def test_local_relative_and_stdlib(self):
        self.assertEqual(audit("import json\nfrom . import utils\nimport demo.x", "x.py",set(),{},{"demo"}),[])

    def test_guarded_and_lazy_imports_ignored(self):
        src = "if FLAG:\n import conditional\ntry:\n import optional\nexcept ImportError:\n pass\ndef f():\n import lazy"
        self.assertEqual(audit(src,"x.py",set(),{},set()),[])

    def test_multiple_modules(self):
        rows = audit("import torch, keras, numpy", "x.py", {"torch"}, {}, set())
        self.assertEqual([r.module for r in rows], ["keras", "numpy"])

    def test_cli_json_and_status(self):
        with TemporaryDirectory() as temp:
            pyproject = Path(temp)/"pyproject.toml"
            src = Path(temp)/"sample.py"
            pyproject.write_text('[project]\nname="demo"\ndependencies=["numpy"]\n[project.optional-dependencies]\ndatasets=["torch"]',encoding="utf-8")
            src.write_text("import torch\nimport keras",encoding="utf-8")
            args = [str(pyproject),str(src),"--extra","datasets","--json"]
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(main(args),1)
            self.assertEqual(json.loads(out.getvalue())[0]["module"],"keras")
            src.write_text("import torch",encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(args),0)
            src.write_text("import (",encoding="utf-8")
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(args),2)


if __name__ == "__main__":
    unittest.main()
