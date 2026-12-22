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
#include "jpype.h"
#include "pyjp.h"
#include <chrono>
#include <thread>

/****************************************************************************
 * Base object
 ***************************************************************************/

static void assertValid(PyObject *obj)
{
#ifndef Py_GIL_DISABLED
	if (Py_REFCNT(obj) >= 1)
		return;

	// GCOVR_EXCL_START
	// At this point our car has traveled beyond the end of the
	// cliff and it will hit the ground some twenty
	// python calls later with a nearly untracable fault, thus
	// rather than waiting for the inevitable, we chose to take
	// a noble death here.
	JP_TRACE_PY("pyref FAULT", obj);
	JP_RAISE(PyExc_SystemError, "Deleted reference");
	// GCOVR_EXCL_STOP
#else
    return; // GIL is disabled; we assume obj is valid
#endif
}

/**
 * This policy is used if we need to hold a reference to an existing
 * object for some duration.  The object may be null.
 *
 * Increment reference count if not null, and decrement when done.
 */
JPPyObject JPPyObject::use(PyObject* obj)
{
	JP_TRACE_PY("pyref use(inc)", obj);
	if (obj != nullptr)
	{
		assertValid(obj);
		Py_INCREF(obj);
	}
	return JPPyObject(obj);
}

/**
 * This policy is used when we are given a new reference that we must
 * destroy.  This will steal a reference.
 *
 * claim reference, and decremented when done.
 */
JPPyObject JPPyObject::accept(PyObject* obj)
{
	JP_TRACE_PY("pyref new(accept)", obj);
	if (obj == nullptr)
		PyErr_Clear();
	return JPPyObject(obj);
}

/**
 * This policy is used when we are given a new reference that we must
 * destroy.  This will steal a reference.
 *
 * Assert not null, claim reference, and decremented when done.
 * Will throw an exception if the object is null.
 */
JPPyObject JPPyObject::claim(PyObject* obj)
{
	JP_TRACE_PY("pyref new(claim)", obj);
	ASSERT_NOT_NULL(obj);
	assertValid(obj);
	return JPPyObject(obj);
}

/**
 * This policy is used when we are capturing an object returned from a python
 * call that we are responsible for.  This will steal a reference.
 *
 * Check for errors, assert not null, then claim.
 * Will throw an exception an error occurs.
 */
JPPyObject JPPyObject::call(PyObject* obj)
{
	JP_TRACE_PY("pyref new(call)", obj);
	JP_PY_CHECK();
	ASSERT_NOT_NULL(obj);
	assertValid(obj);
	return JPPyObject(obj);
}

JPPyObject::JPPyObject(PyObject* obj)
: m_PyObject(obj)
{
}

JPPyObject::JPPyObject(const JPPyObject &self)
: m_PyObject(self.m_PyObject)
{
	if (m_PyObject != nullptr)
	{
		incref();
		JP_TRACE_PY("pyref copy ctor(inc)", m_PyObject);
	}
}

JPPyObject::~JPPyObject()
{
	if (m_PyObject != nullptr)
	{
		JP_TRACE_PY("pyref dtor(dec)", m_PyObject);
		decref();
	} else
	{
		JP_TRACE_PY("pyref dtor(null)", m_PyObject);
	}
}

JPPyObject& JPPyObject::operator=(const JPPyObject& self)
{
	if (m_PyObject == self.m_PyObject)
		return *this;
	if (m_PyObject != nullptr)
	{
		JP_TRACE_PY("pyref op=(dec)", m_PyObject);
		decref();
	}
	m_PyObject = self.m_PyObject;
	if (m_PyObject != nullptr)
	{
		incref();
		JP_TRACE_PY("pyref op=(inc)", m_PyObject);
	}
	return *this;
}

PyObject* JPPyObject::keep()
{
	// This can only happen if we have a fatal error in our reference
	// management system.  It should never be triggered by the user.
	if (m_PyObject == nullptr)
	{
		JP_RAISE(PyExc_SystemError, "Attempt to keep null reference"); // GCOVR_EXCL_LINE
	}
	JP_TRACE_PY("pyref keep ", m_PyObject);
	PyObject *out = m_PyObject;
	m_PyObject = nullptr;
	return out;
}

void JPPyObject::incref()
{
	assertValid(m_PyObject);
	Py_INCREF(m_PyObject);
}

void JPPyObject::decref()
{
	assertValid(m_PyObject);
	Py_DECREF(m_PyObject);
	m_PyObject = nullptr;
}

JPPyObject JPPyObject::getNone()
{
	return JPPyObject::use(Py_None);
}

