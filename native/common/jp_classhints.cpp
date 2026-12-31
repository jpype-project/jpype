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
#include <utility>

#include <Python.h>
#include "jpype.h"
#include "jp_array.h"
#include "jp_boxedtype.h"
#include "jp_arrayclass.h"
#include "jp_classhints.h"
#include "jp_proxy.h"
#include "jp_stringtype.h"

#include "pyjp.h"

JPMatch::JPMatch() : conversion(nullptr), frame(nullptr), object(nullptr),
					 type(JPMatch::_none), closure(nullptr),
					 m_SlotResolved(false), m_SlotClass(nullptr), m_SlotValue()
{}

JPMatch::JPMatch(JPJavaFrame *fr, PyObject *obj) : conversion(nullptr), frame(fr), object(obj),
												   type(JPMatch::_none), closure(nullptr),
												   m_SlotResolved(false), m_SlotClass(nullptr), m_SlotValue()
{}

void JPMatch::resolveSlot()
{
	if (m_SlotResolved)
		return;
	m_SlotResolved = true;
	m_SlotClass = PyJPValue_getJPClass(object);
	if (m_SlotClass == nullptr || frame == nullptr)
		return;
	m_SlotValue = PyJPValue_getJValue(*frame, object);
	if (m_SlotClass->isArray() && PyObject_TypeCheck(object, PyJPArray_Type))
	{
		JPArray *array = ((PyJPArray*) object)->m_Array;
		m_SlotSlice = array != nullptr && array->isSlice();
	}
}

JPClass *JPMatch::getJPClass()
{
	resolveSlot();
	return m_SlotClass;
}

jvalue JPMatch::getJValue()
{
	resolveSlot();
	// A slice of a Java array is a view that shares the whole array's
	// value.  Java has no views, so it receives a copy of the slice, made
	// only when the value is converted.  Java's changes to the copy are
	// not seen through the slice.
	if (m_SlotSlice)
	{
		m_SlotSlice = false;
		m_SlotValue.l = ((PyJPArray*) object)->m_Array->clone(*frame, object);
	}
	return m_SlotValue;
}

jvalue JPMatch::convert()
{
	// Sanity check, this should not happen
	if (conversion == nullptr)
		JP_RAISE(PyExc_SystemError, "Fail in conversion"); // GCOVR_EXCL_LINE
	return conversion->convert(*this);
}

// The functional conversion checks the number of arguments a function
// accepts, which depends on its code and on its defaults.
static long functionDefaults(PyObject* func)
{
	if (!PyFunction_Check(func))
		return 0;
	JPPyObject defaults = JPPyObject::accept(PyObject_GetAttrString(func, "__defaults__"));
	if (defaults.isNull())
	{
		PyErr_Clear();
		return 0;
	}
	return PyTuple_Check(defaults.get()) ? 1 + (long) PyTuple_GET_SIZE(defaults.get()) : 0;
}

std::atomic<long> JPClassHints::s_Generation{0};

// The type's version tag, which CPython changes whenever the type is
// modified and does not give to another type; 0 when the type has none.
static unsigned int typeVersionTag(PyTypeObject *type)
{
#if PY_VERSION_HEX >= 0x030D0000
	// The tag is 0 when unassigned or invalidated (the valid-tag flag is no
	// longer maintained).  Read without the type lock, which a free-threaded
	// build takes in PyUnstable_Type_AssignVersionTag.
	unsigned int tag = *(volatile unsigned int*) &type->tp_version_tag;
	if (tag != 0 || !PyUnstable_Type_AssignVersionTag(type))
		return tag;
	return *(volatile unsigned int*) &type->tp_version_tag;
#elif PY_VERSION_HEX >= 0x030C0000
	if (!PyType_HasFeature(type, Py_TPFLAGS_VALID_VERSION_TAG)
			&& !PyUnstable_Type_AssignVersionTag(type))
		return 0;
	return type->tp_version_tag;
#else
	if (!PyType_HasFeature(type, Py_TPFLAGS_VALID_VERSION_TAG))
	{
		// Before 3.12 a type is given a tag by a lookup through the
		// method cache.
		static PyObject *name = PyUnicode_InternFromString("__jpype_version_tag__");
		if (name != nullptr)
			_PyType_Lookup(type, name);
		if (!PyType_HasFeature(type, Py_TPFLAGS_VALID_VERSION_TAG))
			return 0;
	}
	return type->tp_version_tag;
#endif
}

// abc.register changes what an argument is an instance of without changing
// the argument's type, so a conversion declared for an abstract base class
// may start to apply to a type with the same version tag.  The ABC cache
// token changes on every register and is part of the hash of any call with a
// Python argument.
static PyObject *abcCacheTokenFunction()
{
	static PyObject *func = []() -> PyObject*
	{
		PyObject *mod = PyImport_ImportModule("abc");
		PyObject *f = mod == nullptr ? nullptr
				: PyObject_GetAttrString(mod, "get_cache_token");
		Py_XDECREF(mod);
		if (f == nullptr)
			PyErr_Clear();
		return f;
	}();
	return func;
}

static long abcCacheToken()
{
	PyObject *func = abcCacheTokenFunction();
	if (func == nullptr)
		return 0;
	PyObject *r = PyObject_CallObject(func, nullptr);
	long v = (r != nullptr && PyLong_Check(r)) ? PyLong_AsLong(r) : 0;
	Py_XDECREF(r);
	PyErr_Clear();
	return v;
}

