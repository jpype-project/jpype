# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#          http://www.apache.org/licenses/LICENSE-2.0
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
"""Every shape of Python error must cross JPype unchanged.

JPype runs Python code from C++ in many places: proxy methods called from
Java, Python callables used as functional interfaces, and dunder methods
read during conversions.  An error raised there is fetched, possibly carried
through Java as an exception, and restored for the caller.

Before Python 3.12 a pending error is a lazy (type, value, traceback)
triple: the value may be NULL (PyErr_SetNone, e.g. StopIteration from
next()) or an argument for the type rather than an instance
(PyErr_SetString, PyErr_SetObject).  JPype 1.8.0 crashed on the NULL value
(#1612).  On 3.12+ CPython normalizes at raise time, so these tests pass
trivially there and guard the older versions.

The tests are the product of SHAPES (how the error is raised) and SITES
(where JPype runs the raising code), so a new site or shape is one entry.
"""
import ctypes
import platform
import unittest

import jpype
from jpype import JArray, JClass, JDouble, JImplements, JInt, JOverride, JProxy
import common

_api = getattr(ctypes, "pythonapi", None)
if _api is not None:
    _api.PyErr_SetNone.argtypes = [ctypes.py_object]
    _api.PyErr_SetNone.restype = None
    _api.PyErr_SetObject.argtypes = [ctypes.py_object, ctypes.py_object]
    _api.PyErr_SetObject.restype = None


class _BrokenInit(Exception):
    """Normalizing this lazy error fails and raises RuntimeError instead."""

    def __init__(self, *args):
        raise RuntimeError("broken __init__")


def _set_none(cls):
    # Leaves cls pending with a NULL value, as C code raising with
    # PyErr_SetNone does.  ctypes returns the pending error unchanged.
    def raiser():
        _api.PyErr_SetNone(cls)
    return raiser


def _set_object(cls, value):
    # Leaves cls pending with value as the argument, not an instance.
    def raiser():
        _api.PyErr_SetObject(cls, value)
    return raiser


def _raise(exc):
    def raiser():
        raise exc
    return raiser


# name: (raiser, expected type, expected args or None, needs ctypes.pythonapi)
SHAPES = {
    "StopIterationFromNext": (lambda: next(iter([])), StopIteration, (), False),
    "NullValue": (_set_none(ValueError), ValueError, (), True),
    "NullKeyboardInterrupt": (_set_none(KeyboardInterrupt), KeyboardInterrupt, (), True),
    "NullSystemExit": (_set_none(SystemExit), SystemExit, (), True),
    "StringValue": (lambda: int("x"), ValueError, None, False),
    "TupleValue": (_set_object(KeyError, ("a", "b")), KeyError, ("a", "b"), True),
    "Instance": (_raise(ValueError("msg")), ValueError, ("msg",), False),
    "FailedNormalization": (_set_object(_BrokenInit, "x"), RuntimeError, ("broken __init__",), True),
}


def _optional():
    return JClass("java.util.Optional").empty()


def _site_proxy(f):
    _optional().orElseGet(JProxy("java.util.function.Supplier", dict={"get": f}))


def _site_implements(f):
    @JImplements("java.util.function.Supplier")
    class Supplier:
        @JOverride
        def get(self):
            return f()
    _optional().orElseGet(Supplier())


def _site_callable(f):
    # A Python callable converted to a functional interface.
    _optional().orElseGet(f)


def _site_nested_proxy(f):
    # Through Java and back twice: Python -> Java -> proxy -> Java -> proxy.
    _site_proxy(lambda: _site_proxy(f))


def _site_java_iterates_proxy(f):
    iterator = JProxy("java.util.Iterator",
                      dict={"hasNext": lambda: True, "next": f})
    iterable = JProxy("java.lang.Iterable", dict={"iterator": lambda: iterator})
    JClass("java.lang.String").join(",", iterable)


def _number(dunder, f):
    return type("Number", (), {dunder: lambda self: f()})()


def _site_index_cast(f):
    JInt(_number("__index__", f))


def _site_index_argument(f):
    # __index__ read while matching and converting a method argument.
    JClass("java.lang.Integer").valueOf(_number("__index__", f))


def _site_float_cast(f):
    JDouble(_number("__float__", f))


def _site_sequence_to_array(f):
    seq = type("Seq", (), {"__len__": lambda self: 1,
                           "__getitem__": lambda self, i: f()})()
    JArray(JInt)(seq)


SITES = {
    "Proxy": _site_proxy,
    "Implements": _site_implements,
    "Callable": _site_callable,
    "NestedProxy": _site_nested_proxy,
    "JavaIteratesProxy": _site_java_iterates_proxy,
    "IndexCast": _site_index_cast,
    "IndexArgument": _site_index_argument,
    "FloatCast": _site_float_cast,
    "SequenceToArray": _site_sequence_to_array,
}


class ExceptionSweepTestCase(common.JPypeTestCase):
    pass


def _make_test(site, raiser, expected, args, needs_api):
    def test(self):
        if needs_api and _api is None:
            raise unittest.SkipTest("needs ctypes.pythonapi (%s)" % platform.python_implementation())
        with self.assertRaises(expected) as cm:
            site(raiser)
        self.assertIs(type(cm.exception), expected)
        if args is not None:
            self.assertEqual(cm.exception.args, args)
    return test


for _site_name, _site in SITES.items():
    for _shape_name, (_raiser, _expected, _args, _needs_api) in SHAPES.items():
        _test = _make_test(_site, _raiser, _expected, _args, _needs_api)
        _test.__name__ = "test%s_%s" % (_site_name, _shape_name)
        setattr(ExceptionSweepTestCase, _test.__name__, _test)
del _site_name, _site, _shape_name, _raiser, _expected, _args, _needs_api, _test