/****************************************************************************
 * String
 ***************************************************************************/

JPPyObject JPPyString::fromCharUTF16(jchar c)
{
#if defined(PYPY_VERSION)
	wchar_t buf[1];
	buf[0] = c;
	return JPPyObject::call(PyUnicode_FromWideChar(buf, 1));
#else
	if (c < 128)
	{
		char c1 = (char) c;
		return JPPyObject::call(PyUnicode_FromStringAndSize(&c1, 1));
	}
	JPPyObject buf = JPPyObject::call(PyUnicode_New(1, 65535));
	Py_UCS4 c2 = c;
	PyUnicode_WriteChar(buf.get(), 0, c2);
	JP_PY_CHECK();
	PyUnicode_READY(buf.get());
	return buf;
#endif
}

bool JPPyString::checkCharUTF16(PyObject* pyobj)
{
	JP_TRACE_IN("JPPyString::checkCharUTF16");
	if (PyIndex_Check(pyobj))
		return true;
	if (PyUnicode_Check(pyobj) && PyUnicode_GetLength(pyobj) == 1)
		return true;
	if (PyBytes_Check(pyobj) && PyBytes_Size(pyobj) == 1)
		return true;
	// bytearray should NOT match char[] to avoid ambiguity with byte[]
	// See issue #598
	return false;
	JP_TRACE_OUT;  // GCOVR_EXCL_LINE
}

jchar JPPyString::asCharUTF16(PyObject* pyobj)
{
	if (PyIndex_Check(pyobj))
	{
		jlong val = PyLong_AsLongLong(pyobj);
		if (val < 0 || val > 65535)
			JP_RAISE(PyExc_OverflowError, "Unable to convert int into char range");
		return (jchar) val;
	}

#if defined(PYPY_VERSION)
	if (PyBytes_Check(pyobj))
	{
		Py_ssize_t sz = PyBytes_Size(pyobj);
		if (sz != 1)
			JP_RAISE(PyExc_ValueError, "Char must be length 1");

		const char *data = PyBytes_AsString(pyobj);
		if (data == nullptr)
			JP_RAISE_PYTHON();
		// Bytes are Latin-1 code points; do not sign-extend through char.
		return (unsigned char) data[0];
	}
	if (PyUnicode_Check(pyobj))
	{
		Py_ssize_t len = PyUnicode_GetLength(pyobj);
		// An empty str has always raised IndexError here; keep the type
		// for callers that catch it.
		if (len == 0)
			JP_RAISE(PyExc_IndexError, "Char must be length 1");
		if (len != 1)
			JP_RAISE(PyExc_ValueError, "Char must be length 1");

		PyUnicode_READY(pyobj);
		Py_UCS4 value = PyUnicode_READ_CHAR(pyobj, 0);
		if (value > 0xffff)
		{
			JP_RAISE(PyExc_ValueError, "Unable to pack 4 byte unicode into Java char");
		}
		return value;
	}
#else
	if (PyBytes_Check(pyobj))
	{
		Py_ssize_t sz = PyBytes_Size(pyobj);
		if (sz != 1)
			JP_RAISE(PyExc_ValueError, "Char must be length 1");

		const char *data = PyBytes_AsString(pyobj);
		if (data == nullptr)
			JP_RAISE_PYTHON();
		// Bytes are Latin-1 code points; do not sign-extend through char.
		return (unsigned char) data[0];
	}
	if (PyUnicode_Check(pyobj))
	{
		Py_ssize_t len = PyUnicode_GetLength(pyobj);
		// An empty str has always raised IndexError here; keep the type
		// for callers that catch it.
		if (len == 0)
			JP_RAISE(PyExc_IndexError, "Char must be length 1");
		if (len != 1)
			JP_RAISE(PyExc_ValueError, "Char must be length 1");

		PyUnicode_READY(pyobj);
		Py_UCS4 value = PyUnicode_ReadChar(pyobj, 0);
		if (value > 0xffff)
		{
			JP_RAISE(PyExc_ValueError, "Unable to pack 4 byte unicode into Java char");
		}
		return value;
	}
#endif
	PyErr_Format(PyExc_TypeError, "Unable to convert '%s' to Java char", Py_TYPE(pyobj)->tp_name);
	JP_RAISE_PYTHON();
}

/** Check if the object is a bytes or unicode.
 *
 * @returns true if the object is bytes or unicode.
 */
bool JPPyString::check(PyObject* obj)
{
	return PyUnicode_Check(obj) || PyBytes_Check(obj);
}

