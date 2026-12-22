/*****************************************************************************
   Licensed under the Apache License, Version 2.0 (the "License");
   you may not use this file except in compliance with the License.
   You may obtain a copy of the License at

		http://www.apache.org/licenses/LICENSE-2.0

   Unless required by applicable law or agreed to in writing, software
   distributed under the License is distributed on an "AS IS" BASIS,
   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
   See the License for the specific language governing permissions and
   limitations under the License.

   See NOTICE file for details.
 *****************************************************************************/
#include <cstddef>
#include "jpype.h"
#include "pyjp.h"
#include <structmember.h>
#include "jp_boxedtype.h"

// No extern "C" block here: MSVC (/EHsc) assumes a function with C linkage
// never throws, so a throwing helper inside one (charClass raises
// JVMNotRunning) escaped the slot's catch and terminated the process.  The
// exported names keep C linkage from their declarations in pyjp.h.
PyTypeObject *PyJPChar_Type = nullptr;

// m_Data is a fixed 4 bytes regardless of the boxed value (enough for one
// UCS-2 code point + null in any compact-unicode kind), so -- unlike
// PyLong/PyFloat subclasses in pyjp_number.cpp -- there's no value-dependent
// sizing hazard here.  Char can go straight to concrete like Exception/Array/
// Buffer: single inheritance below Object (plus str, which is trivially
// compatible since Object is kept layout-trivial).
//
// No trailing jvalue field at all: the character value already lives in
// m_Data, and tp_jvalue (charJValue, below) reconstructs a jvalue from it
// on demand -- boxing via a real JNI call only when this instance's class
// is boxed Character.
struct PyJPChar
{
	PyCompactUnicodeObject m_Obj;
	char m_Data[4];
} ;

#define _PyUnicode_LENGTH(op) (((PyASCIIObject *)(op))->length)
#define _PyUnicode_STATE(op) (((PyASCIIObject *)(op))->state)
#define _PyUnicode_HASH(op) (((PyASCIIObject *)(op))->hash)
#define _PyUnicode_WSTR(op) (((PyASCIIObject*)(op))->wstr)
#define _PyUnicode_WSTR_LENGTH(op)  (((PyCompactUnicodeObject*)(op))->wstr_length)

// The character JChar() is given, or (Py_UCS4) -1 if it is not one.
static Py_UCS4 ord(PyObject *c)
{
	// str and bytes go through the same conversion as assignment into a
	// char, so the rules (Latin-1 bytes, nothing outside the BMP) live in
	// one place.
	if ((PyUnicode_Check(c) || PyBytes_Check(c)) && JPPyString::checkCharUTF16(c))
		return JPPyString::asCharUTF16(c);
	// bytearray is accepted only here: checkCharUTF16 leaves it out so that
	// it does not match char[] (#598).
	if (PyByteArray_Check(c) && PyByteArray_GET_SIZE(c) == 1)
		return (Py_UCS4) ((unsigned char) *PyByteArray_AS_STRING(c));
	return (Py_UCS4) - 1;
}

// The class of a Java char value, or nullptr for any other object.
// shutdownJVM() frees the JPClass, so every slot reaches it through here
// and raises JVMNotRunning after shutdown instead of using it.
static JPClass *charClass(PyObject *obj)
{
	JPClass *cls = PyJPValue_getJPClass(obj);
	if (cls != nullptr)
		_ASSERT_JVM_RUNNING(JPContext_global);
	return cls;
}

// cls overload lets callers that already looked up charClass(self)
// (has0/has1 checks, str/repr's own required-slot check, ...) skip repeating
// that lookup.
static int isNullClass(PyObject *self, JPClass *cls)
{
	if (cls == nullptr)
		return 1;
	if (cls->isPrimitive())
		return 0;
	// Char keeps no per-instance storage (see charJValue below): a real Java
	// null is instead the per-class nullBoxed singleton, an identity check.
	if (PyJPClass_GetJValueFn(Py_TYPE(self)) != nullptr)
		return self == PyJPClass_GetNullBoxed(Py_TYPE(self));
	JPJavaFrame frame = JPJavaFrame::outer();
	return PyJPValue_getJValue(frame, self).l == nullptr;
}