JPMethodMatch::JPMethodMatch(JPJavaFrame &frame, JPPyObjectVector& args, bool callInstance)
	: m_Arguments(args.size()), m_Type(JPMatch::_none), m_IsVarIndirect(false),// m_Overload(nullptr),
	  m_Offset(0), m_Skip(0)
{
	// A conversion added since a result was cached may choose another
	// overload, so the hash includes the conversions' generation.
	m_Hash = (callInstance ? 0 : 1000)
			^ (long) ((unsigned long) JPClassHints::s_Generation.load(std::memory_order_acquire) * 0x5851F42DUL);
	bool cacheable = true;
	bool tokenAdded = false;
	for (size_t i = 0; i < args.size(); ++i)
	{
		PyObject *arg = args[i];
		m_Arguments[i] = JPMatch(&frame, arg);

		// This is an LCG used to compute a hash code for the incoming
		// arguments using (A*X+A_i) mod2^64 where A_i is the address of each
		// type the argument list.  The hash will be checked to avoid needing
		// to resolve the method if the same overload is called twice. There
		// is only a speed cost if there is a collision, so we don't need to
		// prove this is a perfect hash function.
		m_Hash *= 0x10523C01;
		PyTypeObject* type = Py_TYPE(arg);
		m_Hash += (long)type;
		// The version tag changes when the type is modified (a method such
		// as __index__ added) and differs for a later type allocated at the
		// same address.  A type without one is not cached.  JPype's own
		// classes have none from 3.13 (their metaclass defines mro()) and
		// are changed by JPype itself as they are set up, so they are keyed
		// by address alone, on every version.
		if (!PyJPClass_Check((PyObject*) type))
		{
			unsigned int tag = typeVersionTag(type);
			if (tag == 0)
				cacheable = false;
			m_Hash ^= (long) ((unsigned long) tag * 0x9E3779B1UL);

			// Read once per call, for the first argument it applies to.
			if (!tokenAdded)
			{
				tokenAdded = true;
				m_Hash ^= abcCacheToken() * 0x2545F491L;
			}
		}

		// Specialized fast-check for functional types
		if (type == &PyFunction_Type)
		{
			// A single pointer dereference is much faster than PyFunction_GetCode
			// co_argcount is at a fixed offset in the code object.
			PyObject* code = ((PyFunctionObject*)arg)->func_code;
			m_Hash ^= (long)code;
			m_Hash += functionDefaults(arg);
		}
		else if (type == &PyMethod_Type)
		{
			PyObject* func = ((PyMethodObject*)arg)->im_func;
			m_Hash ^= (long)func;
			m_Hash += functionDefaults(func);
		}
		// A string or bytes of length one also converts to char.
		else if ((PyUnicode_Check(arg) && PyUnicode_GetLength(arg) == 1)
				|| (PyBytes_Check(arg) && PyBytes_Size(arg) == 1))
		{
			m_Hash ^= 0x5bd1e995;
		}
		// A proxy converts according to its interfaces.  A JProxy has its
		// own, while a JImplements class shares them, but both are hashed.
		else if (PyObject_TypeCheck(arg, PyJPProxy_Type))
		{
			JPProxy *proxy = ((PyJPProxy*) arg)->m_Proxy;
			if (proxy != nullptr)
			{
				for (JPClass *itf : proxy->getInterfaces())
					m_Hash = m_Hash * 31 + (long) itf;
			}
		}
	}
	if (!cacheable)
		m_Hash = -1;
}

JPConversion::~JPConversion() = default;
JPClassHints::JPClassHints() = default;

// The conversions and every block are owned by m_Owned and the lanes and
// released with them.  No reader can be active any more: the hints object is
// dying.
JPClassHints::~JPClassHints() = default;

void JPClassHints::append(Lane &lane, JPConversion *conversion)
{
	std::lock_guard<JPMutex> guard(m_Lock);
	m_Owned.emplace_back(conversion);
	Block *block = lane.m_Current.load(std::memory_order_relaxed);
	size_t size = block ? block->m_Size.load(std::memory_order_relaxed) : 0;
	if (block != nullptr && size < block->m_Capacity)
	{
		// Readers only read below the published size, so this slot is free.
		block->m_Items[size] = conversion;
		block->m_Size.store(size + 1, std::memory_order_release);
		return;
	}
	auto next = std::make_unique<Block>(block ? 2 * block->m_Capacity : 4);
	for (size_t i = 0; i < size; ++i)
		next->m_Items[i] = block->m_Items[i];
	next->m_Items[size] = conversion;
	next->m_Size.store(size + 1, std::memory_order_relaxed);
	Block *published = next.get();
	lane.m_Blocks.emplace_back(std::move(next));
	lane.m_Current.store(published, std::memory_order_release);
}

template <class Visit>
void JPClassHints::forEach(Visit visit) const
{
	const Block *block = m_Excludes.m_Current.load(std::memory_order_acquire);
	if (block != nullptr)
	{
		for (size_t i = block->m_Size.load(std::memory_order_acquire); i > 0; --i)
			if (visit(block->m_Items[i - 1]))
				return;
	}
	block = m_Conversions.m_Current.load(std::memory_order_acquire);
	if (block != nullptr)
	{
		size_t size = block->m_Size.load(std::memory_order_acquire);
		for (size_t i = 0; i < size; ++i)
			if (visit(block->m_Items[i]))
				return;
	}
}

JPMatch::Type JPClassHints::getConversion(JPMatch& match, JPClass *cls)
{
	JPConversion *best = nullptr;
	bool done = false;
	forEach([&](JPConversion *conversion)
	{
		JPMatch::Type quality = conversion->matches(cls, match);
		if (quality > JPMatch::_explicit)
			return done = true;
		if (quality != JPMatch::_none)
			best = conversion;
		return false;
	});
	if (done)
		return match.type;
	match.conversion = best;
	if (best == nullptr)
		return match.type = JPMatch::_none;
	return match.type = JPMatch::_explicit;
}

