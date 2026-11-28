"""Smoke test for a freshly built wheel: start the JVM and round-trip a Java
exception through _jpype.  Run by cibuildwheel after installing the wheel."""
import jpype
import jpype.imports  # noqa: F401  (enables "from java.lang import ...")
import _jpype

print("jpype", jpype.__version__, "from", _jpype.__file__)
jpype.startJVM()
from java.lang import Integer, NumberFormatException, String

try:
    Integer.parseInt("not a number")
except NumberFormatException:
    pass
else:
    raise SystemExit("expected NumberFormatException")
assert str(String("ok").toUpperCase()) == "OK"
print("JVM start and exception round trip OK")