static int isNull(PyObject *self)
{
	return isNullClass(self, charClass(self));
}

static PyObject* notSupported()
{
	PyErr_SetString(PyExc_TypeError, "unsupported operation");
	return nullptr;
}

static int assertNotNullClass(PyObject *self, JPClass *cls)
{
	if (!isNullClass(self, cls))
		return 0;
	PyErr_SetString(PyExc_TypeError, "jchar cast of null pointer");
	return 1;
}

static int assertNotNull(PyObject *self)
{
	return assertNotNullClass(self, charClass(self));
}

PyObject *PyJPChar_Create(PyTypeObject *type, Py_UCS2 p)
{
	// Allocate a new string type (derived from UNICODE)
	PyJPChar  *self = (PyJPChar*) type->tp_alloc(type, 0);
	if (self == nullptr)
		return nullptr;

	// Set up a wide char with value of zero
	self->m_Data[0] = 0;
	self->m_Data[1] = 0;
	self->m_Data[2] = 0;
	self->m_Data[3] = 0;

	// Values taken from internal/cpython/unicode.h

	// Mark the type in unicode
	_PyUnicode_LENGTH(self) = 1;
	_PyUnicode_HASH(self) = -1;

	_PyUnicode_STATE(self).compact = 1;
	_PyUnicode_STATE(self).interned = 0;

#if PY_VERSION_HEX < 0x030c0000
	_PyUnicode_STATE(self).ready = 1;
#endif

	// Copy the value based on the length
	if (p < 128)
	{
		_PyUnicode_STATE(self).ascii = 1;
		_PyUnicode_STATE(self).kind = PyUnicode_1BYTE_KIND;

		// self's real allocation is sizeof(struct PyJPChar) -- a full
		// PyCompactUnicodeObject plus m_Data[4] -- so indexing past the
		// (smaller) PyASCIIObject header stays in-bounds, matching CPython's
		// own PyUnicode_1BYTE_DATA for ascii-compact strings.
		char *data = (char*) &((PyASCIIObject*) self)[1];
		data[0] = (char) p;
		data[1] = 0;
	} else if (p < 256)
	{
		_PyUnicode_STATE(self).ascii = 0;
		_PyUnicode_STATE(self).kind = PyUnicode_1BYTE_KIND;

		// See the ASCII branch above; here the data trails the full
		// PyCompactUnicodeObject header, matching CPython's layout for
		// compact non-ASCII 1-byte-kind strings.
		char *data = (char*) &((PyCompactUnicodeObject*) self)[1];
		data[0] = (char) p;
		data[1] = 0;

#if PY_VERSION_HEX < 0x030c0000
		_PyUnicode_WSTR_LENGTH(self) = 0;
		_PyUnicode_WSTR(self) = nullptr;
#endif
		self->m_Obj.utf8 = NULL;
		self->m_Obj.utf8_length = 0;
	} else
	{
		_PyUnicode_STATE(self).ascii = 0;
		_PyUnicode_STATE(self).kind = PyUnicode_2BYTE_KIND;

		// Same reasoning as the Latin-1 branch above; m_Data[4] is sized
		// exactly for this (worst-case, 2-byte-kind) offset, ending at
		// sizeof(struct PyJPChar).
		auto *data = (Py_UCS2*) &((PyCompactUnicodeObject*) self)[1];
		data[0] = p;
		data[1] = 0;
#if PY_VERSION_HEX < 0x030c0000
		if (sizeof (wchar_t) == 2)
		{
			_PyUnicode_WSTR_LENGTH(self) = 1;
			_PyUnicode_WSTR(self) = (wchar_t *) data;
		} else
		{
			_PyUnicode_WSTR_LENGTH(self) = 0;
			_PyUnicode_WSTR(self) = nullptr;
		}
#endif
		self->m_Obj.utf8 = nullptr;
		self->m_Obj.utf8_length = 0;
	}

	return (PyObject*) self;
}