void JPIndexConversion::getInfo(JPClass *cls, JPConversionInfo &info)
{
	PyObject *typing = PyImport_AddModule("jpype.protocol");
	JPPyObject proto = JPPyObject::call(PyObject_GetAttrString(typing, "SupportsIndex"));
	PyList_Append(info.implicit, proto.get());
}

void JPNumberConversion::getInfo(JPClass *cls, JPConversionInfo &info)
{
	JPIndexConversion::getInfo(cls, info);
	PyObject *typing = PyImport_AddModule("jpype.protocol");
	JPPyObject proto = JPPyObject::call(PyObject_GetAttrString(typing, "SupportsFloat"));
	PyList_Append(info.implicit, proto.get());
}

/**
 * Conversion for all user specified conversions.
 */
// The instance check of a plain class, an abstract base class, or a typing
// alias such as typing.Sequence is decided by the object's type.  Another
// __instancecheck__, such as a runtime checkable typing.Protocol's, can look
// at the object itself.
static PyObject *getAttr(PyObject *obj, const char *name)
{
	if (obj == nullptr)
		return nullptr;
	return PyObject_GetAttrString(obj, name);
}

// An object of a built-in type without an instance dictionary gets its
// attributes from its type, so even an instance check that reads the object
// gives the same answer for every object of that type.  A type that
// overrides attribute lookup (weakref.proxy forwards it to the referent)
// does not.
static bool attributesFromType(PyObject *obj)
{
	PyTypeObject *type = Py_TYPE(obj);
	return !(type->tp_flags & Py_TPFLAGS_HEAPTYPE) && type->tp_dictoffset == 0
			&& type->tp_getattro == PyObject_GenericGetAttr;
}

static bool instanceCheckReadsObject(PyObject *type)
{
	PyObject *meta = (PyObject*) Py_TYPE(type);
	if (meta == (PyObject*) &PyType_Type)
		return false;
	JPPyObject check = JPPyObject::accept(getAttr(meta, "__instancecheck__"));
	JPPyObject plain = JPPyObject::accept(getAttr((PyObject*) &PyType_Type, "__instancecheck__"));
	JPPyObject abc = JPPyObject::accept(PyImport_ImportModule("abc"));
	JPPyObject abcMeta = JPPyObject::accept(getAttr(abc.get(), "ABCMeta"));
	JPPyObject abcCheck = JPPyObject::accept(getAttr(abcMeta.get(), "__instancecheck__"));
	JPPyObject typing = JPPyObject::accept(PyImport_ImportModule("typing"));
	JPPyObject alias = JPPyObject::accept(getAttr(typing.get(), "_BaseGenericAlias"));
	JPPyObject aliasCheck = JPPyObject::accept(getAttr(alias.get(), "__instancecheck__"));
	PyErr_Clear();
	if (check.isNull())
		return true;
	PyObject *c = check.get();
	return c != plain.get() && c != abcCheck.get() && c != aliasCheck.get();
}

class JPPythonConversion : public JPConversion
{
public:

	explicit JPPythonConversion(PyObject *method)
	{
		method_ = JPPyObject::use(method);
	}

	~JPPythonConversion() override = default;

	jvalue convert(JPMatch &match) override
	{
		JP_TRACE_IN("JPPythonConversion::convert");
		JPClass *cls = ((JPClass*) match.closure);
		// The hints are published before the wrapper, so it may still be
		// missing here; PyJPClass_create waits for the thread that builds it.
		JPPyObject host = PyJPClass_create(*match.frame, cls);
		JPPyObject args = JPPyTuple_Pack(host.get(), match.object);
		JPPyObject ret = JPPyObject::call(JPPy_CallParked(method_.get(), args.get(), nullptr));
		JPClass *retCls = PyJPValue_getJPClass(ret.get());
		if (retCls != nullptr)
		{
			// Read it as an argument is read, so a returned array slice is
			// copied.
			JPMatch result(match.frame, ret.get());
			jvalue v = result.getJValue();
			JP_TRACE("Value", v.l);
			// Primitive classes never consult user conversions, so the target
			// is a reference type and the result must be one too.
			if (retCls->isPrimitive())
				JP_RAISE(PyExc_TypeError, "Conversion to a Java object must not return a Java primitive");
			if (v.l != nullptr && !match.frame->IsInstanceOf(v.l, cls->getJavaClass()))
				JP_RAISE(PyExc_TypeError, "Conversion returned an object of the wrong Java type");
			v.l = match.frame->NewLocalRef(v.l);
			return v;
		}
		JPProxy *proxy = PyJPProxy_getJPProxy(ret.get());
		if (proxy != nullptr)
		{
			jvalue v = proxy->getProxy();
			JP_TRACE("Proxy", v.l);
			if (!match.frame->IsInstanceOf(v.l, cls->getJavaClass()))
				JP_RAISE(PyExc_TypeError, "Conversion returned a proxy of the wrong Java type");
			v.l = match.frame->NewLocalRef(v.l);
			return v;
		}
		JP_RAISE(PyExc_TypeError, "Bad type conversion");
		JP_TRACE_OUT;
	}
private:

	JPPyObject method_;
} ;

//<editor-fold desc="attribute conversion" defaultstate="collapsed">

class JPAttributeConversion : public JPPythonConversion
{
public:

	JPAttributeConversion(string attribute, PyObject *method)
	: JPPythonConversion(method), attribute_(std::move(attribute))
	{
	}

