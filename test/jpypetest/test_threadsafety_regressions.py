# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.
#
#   See NOTICE file for details.
#
# *****************************************************************************
"""Regressions for races found while reviewing the free-threaded support.

Every scenario that touches process-wide state (JVM start, registered
conversions, patched hooks) runs in its own interpreter, so these tests are
safe under the parallel runner.
"""
import os
from pathlib import Path
import subprocess
import sys
import unittest


CLASSES = Path(__file__).resolve().parents[1] / "classes"


def _run(script, marker, timeout=60):
    env = dict(os.environ)
    # The scenarios control the classpath themselves.
    env.pop("CLASSPATH", None)
    result = subprocess.run(
        [sys.executable, "-c", script, str(CLASSES)],
        capture_output=True, text=True, timeout=timeout, env=env,
    )
    output = result.stdout + result.stderr
    if result.returncode != 0 or marker not in result.stdout:
        raise AssertionError("scenario failed (rc=%d):\n%s" % (result.returncode, output))


class DocBuildDeadlockTest(unittest.TestCase):

    def testDocReadFromCustomizerDuringConcurrentDocBuild(self):
        """A customizer reading __doc__ must not deadlock against a doc build.

        Thread A builds ArrayList.__doc__ and, while doing so, needs a class
        wrapper (type factory monitor).  Thread B holds that monitor while
        running a customizer that reads ArrayList.__doc__.  If B waits for A's
        build to finish, neither thread can make progress.
        """
        script = r'''
import os
import sys
import threading
import _jpype
import jpype

X = "java.util.ArrayList"
Y = "jpype.overloads.DerivedTest"
a_building = threading.Event()
b_in_post = threading.Event()
errors = []
original_doc = _jpype._jclassDoc

def doc(cls):
    if cls.__name__ == X and threading.current_thread().name == "A":
        if not b_in_post.wait(10):
            raise RuntimeError("B never entered the customizer")
        a_building.set()
        jpype.JClass(Y)   # blocks on the type factory monitor held by B
    return original_doc(cls)

_jpype._jclassDoc = doc
jpype.startJVM(classpath=[sys.argv[1]])
ArrayList = jpype.JClass(X)

@jpype.JImplementationFor(Y)
class _Customizer:
    def __jclass_init__(cls):
        if threading.current_thread().name == "B":
            b_in_post.set()
            if not a_building.wait(10):
                raise RuntimeError("A never started building the doc")
            ArrayList.__doc__

def run(fn):
    def target():
        try:
            fn()
        except BaseException as ex:
            errors.append(ex)
    return target

a = threading.Thread(target=run(lambda: ArrayList.__doc__), name="A", daemon=True)
b = threading.Thread(target=run(lambda: jpype.JClass(Y)), name="B", daemon=True)
b.start()
a.start()
a.join(20)
b.join(20)
if a.is_alive() or b.is_alive():
    print("DEADLOCK", flush=True)
    os._exit(1)   # threads are stuck in native code; do not wait for them
assert not errors, errors
assert isinstance(ArrayList.__doc__, str)
print("NO DEADLOCK", flush=True)
'''
        _run(script, "NO DEADLOCK")


class SlotTraverseRaceTest(unittest.TestCase):

    def testTraverseWhileSlotsChange(self):
        """tp_traverse reads the lazy slots without a lock.

        This is only safe because every caller of tp_traverse stops the world
        on free-threaded builds.  Replace __doc__/__annotations__ on shared
        method objects while other threads collect and call
        gc.get_referents(), which would visit freed objects otherwise.
        """
        script = r'''
import gc
import threading
import jpype

jpype.startJVM()
s = jpype.JClass("java.lang.String")("x")
methods = [getattr(s, n) for n in ("length", "trim", "isEmpty", "hashCode")] * 8
stop = threading.Event()
errors = []

def writer(i):
    try:
        n = 0
        while not stop.is_set():
            m = methods[(i + n) % len(methods)]
            m.__doc__ = "doc %d %d" % (i, n)   # a fresh object every time
            m.__annotations__ = {"return": str(n)}
            m.__doc__
            n += 1
    except BaseException as ex:
        errors.append(ex)

def collector():
    try:
        while not stop.is_set():
            gc.collect()
            for m in methods:
                gc.get_referents(m)
    except BaseException as ex:
        errors.append(ex)

threads = [threading.Thread(target=writer, args=(i,)) for i in range(4)]
threads += [threading.Thread(target=collector) for _ in range(2)]
for t in threads:
    t.start()
stop.wait(3)
stop.set()
for t in threads:
    t.join(30)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
print("TRAVERSE OK", flush=True)
'''
        _run(script, "TRAVERSE OK", timeout=60)