/** This one is just used for initializing so the local copy matches.
 */
Py_UCS2 fromJPValue(const JPValue & value)
{
	JPJavaFrame frame = JPJavaFrame::outer();
	JPClass* cls = value.getClass();
	if (cls->isPrimitive())
		return (Py_UCS2) (value.getValue().c);
	JPPrimitiveType* pcls = (dynamic_cast<JPBoxedType*>( cls))->getPrimitive();
	if (value.getValue().l == nullptr)
		return (Py_UCS2) - 1;
	else
		return (Py_UCS2) (pcls->getValueFromObject(frame, value).getValue().c);
}

/** Get the value of the char.  Does not touch Java.
 */
Py_UCS2 fromJPChar(PyJPChar *self)
{
	if (_PyUnicode_STATE(self).ascii == 1)
	{
		auto *data = (Py_UCS1*) &(((PyASCIIObject*) self)[1]);
		return data[0];
	}
	if (_PyUnicode_STATE(self).kind == PyUnicode_1BYTE_KIND)
	{
		auto *data = (Py_UCS1*) &(((PyCompactUnicodeObject*) self)[1]);
		return data[0];
	}
	auto *data = (Py_UCS2*) &(((PyCompactUnicodeObject*) self)[1]);
	return data[0];
}

// tp_jvalue for the char family: reconstructs a jvalue from the instance's
// own character data, boxing via a real JNI call only when this instance's
// class is boxed Character. The null-boxed singleton is special-cased first
// so it costs a pointer compare, not a JNI round trip.
static jvalue charJValue(JPJavaFrame& frame, PyObject* self)
{
	JPClass *cls = PyJPValue_getJPClass(self);
	jvalue prim{};
	prim.c = fromJPChar((PyJPChar*) self);
	if (cls == nullptr || cls->isPrimitive())
		return prim;
	if (self == PyJPClass_GetNullBoxed(Py_TYPE(self)))
	{
		jvalue null_{};
		return null_;
	}
	jvalue out{};
	out.l = (dynamic_cast<JPBoxedType*>(cls))->box(frame, prim);
	return out;
}