	~JPAttributeConversion() override = default;

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPAttributeConversion::matches");
		match.contentDependent = true;
		JPPyObject attr = JPPyObject::accept(PyObject_GetAttrString(match.object, attribute_.c_str()));
		if (attr.isNull())
			return JPMatch::_none;
		match.conversion = this;
		match.closure = cls;
		return match.type = JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyList_Append(info.attributes, JPPyString::fromStringUTF8(attribute_).get());
	}


private:
	std::string attribute_;

} ;

void JPClassHints::addAttributeConversion(const string &attribute, PyObject *conversion)
{
	JP_TRACE_IN("JPClassHints::addAttributeConversion", this);
	JP_TRACE(attribute);
	auto *created = new JPAttributeConversion(attribute, conversion);
	append(m_Conversions, created);
	s_Generation++;
	JP_TRACE_OUT;
}

//</editor-fold>
//<editor-fold desc="type conversion" defaultstate="collapsed">

class JPNoneConversion : public JPConversion
{
public:

	explicit JPNoneConversion(PyObject *type)
	{
		type_ = JPPyObject::use(type);
		readsObject_ = instanceCheckReadsObject(type);
	}

	~JPNoneConversion() override
	= default;

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPTypeConversion::matches");
		if (readsObject_ && !attributesFromType(match.object))
			match.contentDependent = true;
		int ok = PyObject_IsInstance(match.object, type_.get());
		if (ok < 0)
			JP_RAISE_PYTHON();
		if (!ok)
			return JPMatch::_none;
		match.closure = cls;
		match.conversion = this;
		match.type = JPMatch::_none;
		return JPMatch::_implicit; // Prevent further searching
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyList_Append(info.none, type_.get());
	}

	jvalue convert(JPMatch &match) override
	{
		return jvalue();
	}

private:
	JPPyObject type_;
	bool readsObject_;
} ;

class JPTypeConversion : public JPPythonConversion
{
public:

	JPTypeConversion(PyObject *type, PyObject *method, bool exact)
	: JPPythonConversion(method), exact_(exact)
	{
		type_ = JPPyObject::use(type);
		// exact= compares the type alone, which never reads the object.
		readsObject_ = !exact && instanceCheckReadsObject(type);
	}

	~JPTypeConversion() override
	= default;

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPTypeConversion::matches");
		if (readsObject_ && !attributesFromType(match.object))
			match.contentDependent = true;
		int ok;
		if (exact_)
		{
			// Only the type itself, not subclasses or anything isinstance()
			// would accept.
			ok = ((PyObject*) Py_TYPE(match.object)) == type_.get();
		} else
		{
			ok = PyObject_IsInstance(match.object, type_.get());
			if (ok < 0)
				JP_RAISE_PYTHON();
		}
		if (ok)
		{
			match.closure = cls;
			match.conversion = this;
			return match.type = JPMatch::_implicit;
		}
		return JPMatch::_none;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyList_Append(info.implicit, type_.get());
	}

private:
	JPPyObject type_;
	bool exact_;
	bool readsObject_;
} ;

void JPClassHints::addTypeConversion(PyObject *type, PyObject *method, bool exact)
{
	JP_TRACE_IN("JPClassHints::addTypeConversion", this);
	auto *created = new JPTypeConversion(type, method, exact);
	// Set before publishing, so a reader that finds the conversion also sees the flag.
	if (PyJPClass_Check(type))
		m_ConvertJava.store(true, std::memory_order_release);
	append(m_Conversions, created);
	s_Generation++;
	JP_TRACE_OUT;
}

void JPClassHints::excludeConversion(PyObject *type)
{
	JP_TRACE_IN("JPClassHints::addTypeConversion", this);
	auto *created = new JPNoneConversion(type);
	append(m_Excludes, created);
	s_Generation++;
	JP_TRACE_OUT;
}

void JPClassHints::getInfo(JPClass *cls, JPConversionInfo &info)
{
	forEach([&](JPConversion *conversion)
	{
		conversion->getInfo(cls, info);
		return false;
	});
}

class JPHintsConversion : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		auto *pyhints = (PyJPClassHints*) cls->getHints();
		if (pyhints == nullptr)
			return match.type = JPMatch::_none;
		JPClassHints *hints = pyhints->m_Hints;
		hints->getConversion(match, cls);
		return match.type;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		auto *pyhints = (PyJPClassHints*) cls->getHints();
		if (pyhints == nullptr)
			return;
		JPClassHints *hints = pyhints->m_Hints;
		hints->getInfo(cls, info);
	}

	jvalue convert(JPMatch &match) override
	{
		return jvalue();
	}
} _hintsConversion;

//</editor-fold>