class ClassDocSlotTest(unittest.TestCase):

    def testSetDoc(self):
        """``__doc__`` of a class can be set, replaced and deleted."""
        script = r'''
import gc
import weakref
import jpype

class Doc(str):
    pass

jpype.startJVM()
cls = jpype.JClass("java.util.ArrayList")
doc = Doc("first")
ref = weakref.ref(doc)
cls.__doc__ = doc
assert cls.__doc__ is doc
del doc
gc.collect()
assert ref() is not None, "the class does not keep its __doc__"
cls.__doc__ = "second"
gc.collect()
assert cls.__doc__ == "second", cls.__doc__
assert ref() is None, "the replaced __doc__ was not released"
del cls.__doc__
assert isinstance(cls.__doc__, str) and cls.__doc__ != "second", cls.__doc__
print("SETDOC OK", flush=True)
'''
        _run(script, "SETDOC OK")

    def testDocSetWhileClassIsCreated(self):
        """A ``__doc__`` set by ``__init_subclass__`` is kept.

        It runs inside type.__new__, before the type's own init.
        """
        script = r'''
import jpype

@jpype.JImplementationFor("java.util.zip.Adler32", base=True)
class Base:
    def __init_subclass__(cls, **kwargs):
        cls.__doc__ = "from __init_subclass__"

jpype.startJVM()
cls = jpype.JClass("java.util.zip.Adler32")
assert cls.__doc__ == "from __init_subclass__", cls.__doc__
print("EARLY DOC OK", flush=True)
'''
        _run(script, "EARLY DOC OK")

    def testFailedBuildIsNotCached(self):
        """An error while building ``__doc__`` is raised, and not cached."""
        script = r'''
import _jpype
import jpype

fail = True

def wrap(original):
    def build(*args):
        if fail:
            raise RuntimeError("build failed")
        return original(*args)
    return build

_jpype._jclassDoc = wrap(_jpype._jclassDoc)
_jpype.getMethodDoc = wrap(_jpype.getMethodDoc)
jpype.startJVM()
cls = jpype.JClass("java.util.ArrayList")
for obj in (cls, cls.add):
    fail = True
    try:
        obj.__doc__
    except RuntimeError as ex:
        assert str(ex) == "build failed", ex
    else:
        raise AssertionError("no error from %r" % obj)
    fail = False
    assert isinstance(obj.__doc__, str), obj
print("FAILED BUILD OK", flush=True)
'''
        _run(script, "FAILED BUILD OK")


class LazySlotFirstAccessTest(unittest.TestCase):

    def testFirstAccessPublishesOneObject(self):
        """Concurrent first reads of a lazy slot return one object.

        ``__doc__``, ``__annotations__`` and ``__code__`` of a method and
        ``__doc__`` of a class are built on first access.  Every thread racing
        to build one must get the same object, and so must later reads; the
        unsynchronized slots used to hand each racer its own result and keep
        whichever was stored last.
        """
        script = r'''
import threading
import _jpype
import jpype

original_code = _jpype.getMethodCode

def code(method):
    # The code object of a nested function is shared by all its instances.
    # Give each build its own, so that two builds can be told apart.
    func = original_code(method)
    func.__code__ = func.__code__.replace()
    return func

_jpype.getMethodCode = code
jpype.startJVM()
threads_count = 8
barrier = threading.Barrier(threads_count, timeout=30)
errors = []
mismatch = []
# Methods nobody has touched yet in this interpreter: their __doc__,
# __annotations__ and __code__ slots are still empty.
names = ("add", "remove", "contains", "indexOf", "lastIndexOf", "subList",
         "toArray", "removeIf", "retainAll", "ensureCapacity", "trimToSize",
         "replaceAll", "sort", "spliterator", "forEach")
classes = [jpype.JClass(c) for c in ("java.util.ArrayList", "java.util.LinkedList",
                                    "java.util.Vector")]
methods = [getattr(c, n) for c in classes for n in names if hasattr(c, n)]
results = [[None] * threads_count for _ in methods]
class_docs = [[None] * threads_count for _ in classes]

# Build the metadata of another class first, so that the threads race on the
# slots and not on the first use of the reflection methods.
HashMap = jpype.JClass("java.util.HashMap")
HashMap.__doc__
for m in (HashMap.put, HashMap.remove):
    m.__doc__, m.__annotations__, m.__code__

def work(t):
    try:
        # The classes go first: building the __doc__ of a method reads the
        # __doc__ of its class.
        for i, c in enumerate(classes):
            barrier.wait()
            class_docs[i][t] = c.__doc__
        for i, m in enumerate(methods):
            barrier.wait()
            results[i][t] = (m.__doc__, m.__annotations__, m.__code__)
    except BaseException as ex:
        errors.append(ex)
        barrier.abort()

threads = [threading.Thread(target=work, args=(t,)) for t in range(threads_count)]
for t in threads:
    t.start()
for t in threads:
    t.join(120)
assert all(not t.is_alive() for t in threads), "hang"
assert not errors, errors
for c, values in zip(classes, class_docs):
    assert isinstance(values[0], str), values[0]
    if any(v is not values[0] for v in values) or c.__doc__ is not values[0]:
        mismatch.append((c.__name__, "__doc__"))
for m, per_thread in zip(methods, results):
    for k, key in enumerate(("__doc__", "__annotations__", "__code__")):
        values = [r[k] for r in per_thread]
        if any(v is not values[0] for v in values):
            mismatch.append((m.__qualname__, key))
        if getattr(m, key) is not values[0]:
            mismatch.append((m.__qualname__, key, "later read"))
assert not mismatch, mismatch[:10]
print("SLOTS OK", len(methods), flush=True)
'''
        _run(script, "SLOTS OK", timeout=300)