static PyObject * PyJPChar_new(PyTypeObject *type, PyObject *pyargs, PyObject * kwargs)
{
	JP_PY_TRY("PyJPChar_new");
	if (kwargs != nullptr && PyDict_Size(kwargs) > 0)
	{
		PyErr_Format(PyExc_TypeError, "%s() takes no keyword arguments", type->tp_name);
		return nullptr;
	}
	// shutdownJVM() frees the class; check before anything reads it.
	_ASSERT_JVM_RUNNING(JPContext_global);
	// Get the Java class from the type.
	JPClass *cls = PyJPClass_getJPClass((PyObject*) type);
	if (cls == nullptr)
	{  // GCOVR_EXCL_START
		PyErr_SetString(PyExc_TypeError, "Java class type is incorrect");
		return nullptr;
	}  // GCOVR_EXCL_STOP

	// Create an instance (this may fail)
	if (PyTuple_Size(pyargs) != 1)
	{
		PyErr_SetString(PyExc_TypeError, "Java chars require one argument");
		return nullptr;
	}

	JPValue jv;
	PyObject *in = PyTuple_GetItem(pyargs, 0);
	// A Java null Character is stored as U+0000; it has no value to copy.
	if (PyObject_TypeCheck(in, PyJPChar_Type) && assertNotNull(in))
		return nullptr;
	// A boxed Character of a str outside the BMP has always raised
	// OverflowError, where JChar and assignment into a char raise
	// ValueError; keep the type for callers that catch it.
	if (!cls->isPrimitive() && PyUnicode_Check(in) && PyUnicode_GetLength(in) == 1
			&& PyUnicode_ReadChar(in, 0) > 0xffff)
	{
		PyErr_SetString(PyExc_OverflowError, "Unable to convert int into char range");
		return nullptr;
	}
	Py_UCS4 cv = ord(in);
	if (cv == (Py_UCS4) - 1 && PyErr_Occurred())
		return nullptr;

	JPJavaFrame frame = JPJavaFrame::outer();
	if (cv != (Py_UCS4) - 1)
	{
		JPPyObject v = JPPyObject::call(PyLong_FromLong(cv));
		JPPyObject args0 = JPPyTuple_Pack(v.get());
		JPPyObjectVector args(args0.get());
		jv = cls->newInstance(frame, args);
	} else if (PyIndex_Check(in))
	{
		JPPyObjectVector args(pyargs);
		jv = cls->newInstance(frame, args);
	} else if (PyNumber_Check(in))
	{
		// A number that isn't an integer (a float, Decimal, ...) truncates
		// as int() does, which raises for NaN and infinities, and must fit a
		// char.
		JPPyObject v = JPPyObject::call(PyNumber_Long(in));
		long long c = PyLong_AsLongLong(v.get());
		if (c == -1)
			JP_PY_CHECK();
		if (c < 0 || c > 65535)
			JP_RAISE(PyExc_OverflowError, "Cannot convert value to Java char");
		JPPyObject args0 = JPPyTuple_Pack(v.get());
		JPPyObjectVector args(args0.get());
		jv = cls->newInstance(frame, args);
	} else
	{
		// This is not strictly true as we can cast a float to a char
		PyErr_SetString(PyExc_TypeError, "Java require index or str with length 1");
		return nullptr;
	}

	PyObject *self = PyJPChar_Create(type, fromJPValue(jv));
	JP_PY_CHECK();
	PyJPValue_assignJavaSlot(frame, self, jv);
	return self;
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_str(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_str");
	JPClass *cls = charClass((PyObject*) self);
	if (cls == nullptr)
	{  // GCOVR_EXCL_START
		// A slot is required
		PyErr_SetString(PyExc_TypeError, "Java slot is not set on Java char");
		return nullptr;
	}  // GCOVR_EXCL_STOP
	if (isNullClass((PyObject*) self, cls))
		return JPPyString::fromStringUTF8("None").keep();
	return PyUnicode_FromOrdinal(fromJPChar(self));
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_repr(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_repr");
	JPClass *cls = charClass((PyObject*) self);
	if (cls == nullptr)
	{  // GCOVR_EXCL_START
		// A slot is required
		PyErr_SetString(PyExc_TypeError, "Java slot is not set on Java char");
		return nullptr;
	}  // GCOVR_EXCL_STOP
	if (isNullClass((PyObject*) self, cls))
		return JPPyString::fromStringUTF8("None").keep();
	return PyUnicode_Type.tp_repr((PyObject*) self);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_index(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_index");
	if (assertNotNull((PyObject*) self))
		return nullptr;
	return PyLong_FromLong(fromJPChar(self));
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_float(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_float");
	if (assertNotNull((PyObject*) self))
		return nullptr;
	return PyFloat_FromDouble(fromJPChar(self));
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_abs(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_nop");
	if (assertNotNull((PyObject*) self))
		return nullptr;

	// Promote to int as per Java rules
	JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar(self)));
	return PyLong_Type.tp_as_number->nb_absolute(v.get());
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static Py_ssize_t PyJPChar_len(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_nop");
	if (assertNotNull((PyObject*) self))
		return -1;
	return 1;
	JP_PY_CATCH(-1);  // GCOVR_EXCL_LINE
}

// The Java class of an operand only if it really is a Java char (JChar or
// java.lang.Character).  Other Java values (String, Integer, Double, ...)
// are not chars and must not be read with fromJPChar; they take the
// plain-operand path instead.
static JPClass *charOperandClass(PyObject *obj)
{
	if (!PyObject_TypeCheck(obj, PyJPChar_Type))
		return nullptr;
	return charClass(obj);
}

// A non-char operand that is a Java null (for example JObject(None, JInt))
// must raise rather than be handed to PyNumber_*, which would read the null
// singleton as 0.  Plain Python operands have no Java class and pass.
static int assertOperandNotNull(PyObject *obj)
{
	JPClass *cls = charClass(obj);
	if (cls == nullptr)
		return 0;
	return assertNotNullClass(obj, cls);
}

static PyObject *apply(PyObject *first, PyObject *second, PyObject* (*func)(PyObject*, PyObject*))
{
	JPClass *cls0 = charOperandClass(first);
	JPClass *cls1 = charOperandClass(second);
	if (cls0 != nullptr && cls1 != nullptr)
	{
		if (assertNotNullClass(first, cls0))
			return nullptr;
		if (assertNotNullClass(second, cls1))
			return nullptr;
		JPPyObject v1 = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)first)));
		JPPyObject v2 = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)second)));
		return func(v1.get(), v2.get());
	}
	else if (cls0 != nullptr)
	{
		if (assertNotNullClass(first, cls0) || assertOperandNotNull(second))
			return nullptr;
		// Promote to int as per Java rules
		JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)first)));
		return func(v.get(), second);
	}
	else if (cls1 != nullptr)
	{
		if (assertNotNullClass(second, cls1) || assertOperandNotNull(first))
			return nullptr;
		// Promote to int as per Java rules
		JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)second)));
		return func(first, v.get());
	}
	return notSupported();
}