class JPConversionCharArray : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionCharArray::matches");
		auto* acls = dynamic_cast<JPArrayClass*>( cls);
		if (match.frame == nullptr  || !JPPyString::check(match.object) ||
				acls->getComponentType() != JPContext_global->_char)
			return match.type = JPMatch::_none;
		match.conversion = this;
		return match.type = JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		auto* acls = dynamic_cast<JPArrayClass*>( cls);
		if (acls->getComponentType() != JPContext_global->_char)
			return;
		PyList_Append(info.implicit, (PyObject*) & PyUnicode_Type);
	}

	jvalue convert(JPMatch &match) override
	{
		JPJavaFrame *frame = match.frame;
		JP_TRACE("char[]");
		jvalue res;

		// bytes are decoded as UTF-8 here, but JArray(JChar)(b) widens each
		// byte to one char.  Warn from convert() rather than matches() so
		// overload resolution does not warn for candidates that lose.
		if (PyBytes_Check(match.object))
		{
			if (PyErr_WarnEx(_JDeprecationWarning,
					"Implicit conversion of bytes to char[] is deprecated and "
					"will be removed; pass bytes.decode(<encoding>) instead", 1) < 0)
				JP_PY_CHECK();
		}

		// Convert to a string
		string str;
		if (PyBytes_Check(match.object))
		{
			// Bytes are decoded as UTF-8.  Decode strictly so that invalid
			// input raises rather than being silently cut short.
			char *buffer = nullptr;
			Py_ssize_t size = 0;
			if (PyBytes_AsStringAndSize(match.object, &buffer, &size) == -1)
				JP_RAISE_PYTHON();  // GCOVR_EXCL_LINE
			JPPyObject decoded = JPPyObject::call(
					PyUnicode_DecodeUTF8(buffer, size, nullptr));
			str = JPPyString::asStringUTF8(decoded.get());
		} else
			str = JPPyString::asStringUTF8(match.object);

		// Convert to new java string
		jstring jstr = frame->fromStringUTF8(str);

		// call toCharArray()
		res.l = frame->toCharArray(jstr);
		return res;
	}
} _charArrayConversion;

class JPConversionByteArray : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionByteArray::matches");
		auto* acls = dynamic_cast<JPArrayClass*>( cls);
		if (match.frame == nullptr ||
				acls->getComponentType() != JPContext_global->_byte)
			return match.type = JPMatch::_none;

		// Check for bytes first - implicit conversion
		if (PyBytes_Check(match.object))
		{
			match.conversion = this;
			return match.type = JPMatch::_implicit;
		}

		return match.type = JPMatch::_none;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		auto* acls = dynamic_cast<JPArrayClass*>( cls);
		if (acls->getComponentType() != JPContext_global->_byte)
			return;
		PyList_Append(info.implicit, (PyObject*) & PyBytes_Type);
	}

	jvalue convert(JPMatch &match) override
	{
		JPJavaFrame frame(*match.frame);
		jvalue res;
		Py_ssize_t size = 0;
		char *buffer = nullptr;
		PyBytes_AsStringAndSize(match.object, &buffer, &size); // internal reference

		jbyteArray byteArray = frame.NewByteArray((jsize) size);
		frame.SetByteArrayRegion(byteArray, 0, (jsize) size, (jbyte*) buffer);
		res.l = frame.keep(byteArray);
		return res;
	}
} _byteArrayConversion;

class JPConversionBuffer : public JPConversion
{
	// True when a buffer item is stored the way Java stores an element of
	// componentType, in one dimension: the same kind and size, signed except for one-byte
	// items (bytes are unsigned in Python) and char (unsigned in Java).
	static bool isExactElement(JPClass *componentType, const Py_buffer &view)
	{
		if (view.ndim != 1)
			return false;
		const char *format = view.format;
		if (format == nullptr)
			format = "B";
		if (*format == '@' || *format == '=' || *format == '<' || *format == '>' || *format == '!')
			format++;
		if (format[0] == 0 || format[1] != 0)
			return false;
		char code = format[0];
		Py_ssize_t size = view.itemsize;
		JPContext *context = JPContext_global;
		if (componentType == context->_boolean)
			return code == '?' && size == 1;
		if (componentType == context->_byte)
			return (code == 'b' || code == 'B') && size == 1;
		if (componentType == context->_char)
			return code == 'H' && size == 2;
		if (componentType == context->_short)
			return code == 'h' && size == 2;
		if (componentType == context->_int)
			return (code == 'i' || code == 'l') && size == 4;
		if (componentType == context->_long)
			return (code == 'l' || code == 'q') && size == 8;
		if (componentType == context->_float)
			return code == 'f' && size == 4;
		if (componentType == context->_double)
			return code == 'd' && size == 8;
		return false;
	}

public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionBuffer::matches");
		auto *acls = dynamic_cast<JPArrayClass*>( cls);
		JPClass *componentType = acls->getComponentType();
		if ( !componentType->isPrimitive())
			return match.type = JPMatch::_none;

		// A sequence is matched by its element format and first element,
		// so the match depends on the object's contents.  Anything else,
		// such as a numpy scalar, has no length and never matches.  An
		// exact bytearray is the exception: its format is always "B" and
		// its items are ints, so byte[] rates it _derived and every other
		// primitive array _implicit, whether or not it is empty.  Its
		// cached choice therefore holds for any exact bytearray.  A
		// subclass can change how its items are read.
		if (PySequence_Check(match.object) && !PyByteArray_CheckExact(match.object))
			match.contentDependent = true;

		// If is isn't a buffer we can skip
		JPPyBuffer	buffer(match.object, PyBUF_ND | PyBUF_FORMAT);
		if (!buffer.valid())
		{
			JPPyBuffer::clearRefusal();
			return match.type = JPMatch::_none;
		}

		// A buffer of Python objects is matched item by item, as a list is,
		// by the sequence conversion.
		if (isObjectFormat(buffer.getView().format))
			return match.type = JPMatch::_none;

		// If it is a buffer we only need to test the first item in the list
		JPPySequence seq = JPPySequence::use(match.object);
		jlong length = seq.size();
		if (length == -1 && PyErr_Occurred())
		{
			PyErr_Clear();
			return match.type = JPMatch::_none;
		}
		match.closure = cls;
		match.conversion = bufferConversion;

		// Elements stored exactly as the Java component type rank above
		// other primitive arrays, so a numpy uint8 array or a memoryview
		// of bytes picks byte[] over char[] or short[].
		if (isExactElement(componentType, buffer.getView()))
			return match.type = JPMatch::_derived;