/** Create a new string from utf8 encoded string.
 * Note: java utf8 is not utf8.
 */
JPPyObject JPPyString::fromStringUTF8(const string& str)
{
	auto len = static_cast<Py_ssize_t>(str.size());

	// Python 3 is always unicode
	JPPyObject bytes = JPPyObject::call(PyBytes_FromStringAndSize(str.c_str(), len));
	return JPPyObject::call(PyUnicode_FromEncodedObject(bytes.get(), "UTF-8", "strict"));
}

/** Create a string for a Java name or exception message.
 *
 * Java names (legal in class files and in StackTraceElement) and exception
 * messages may hold unpaired surrogates, which arrive here as 3-byte
 * sequences that strict UTF-8 rejects.  They are decoded with surrogatepass,
 * so one bad name cannot make a whole class unusable and converting an
 * exception cannot fail.  Ordinary string conversion stays strict.
 */
JPPyObject JPPyString::fromNameUTF8(const string& str)
{
	auto len = static_cast<Py_ssize_t>(str.size());
	JPPyObject bytes = JPPyObject::call(PyBytes_FromStringAndSize(str.c_str(), len));
	return JPPyObject::call(PyUnicode_FromEncodedObject(bytes.get(), "UTF-8", "surrogatepass"));
}

/** Create the name of a Python type for a Java class.
 *
 * Python rejects a type name that is not valid UTF-8, so a class whose own
 * name holds an unpaired surrogate gets it spelled out as a \\udXXXX escape.
 * The wrapper is found by the Java Class object, not by this name.  Class
 * hints and the failed-class cache are keyed by this escaped __name__, so a
 * customizer registered under the real Java name does not match such a class.
 */
JPPyObject JPPyString::fromClassNameUTF8(const string& str)
{
	JPPyObject name = fromNameUTF8(str);
	JPPyObject bytes = JPPyObject::call(
			PyUnicode_AsEncodedString(name.get(), "UTF-8", "backslashreplace"));
	return JPPyObject::call(PyUnicode_FromEncodedObject(bytes.get(), "UTF-8", "strict"));
}

string JPPyString::asStringUTF8(PyObject* pyobj)
{
	JP_TRACE_IN("JPPyUnicode::asStringUTF8");
	ASSERT_NOT_NULL(pyobj);

	if (PyUnicode_Check(pyobj))
	{
		Py_ssize_t size = 0;
		char *buffer = nullptr;
		JPPyObject val = JPPyObject::call(PyUnicode_AsEncodedString(pyobj, "UTF-8", "strict"));
		PyBytes_AsStringAndSize(val.get(), &buffer, &size);
		JP_PY_CHECK();
		if (buffer != nullptr)
			return {buffer, static_cast<size_t>(size)};
		else
			return {};
	} else if (PyBytes_Check(pyobj))
	{
		Py_ssize_t size = 0;
		char *buffer = nullptr;
		PyBytes_AsStringAndSize(pyobj, &buffer, &size);
		JP_PY_CHECK();
		return {buffer, static_cast<size_t>(size)};
	}
	// GCOVR_EXCL_START
	JP_RAISE(PyExc_TypeError, "Failed to convert to string.");
	return {};
	JP_TRACE_OUT;
	// GCOVR_EXCL_STOP
}

/****************************************************************************
 * Container types
 ***************************************************************************/

jlong JPPySequence::size()
{
	return PySequence_Size(m_Sequence.get());
}

JPPyObject JPPySequence::operator[](jlong i)
{
	return JPPyObject::call(PySequence_GetItem(m_Sequence.get(), (Py_ssize_t) i)); // new reference
}

JPPyObjectVector::JPPyObjectVector(PyObject* sequence)
{
	m_Sequence = JPPyObject::use(sequence);
	auto n = PySequence_Size(m_Sequence.get());
	m_Contents.resize(n);
	for (decltype(n) i = 0; i < n; ++i)
	{
		m_Contents[i] = JPPyObject::call(PySequence_GetItem(m_Sequence.get(), i));
	}
}

JPPyObjectVector::JPPyObjectVector(PyObject* inst, PyObject* sequence)
{
	m_Instance = JPPyObject::use(inst);
	m_Sequence = JPPyObject::use(sequence);
	Py_ssize_t n = 0;
	if (sequence != nullptr)
		n = PySequence_Size(m_Sequence.get());
	m_Contents.resize(n + 1);
	for (decltype(n) i = 0; i < n; ++i)
	{
		m_Contents[i + 1] = JPPyObject::call(PySequence_GetItem(m_Sequence.get(), i));
	}
	m_Contents[0] = m_Instance;
}