static  PyObject *PyJPChar_and(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_and");
	return apply(first, second, PyNumber_And);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_or(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_or");
	return apply(first, second, PyNumber_Or);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_xor(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_xor");
	return apply(first, second, PyNumber_Xor);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_add(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_add");
	JPClass *cls0 = charOperandClass(first);
	JPClass *cls1 = charOperandClass(second);
	if (cls0 != nullptr && cls1 != nullptr)
	{
		if (assertNotNullClass(first, cls0))
			return nullptr;
		if (assertNotNullClass(second, cls1))
			return nullptr;
		JPPyObject v1 = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)first)));
		JPPyObject v2 = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)second)));
		return PyNumber_Add(v1.get(), v2.get());
	}
	else if (cls0 != nullptr)
	{
		if (assertNotNullClass(first, cls0) || assertOperandNotNull(second))
			return nullptr;
		if (PyUnicode_Check(second))
			return PyUnicode_Concat(first, second);

		// Promote to int as per Java rules
		JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)first)));
		return PyNumber_Add(v.get(), second);
	}
	else if (cls1 != nullptr)
	{
		if (assertNotNullClass(second, cls1) || assertOperandNotNull(first))
			return nullptr;
		if (PyUnicode_Check(first))
			return PyUnicode_Concat(first, second);

		// Promote to int as per Java rules
		JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*)second)));
		return PyNumber_Add(first, v.get());
	}
	return notSupported();
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}