		match.type = JPMatch::_implicit;
		if (length > 0)
		{
			JPPyObject item = seq[0];
			JPMatch imatch(match.frame, item.get());
			componentType->findJavaConversion(imatch);
			if (imatch.type < match.type)
				match.type = imatch.type;
		}
		return match.type;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		// This will be covered by Sequence
	}

	jvalue convert(JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionBuffer::convert");
		JPJavaFrame frame(*match.frame);
		jvalue res;
		auto *acls = (JPArrayClass *) match.closure;
		auto length = (jsize) PySequence_Length(match.object);
		JPClass *ccls = acls->getComponentType();
		if (ccls == JPContext_global->_byte && PyByteArray_CheckExact(match.object))
		{
			// The bytes are copied as they are, in one call.
			jbyteArray byteArray = frame.NewByteArray(length);
			frame.SetByteArrayRegion(byteArray, 0, length,
					(jbyte*) PyByteArray_AS_STRING(match.object));
			res.l = frame.keep(byteArray);
			return res;
		}
		jarray array = ccls->newArrayOf(frame, (jsize) length);
		ccls->setArrayRange(frame, array, 0, length, 1, match.object);
		res.l = frame.keep(array);
		return res;
		JP_TRACE_OUT;
	}
}  _bufferConversion;

class JPConversionSequence : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionSequence::matches");
		if ( !PySequence_Check(match.object) || JPPyString::check(match.object))
			return match.type = JPMatch::_none;
		// Matched by its elements.
		match.contentDependent = true;
		auto *acls = dynamic_cast<JPArrayClass*>( cls);
		JPClass *componentType = acls->getComponentType();
		JPPySequence seq = JPPySequence::use(match.object);
		jlong length = seq.size();
		if (length==-1 && PyErr_Occurred())
		{
			PyErr_Clear();
			return match.type = JPMatch::_none;
		}
		match.type = JPMatch::_implicit;
		for (jlong i = 0; i < length && match.type > JPMatch::_none; i++)
		{
			// This is a special case.  Sequences produce new references
			// so we must hold the reference in a container while
			// the match is caching it.
			JPPyObject item = seq[i];
			JPMatch imatch(match.frame, item.get());
			componentType->findJavaConversion(imatch);
			if (imatch.type < match.type)
				match.type = imatch.type;
		}
		match.closure = cls;
		match.conversion = sequenceConversion;
		return match.type;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyObject *typing = PyImport_AddModule("jpype.protocol");
		JPPyObject proto = JPPyObject::call(PyObject_GetAttrString(typing, "Sequence"));
		PyList_Append(info.implicit, proto.get());
		auto* acls = dynamic_cast<JPArrayClass*>( cls);
		if (acls->getComponentType() == JPContext_global->_char)
			return;
		PyList_Append(info.none, (PyObject*) & PyUnicode_Type);
	}

	jvalue convert(JPMatch &match) override
	{
		JPJavaFrame frame(*match.frame);
		jvalue res;
		auto *acls = (JPArrayClass *) match.closure;
		auto length = (jsize) PySequence_Length(match.object);
		JPClass *ccls = acls->getComponentType();
		jarray array = ccls->newArrayOf(frame, (jsize) length);
		ccls->setArrayRange(frame, array, 0, length, 1, match.object);
		res.l = frame.keep(array);
		return res;
	}
} _sequenceConversion;

class JPConversionNull : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionNull::matches");
		if (match.object != Py_None)
			return match.type = JPMatch::_none;
		match.conversion = this;
		return match.type = JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
	}

	jvalue convert(JPMatch &match) override
	{
		jvalue v;
		v.l = nullptr;
		return v;
	}
} _nullConversion;

class JPConversionClass : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionClass::matches");
		if (match.frame == nullptr)
			return match.type = JPMatch::_none;
		JPClass* cls2 = PyJPClass_getJPClass(match.object);
		if (cls2 == nullptr)
			return match.type = JPMatch::_none;
		match.conversion = this;
		match.closure = cls2;
		return match.type = JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		PyList_Append(info.implicit, (PyObject*) PyJPClass_Type);
	}

	jvalue convert(JPMatch &match) override
	{
		jvalue res;
		auto* cls2 = (JPClass*) match.closure;
		res.l = match.frame->NewLocalRef(cls2->getJavaClass());
		return res;
	}
} _classConversion;

class JPConversionObject : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionObject::matches");
		JPClass *oc = match.getJPClass();
		if (oc == nullptr || match.frame == nullptr)
			return match.type = JPMatch::_none;
		match.conversion = this;
		if (oc == cls)
		{
			// hey, this is me! :)
			return match.type = JPMatch::_exact;
		}
		bool assignable = match.frame->IsAssignableFrom(oc->getJavaClass(), cls->getJavaClass()) != 0;
		JP_TRACE("assignable", assignable, oc->getCanonicalName(), cls->getCanonicalName());
		match.type = (assignable ? JPMatch::_derived : JPMatch::_none);

		// User has request a Java class to class conversion.  We must pass through check it.
		if (!assignable)
		{
			auto *pyhints = (PyJPClassHints*) cls->getHints();
			if (pyhints != nullptr && pyhints->m_Hints->m_ConvertJava)
				return match.type;
		}

		// This is the one except to the conversion rule patterns.
		// If it is a Java value then we must prevent it from proceeding
		// through the conversion rules even if it was not a match.
		// Thus the return result and the match type differ here.
		return JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		PyList_Append(info.exact, PyJPClass_create(frame, cls).get());
	}

	jvalue convert(JPMatch &match) override
	{
		jvalue res;
		res.l = match.frame->NewLocalRef(match.getJValue().l);
		return res;
	}
} _objectConversion;