bool JPPyErr::fetch(JPPyObject& exceptionClass, JPPyObject& exceptionValue, JPPyObject& exceptionTrace)
{
	PyObject *v1, *v2, *v3;
	PyErr_Fetch(&v1, &v2, &v3);
	if (v1 == nullptr && v2 == nullptr && v3 == nullptr)
		return false;
	exceptionClass = JPPyObject::accept(v1);
	exceptionValue = JPPyObject::accept(v2);
	exceptionTrace = JPPyObject::accept(v3);
	return true;
}

void JPPyErr::restore(JPPyObject& exceptionClass, JPPyObject& exceptionValue, JPPyObject& exceptionTrace)
{
	PyErr_Restore(exceptionClass.keepNull(), exceptionValue.keepNull(), exceptionTrace.keepNull());
}

void JPPyErr::restore(JPPyObject& exceptionValue)
{
	// Only valid for an already-normalized instance: its class and
	// traceback are then recoverable from the instance itself, so there
	// is no need to have held separate references to them.
	PyObject *value = exceptionValue.keepNull();
	if (value == nullptr)
	{
		// GCOVR_EXCL_START
		// Normalization always yields an instance; a null here means a
		// Python error was raised without one pending.  Report that
		// instead of dereferencing the null.
		PyErr_SetString(PyExc_SystemError, "JPype raised a Python error without an exception set");
		return;
		// GCOVR_EXCL_STOP
	}
	PyObject *type = (PyObject*) Py_TYPE(value);
	Py_INCREF(type);
	PyErr_Restore(type, value, PyException_GetTraceback(value));
}

void JPPyThread_parkForever()
{
	for (;;)
		std::this_thread::sleep_for(std::chrono::hours(24));
}

PyObject *JPPy_CallParked(PyObject *callable, PyObject *args, PyObject *kw)
{
	try
	{
		return PyObject_Call(callable, args, kw);
	}
	JP_PY_CATCH_THREAD_EXIT
	// Not reached where the handler parks; other C libraries never unwind.
	return nullptr;
}

// A thread that Python did not create, such as a thread created by the JVM,
// has no Python thread state.  PyGILState_Ensure() makes one for it, and the
// matching PyGILState_Release() deletes it again, so everything stored on the
// thread (threading.local, context variables, the decimal context, the
// threading.Thread object) is lost between two callbacks on the same thread,
// and every callback pays for creating and destroying a thread state.
//
// To keep the state we call PyGILState_Ensure() once more, the first time a
// thread without a state calls in, and never pair that call with a
// PyGILState_Release().  CPython only deletes a state it created when its
// counter drops to zero, so the state now lives until the thread exits.  A
// thread_local object then makes the missing Release call.
//
// Whether the public PyGILState API still works at that point depends on the C
// library.  A C library clears the value of each pthread key just before it
// runs that key's destructor, in key order, and CPython's key for the state of
// the current thread was created first.  With glibc the C++ destructors of a
// thread_local run before any key is processed, so the key is intact and
// PyGILState_Release() finds the state.  musl has no __cxa_thread_atexit_impl,
// so libstdc++ runs them from a key of its own, created later than CPython's,
// and by then CPython's key is already cleared.  PyGILState_Release() would
// find no state and abort.  The guard therefore remembers the state itself and
// deletes it directly when the key has been cleared.
namespace
{
	struct KeptState
	{
		PyThreadState* state = nullptr;

		~KeptState()
		{
			if (state == nullptr)
				return;

			// The state is deleted by Py_Finalize() when the interpreter
			// shuts down first, and attaching to it then would use a freed
			// pointer or terminate the thread.  The check narrows the
			// window; it cannot close it, because finalization can start
			// right after it.
			// GCOVR_EXCL_START
#if PY_VERSION_HEX >= 0x030d0000
			if (!Py_IsInitialized() || Py_IsFinalizing())
#else
			if (!Py_IsInitialized() || _Py_IsFinalizing())
#endif
				return;
			// GCOVR_EXCL_STOP

			if (PyGILState_GetThisThreadState() == state)
			{
				// The key still names the state: attach to it (waiting for
				// the GIL if needed), drop the count that kept it alive,
				// and release our own.  The last release deletes the state.
				PyGILState_STATE held = PyGILState_Ensure();
				PyGILState_Release(PyGILState_LOCKED);
				PyGILState_Release(held);
			}
			else
			{
				// The C library cleared CPython's key first, so the
				// PyGILState calls cannot find the state.  It is still a
				// valid, detached state, so take the GIL with it and delete
				// it directly; the count that kept it alive no longer matters.
				PyEval_RestoreThread(state);
				PyThreadState_Clear(state);
				PyThreadState_DeleteCurrent();
			}
		}
	};
}