static  PyObject *PyJPChar_subtract(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_subtract");
	return apply(first, second, PyNumber_Subtract);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_mult(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_mult");
	return apply(first, second, PyNumber_Multiply);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_rshift(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_rshift");
	return apply(first, second, PyNumber_Rshift);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_lshift(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_lshift");
	return apply(first, second, PyNumber_Lshift);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_floordiv(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_floordiv");
	return apply(first, second, PyNumber_FloorDivide);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_truediv(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_truediv");
	return apply(first, second, PyNumber_TrueDivide);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_mod(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_mod");
	// JChar is a str subclass, so for "%s" % c CPython tries this slot
	// before str's.  Leave string formatting to str.
	if (charOperandClass(first) == nullptr && PyUnicode_Check(first))
		Py_RETURN_NOTIMPLEMENTED;
	return apply(first, second, PyNumber_Remainder);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static  PyObject *PyJPChar_divmod(PyObject *first, PyObject *second)
{
	JP_PY_TRY("PyJPChar_divmod");
	return apply(first, second, PyNumber_Divmod);
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_neg(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_neg");
	if (assertNotNull((PyObject*) self))
		return nullptr;
	// Promote to int as per Java rules
	JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar(self)));
	return PyNumber_Negative(v.get());
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_pos(PyJPChar *self)
{
	JP_PY_TRY("PyJPChar_pos");
	if (assertNotNull((PyObject*) self))
		return nullptr;
	// Promote to int as per Java rules
	JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar(self)));
	return PyNumber_Positive(v.get());
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPChar_inv(PyJPChar *self)
{
	JP_PY_TRY("PyJPObject_neg");
	if (assertNotNull((PyObject*) self))
		return nullptr;
	// Promote to int as per Java rules
	JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar(self)));
	return PyNumber_Invert(v.get());
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static PyObject *PyJPJChar_compare(PyObject *self, PyObject *other, int op)
{
	JP_PY_TRY("PyJPJChar_compare");
	bool has1 = charClass(other) != nullptr;
	if (isNull(self))
	{
		if (has1 && isNull(other))
			other = Py_None;
		if (op == Py_EQ)
			return PyBool_FromLong(other == Py_None );
		if (op == Py_NE)
			return PyBool_FromLong(other != Py_None);
		PyObject *out = Py_NotImplemented;
		Py_INCREF(out);
		return out;
		JP_RAISE_PYTHON();
	}
	if (has1 && isNull(other))
		return PyBool_FromLong(op == Py_NE);

	if (PyUnicode_Check(other))
	{
		// char <=> char
		// char <=> str
		return PyUnicode_Type.tp_richcompare(self, other, op);
	}
	if (PyFloat_Check(other))
	{
		JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*) self)));
		if (op < 2)
			op += 4;
		else if (op > 3)
			op -= 4;
		return PyFloat_Type.tp_richcompare(other, v.get(), op);
	}
	if (PyNumber_Check(other))
	{
		JPPyObject v = JPPyObject::call(PyLong_FromLong(fromJPChar((PyJPChar*) self)));
		return PyLong_Type.tp_richcompare(v.get(), other, op);
	}
	if (has1)
	{
		// char  <=> object
		// object <=> char
		// object <=> object
		switch (op)
		{
			case Py_EQ:
				Py_RETURN_FALSE;
			case Py_NE:
				Py_RETURN_TRUE;
		}
		PyObject *out = Py_NotImplemented;
		Py_INCREF(out);
		return out;
	}

	PyObject *out = Py_NotImplemented;
	Py_INCREF(out);
	return out;
	JP_PY_CATCH(nullptr);  // GCOVR_EXCL_LINE
}

static Py_hash_t PyJPChar_hash(PyObject *self)
{
	JP_PY_TRY("PyJPObject_hash");
	if (isNull(self))
		return Py_TYPE(Py_None)->tp_hash(Py_None);
	return PyUnicode_Type.tp_hash((PyObject*) self);
	JP_PY_CATCH(-1);  // GCOVR_EXCL_LINE
}

static int PyJPChar_bool(PyJPChar *self)
{
	JP_PY_TRY("PyJPObject_bool");
	if (isNull((PyObject*) self))
		return 0;
	return fromJPChar(self) != 0;
	JP_PY_CATCH(-1);  // GCOVR_EXCL_LINE
}


static PyMethodDef charMethods[] = {
	{nullptr},
};

struct PyGetSetDef charGetSet[] = {
	{nullptr},
};

static PyType_Slot charSlots[] = {
	{Py_tp_new,       (void*) PyJPChar_new},
	{Py_tp_methods,   (void*) charMethods},
	{Py_tp_getset,    (void*) charGetSet},
	{Py_tp_str,       (void*) PyJPChar_str},
	{Py_tp_repr,      (void*) PyJPChar_repr},
	{Py_nb_index,     (void*) PyJPChar_index},
#if PY_VERSION_HEX<0x03080000
	{Py_nb_int,     (void*) PyJPChar_index},
#endif
	{Py_nb_float,     (void*) PyJPChar_float},
	{Py_nb_absolute,  (void*) PyJPChar_abs},
	{Py_nb_and,       (void*) PyJPChar_and},
	{Py_nb_or,        (void*) PyJPChar_or},
	{Py_nb_xor,       (void*) PyJPChar_xor},
	{Py_nb_add,       (void*) PyJPChar_add},
	{Py_nb_subtract,  (void*) PyJPChar_subtract},
	{Py_nb_multiply,  (void*) PyJPChar_mult},
	{Py_nb_rshift,    (void*) PyJPChar_rshift},
	{Py_nb_lshift,    (void*) PyJPChar_lshift},
	{Py_tp_richcompare, (void*) PyJPJChar_compare},
	{Py_tp_hash,      (void*) PyJPChar_hash},
	{Py_nb_bool,      (void*) PyJPChar_bool},
	{Py_nb_negative,  (void*) PyJPChar_neg},
	{Py_nb_positive,  (void*) PyJPChar_pos},
	{Py_nb_invert,    (void*) PyJPChar_inv},
	{Py_nb_floor_divide, (void*) PyJPChar_floordiv},
	{Py_nb_true_divide, (void*) PyJPChar_truediv},
	{Py_nb_divmod, (void*) PyJPChar_divmod},
	// Without this slot % would fall through to str formatting.
	{Py_nb_remainder, (void*) PyJPChar_mod},
	{Py_tp_getattro,  (void*) PyJPValue_getattro},
	{Py_tp_setattro,  (void*) PyJPValue_setattro},
	{ Py_sq_length,   (void*) PyJPChar_len},
	{0}
};

static PyType_Spec charSpec = {
	"_jpype._JChar",
	sizeof (PyJPChar),
	0,
	Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE, // | Py_TPFLAGS_HAVE_GC,
	charSlots
};

// Concrete leaf, formerly `class JChar(_jpype._JChar, internal=True): pass`
// in jpype/types.py -- see the matching comment in pyjp_number.cpp for why
// building it here instead, with no additional slots, keeps it non-GC.
static PyType_Slot charLeafSlots[] = {
	{0}
};

// Dotted name -- see the matching comment in pyjp_number.cpp for why (a
// dotless spec name makes PyType_FromMetaclass raise a DeprecationWarning
// instead of defaulting __module__). tp_name is fixed back up to the plain
// name after creation, below.
static PyType_Spec charLeafSpec = {"_jpype.JChar", 0, 0, Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE, charLeafSlots};

void PyJPChar_initType(PyObject* module)
{
	// We will inherit from str and JObject. Char keeps no per-instance
	// storage (see charJValue above), so this offset is a pure sentinel --
	// nonzero only to mark the family as Java-backed; never dereferenced.
	Py_ssize_t offset = sizeof (struct PyJPChar);
	JPPyObject bases = JPPyTuple_Pack(&PyUnicode_Type, PyJPObject_Type);
	PyJPChar_Type = (PyTypeObject*) PyJPClass_FromSpecWithBases(&charSpec, bases.get(), offset);
	JP_PY_CHECK(); // GCOVR_EXCL_LINE
	PyJPClass_SetJValueFn(PyJPChar_Type, &charJValue);
	PyModule_AddObject(module, "_JChar", (PyObject*) PyJPChar_Type);
	JP_PY_CHECK(); // GCOVR_EXCL_LINE

	bases = JPPyTuple_Pack(PyJPChar_Type);
	auto *leaf = (PyTypeObject*) PyJPClass_FromSpecWithBases(&charLeafSpec, bases.get(), offset);
	JP_PY_CHECK(); // GCOVR_EXCL_LINE
	// Restore tp_name and __module__ to what this class had as a
	// jpype/types.py class statement ("JChar" / "jpype.types") -- see the
	// charLeafSpec comment above for tp_name, and FromSpecWithBases always
	// baking in __module__ "_jpype" (right for _JChar itself, not this leaf).
	leaf->tp_name = "JChar";
	PyDict_SetItemString(leaf->tp_dict, "__module__", JPPyObject::call(PyUnicode_FromString("jpype.types")).get());
	JP_PY_CHECK(); // GCOVR_EXCL_LINE
	PyModule_AddObject(module, "JChar", (PyObject*) leaf);
	JP_PY_CHECK(); // GCOVR_EXCL_LINE
}