JPMatch::Type JPConversionJavaValue::matches(JPClass *cls, JPMatch &match)
{
	JP_TRACE_IN("JPConversionJavaValue::matches");
	JPClass *oc = match.getJPClass();
	if (oc == nullptr || oc != cls)
		return match.type = JPMatch::_none;
	match.conversion = this;
	return match.type = JPMatch::_exact;
	JP_TRACE_OUT;
}

void JPConversionJavaValue::getInfo(JPClass *cls, JPConversionInfo &info)
{
	JPJavaFrame frame = JPJavaFrame::outer();
	PyList_Append(info.exact, PyJPClass_create(frame, cls).get());
}

jvalue JPConversionJavaValue::convert(JPMatch &match)
{
	return match.getJValue();
}

JPConversionJavaValue _javaValueConversion;

class JPConversionString : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionString::matches");
		if (match.frame == nullptr || !JPPyString::check(match.object))
			return match.type = JPMatch::_none;
		match.conversion = this;
		if (cls == JPContext_global->_java_lang_String)
			return match.type = JPMatch::_exact;
		return match.type = JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyList_Append(info.implicit, (PyObject*) & PyUnicode_Type);
	}

	jvalue convert(JPMatch &match) override
	{
		jvalue res;
		string str = JPPyString::asStringUTF8(match.object);
		res.l = match.frame->fromStringUTF8(str);
		return res;
	}
} _stringConversion;

class JPConversionBox : public JPConversion
{
public:

	jvalue convert(JPMatch &match) override
	{
		jvalue res;
		auto *cls = (JPClass*) match.closure;
		// Box with valueOf, as Java's autoboxing does (Boolean.TRUE/FALSE,
		// Java's cached small integers), rather than the boxed constructors,
		// which are deprecated for removal.
		auto *boxed = dynamic_cast<JPBoxedType*>(cls);
		if (boxed != nullptr)
		{
			JPMatch prim(match.frame, match.object);
			boxed->getPrimitive()->findJavaConversion(prim);
			// Implicit or better only, as the constructor overload resolution
			// it replaces would accept: JObject(1.5, Integer) must still fail.
			if (prim.type >= JPMatch::_implicit)
			{
				res.l = boxed->box(*match.frame, prim.convert());
				return res;
			}
		}
		JPPyObjectVector args(match.object, nullptr);
		JPValue pobj = cls->newInstance(*match.frame, args);
		res.l = pobj.getJavaObject();
		return res;
	}
} ;

class JPConversionBoxBoolean : public JPConversionBox
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match)  override
	{
		JP_TRACE_IN("JPConversionBoxBoolean::matches");
		if (!PyBool_Check(match.object))
			return match.type = JPMatch::_none;
		match.conversion = this;
		match.closure = JPContext_global->_java_lang_Boolean;
		return match.type = JPMatch::_implicit;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyList_Append(info.implicit, (PyObject*) & PyBool_Type);
	}

} _boxBooleanConversion;

class JPConversionBoxLong : public JPConversionBox
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match)  override
	{
		JP_TRACE_IN("JPConversionBoxLong::matches");
		if (match.frame == nullptr)
			return match.type = JPMatch::_none;
		if (PyLong_CheckExact(match.object) || PyIndex_Check(match.object))
		{
			match.conversion = this;
			return match.type = JPMatch::_implicit;
		}
		return match.type = JPMatch::_none;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyObject *typing = PyImport_AddModule("jpype.protocol");
		JPPyObject proto = JPPyObject::call(PyObject_GetAttrString(typing, "SupportsIndex"));
		PyList_Append(info.implicit, proto.get());
	}

	jvalue convert(JPMatch &match) override
	{
		PyTypeObject* type = Py_TYPE(match.object);
		match.closure = JPContext_global->_java_lang_Long;

		// Hot path dispatch using the numpy tree
		PyTypeObject* nptype = PyJP_GetNumPyBaseType(type);
		if (nptype != nullptr)
		{
			if (nptype == (PyTypeObject*) _numpy_int32_type)
				match.closure = JPContext_global->_java_lang_Integer;
			else if (nptype == (PyTypeObject*) _numpy_int16_type)
				match.closure = JPContext_global->_java_lang_Short;
			else if (nptype == (PyTypeObject*) _numpy_int8_type)
				match.closure = JPContext_global->_java_lang_Byte;
		}

		return JPConversionBox::convert(match);
	}
} _boxLongConversion;

class JPConversionBoxDouble : public JPConversionBox
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionBoxDouble::matches");
		if (match.frame == nullptr)
			return match.type = JPMatch::_none;
		if (PyNumber_Check(match.object))
		{
			match.conversion = this;
			return match.type = JPMatch::_implicit;
		}
		return match.type = JPMatch::_none;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyObject *typing = PyImport_AddModule("jpype.protocol");
		JPPyObject proto = JPPyObject::call(PyObject_GetAttrString(typing, "SupportsFloat"));
		PyList_Append(info.implicit, proto.get());
	}

	jvalue convert(JPMatch &match) override
	{
		PyTypeObject* type = Py_TYPE(match.object);
		const char *name = type->tp_name;
		match.closure = JPContext_global->_java_lang_Double;
		if (strncmp(name, "numpy", 5) == 0)
		{
			// We only handle specific sized types, all others go to double.
			if (strcmp(&name[5], ".float32") == 0)
				match.closure = JPContext_global->_java_lang_Float;
		}
		return JPConversionBox::convert(match);
	}
} _boxDoubleConversion;