JPPyCallAcquire::JPPyCallAcquire()
{
	bool keep = PyGILState_GetThisThreadState() == nullptr;
	try
	{
		m_State = (long) PyGILState_Ensure();
		if (keep)
		{
			// Already holding the GIL, so this only raises the count.
			PyGILState_Ensure();
			static thread_local KeptState guard;
			guard.state = PyGILState_GetThisThreadState();
		}
	}
	JP_PY_CATCH_THREAD_EXIT
}

JPPyCallAcquire::~JPPyCallAcquire()
{
	PyGILState_Release((PyGILState_STATE) m_State);
}

// This is used when leaving python from to perform some

JPPyCallRelease::JPPyCallRelease()
{
	// Release the lock and set the thread state to NULL
	m_State1 = PyEval_SaveThread();
}

JPPyCallRelease::~JPPyCallRelease()
{
	// Re-acquire the lock
	try
	{
		PyEval_RestoreThread(m_State1);
	}
	JP_PY_CATCH_THREAD_EXIT
}

JPPyBuffer::JPPyBuffer(PyObject* obj, int flags)
{
	int ret = PyObject_GetBuffer(obj, &m_View, flags);
	m_Valid = (ret != -1);
}

void JPPyBuffer::clearRefusal()
{
	if (PyErr_Occurred() && !PyErr_ExceptionMatches(PyExc_Exception))
		JP_RAISE_PYTHON();
	PyErr_Clear();
}

JPPyBuffer::~JPPyBuffer()
{
	if (m_Valid)
		PyBuffer_Release(&m_View);
}

char *JPPyBuffer::getBufferPtr(std::vector<Py_ssize_t>& indices) const
{
	char *pointer = (char*) m_View.buf;
	// No shape is just a 1D array
	if (m_View.shape == nullptr)
	{
		return pointer;
	}

	// No strides is C contiguous ND array
	if (m_View.strides == nullptr)
	{
		Py_ssize_t index = 0;
		for (int i = 0; i < m_View.ndim; i++)
		{
			index = index * m_View.shape[i] + indices[i];
		}
		index *= m_View.itemsize;
		return pointer + index;
	}

	// Otherwise we can be a full array
	for (int i = 0; i < m_View.ndim; i++)
	{
		pointer += m_View.strides[i] * indices[i];
		if (m_View.suboffsets != nullptr && m_View.suboffsets[i] >= 0 )
		{
			pointer = *((char**) pointer) + m_View.suboffsets[i];
		}
	}
	return pointer;
}

JPPyErrFrame::JPPyErrFrame()
{
	m_good = JPPyErr::fetch(m_ExceptionClass, m_ExceptionValue, m_ExceptionTrace);
}

JPPyErrFrame::~JPPyErrFrame()
{
	try
	{
		if (m_good)
			JPPyErr::restore(m_ExceptionClass, m_ExceptionValue, m_ExceptionTrace);
	}	catch (...)  // GCOVR_EXCL_LINE
	{
		// No throw is allowed in dtor.
	}
}

void JPPyErrFrame::clear()
{
	m_good = false;
}

void JPPyErrFrame::normalize()
{
	// Python uses lazy evaluation on exceptions thus we can't modify it until
	// we have forced it to realize the exception.  Before Python 3.12 an
	// exception raised from C with PyErr_SetNone (StopIteration from next(),
	// KeyboardInterrupt from the SIGINT handler) is pending with a NULL value,
	// and any value may be an argument rather than an instance.
	// PyErr_NormalizeException handles all of these, and replaces the triple
	// with the error if creating the instance fails.  See #1612.
	if (m_ExceptionClass.get() == nullptr)
		return;
	if (m_ExceptionValue.get() == nullptr || !PyExceptionInstance_Check(m_ExceptionValue.get()))
	{
		PyObject *type = m_ExceptionClass.keepNull();
		PyObject *value = m_ExceptionValue.keepNull();
		PyObject *trace = m_ExceptionTrace.keepNull();
		PyErr_NormalizeException(&type, &value, &trace);
		if (trace != nullptr)
			PyException_SetTraceback(value, trace);
		m_ExceptionClass = JPPyObject::accept(type);
		m_ExceptionValue = JPPyObject::accept(value);
		m_ExceptionTrace = JPPyObject::accept(trace);
	}
}
