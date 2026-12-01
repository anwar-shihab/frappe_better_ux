"""Stand-in for `bench console` in tests: reads Python from stdin and runs it with a fake `frappe`.

Usage: python fake_console.py PACKAGE_DIR [--fail]
Only the calls discover.py makes on an empty site are implemented. Fictional, no real bench needed.
"""
import sys
import types

pkg = sys.argv[1]
fail = "--fail" in sys.argv


class Meta:
    def has_field(self, name):
        return False


class DB:
    def exists(self, *a, **k):
        return False

    def get_value(self, *a, **k):
        return None


frappe = types.SimpleNamespace(
    __version__="16.0.0-test",
    db=DB(),
    get_app_path=lambda app: pkg,
    get_module_list=lambda app: ["Acme Rent"],
    get_meta=lambda dt: Meta(),
    get_all=lambda *a, **k: [],
)
if fail:
    frappe.get_app_path = lambda app: (_ for _ in ()).throw(RuntimeError("boom"))
src = sys.stdin.read()
g = {"frappe": frappe, "exit": lambda *a: None, "__name__": "__main__"}
for line in src.splitlines():
    if line.strip() == "exit()":
        break
    exec(line, g)