class JPConversionJavaObjectAny : public JPConversionBox
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionJavaObjectAny::matches");
		JPClass *oc = match.getJPClass();
		if (oc == nullptr || match.frame == nullptr)
			return match.type = JPMatch::_none;
		match.conversion = this;
		if (oc->isPrimitive())
			match.type = JPMatch::_implicit;
		else if (oc == cls)
			match.type = JPMatch::_exact;
		else
			match.type = JPMatch::_derived;
		return match.type;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		PyList_Append(info.implicit, PyJPClass_create(frame, JPContext_global->_java_lang_Object).get());
	}

	jvalue convert(JPMatch &match) override
	{
		jvalue res;
		JPJavaFrame *frame = match.frame;
		JPClass *oc = match.getJPClass();
		if (!oc->isPrimitive())
		{
			res.l = frame->NewLocalRef(match.getJValue().l);
			return res;
		} else
		{
			// Okay we need to box it.
			auto* type = dynamic_cast<JPPrimitiveType*> (oc);
			match.closure = type->getBoxedClass(*frame);
			res = JPConversionBox::convert(match);
			return res;
		}
	}
} _javaObjectAnyConversion;

class JPConversionJavaNumberAny : public JPConversionJavaObjectAny
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionJavaNumberAny::matches");
		JPContext *context = JPContext_global;
		JPClass *oc = match.getJPClass();
		// This converter only works for number types, thus boolean and char
		// are excluded.
		if (oc == nullptr || match.frame == nullptr
				|| oc == context->_boolean
				|| oc == context->_char)
			return match.type = JPMatch::_none;
		match.conversion = this;
		// If it is the exact type, then it is exact
		if (oc == cls)
			return match.type = JPMatch::_exact;
		// If it is any primitive except char and boolean then implicit
		if (oc->isPrimitive())
			return match.type = JPMatch::_implicit;
		// Otherwise, check if it is assignable according to Java
		bool assignable = match.frame->IsAssignableFrom(oc->getJavaClass(), cls->getJavaClass()) != 0;
		return match.type = (assignable ? JPMatch::_implicit : JPMatch::_none);
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		PyList_Append(info.implicit, (PyObject*) PyJPNumberLong_Type);
		PyList_Append(info.implicit, (PyObject*) PyJPNumberFloat_Type);
	}

} _javaNumberAnyConversion;

class JPConversionUnbox : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JPContext *context = JPContext_global;
		if (context == nullptr)
			return match.type = JPMatch::_none;
		JPClass *oc = match.getJPClass();
		auto *pcls = dynamic_cast<JPPrimitiveType*>( cls);
		if (oc != pcls->getBoxedClass(*match.frame))
			return match.type = JPMatch::_none;
		match.conversion = this;
		match.closure = cls;
		return match.type = JPMatch::_implicit;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		auto *pcls = dynamic_cast<JPPrimitiveType*>( cls);
		PyList_Append(info.implicit,
				PyJPClass_create(frame, pcls->getBoxedClass(frame)).get());
	}

	jvalue convert(JPMatch &match) override
	{
		auto *cls = (JPClass*) match.closure;
		JPJavaFrame &frame = *match.frame;
		// A typed null such as JObject(None, JInt) matches by its class, but
		// has nothing to unbox; throw as Java does.
		if (match.getJValue().l == nullptr)
		{
			frame.ThrowNew(frame.FindClass("java/lang/NullPointerException"),
					"Cannot unbox a null value");
			frame.check();
		}
		return cls->getValueFromObject(frame, JPValue(match.getJPClass(), match.getJValue()));
	}
} _unboxConversion;

class JPConversionProxy : public JPConversion
{
public:

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		JP_TRACE_IN("JPConversionProxy::matches");
		JPProxy* proxy = PyJPProxy_getJPProxy(match.object);
		if (proxy == nullptr || match.frame == nullptr)
			return match.type = JPMatch::_none;

		// Check if any of the interfaces matches ...
		vector<JPClass*> itf = proxy->getInterfaces();
		for (auto & i : itf)
		{
			if (match.frame->IsAssignableFrom(i->getJavaClass(), cls->getJavaClass()))
			{
				JP_TRACE("implicit proxy");
				match.conversion = this;
				return match.type = JPMatch::_implicit;
			}
		}
		return match.type = JPMatch::_none;
		JP_TRACE_OUT;
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
	}

	jvalue convert(JPMatch &match) override
	{
		return PyJPProxy_getJPProxy(match.object)->getProxy();
	}
} _proxyConversion;

JPConversion *hintsConversion = &_hintsConversion;
JPConversion *charArrayConversion = &_charArrayConversion;
JPConversion *byteArrayConversion = &_byteArrayConversion;
JPConversion *bufferConversion = &_bufferConversion;
JPConversion *sequenceConversion = &_sequenceConversion;
JPConversion *nullConversion = &_nullConversion;
JPConversion *classConversion = &_classConversion;
JPConversion *objectConversion = &_objectConversion;
JPConversion *javaObjectAnyConversion = &_javaObjectAnyConversion;
JPConversion *javaNumberAnyConversion = &_javaNumberAnyConversion;
JPConversion *javaValueConversion = &_javaValueConversion;
JPConversion *stringConversion = &_stringConversion;
JPConversion *boxBooleanConversion = &_boxBooleanConversion;
JPConversion *boxLongConversion = &_boxLongConversion;
JPConversion *boxDoubleConversion = &_boxDoubleConversion;
JPConversion *unboxConversion = &_unboxConversion;
JPConversion *proxyConversion = &_proxyConversion;
