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
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstring>
#include <Python.h>
#include <frameobject.h>
#include <structmember.h>
#include <limits>
#include "jpype.h"
#include "pyjp.h"
#include "jp_array.h"
#include "jp_arrayclass.h"
#include "jp_boxedtype.h"
#include "jp_field.h"
#include "jp_method.h"
#include "jp_methoddispatch.h"
#include "jp_primitive_accessor.h"

struct PyJPClass
{
	PyHeapTypeObject ht_type;
	JPClass *m_Class;
	PyObject *m_Doc;
	// Java-value slot bookkeeping for the fixed-offset object model.  See
	// the offset parameter documentation in include/pyjp.h. Once a type is
	// fully created this is ALWAYS the real, resolved byte offset -- for an
	// abstract/concrete pair, the same value is written onto BOTH halves
	// (see the concreteCall branch of PyJPClass_init), so no caller ever
	// needs to branch or chase a companion to use it. Never -1 in steady
	// state; 0 is a hard-error sentinel for legacy families that no longer
	// exist (see PyJPClass_FromSpecWithBases).
	Py_ssize_t offset;
	// Abstract/concrete pairing, split into two one-directional, explicitly
	// named edges rather than one field whose meaning depends on which side
	// you're looking from:
	//   tp_concrete: set only on an abstract type, points to its hidden
	//     concrete companion. This is the OWNED edge -- the companion is
	//     kept alive permanently (for the JVM session) by the reference
	//     PyJPClass_concrete's tp_call never releases; this field is that
	//     same pointer, not a separate incref.
	//   tp_abstract: set only on a concrete companion, points back to the
	//     abstract type it belongs to. This is a raw, NON-owned back-edge:
	//     the pair is created and torn down as a unit, and the abstract
	//     type's own lifetime never depends on its companion, so no
	//     refcounting is needed on this direction. Consequently tp_traverse
	//     visits tp_concrete but never tp_abstract (Py_VISIT should only
	//     report edges this object actually owns a reference on).
	// Both are null for any type that isn't part of such a pair.
	PyTypeObject *tp_concrete;
	PyTypeObject *tp_abstract;
	// Every _JClass instance (i.e. every generated Java class/interface
	// wrapper type object, such as the type object for java.lang.String)
	// itself carries a JPValue for the java.lang.Class object it represents.
	// struct PyJPClass is a single, closed, compile-time-fixed layout --
	// PyJPClass_Type is never used as a base for any other spec, and every
	// wrapper is an *instance* of it, not a Python-level subclass with its
	// own extra slots -- so this can be a plain trailing field, exactly like
	// Exception/Array/Buffer/Char, with no per-family scan needed.  See the
	// PyJPClass_Type special case in PyJPClass_getOffset below.
	JPValue extra;
	// Per-family-root hook (set once on the family root type, e.g.
	// PyJPNumberLong_Type/PyJPChar_Type, and inherited by every leaf
	// wrapper class via PyJPClass_GetJValueFn's tp_base walk) that
	// reconstructs a jvalue on demand for families with no live per-instance
	// JPValue (Long/Boolean/Character). Null for families that still store
	// jvalue directly (general objects/arrays/exceptions, Float/Double).
	PyJPValueFn tp_jvalue;
	// Per-leaf-boxed-class singleton for JObject(None, cls), lazily built and
	// cached on first request (see JPBoxedType::convertToPythonObject). Null
	// for non-boxed types and for boxed classes that haven't had a null cast
	// yet. Deliberately NOT visited/cleared by tp_traverse/tp_clear: this
	// type strongly owns nullBoxed, and nullBoxed's own Py_TYPE strongly owns
	// this type right back (ordinary instance-of-type reference) -- the same
	// owned/back-edge shape as tp_concrete/tp_abstract above, and for the
	// same reason (see those field comments): it's a permanent, JVM-lifetime
	// edge that must stay invisible to the cyclic GC rather than become an
	// uncollectable 2-node cycle tp_clear can never actually break.
	// Published once with a compare-and-swap and never replaced: null-ness
	// is recognised by identity with this object.
	std::atomic<PyObject*> nullBoxed{nullptr};
} ;

PyObject* PyJPClassMagic = nullptr;
PyObject* PyJPClassMagicConcrete = nullptr;

static inline size_t PyJPClass_alignUp(size_t value, size_t alignment)
{
	return (value + alignment - 1) & ~(alignment - 1);
}

#ifdef __cplusplus
extern "C"
{
#endif

int PyJPClass_Check(PyObject* obj)
{
	return PyJP_IsInstanceSingle(obj, PyJPClass_Type);
}

Py_ssize_t PyJPClass_getOffset(PyTypeObject* type)
{
	// Special case: PyJPClass_Type itself.  Its own instances are the
	// generated Java class/interface wrapper type objects (e.g. the type
	// object for java.lang.String) -- each one directly *is* a
	// `struct PyJPClass`, whose `extra` field is a fixed, compile-time-known
	// offset, not something computed per-family.  This is what lets
	// PyJPValue_getJPClass/getJValue(obj) work uniformly whether obj is an ordinary
	// Java object instance (Py_TYPE(obj) is itself a PyJPClass instance,
	// handled below) or a class/interface wrapper object (Py_TYPE(obj) is
	// PyJPClass_Type exactly).
	if (type == (PyTypeObject*) PyJPClass_Type)
		return offsetof (struct PyJPClass, extra);
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return 0;
	return ((PyJPClass*) type)->offset;
}

PyTypeObject* PyJPClass_getConcrete(PyTypeObject* type)
{
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return nullptr;
	return ((PyJPClass*) type)->tp_concrete;
}

PyTypeObject* PyJPClass_getAbstract(PyTypeObject* type)
{
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return nullptr;
	return ((PyJPClass*) type)->tp_abstract;
}

/**
 * The class a hidden concrete companion stands in for, or the type itself.
 *
 * Only the real class carries m_Class and the Java slot, so every _JClass
 * method resolves its receiver through this before touching either.
 */
static inline PyJPClass* PyJPClass_real(PyObject *self)
{
	PyTypeObject *abstractType = ((PyJPClass*) self)->tp_abstract;
	return (PyJPClass*) (abstractType != nullptr ? abstractType : (PyTypeObject*) self);
}

JPClass* PyJPClass_GetClass(PyTypeObject* type)
{
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return nullptr;
	return ((PyJPClass*) type)->m_Class;
}

PyObject* PyJPClass_GetNullBoxed(PyTypeObject* type)
{
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return nullptr;
	return ((PyJPClass*) type)->nullBoxed.load(std::memory_order_acquire);
}

// Returns a new reference to the null singleton of "type": the one another
// thread published first, otherwise "obj", which is then cached.  A new
// reference, so the result stays valid after the caller drops its own
// reference to "obj".  Without a wrapper type there is no cache, and "obj"
// itself is returned.
PyObject* PyJPClass_GetOrSetNullBoxed(PyTypeObject* type, PyObject* obj)
{
	Py_XINCREF(obj); // the caller's reference
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return obj;
	// Keep the first singleton that wins.  Replacing it would leave any
	// instance already handed out no longer identical to the cached one,
	// which is how null-ness is recognised for the reconstructing boxed
	// families (Long/Short/Byte/Boolean/Character), and would free an object
	// a concurrent reader may still use.
	Py_XINCREF(obj); // the cache's reference, if we win
	PyObject *expected = nullptr;
	if (((PyJPClass*) type)->nullBoxed.compare_exchange_strong(
			expected, obj, std::memory_order_acq_rel))
		return obj;
	// Lost: drop both references to ours and return the published one.  The
	// cache keeps it for the life of the type.
	Py_XDECREF(obj);
	Py_XDECREF(obj);
	Py_INCREF(expected);
	return expected;
}

/**
 * Create a hidden, single-purpose concrete companion type for an abstract
 * (offset == -1) type.  The companion shares the abstract type's tp_name,
 * is single-inheritance (bases = (abstract_type,)) so it can never conflict
 * with a foreign layout at creation time, and is not itself subclassable
 * (Py_TPFLAGS_BASETYPE cleared once it is built -- see the concrete branch
 * of PyJPClass_init).
 */
static int PyJPClass_concrete(PyTypeObject *abstractType)
{
	PyObject *bases = PyTuple_Pack(1, (PyObject*) abstractType);
	if (bases == nullptr)
		return -1;
	PyObject *args = Py_BuildValue("sNN", abstractType->tp_name, bases, PyDict_New());
	if (args == nullptr)
		return -1;
	PyObject *self = ((PyTypeObject*) PyJPClass_Type)->tp_call((PyObject*) PyJPClass_Type, args, PyJPClassMagicConcrete);
	Py_DECREF(args);
	if (self == nullptr)
		return -1;
	// Intentionally not decref'd: this is a permanent, JVM-lifetime
	// companion kept alive by the reference tp_call returned. That same
	// pointer is what gets stored into ((PyJPClass*)abstractType)->tp_concrete
	// (see the concreteCall branch of PyJPClass_init) -- it IS the owning
	// reference, not a separate incref.
	return 0;
}

static int PyJPClass_traverse(PyJPClass *self, visitproc visit, void *arg)
{
	// This type overrides type's tp_traverse, so it must chain to it to
	// keep visiting tp_dict/tp_bases/tp_mro/etc, or the GC undercounts
	// outgoing edges from this object while other objects (e.g. the
	// wrapper_descriptors in tp_dict) still count their incoming edge to
	// us - causing a gc refcount underflow assertion at shutdown.
	// tp_traverse must hand the visitor's own result back, not a fixed -1.
	int r = PyType_Type.tp_traverse((PyObject*) self, visit, arg);
	if (r != 0)
		return r; // GCOVR_EXCL_LINE
	r = PyJPSlot_visit((PyObject*) self, &self->m_Doc, visit, arg);
	if (r != 0)
		return r; // GCOVR_EXCL_LINE
	// self->tp_concrete is the one genuinely OWNED edge in the abstract/
	// concrete pair (see the struct PyJPClass field comments) -- but is
	// deliberately not visited here anyway: it is a permanent, JVM-lifetime
	// reference that is intentionally never cleared (the companion's own
	// tp_bases points straight back at this type, so visiting both halves
	// of that pair would turn it into a real, GC-visible 2-node cycle that
	// tp_clear can never actually break -- a traverse/clear contract
	// violation that corrupts cycle-collector refcount accounting for the
	// whole connected component it touches, not just this pair). Treat it
	// the same as the C++-side JPClass::m_Host reference: a permanent edge
	// that is simply invisible to the cyclic GC, exactly like this design
	// already intends it to behave.
	//
	// self->tp_abstract is never visited for a different reason: it is not
	// an owned reference at all (no incref backs it -- see the struct
	// field comment), so there is no edge here for the GC to account for
	// in the first place.
	//
	// self->nullBoxed is likewise deliberately never visited/cleared, for
	// the same reason as tp_concrete -- see the struct field comment.
	return 0;
}

static int PyJPClass_clear(PyJPClass *self)
{
	PyType_Type.tp_clear((PyObject*) self);
	PyObject *doc = PyJPSlot_take((PyObject*) self, &self->m_Doc);
	Py_XDECREF(doc);
	return 0;
}

PyObject* examine(PyObject *module, PyObject *other);

PyObject* PyJPClass_FromSpecWithBases(PyType_Spec *spec, PyObject *bases, Py_ssize_t offset)
{
	JP_PY_TRY("PyJPClass_FromSpecWithBases");
#if PY_VERSION_HEX>=0x030c0000
	// Starting in Python 3.12 there is a function for creating from a meta class
	// that replaces this madeness.
	PyTypeObject *type = (PyTypeObject*) PyType_FromMetaclass((PyTypeObject*) PyJPClass_Type, NULL, spec, bases);
	if (type == nullptr)
		return (PyObject*) type;
#else
	// Python lacks a FromSpecWithMeta so we are going to have to fake it here.
	auto* type = (PyTypeObject*) PyJPClass_Type->tp_alloc(PyJPClass_Type, 0);
	if (type == nullptr)
		return nullptr;
	auto* heap = (PyHeapTypeObject*) type;
	type->tp_flags = spec->flags | Py_TPFLAGS_HEAPTYPE;
	type->tp_name = spec->name;
	const char *s = strrchr(spec->name, '.');
	if (s == nullptr)
		s = spec->name;
	else
		s++;
	heap->ht_qualname = PyUnicode_FromString(s);
	heap->ht_name = heap->ht_qualname;
	Py_INCREF(heap->ht_name);
	if (bases == nullptr)
	{
		// do NOT use JPPyTuple_Pack here
		type->tp_bases = PyTuple_Pack(1, (PyObject*) & PyBaseObject_Type);
	}
	else
	{
		type->tp_bases = bases;
		Py_INCREF(bases);
	}
	type->tp_base = (PyTypeObject*) PyTuple_GetItem(type->tp_bases, 0);
	Py_INCREF(type->tp_base);
	type->tp_as_async = &heap->as_async;
	type->tp_as_buffer = &heap->as_buffer;
	type->tp_as_mapping = &heap->as_mapping;
	type->tp_as_number = &heap->as_number;
	type->tp_as_sequence = &heap->as_sequence;
	type->tp_basicsize = spec->basicsize;
	if (spec->basicsize == 0)
		type->tp_basicsize = type->tp_base->tp_basicsize;
	type->tp_itemsize = spec->itemsize;
	if (spec->itemsize == 0)
		type->tp_itemsize = type->tp_base->tp_itemsize;
	// Default allocator: inherit from the base, exactly like ordinary
	// CPython single-inheritance type creation would.  Every built-in
	// _jpype._J* family now bakes its Java-value slot into tp_basicsize
	// itself (concrete: a real trailing struct field; abstract: no slot of
	// its own yet), so no special allocator is needed here any more.
	type->tp_alloc = type->tp_base->tp_alloc;
	type->tp_free = PyJPValue_free;
	type->tp_finalize = (destructor) PyJPValue_finalize;
	for (PyType_Slot* slot = spec->slots; slot->slot; slot++)
	{
		switch (slot->slot)
		{
			case Py_tp_finalize:
				type->tp_finalize = (destructor) slot->pfunc;
				break;
			case Py_tp_alloc:
				type->tp_alloc = (allocfunc) slot->pfunc;
				break;
			case Py_tp_free:
				type->tp_free = (freefunc) slot->pfunc;
				break;
			case Py_tp_new:
				type->tp_new = (newfunc) slot->pfunc;
				break;
			case Py_tp_init:
				type->tp_init = (initproc) slot->pfunc;
				break;
			case Py_tp_getattro:
				type->tp_getattro = (getattrofunc) slot->pfunc;
				break;
			case Py_tp_setattro:
				type->tp_setattro = (setattrofunc) slot->pfunc;
				break;
			case Py_tp_dealloc:
				type->tp_dealloc = (destructor) slot->pfunc;
				break;
			case Py_tp_str:
				type->tp_str = (reprfunc) slot->pfunc;
				break;
			case Py_tp_repr:
				type->tp_repr = (reprfunc) slot->pfunc;
				break;
			case Py_tp_methods:
				type->tp_methods = (PyMethodDef*) slot->pfunc;
				break;
			case Py_sq_item:
				heap->as_sequence.sq_item = (ssizeargfunc) slot->pfunc;
				break;
			case Py_sq_length:
				heap->as_sequence.sq_length = (lenfunc) slot->pfunc;
				break;
			case Py_mp_ass_subscript:
				heap->as_mapping.mp_ass_subscript = (objobjargproc) slot->pfunc;
				break;
			case Py_tp_hash:
				type->tp_hash = (hashfunc) slot->pfunc;
				break;
			case Py_nb_int:
				heap->as_number.nb_int = (unaryfunc) slot->pfunc;
				break;
			case Py_nb_float:
				heap->as_number.nb_float = (unaryfunc) slot->pfunc;
				break;
			case Py_tp_richcompare:
				type->tp_richcompare = (richcmpfunc) slot->pfunc;
				break;
			case Py_mp_subscript:
				heap->as_mapping.mp_subscript = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_index:
				heap->as_number.nb_index = (unaryfunc) slot->pfunc;
				break;
			case Py_nb_absolute:
				heap->as_number.nb_absolute = (unaryfunc) slot->pfunc;
				break;
			case Py_nb_and:
				heap->as_number.nb_and = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_or:
				heap->as_number.nb_or = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_xor:
				heap->as_number.nb_xor = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_add:
				heap->as_number.nb_add = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_subtract:
				heap->as_number.nb_subtract = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_multiply:
				heap->as_number.nb_multiply = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_rshift:
				heap->as_number.nb_rshift = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_lshift:
				heap->as_number.nb_lshift = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_negative:
				heap->as_number.nb_negative = (unaryfunc) slot->pfunc;
				break;
			case Py_nb_bool:
				heap->as_number.nb_bool = (inquiry) slot->pfunc;
				break;
			case Py_nb_invert:
				heap->as_number.nb_invert = (unaryfunc) slot->pfunc;
				break;
			case Py_nb_positive:
				heap->as_number.nb_positive = (unaryfunc) slot->pfunc;
				break;
			case Py_nb_floor_divide:
				heap->as_number.nb_floor_divide = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_true_divide:
				heap->as_number.nb_true_divide = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_divmod:
				heap->as_number.nb_divmod = (binaryfunc) slot->pfunc;
				break;
			case Py_nb_remainder:
				heap->as_number.nb_remainder = (binaryfunc) slot->pfunc;
				break;
			case Py_tp_getset:
				type->tp_getset = (PyGetSetDef*) slot->pfunc;
				break;
#if PY_VERSION_HEX >= 0x03090000
			case Py_bf_getbuffer:
				type->tp_as_buffer->bf_getbuffer = (getbufferproc) slot->pfunc;
				break;
			case Py_bf_releasebuffer:
				type->tp_as_buffer->bf_releasebuffer = (releasebufferproc) slot->pfunc;
				break;
#endif
				// GCOVR_EXCL_START
			default:
				PyErr_Format(PyExc_TypeError, "slot %d not implemented", slot->slot);
				Py_DECREF(type);
				JP_RAISE_PYTHON();
				// GCOVR_EXCL_STOP
		}
	}

	// GC objects are required to implement clear and traverse, this is a
	// safety check to make sure we implemented all properly.	This error should
	// never happen in production code.
	if (PyType_IS_GC(type) && (
			type->tp_traverse==nullptr ||
			type->tp_clear==nullptr))
	{
		PyErr_Format(PyExc_TypeError, "GC requirements failed for %s", spec->name);
		Py_DECREF(type);
		JP_RAISE_PYTHON();
	}

#endif

	// Every built-in family now has its Java-value slot's location either
	// baked into tp_basicsize (concrete) or deliberately absent (abstract,
	// awaiting a concrete companion) -- so the inherited allocator set
	// above is always correct and there is no legacy (offset == 0) case
	// left to force onto the thread-local dummy-heap-type allocator.
	if (offset == 0)
	{
		PyErr_Format(PyExc_TypeError,
				"internal error: '%s' registered with offset 0 (legacy "
				"allocator no longer exists)", spec->name);
		Py_DECREF(type);
		JP_RAISE_PYTHON();
	}
	type->tp_finalize = (destructor) PyJPValue_finalize;
	((PyJPClass*) type)->offset = offset;
	((PyJPClass*) type)->tp_concrete = nullptr;
	((PyJPClass*) type)->tp_abstract = nullptr;
	((PyJPClass*) type)->tp_jvalue = nullptr;
	((PyJPClass*) type)->nullBoxed.store(nullptr, std::memory_order_relaxed);

	PyType_Ready(type);
	PyDict_SetItemString(type->tp_dict, "__module__", JPPyObject::call(PyUnicode_FromString("_jpype")).get());

	if (offset == -1 && PyJPClass_concrete(type) == -1)
	{
		Py_DECREF(type);
		return nullptr;
	}

	return (PyObject*) type;
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

int PyJPClass_init(PyObject *self, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPClass_init");

	// Unreachable: Python only calls tp_init on an instance of the type, and
	// its slot wrapper rejects any other self first.
	if (!PyObject_TypeCheck(self, PyJPClass_Type)) // GCOVR_EXCL_BR_LINE
	{
		PyErr_SetString(PyExc_TypeError, "Type incorrect"); // GCOVR_EXCL_LINE
		return -1; // GCOVR_EXCL_LINE
	}

	PyTypeObject *type = (PyTypeObject*) self;

#if PY_VERSION_HEX >= 0x030d0000
	// Python 3.13 - This flag will try to place the dictionary are part of the object which 
	// adds an unknown number of bytes to the end of the object making it impossible
	// to attach our needed data.  If we kill the flag then we get usable behavior.
	type->tp_flags &= ~Py_TPFLAGS_INLINE_VALUES;
#endif

	// Verify that we were called internally
	int magic = 0;
	bool concreteCall = false;
	if (kwargs == PyJPClassMagicConcrete)
	{
		magic = 1;
		concreteCall = true;
		kwargs = nullptr;
	} else if (kwargs == PyJPClassMagic || (kwargs != nullptr && PyDict_GetItemString(kwargs, "internal") != nullptr))
	{
		magic = 1;
		kwargs = nullptr;
	}
	if (magic == 0)
	{
		PyErr_Format(PyExc_TypeError, "Java classes cannot be extended in Python");
		return -1;
	}

	// Set the host object
	PyObject *name = nullptr;
	PyObject *bases = nullptr;
	PyObject *members = nullptr;
	if (!PyArg_ParseTuple(args, "OOO", &name, &bases, &members))
		return -1;

	//	 Check that all types are Java types
	if (!PyTuple_Check(bases))
	{
		PyErr_SetString(PyExc_TypeError, "Bases must be a tuple");
		return -1;
	}

	JP_BLOCK("PyJPClass_new::verify")
	{
		// Watch for final classes
		Py_ssize_t len = PyTuple_Size(bases);
		for (Py_ssize_t i = 0; i < len; ++i)
		{
			PyObject *item = PyTuple_GetItem(bases, i);
			JPClass *cls = PyJPClass_getJPClass(item);
			if (cls != nullptr && cls->isFinal())
			{
				PyErr_Format(PyExc_TypeError, "Cannot extend final class '%s'",
						((PyTypeObject*) item)->tp_name);
				return -1;
			}
		}
	}

	// Resolve this type's Java-value slot family by scanning all bases.
	// Priority is legacy > concrete > abstract:
	//  - any legacy base forces the whole type back to the fully-legacy
	//    path, no matter what else is mixed in.  This is what keeps boxed
	//    Number types (which implement Comparable/Serializable -- abstract,
	//    migrated bases) safe: they stay on the untouched legacy allocator
	//    rather than risk a CPython "instance lay-out conflict" from mixing
	//    a migrated family's layout with PyLong/PyFloat ancestry.
	//  - failing that, a concrete base's offset is inherited directly (no
	//    further work needed -- CPython's own type_new already grew
	//    tp_basicsize correctly via ordinary single/solid-base inheritance).
	//  - failing that, if any base is abstract, this type is abstract too
	//    and needs its own concrete companion before it can be instantiated.
	bool anyLegacy = false;
	Py_ssize_t concreteOffset = 0;
	bool anyAbstract = false;
	{
		Py_ssize_t n = PyTuple_Size(bases);
		for (Py_ssize_t i = 0; i < n; ++i)
		{
			PyObject *b = PyTuple_GetItem(bases, i);
			if (Py_TYPE(b) != (PyTypeObject*) PyJPClass_Type)
				continue;
			// An already-linked abstract-kind base has tp_concrete set (see
			// the struct PyJPClass field comments) -- check that FIRST and
			// unconditionally treat it as abstract for inheritance-safety
			// classification, regardless of what its own offset field says.
			// offset is now always the real, resolved byte offset even on
			// abstract types (flattened onto both halves of the pair when
			// the companion is built -- see the concreteCall branch below),
			// so once linked it can no longer be used as the abstract/
			// concrete signal here: that field answers "where is my data",
			// not "am I safe to physically extend tp_basicsize with" --
			// interfaces must stay classified as abstract forever so they
			// remain safe to mix into arbitrary multiple-inheritance
			// chains, even though their offset is a real, usable number.
			if (((PyJPClass*) b)->tp_concrete != nullptr)
			{
				anyAbstract = true;
				continue;
			}
			Py_ssize_t bo = ((PyJPClass*) b)->offset;
			if (bo == 0)
				anyLegacy = true;
			else if (bo > 0)
			{
				if (concreteOffset == 0)
					concreteOffset = bo;
			}
			else
			{
				// bo == -1: an abstract base that is mid-construction of
				// its own companion RIGHT NOW (this scan is running as
				// part of that very concreteCall -- see PyJPClass_concrete)
				// and hasn't been flattened/linked yet. Still abstract.
				anyAbstract = true;
			}
		}
	}

	// anyLegacy can no longer trip (no family registers offset == 0 any
	// more -- see PyJPClass_FromSpecWithBases), and the "no Java-value-
	// bearing base at all" case is unreachable in practice: PyJPClass_
	// getBases always supplies either an interface/superclass base (which
	// itself resolves recursively) or, when super == nullptr, the abstract
	// PyJPObject_Type explicitly -- so every wrapper's bases tuple contains
	// at least one non-zero-offset PyJPClass_Type instance, bottoming out
	// at Object. Both are asserted here rather than silently forced onto a
	// (now-deleted) legacy allocator, so that if this reasoning is ever
	// wrong for some case we haven't enumerated, it fails loudly instead of
	// corrupting memory.
	if (anyLegacy || (!(concreteOffset > 0) && !anyAbstract))
	{
		PyErr_Format(PyExc_TypeError,
				"internal error: '%s' has no Java-value-bearing base "
				"(legacy allocator no longer exists)",
				((PyHeapTypeObject*) type)->ht_name ?
				PyUnicode_AsUTF8(((PyHeapTypeObject*) type)->ht_name) : "?");
		return -1;
	}
	Py_ssize_t resolvedOffset = (concreteOffset > 0) ? concreteOffset : -1;

	type->tp_finalize = (destructor) PyJPValue_finalize;
	// m_Doc is left alone: the allocator zeroed it, and __init_subclass__ of a
	// base may have set __doc__ already.
	((PyJPClass*) self)->offset = resolvedOffset;
	((PyJPClass*) self)->tp_concrete = nullptr;
	((PyJPClass*) self)->tp_abstract = nullptr;
	((PyJPClass*) self)->tp_jvalue = nullptr;
	((PyJPClass*) self)->nullBoxed.store(nullptr, std::memory_order_relaxed);

	// Call the type init
	int rc = PyType_Type.tp_init(self, args, nullptr);
	if (rc == -1)
		return rc; // GCOVR_EXCL_LINE no clue how to trigger this one

	// GCOVR_EXCL_START
	// Sanity checks.  Not testable
	if (type == nullptr)
		return -1;
	if (type->tp_finalize != nullptr && type->tp_finalize != (destructor) PyJPValue_finalize)
	{
		PyErr_SetString(PyExc_TypeError, "finalizer conflict");
		return -1;
	}

	// This sanity check is trigger if the user attempts to build their own
	// type wrapper with a __del__ method defined.	It is hard to trigger.
	// No family forces its own allocator any more (see PyJPClass_init above),
	// so the only correct value is whatever ordinary CPython inheritance
	// already gave this type from its base.
	if (type->tp_alloc != type->tp_base->tp_alloc)
	{
		PyErr_SetString(PyExc_TypeError, "alloc conflict");
		return -1;
	}
	// GCOVR_EXCL_STOP

#if PY_VERSION_HEX < 0x03090000
	// This was required at one point but I don't know what version it applied to.
	// PyJPException_Type is null while it is itself under construction (see
	// PyJPObject_initType), which this type-init path runs through too -- guard
	// against that self-referential bootstrap case rather than dereferencing null.
	if (PyJPException_Type != nullptr &&
			PyObject_IsSubclass((PyObject*) type, (PyObject*) PyJPException_Type))
	{
		type->tp_new = PyJPException_Type->tp_new;
	}
#endif

	if (concreteCall)
	{
		// This call came from PyJPClass_concrete: bases is exactly
		// (abstractType,).  Bake in the real fixed offset for it now and
		// pair the two types together; no further Python-level subclassing
		// of this hidden companion is allowed.
		PyObject *abstractBase = PyTuple_GetItem(bases, 0);
		// Bare jvalue, not a full JPValue -- class is always derived from the
		// wrapper type (PyJPClass_GetClass/PyJPValue_getJPClass), never
		// stored per-instance.
		size_t off = PyJPClass_alignUp((size_t) type->tp_basicsize, alignof (jvalue));
		type->tp_basicsize = (Py_ssize_t) (off + sizeof (jvalue));
		((PyJPClass*) self)->offset = (Py_ssize_t) off;
		// Flatten the SAME real offset onto the abstract half too, so
		// resolving a live instance's jvalue never needs to branch or
		// chase a companion again -- offset becomes a hard invariant on
		// both halves of the pair, not just the concrete one. See the
		// struct PyJPClass field comments for why tp_concrete is the owned
		// edge and tp_abstract is a raw, non-owned back-edge.
		((PyJPClass*) abstractBase)->offset = (Py_ssize_t) off;
		((PyJPClass*) abstractBase)->tp_concrete = type;
		((PyJPClass*) self)->tp_abstract = (PyTypeObject*) abstractBase;
		type->tp_flags &= ~Py_TPFLAGS_BASETYPE;
	} else if (resolvedOffset == -1)
	{
		// An ordinary type that resolved to abstract: give it its own
		// hidden concrete companion so it can actually be instantiated.
		if (PyJPClass_concrete(type) == -1)
			return -1;
	}

	return rc;
	JP_PY_CATCH(-1);
}

static void PyJPClass_dealloc(PyJPClass *self)
{
	JP_PY_TRY("PyJPClass_dealloc");
	// Our own field; type_dealloc frees the rest of the type (its bases,
	// names and place among its bases' subclasses).  The type's reference
	// to this metaclass, a heap type, is ours to drop, as subtype_dealloc
	// does for a metaclass written in Python.
	// m_Doc is released after the type is untracked and freed.
	PyTypeObject *meta = Py_TYPE(self);
	PyObject *doc = self->m_Doc;
	self->m_Doc = nullptr;
	PyType_Type.tp_dealloc((PyObject*) self);
	Py_XDECREF(doc);
	Py_DECREF(meta);
	JP_PY_CATCH_NONE(); // GCOVR_EXCL_LINE
}

PyObject* PyJPClass_mro(PyTypeObject *self)
{
	Py_ssize_t sz = PySequence_Size(self->tp_bases);
	std::list<PyObject*> bases;
	bases.push_back((PyObject*) self);

	// Merge together all bases
	std::list<PyObject*> out;
	for (auto iter = bases.begin();
			iter != bases.end(); ++iter)
	{
		PyObject *l = ((PyTypeObject*) * iter)->tp_bases;
		sz = PySequence_Size(l);
		for (Py_ssize_t i = 0; i < sz; ++i)
		{
			PyObject *obj = PyTuple_GetItem(l, i);
			bool found = (std::find(bases.begin(), bases.end(), obj) != bases.end());
			if (!found)
			{
				bases.push_back(obj);
			}
		}
	}

	while (!bases.empty())
	{
		PyObject* front = bases.front();
		bases.pop_front();
		for (auto iter = bases.begin();
				iter != bases.end(); ++iter)
		{
			if (PySequence_Contains(((PyTypeObject*) * iter)->tp_bases, front))
			{
				bases.push_back(front);
				front = nullptr;
				break;
			}
		}
		if (front != nullptr)
		{
			out.push_back(front);
			auto* next = (PyObject*) ((PyTypeObject*) front)->tp_base;
			if (next)
			{
				bases.remove(next);
				bases.push_front(next);
			}
		}
	}

	PyObject *obj = PyTuple_New(out.size());
	int j = 0;
	for (auto iter = out.begin();
			iter != out.end(); ++iter)
	{
		Py_INCREF(*iter);
		PyTuple_SetItem(obj, j++, *iter);
	}
	return obj;
}

// Whether the metaclass has a data descriptor of this name, which Python's
// own setattr would use ahead of anything in the class.
static bool PyJPClass_hasMetaDataDescriptor(PyTypeObject *meta, PyObject *name)
{
	PyObject *mro = meta->tp_mro;
	if (mro == nullptr)
		return false;
	for (Py_ssize_t i = 0; i < PyTuple_Size(mro); ++i)
	{
		PyObject *dict = ((PyTypeObject*) PyTuple_GetItem(mro, i))->tp_dict;
		if (dict == nullptr)
			continue;
		PyObject *attr = PyDict_GetItem(dict, name);
		if (attr != nullptr)
			return Py_TYPE(attr)->tp_descr_set != nullptr;
	}
	return false;
}

PyObject *PyJPClass_getattro(PyObject *obj, PyObject *name)
{
	JP_PY_TRY("PyJPClass_getattro");
	if (!PyUnicode_Check(name))
	{
		PyErr_Format(PyExc_TypeError,
				"attribute name must be string, not '%.200s'",
				Py_TYPE(name)->tp_name);
		return nullptr;
	}

	// Private members are accessed directly
	PyObject* pyattr = PyType_Type.tp_getattro(obj, name);
	if (pyattr == nullptr)
		return nullptr;
	JPPyObject attr = JPPyObject::claim(pyattr);

	// Private members go regardless
	if (PyUnicode_GetLength(name) && PyUnicode_ReadChar(name, 0) == '_')
		return attr.keep();

	// Methods
	if (Py_TYPE(attr.get()) == PyJPMethod_Type)
		return attr.keep();

	// Don't allow properties to be rewritten
	if (!PyObject_IsInstance(attr.get(), (PyObject*) & PyProperty_Type))
		return attr.keep();

	// %U takes the name object, so a name with an unpaired surrogate works.
	PyErr_Format(PyExc_AttributeError, "Field '%U' is static", name);
	return nullptr;
	JP_PY_CATCH(nullptr);
}

// A special method (__call__, __index__, ...) added to or removed from a
// Java class can change which overload its instances match, so the cached
// overloads are dropped.  JPype's own setup (_hints, inner classes,
// __javadoc__) does not.
static void dropCachedOverloads(PyObject *name)
{
	if (!PyUnicode_Check(name) || PyUnicode_GetLength(name) < 5)
		return;
	const char *s = PyUnicode_AsUTF8(name);
	if (s == nullptr)
	{
		PyErr_Clear();
		return;
	}
	size_t n = strlen(s);
	if (strncmp(s, "__", 2) == 0 && strcmp(s + n - 2, "__") == 0
			&& strcmp(s, "__javadoc__") != 0)
		JPClassHints::s_Generation++;
}

int PyJPClass_setattro(PyObject *self, PyObject *attr_name, PyObject *v)
{
	JP_PY_TRY("PyJPClass_setattro");
	PyJPModule_getContext();
	if (!PyUnicode_Check(attr_name))
	{
		PyErr_Format(PyExc_TypeError,
				"attribute name must be string, not '%.200s'",
				Py_TYPE(attr_name)->tp_name);
		return -1;
	}

	JPPyObject f = JPPyObject::accept(PyJP_GetAttrDescriptor((PyTypeObject*) self, attr_name));
	if (f.isNull() && PyErr_Occurred())
		return -1;

	// Private members are accessed directly, unless the name is a Java
	// field, as Java names may start with "_" too.  A data descriptor of the
	// metaclass, such as _hints, still comes first, as it does in Python.
	if (PyUnicode_GetLength(attr_name) && PyUnicode_ReadChar(attr_name, 0) == '_'
			&& (f.isNull() || Py_TYPE(f.get()) != PyJPField_Type
			|| PyJPClass_hasMetaDataDescriptor(Py_TYPE(self), attr_name)))
	{
		int ret = PyType_Type.tp_setattro(self, attr_name, v);
		// A failed change leaves its own error, which the name check
		// must not clear.
		if (ret == 0)
			dropCachedOverloads(attr_name);
		return ret;
	}

	if (f.isNull())
	{
		PyErr_Format(PyExc_AttributeError, "Field '%U' is not found", attr_name);
		return -1;
	}

	descrsetfunc desc = Py_TYPE(f.get())->tp_descr_set;
	if (desc != nullptr)
		return desc(f.get(), self, v);

	// Not a descriptor
	PyErr_Format(PyExc_AttributeError,
			"Static field '%U' is not settable on Java '%s' object",
			attr_name, ((PyTypeObject*) self)->tp_name);
	return -1;
	JP_PY_CATCH(-1);
}

PyObject* PyJPClass_subclasscheck(PyTypeObject *type, PyTypeObject *test)
{
	JP_PY_TRY("PyJPClass_subclasscheck");
	if (test == type)
		Py_RETURN_TRUE;

	// GCOVR_EXCL_START
	// This is triggered only if the user asks for isInstance when the
	// JVM is shutdown. It should not happen in normal operations.
	if (!JPContext_global->isRunning())
	{
		// A Class instance is resolved through the JVM, which is gone.
		if (!PyType_Check((PyObject*) test))
		{
			PyErr_SetString(PyExc_TypeError, "issubclass() arg 1 must be a class");
			return nullptr;
		}
		if ((PyObject*) type == _JObject)
			return PyBool_FromLong(PyJP_IsSubClassSingle(PyJPObject_Type, test));
		return PyBool_FromLong(PyJP_IsSubClassSingle(type, test));
	}
	// GCOVR_EXCL_STOP

	JPJavaFrame frame = JPJavaFrame::outer();

	// Check for class inheritance first
	JPClass *testClass = PyJPClass_getJPClass((PyObject*) test);
	JPClass *typeClass = PyJPClass_getJPClass((PyObject*) type);
	if (testClass == nullptr)
		Py_RETURN_FALSE;
	if (testClass == typeClass)
		Py_RETURN_TRUE;
	if (typeClass != nullptr)
	{
		if (typeClass->isPrimitive())
			Py_RETURN_FALSE;
		bool b = frame.IsAssignableFrom(testClass->getJavaClass(), typeClass->getJavaClass()) != 0;
		return PyBool_FromLong(b);
	}

	// Otherwise check for special cases
	if ((PyObject*) type == _JInterface)
		return PyBool_FromLong(testClass->isInterface());
	if ((PyObject*) type == _JObject)
		return PyBool_FromLong(!testClass->isPrimitive());
	if ((PyObject*) type == _JArray)
		return PyBool_FromLong(testClass->isArray());
	if ((PyObject*) type == _JException)
		return PyBool_FromLong(testClass->isThrowable());

	if (!PyType_Check((PyObject*) test))
	{
		PyErr_SetString(PyExc_TypeError, "issubclass() arg 1 must be a class");
		return nullptr;
	}
	PyObject* mro1 = test->tp_mro;
	Py_ssize_t n1 = PyTuple_Size(mro1);
	for (int i = 0; i < n1; ++i)
	{
		if (PyTuple_GetItem(mro1, i) == (PyObject*) type)
			Py_RETURN_TRUE;
	}
	Py_RETURN_FALSE;
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPClass_class(PyObject *self, PyObject *closure)
{
	JP_PY_TRY("PyJPClass_class");
	JPJavaFrame frame = JPJavaFrame::outer();
	self = (PyObject*) PyJPClass_real(self);
	JPClass* cls = PyJPValue_getJPClass(self);
	if (cls == nullptr)
	{
		PyErr_SetString(PyExc_AttributeError, "Java slot is null");
		return nullptr;
	}
	return cls->convertToPythonObject(frame, PyJPValue_getJValue(frame, self), false).keep();
	JP_PY_CATCH(nullptr);
}

static int PyJPClass_setClass(PyObject *self, PyObject *type, PyObject *closure)
{
	JP_PY_TRY("PyJPClass_setClass", self);
	// A delete arrives here with no value.
	if (type == nullptr)
	{
		PyErr_SetString(PyExc_AttributeError, "class_ can't be deleted");
		return -1;
	}
	self = (PyObject*) PyJPClass_real(self);
	JPJavaFrame frame = JPJavaFrame::outer();
	JPContext *context = frame.getContext();
	JPClass* typeCls = PyJPValue_getJPClass(type);
	if (typeCls == nullptr || typeCls != context->_java_lang_Class)
	{
		PyErr_SetString(PyExc_TypeError, "Java class instance is required");
		return -1;
	}
	if (PyJPValue_isSetJavaSlot(self))
	{
		PyErr_SetString(PyExc_AttributeError, "Java class can't be set");
		return -1;
	}
	jvalue typeVal = PyJPValue_getJValue(frame, type);
	PyJPValue_assignJavaSlot(frame, self, JPValue(typeCls, typeVal));

	JPClass* cls = frame.findClass((jclass) typeVal.l);
	JP_TRACE("Set host", cls, typeCls->getCanonicalName().c_str());
	if (cls->getHost() == nullptr)
		cls->setHost(self);
	((PyJPClass*) self)->m_Class = cls;
	return 0;
	JP_PY_CATCH(-1);
}

// The Java class behind a class wrapper.  JInterface, JArray and
// JException stand for a group of classes and have none; for those raise
// the given error (TypeError unless the caller chooses another) instead of
// dereferencing null.
static JPClass *PyJPClass_getJPClass(PyJPClass *self, PyObject *error = PyExc_TypeError)
{
	JPClass *cls = self->m_Class;
	if (cls == nullptr)
		PyErr_Format(error, "'%s' is not a specific Java class",
				((PyTypeObject*) self)->tp_name);
	return cls;
}

static PyObject *PyJPClass_hints(PyJPClass *self, PyObject *closure)
{
	JP_PY_TRY("PyJPClass_hints");
	self = PyJPClass_real((PyObject*) self);
	PyJPModule_getContext();
	// AttributeError, so hasattr() and getattr() with a default still work.
	JPClass *cls = PyJPClass_getJPClass(self, PyExc_AttributeError);
	if (cls == nullptr)
		return nullptr;
	JPPyObject hints = JPPyObject::use(cls->getHints());
	if (hints.get() == nullptr)
		Py_RETURN_NONE; // not published yet, or the class failed to initialize
	return hints.keep();
	JP_PY_CATCH(nullptr);
}

// Describe which Python types the conversion rules of this class accept and
// return, sorted into six lists, as a types.SimpleNamespace.  It is built on
// every call and shared with nobody, so concurrent callers and concurrent
// JConversion registrations need no coordination.  Only introspection uses
// it.  (The _hints getter used to store these lists on the shared hints
// object, which raced with registrations and other readers.)
static PyObject *PyJPClass_conversionInfo(PyJPClass *self, PyObject *)
{
	JP_PY_TRY("PyJPClass_conversionInfo");
	self = PyJPClass_real((PyObject*) self);
	PyJPModule_getContext();
	JPClass *cls = PyJPClass_getJPClass(self);
	if (cls == nullptr)
		return nullptr;
	JPConversionInfo info;
	JPPyObject ret = JPPyObject::call(PyList_New(0));
	JPPyObject implicit = JPPyObject::call(PyList_New(0));
	JPPyObject attribs = JPPyObject::call(PyList_New(0));
	JPPyObject exact = JPPyObject::call(PyList_New(0));
	JPPyObject expl = JPPyObject::call(PyList_New(0));
	JPPyObject none = JPPyObject::call(PyList_New(0));
	info.ret = ret.get();
	info.implicit = implicit.get();
	info.attributes = attribs.get();
	info.exact = exact.get();
	info.expl = expl.get();
	info.none = none.get();
	cls->getConversionInfo(info);

	JPPyObject kwargs = JPPyObject::call(Py_BuildValue("{sOsOsOsOsOsO}",
			"returns", ret.get(), "implicit", implicit.get(),
			"exact", exact.get(), "explicit", expl.get(),
			"none", none.get(), "attributes", attribs.get()));
	JPPyObject types = JPPyObject::call(PyImport_ImportModule("types"));
	JPPyObject ns = JPPyObject::call(PyObject_GetAttrString(types.get(), "SimpleNamespace"));
	JPPyObject args = JPPyObject::call(PyTuple_New(0));
	return PyObject_Call(ns.get(), args.get(), kwargs.get());
	JP_PY_CATCH(nullptr);
}

static int PyJPClass_setHints(PyObject *self, PyObject *value, PyObject *closure)
{
	JP_PY_TRY("PyJPClass_setHints", self);
	self = (PyObject*) PyJPClass_real(self);
	PyJPModule_getContext();
	// AttributeError, as for a class whose hints are already set.
	JPClass *cls = PyJPClass_getJPClass((PyJPClass*) self, PyExc_AttributeError);
	if (cls == nullptr)
		return -1;
	// Check and set in one step: two concurrent setters must not both succeed,
	// the second would drop the hints the first one published.
	if (!cls->setHints(value))
	{
		PyErr_SetString(PyExc_AttributeError, "_hints can't be set");
		return -1;
	}
	return 0;
	JP_PY_CATCH(-1);
}

PyObject* PyJPClass_instancecheck(PyTypeObject *self, PyObject *test)
{
	// The frames below can throw (attach failing, the JVM shutting down on
	// another thread); a C++ exception must not leave a Python slot.
	JP_PY_TRY("PyJPClass_instancecheck");
	// Issue #1329: Check if JVM is running before creating JPJavaFrame
	// This prevents crashes when isinstance() is called with JException
	// after a failed JVM initialization
	if (!JPContext_global->isRunning())
	{
		// Fall back to Python-only type checking when JVM is not running
		return PyJPClass_subclasscheck(self, Py_TYPE(test));
	}

	// JInterface is a meta
	if ((PyObject*) self == _JInterface)
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		JPClass *testClass = PyJPClass_getJPClass((PyObject*) test);
		return PyBool_FromLong(testClass != nullptr && testClass->isInterface());
	}
	if ((PyObject*) self == _JException)
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		JPClass *testClass = PyJPClass_getJPClass((PyObject*) test);
		if (testClass)
			return PyBool_FromLong(testClass->isThrowable());
	}
	return PyJPClass_subclasscheck(self, Py_TYPE(test));
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPClass_canCast(PyJPClass *self, PyObject *other)
{
	JP_PY_TRY("PyJPClass_canCast");
	self = PyJPClass_real((PyObject*) self);
	JPJavaFrame frame = JPJavaFrame::outer();

	JPClass *cls = PyJPClass_getJPClass(self);
	if (cls == nullptr)
		return nullptr;

	// Test the conversion
	JPMatch match(&frame, other);
	cls->findJavaConversion(match);

	// Report to user
	return PyBool_FromLong(match.type == JPMatch::_exact || match.type == JPMatch::_implicit);
	JP_PY_CATCH(nullptr);
}
// Added for auditing

static PyObject *PyJPClass_canConvertToJava(PyJPClass *self, PyObject *other)
{
	JP_PY_TRY("PyJPClass_canConvertToJava");
	self = PyJPClass_real((PyObject*) self);
	JPJavaFrame frame = JPJavaFrame::outer();

	JPClass *cls = PyJPClass_getJPClass(self);
	if (cls == nullptr)
		return nullptr;

	// Test the conversion
	JPMatch match(&frame, other);
	cls->findJavaConversion(match);

	// Report to user
	if (match.type == JPMatch::_none)
		return JPPyString::fromStringUTF8("none").keep();
	if (match.type == JPMatch::_explicit)
		return JPPyString::fromStringUTF8("explicit").keep();
	if (match.type == JPMatch::_implicit)
		return JPPyString::fromStringUTF8("implicit").keep();
	if (match.type == JPMatch::_derived)
		return JPPyString::fromStringUTF8("derived").keep();
	if (match.type == JPMatch::_exact)
		return JPPyString::fromStringUTF8("exact").keep();

	// Not sure how this could happen
	Py_RETURN_NONE; // GCOVR_EXCL_LINE
	JP_PY_CATCH(nullptr);
}

// Return true if the slice is all indices

static bool PySlice_CheckFull(PyObject *item)
{
	if (!PySlice_Check(item))
		return false;
	Py_ssize_t start, stop, step;
	int rc = PySlice_Unpack(item, &start, &stop, &step);
	return (rc == 0)&&(start == 0)&&(step == 1)&&(stop == PY_SSIZE_T_MAX);
}

static PyObject *PyJPClass_array(PyJPClass *self, PyObject *item)
{
	JP_PY_TRY("PyJPClass_array");
	self = PyJPClass_real((PyObject*) self);
	JPJavaFrame frame = JPJavaFrame::outer();
	JPContext *context = frame.getContext();

	if (self->m_Class == NULL)
	{
		// This is only reachable through an internal Jpype type that doesn't have a
		// Java class equivalent such as JArray.
		// __getitem__ takes precedence over __class_getitem__ which forces us through
		// this path.
		// If __class_getitem__ is not implemented in this class, the raised AttributeError
		// will make its way back to Python.
		// item is borrowed; it must not be released here.
		return PyObject_CallMethod((PyObject *)self, "__class_getitem__", "O", item);
	}

	if (PyIndex_Check(item))
	{
		Py_ssize_t sz = PyNumber_AsSsize_t(item, PyExc_ValueError);
		if (sz == -1 && PyErr_Occurred())
			return nullptr;
		if (sz > (std::numeric_limits<jint>::max)() || sz < (std::numeric_limits<jint>::min)())
		{
			PyErr_SetString(PyExc_ValueError, "array size is too large for Java");
			return nullptr;
		}
		auto *cls = dynamic_cast<JPArrayClass*>( self->m_Class->newArrayType(frame, 1));
		JPValue v = cls->newArray(frame, sz);
		return cls->convertToPythonObject(frame, v.getValue(), true).keep();
	}

	if (PySlice_Check(item))
	{
		if (PySlice_CheckFull(item))
		{
			JPClass *cls = self->m_Class->newArrayType(frame, 1);
			return PyJPClass_create(frame, cls).keep();
		}
		PyErr_Format(PyExc_TypeError, "Bad array specification on slice");
		return nullptr;
	}

	if (PyTuple_Check(item))
	{
		Py_ssize_t dims = PyTuple_Size(item);
		Py_ssize_t i = 0;
		Py_ssize_t defined = 0;
		Py_ssize_t undefined = 0;

		std::vector<int> sz;
		for (; i < dims; ++i)
		{
			PyObject* t = PyTuple_GetItem(item, i);
			if (!PyIndex_Check(t))
				break;
			Py_ssize_t n = PyNumber_AsSsize_t(t, PyExc_ValueError);
			if (n == -1 && PyErr_Occurred())
				return nullptr;
			if (n > (std::numeric_limits<jint>::max)())
			{
				PyErr_SetString(PyExc_ValueError, "array size is too large for Java");
				return nullptr;
			}
			if (n <= 0)
				break;
			defined++;
			sz.push_back((int) n);
		}
		for (; i < dims; ++i)
			if (PySlice_CheckFull(PyTuple_GetItem(item, i)))
				undefined++;
			else
				break;
		if (defined + undefined != dims)
		{
			PyErr_SetString(PyExc_TypeError, "Invalid array definition");
			return nullptr;
		}

		// Get the type
		JPClass *cls;
		if (undefined > 0)
			cls = self->m_Class->newArrayType(frame, undefined);
		else
			cls = self->m_Class;

		// If no dimensions were defined then just return the type
		if (defined == 0)
			return PyJPClass_create(frame, cls).keep();

		// Otherwise create an array
		jintArray u = frame.NewIntArray(defined);
		JPPrimitiveArrayAccessor<jintArray, jint*> accessor(frame, u,
				&JPJavaFrame::GetIntArrayElements, &JPJavaFrame::ReleaseIntArrayElements);
		for (size_t j = 0; j < sz.size(); ++j)
			accessor.get()[j] = sz[j];
		accessor.commit();

		jvalue v;
		v.l = frame.newArrayInstance(cls->getJavaClass(), u);
		return context->_java_lang_Object->convertToPythonObject(frame, v, false).keep();
	}

	PyErr_Format(PyExc_TypeError, "Bad array specification");
	JP_PY_CATCH(nullptr);
}

// Java (long)d: NaN is 0, out of range saturates.
static jlong PyJPClass_saturate(jdouble d)
{
	if (d != d)
		return 0;
	if (d >= 9223372036854775807.0)
		return INT64_MAX;
	if (d <= -9223372036854775808.0)
		return INT64_MIN;
	return (jlong) d;
}

// Truncate a source which is not an integer toward zero, saturated to a long.
// NaN is 0.  Returns false with the Python error set.
static bool PyJPClass_truncate(PyObject *other, jlong &w)
{
	PyNumberMethods *nb = Py_TYPE(other)->tp_as_number;
	bool exact = nb->nb_int != nullptr;
#if PY_VERSION_HEX < 0x030b0000
	// Fraction has no __int__ before 3.11, so int() uses its __trunc__.
	exact = exact || PyObject_HasAttrString((PyObject*) Py_TYPE(other), "__trunc__");
#endif
	if (!exact)
	{
		jdouble d = PyFloat_AsDouble(other);
		if (d == -1.0 && PyErr_Occurred())
			return false;
		w = PyJPClass_saturate(d);
		return true;
	}

	// Exact for any size of number
	PyObject *integer = PyNumber_Long(other);
	if (integer != nullptr)
	{
		int overflow = 0;
		w = (jlong) PyLong_AsLongLongAndOverflow(integer, &overflow);
		if (overflow != 0)
			w = overflow > 0 ? INT64_MAX : INT64_MIN;
		Py_DECREF(integer);
		return true;
	}

	// NaN and the infinities have no integer value, so ask for the float.
	if (nb->nb_float == nullptr || (!PyErr_ExceptionMatches(PyExc_ValueError)
			&& !PyErr_ExceptionMatches(PyExc_OverflowError)))
		return false;
	PyObject *type, *value, *trace;
	PyErr_Fetch(&type, &value, &trace);
	jdouble d = PyFloat_AsDouble(other);
	bool failed = PyErr_Occurred() != nullptr;
	// Keep an interrupt from __float__; otherwise the first error stands.
	bool interrupted = failed && !PyErr_ExceptionMatches(PyExc_Exception);
	if (!interrupted && (failed || std::isfinite(d)))
	{
		PyErr_Restore(type, value, trace);
		return false;
	}
	Py_XDECREF(type);
	Py_XDECREF(value);
	Py_XDECREF(trace);
	if (interrupted)
		return false;
	w = PyJPClass_saturate(d);
	return true;
}

static PyObject *PyJPClass_cast(PyJPClass *self, PyObject *other)
{
	JP_PY_TRY("PyJPClass_cast");
	// This is also the @ slot, which Python calls for "value @ cls" with the
	// value first; only "cls @ value" is a cast.
	if (!PyJPClass_Check((PyObject*) self))
		Py_RETURN_NOTIMPLEMENTED;
	self = PyJPClass_real((PyObject*) self);
	JPJavaFrame frame = JPJavaFrame::outer();
	JPClass *type = PyJPClass_getJPClass(self);
	if (type == nullptr)
		return nullptr;
	JPClass *valCls = PyJPValue_getJPClass(other);

	// Cast on non-Java
	if (valCls == nullptr || valCls->isPrimitive())
	{
		// A number cast to an integral primitive follows JLS 5.1.3.  Other
		// targets must not touch the source here, as reading it can fail.
		JPPrimitiveType *prim = dynamic_cast<JPPrimitiveType*> (type);
		// A boxed target casts as its primitive does, then boxes, unless the
		// boxed class converts the source itself (null, user conversions).
		JPBoxedType *boxed = dynamic_cast<JPBoxedType*> (type);
		if (boxed != nullptr)
		{
			JPMatch own(&frame, other);
			if (boxed->JPClass::findJavaConversion(own) == JPMatch::_none)
				prim = boxed->getPrimitive();
		}
		char target = (prim != nullptr) ? prim->getTypeCode() : 'Z';
		if (target == 'B' || target == 'C' || target == 'S' || target == 'I'
				|| target == 'J')
		{
			jlong w = 0;
			bool real = false;
			bool isNumber = false;
			if (valCls != nullptr)
			{
				// A Java primitive source, boolean excluded.
				JPPrimitiveType *src = dynamic_cast<JPPrimitiveType*> (valCls);
				char code = (src != nullptr) ? src->getTypeCode() : 'Z';
				real = (code == 'F' || code == 'D');
				isNumber = (code != 'Z');
				if (isNumber)
				{
					jvalue sv = PyJPValue_getJValue(frame, other);
					w = real ? PyJPClass_saturate(src->getAsDouble(sv))
							: src->getAsLong(sv);
				}
			} else if (PyIndex_Check(other))
			{
				// An integer rolls; __index__ is called only once.
				JPPyObject index = JPPyObject::call(PyNumber_Index(other));
				int overflow = 0;
				w = (jlong) PyLong_AsLongLongAndOverflow(index.get(), &overflow);
				if (overflow != 0)
					w = (jlong) PyLong_AsUnsignedLongLongMask(index.get());
				isNumber = true;
			} else if (!PyUnicode_Check(other) && !PyBytes_Check(other))
			{
				// A string subclass with __int__ is still a string.
				PyNumberMethods *nb = Py_TYPE(other)->tp_as_number;
				if (nb != nullptr && (nb->nb_int != nullptr || nb->nb_float != nullptr))
				{
					if (!PyJPClass_truncate(other, w))
						return nullptr;
					real = true;
					isNumber = true;
				}
			}
			if (isNumber)
			{
				// A real source saturates to an int before it narrows further.
				if (real && target != 'J')
					w = std::max<jlong>(INT32_MIN, std::min<jlong>(INT32_MAX, w));
				jvalue cv = jvalue();
				switch (target)
				{
					case 'B':
						cv.b = (jbyte) w;
						break;
					case 'C':
						cv.c = (jchar) w;
						break;
					case 'S':
						cv.s = (jshort) w;
						break;
					case 'I':
						cv.i = (jint) w;
						break;
					default:
						cv.j = w;
						break;
				}
				if (boxed != nullptr)
					cv.l = boxed->box(frame, cv);
				return type->convertToPythonObject(frame, cv, true).keep();
			}
		}
		JPMatch match(&frame, other);
		type->findJavaConversion(match);
		// Otherwise, see if we can convert it
		if (match.type == JPMatch::_none)
		{
			JPPyObject tname = JPPyString::fromClassNameUTF8(type->getCanonicalName());
			PyErr_Format(PyExc_TypeError,
					"Unable to cast '%s' to java type '%U'",
					Py_TYPE(other)->tp_name,
					tname.get()
					);
			return nullptr;
		}
		jvalue v = match.convert();
		return type->convertToPythonObject(frame, v, true).keep();
	}

	// Cast on java object
	//	if (!type->isSubTypeOf(valCls))
	jvalue val = PyJPValue_getJValue(frame, other);
	jobject obj = val.l;
	if (obj == nullptr)
	{
		jvalue v;
		v.l = nullptr;
		return type->convertToPythonObject(frame, v, true).keep();
	}
	JPClass *otherClass = frame.findClassForObject(obj);
	if (otherClass == nullptr)
	{
		return type->convertToPythonObject(frame, val, true).keep();
	}

	if (!otherClass->isAssignableFrom(frame, type))
	{
		JPPyObject oname = JPPyString::fromClassNameUTF8(otherClass->getCanonicalName());
		JPPyObject tname = JPPyString::fromClassNameUTF8(type->getCanonicalName());
		PyErr_Format(PyExc_TypeError,
				"Unable to cast '%U' to java type '%U'",
				oname.get(),
				tname.get()
				);
		return nullptr;
	}

	// Special case.  If the otherClass is an array and the array is
	// a slice then we need to copy it here.
	if (PyObject_TypeCheck(other, PyJPArray_Type))
	{
		auto *array = (PyJPArray*) other;
		if (array->m_Array->isSlice())
		{
			jvalue v;
			v.l = array->m_Array->clone(frame, other);
			return type->convertToPythonObject(frame, v, true).keep();
		}
	}

	return type->convertToPythonObject(frame, val, true).keep();

	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPClass_castEq(PyJPClass *self, PyObject *other)
{
	PyErr_Format(PyExc_TypeError, "Invalid operation");
	return nullptr;
}

// Added for auditing

static PyObject *PyJPClass_convertToJava(PyJPClass *self, PyObject *other)
{
	JP_PY_TRY("PyJPClass_convertToJava");
	self = PyJPClass_real((PyObject*) self);
	JPJavaFrame frame = JPJavaFrame::outer();

	JPClass *cls = PyJPClass_getJPClass(self);
	if (cls == nullptr)
		return nullptr;

	// Test the conversion
	JPMatch match(&frame, other);
	cls->findJavaConversion(match);

	// If there is no conversion report a failure
	if (match.type == JPMatch::_none)
	{
		PyErr_SetString(PyExc_TypeError, "Unable to create an instance.");
		return nullptr;
	}

	// Otherwise give back a PyJPValue
	jvalue v = match.convert();
	return cls->convertToPythonObject(frame, v, true).keep();
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPClass_repr(PyJPClass *self)
{
	JP_PY_TRY("PyJPClass_repr");
	string name = ((PyTypeObject*) self)->tp_name;
	return PyUnicode_FromFormat("<java class '%s'>", name.c_str());
	JP_PY_CATCH(nullptr); // GCOVR_EXCL_LINE
}

static PyObject *PyJPClass_getDoc(PyJPClass *self, void *ctxt)
{
	JP_PY_TRY("PyJPMethod_getDoc");
	self = PyJPClass_real((PyObject*) self);
	JPJavaFrame frame = JPJavaFrame::outer();
	PyObject *cached = PyJPSlot_peek((PyObject*) self, &self->m_Doc);
	if (cached != nullptr)
		return cached;

	// Concurrent callers may each build the documentation; the first one published wins (see PyJPSlot_publish).
	// Waiting for another builder could deadlock: _jclassDoc creates class wrappers (type factory monitor), and the
	// monitor holder may be running a customizer that reads this __doc__.

	// Pack the arguments
	{
		JP_TRACE("Pack arguments");
		JPPyObject args = JPPyTuple_Pack(self);
		JP_TRACE("Call Python");
		return PyJPSlot_publish((PyObject*) self, &self->m_Doc, PyObject_Call(_JClassDoc, args.get(), nullptr));
	}
	JP_PY_CATCH(nullptr);
}

int PyJPClass_setDoc(PyJPClass *self, PyObject *obj, void *ctxt)
{
	JP_PY_TRY("PyJPClass_setDoc");
	self = PyJPClass_real((PyObject*) self);
	PyJPSlot_replace((PyObject*) self, &self->m_Doc, obj);
	return 0;
	JP_PY_CATCH(-1);
}

PyObject* PyJPClass_customize(PyJPClass *self, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPClass_customize");
	self = PyJPClass_real((PyObject*) self);
	PyObject *name = nullptr;
	PyObject *value = nullptr;
	if (!PyArg_ParseTuple(args, "OO", &name, &value))
		return nullptr;
	if (PyType_Type.tp_setattro((PyObject*) self, name, value) == -1)
		return nullptr;
	dropCachedOverloads(name);
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

/**
 * type.__subclasses__ without the hidden concrete companions.
 *
 * A companion is an implementation detail with the same name as the class it
 * belongs to, so code that walks the class tree (customizers applied after
 * the JVM starts, user tools) must never see it.
 */
static PyObject *PyJPClass_subclasses(PyObject *self, PyObject *Py_UNUSED(ignored))
{
	JP_PY_TRY("PyJPClass_subclasses");
	JPPyObject method = JPPyObject::call(PyObject_GetAttrString((PyObject*) &PyType_Type, "__subclasses__"));
	JPPyObject all = JPPyObject::call(PyObject_CallFunctionObjArgs(method.get(), self, nullptr));
	JPPyObject out = JPPyObject::call(PyList_New(0));
	Py_ssize_t n = PyList_Size(all.get());
	for (Py_ssize_t i = 0; i < n; ++i)
	{
		PyObject *sub = PyList_GetItem(all.get(), i);
		if (PyJPClass_getAbstract((PyTypeObject*) sub) != nullptr)
			continue;
		if (PyList_Append(out.get(), sub) == -1)
			return nullptr;
	}
	return out.keep();
	JP_PY_CATCH(nullptr);
}

static PyMethodDef classMethods[] = {
	{"__subclasses__", (PyCFunction) PyJPClass_subclasses, METH_NOARGS, ""},
	{"__instancecheck__", (PyCFunction) PyJPClass_instancecheck, METH_O, ""},
	{"__subclasscheck__", (PyCFunction) PyJPClass_subclasscheck, METH_O, ""},
	{"mro", (PyCFunction) PyJPClass_mro, METH_NOARGS, ""},
	{"_canConvertToJava", (PyCFunction) PyJPClass_canConvertToJava, METH_O, ""},
	{"_convertToJava", (PyCFunction) PyJPClass_convertToJava, METH_O, ""},
	{"_cast", (PyCFunction) PyJPClass_cast, METH_O, ""},
	{"_canCast", (PyCFunction) PyJPClass_canCast, METH_O, ""},
	{"_conversionInfo", (PyCFunction) PyJPClass_conversionInfo, METH_NOARGS, ""},
	{"__getitem__", (PyCFunction) PyJPClass_array, METH_O | METH_COEXIST, ""},
	{"_customize", (PyCFunction) PyJPClass_customize, METH_VARARGS, ""},
	{nullptr},
};

// __doc__ is installed separately after type creation, via
// PyJP_NewUnboundSafeGetSet (see below) rather than as a plain entry here -
// see that function's comment for why.
static PyGetSetDef classGetSets[] = {
	{"class_", (getter) PyJPClass_class, (setter) PyJPClass_setClass, ""},
	{"_hints", (getter) PyJPClass_hints, (setter) PyJPClass_setHints, ""},
	{nullptr}
};

typedef struct
{
	PyObject_HEAD
	getter get;
	setter set;
	// The type the descriptor is installed on (borrowed: that type's dict
	// owns the descriptor).  The getter and setter read that type's fields,
	// so any other object must be refused.
	PyTypeObject *owner;
} PyJPUnboundSafeGetSet;

static bool PyJPUnboundSafeGetSet_check(PyJPUnboundSafeGetSet *descr, PyObject *obj)
{
	if (PyObject_TypeCheck(obj, descr->owner))
		return true;
	PyErr_Format(PyExc_TypeError, "descriptor '__doc__' for '%s' objects doesn't apply to a '%s' object",
			descr->owner->tp_name, Py_TYPE(obj)->tp_name);
	return false;
}

static PyObject *PyJPUnboundSafeGetSet_descrGet(PyObject *self, PyObject *obj, PyObject *type)
{
	PyJPUnboundSafeGetSet *descr = (PyJPUnboundSafeGetSet*) self;
	// Accessed on the type itself (e.g. _jpype._JClass.__doc__ or
	// _jpype._JMethod.__doc__), not on an instance of it. The most common
	// path here is CPython's own type.__doc__ getter, which for heap types
	// looks "__doc__" up directly in the type's tp_dict and invokes its
	// descr_get with obj=NULL - which for a plain PyGetSetDef-based
	// descriptor just returns the descriptor object itself rather than
	// calling the getter (see #1213). The wrapped getter here expects a
	// real instance's extra fields (e.g. m_Doc); calling it with the type
	// object itself would misinterpret the type's own memory as an
	// instance of itself, so return None instead.
	if (obj == nullptr || obj == Py_None)
		Py_RETURN_NONE;
	if (!PyJPUnboundSafeGetSet_check(descr, obj))
		return nullptr;
	return descr->get(obj, nullptr);
}

static int PyJPUnboundSafeGetSet_descrSet(PyObject *self, PyObject *obj, PyObject *value)
{
	PyJPUnboundSafeGetSet *descr = (PyJPUnboundSafeGetSet*) self;
	if (obj == nullptr || obj == Py_None || descr->set == nullptr)
	{
		PyErr_SetString(PyExc_AttributeError, "can't set attribute");
		return -1;
	}
	if (!PyJPUnboundSafeGetSet_check(descr, obj))
		return -1;
	return descr->set(obj, value, nullptr);
}

static PyType_Slot unboundSafeGetSetSlots[] = {
	{ Py_tp_descr_get, (void*) PyJPUnboundSafeGetSet_descrGet},
	{ Py_tp_descr_set, (void*) PyJPUnboundSafeGetSet_descrSet},
	{0}
};

static PyType_Spec unboundSafeGetSetSpec = {
	"_jpype._UnboundSafeGetSet",
	sizeof (PyJPUnboundSafeGetSet),
	0,
	Py_TPFLAGS_DEFAULT,
	unboundSafeGetSetSlots
};

static PyTypeObject *PyJPUnboundSafeGetSet_Type = nullptr;

/**
 * Create a data descriptor equivalent to a single PyGetSetDef entry, except
 * that accessing it unbound (directly on the type that owns it, rather than
 * on an instance) safely returns None instead of either the raw descriptor
 * object (CPython's default for a plain PyGetSetDef) or misinterpreting the
 * type object as an instance of itself.
 *
 * Used for __doc__ on PyJPClass_Type/PyJPMethod_Type, whose getters are
 * meant only for instances (ordinary wrapper classes / bound methods) but
 * which CPython's type.__doc__ heap-type fallback can otherwise reach
 * unbound (see #1213).
 */
PyObject* PyJP_NewUnboundSafeGetSet(PyTypeObject *owner, getter get, setter set)
{
	if (PyJPUnboundSafeGetSet_Type == nullptr)
	{
		PyJPUnboundSafeGetSet_Type = (PyTypeObject*) PyType_FromSpec(&unboundSafeGetSetSpec);
		JP_PY_CHECK();
	}
	PyJPUnboundSafeGetSet *descr = (PyJPUnboundSafeGetSet*)
			PyJPUnboundSafeGetSet_Type->tp_alloc(PyJPUnboundSafeGetSet_Type, 0);
	JP_PY_CHECK();
	descr->get = get;
	descr->set = set;
	descr->owner = owner;
	return (PyObject*) descr;
}

static PyType_Slot classSlots[] = {
	// No Py_tp_alloc override: struct PyJPClass's own JPValue ("extra") is
	// now a compile-time-fixed trailing field (see PyJPClass_getOffset's
	// PyJPClass_Type special case), so classSpec.basicsize already accounts
	// for it and the ordinary inherited (PyType_Type) allocator is correct.
	{ Py_tp_finalize, (void*) PyJPValue_finalize},
	{ Py_tp_init, (void*) PyJPClass_init},
	{ Py_tp_dealloc, (void*) PyJPClass_dealloc},
	{ Py_tp_traverse, (void*) PyJPClass_traverse},
	{ Py_tp_clear, (void*) PyJPClass_clear},
	{ Py_tp_repr, (void*) PyJPClass_repr},
	{ Py_tp_getattro, (void*) PyJPClass_getattro},
	{ Py_tp_setattro, (void*) PyJPClass_setattro},
	{ Py_tp_methods, (void*) classMethods},
	{ Py_tp_getset, (void*) classGetSets},
	{ Py_mp_subscript, (void*) PyJPClass_array},
	{ Py_nb_matrix_multiply, (void*) PyJPClass_cast},
	{ Py_nb_inplace_matrix_multiply, (void*) PyJPClass_castEq},
	{0}
};

PyTypeObject* PyJPClass_Type = nullptr;
static PyType_Spec classSpec = {
	"_jpype._JClass",
	sizeof (PyJPClass),
	0,
	Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE | Py_TPFLAGS_HAVE_GC,
	classSlots
};

#ifdef __cplusplus
}
#endif

void PyJPClass_initType(PyObject* module)
{
	JPPyObject bases = JPPyTuple_Pack(&PyType_Type);
	PyJPClass_Type = (PyTypeObject*) PyType_FromSpecWithBases(&classSpec, bases.get());
	JP_PY_CHECK();

	PyObject *doc = PyJP_NewUnboundSafeGetSet(PyJPClass_Type, (getter) PyJPClass_getDoc, (setter) PyJPClass_setDoc);
	JP_PY_CHECK();
	PyDict_SetItemString(PyJPClass_Type->tp_dict, "__doc__", doc);
	Py_DECREF(doc);
	JP_PY_CHECK();
	PyType_Modified(PyJPClass_Type);

	PyModule_AddObject(module, "_JClass", (PyObject*) PyJPClass_Type);
	JP_PY_CHECK();
}

PyJPValueFn PyJPClass_GetJValueFn(PyTypeObject* type)
{
	// Unlike m_Class (set explicitly on every wrapped Java class, see
	// PyJPClass_hook), tp_jvalue is only ever set once, on a family's root
	// type (e.g. PyJPNumberLong_Type -- see PyJPNumber_initType). Every real
	// wrapped class (java.lang.Integer, ...) is a plain single-inheritance
	// subclass of that root and must inherit it, so walk tp_base until we
	// leave the PyJPClass-metaclass family entirely.
	while (type != nullptr && Py_TYPE(type) == (PyTypeObject*) PyJPClass_Type)
	{
		PyJPValueFn fn = ((PyJPClass*) type)->tp_jvalue;
		if (fn != nullptr)
			return fn;
		type = type->tp_base;
	}
	return nullptr;
}

void PyJPClass_SetJValueFn(PyTypeObject* type, PyJPValueFn fn)
{
	if (type == nullptr || Py_TYPE(type) != (PyTypeObject*) PyJPClass_Type)
		return;
	((PyJPClass*) type)->tp_jvalue = fn;
}

JPClass* PyJPClass_getJPClass(PyObject* obj)
{
	try
	{
		if (obj == nullptr)
			return nullptr;
		if (PyJPClass_Check(obj))
		{
			JPClass *cls = ((PyJPClass*) obj)->m_Class;
			if (cls != nullptr)
				return cls;
			// obj may be either half of an abstract/concrete pair --
			// m_Class is only ever set on the canonical type returned to
			// PyJPClass_hook's caller, so hop to whichever paired type obj
			// points to (at most one of tp_concrete/tp_abstract is ever
			// non-null on a given type) to find it. This is what keeps the
			// fast subtype check and isinstance/issubclass correct
			// regardless of which paired type a live instance's Py_TYPE
			// happens to be.
			PyTypeObject *paired = ((PyJPClass*) obj)->tp_concrete;
			if (paired == nullptr)
				paired = ((PyJPClass*) obj)->tp_abstract;
			return (paired != nullptr) ? ((PyJPClass*) paired)->m_Class : nullptr;
		}
		JPClass* cls = PyJPValue_getJPClass(obj);
		if (cls == nullptr)
			return nullptr;
		JPJavaFrame frame = JPJavaFrame::outer();
		if (cls != frame.getContext()->_java_lang_Class)
			return nullptr;
		return frame.findClass((jclass) PyJPValue_getJValue(frame, obj).l);
	} catch (...) // GCOVR_EXCL_LINE
	{
		return nullptr; // GCOVR_EXCL_LINE
	}
}

JPPyObject PyJPClass_getBases(JPJavaFrame &frame, JPClass* cls)
{
	JP_TRACE_IN("PyJPClass_bases");

	cls->ensureMembers(frame);

	// Decide the base for this object
	JPPyObject baseType;
	JPContext *context = frame.getContext();
	JPClass *super = cls->getSuperClass();
	if (dynamic_cast<JPBoxedType*> (cls) == cls)
	{
		if (cls == context->_java_lang_Boolean)
		{
			baseType = JPPyObject::use((PyObject*) PyJPNumberBool_Type);
		} else if (cls == context->_java_lang_Character)
		{
			baseType = JPPyObject::use((PyObject*) PyJPChar_Type);
		} else if (cls == context->_java_lang_Boolean
				|| cls == context->_java_lang_Byte
				|| cls == context->_java_lang_Short
				|| cls == context->_java_lang_Integer
				|| cls == context->_java_lang_Long
				)
		{
			baseType = JPPyObject::use((PyObject*) PyJPNumberLong_Type);
		} else if (cls == context->_java_lang_Float
				|| cls == context->_java_lang_Double
				)
		{
			baseType = JPPyObject::use((PyObject*) PyJPNumberFloat_Type);
		}
	} else if (JPModifier::isBuffer(cls->getModifiers()))
	{
		baseType = JPPyObject::use((PyObject*) PyJPBuffer_Type);
	} else if (cls == context->_java_lang_Throwable)
	{
		baseType = JPPyObject::use((PyObject*) PyJPException_Type);
	} else if (cls->isArray())
	{
		auto* acls = dynamic_cast<JPArrayClass*>( cls);
		if (acls->getComponentType()->isPrimitive())
			baseType = JPPyObject::use((PyObject*) PyJPArrayPrimitive_Type);
		else
			baseType = JPPyObject::use((PyObject*) PyJPArray_Type);
	} else if (cls->getCanonicalName() == "java.lang.Comparable")
	{
		baseType = JPPyObject::use((PyObject*) PyJPComparable_Type);
	} else if (super == nullptr)
	{
		baseType = JPPyObject::use((PyObject*) PyJPObject_Type);
	}

	const JPClassList& baseItf = cls->getInterfaces();
	Py_ssize_t count = baseItf.size() + (!baseType.isNull() ? 1 : 0) + (super != nullptr ? 1 : 0);

	// Pack into a tuple
	JPPyObject result = JPPyObject::call(PyList_New(count));
	unsigned int i = 0;
	for (; i < baseItf.size(); i++)
	{
		PyList_SetItem(result.get(), i, PyJPClass_create(frame, baseItf[i]).keep());
	}
	if (super != nullptr)
	{
		PyList_SetItem(result.get(), i++, PyJPClass_create(frame, super).keep());
	}
	if (!baseType.isNull())
	{
		PyList_SetItem(result.get(), i++, baseType.keep());
	}
	return result;
	JP_TRACE_OUT;
}

/**
 * Internal method for wrapping a returned Java class instance.
 *
 * This checks the cache for existing wrappers and then
 * transfers control to JClassFactory.	This is required because all of
 * the post load stuff needs to be in Python.
 *
 * @param cls
 * @return
 */
static void PyJPClass_raiseFailed(JPClass *cls)
{
	JPPyObject name = JPPyString::fromClassNameUTF8(cls->getCanonicalName());
	JPPyObject args = JPPyTuple_Pack(name.get());
	// _jclassFailed always raises the recorded error.
	JPPyObject::call(PyObject_Call(_JClassFailed, args.get(), nullptr));
	JP_RAISE(PyExc_RuntimeError,
			"Java class '" + cls->getCanonicalName() + "' failed to initialize");
}

JPPyObject PyJPClass_create(JPJavaFrame &frame, JPClass* cls)
{
	JP_TRACE_IN("PyJPClass_create", cls);
	// Check the cache for speed

	auto *host = (PyObject*) cls->getHost();
	if (host == nullptr)
	{
		frame.newWrapper(cls);
		host = (PyObject*) cls->getHost();
	}
	// A class whose customizers failed is never handed out; the first
	// failure is raised again.
	if (cls->isHostFailed())
		PyJPClass_raiseFailed(cls);
	return JPPyObject::use(host);
	JP_TRACE_OUT;
}

void PyJPClass_hook(JPJavaFrame &frame, JPClass* cls)
{
	JPContext *context = frame.getContext();
	auto *host = (PyObject*) cls->getHost();
	if (host != nullptr)
		return;


	JPPyObject members = JPPyObject::call(PyDict_New());
	JPPyObject args = JPPyTuple_Pack(
			JPPyString::fromClassNameUTF8(cls->getCanonicalName()).get(),
			PyJPClass_getBases(frame, cls).get(),
			members.get());

	// Catch creation loop,  the process of creating our parent
	host = (PyObject*) cls->getHost();
	if (host != nullptr)
		return;

	const JPFieldList & instFields = cls->getFields();
	for (auto instField : instFields)
	{
		JPPyObject fieldName(JPPyString::fromNameUTF8(instField->getName()));
		PyDict_SetItem(members.get(), fieldName.get(), PyJPField_create(instField).get());
	}
	const JPMethodDispatchList& m_Methods = cls->getMethods();
	for (auto m_Method : m_Methods)
	{
		JPPyObject methodName(JPPyString::fromNameUTF8(m_Method->getName()));
		PyDict_SetItem(members.get(), methodName.get(),
				PyJPMethod_create(m_Method, nullptr).get());
	}

	if (cls->isInterface())
	{
		const JPMethodDispatchList& m_Methods2 = context->_java_lang_Object->getMethods();
		for (auto m_Method : m_Methods2)
		{
			JPPyObject methodName(JPPyString::fromNameUTF8(m_Method->getName()));
			PyDict_SetItem(members.get(), methodName.get(),
					PyJPMethod_create(m_Method, nullptr).get());
		}
	}

	// Call the customizer to make any required changes to the tables.
	JP_TRACE("call pre");
	JPPyObject rc = JPPyObject::call(PyObject_Call(_JClassPre, args.get(), nullptr));

	JP_TRACE("type new");
	// Create the type using the meta class magic
	JPPyObject vself = JPPyObject::call(PyJPClass_Type->tp_call((PyObject*) PyJPClass_Type, rc.get(), PyJPClassMagic));
	auto *self = (PyJPClass*) vself.get();

	// Attach the javaSlot
	self->m_Class = cls;
	PyJPValue_assignJavaSlot(frame, (PyObject*) self, JPValue(context->_java_lang_Class,
			(jobject) self->m_Class->getJavaClass()));

	// Attach the hints before the wrapper is published.  Once setHost() has
	// run, other threads find the class, and without its hints they would
	// skip its user conversions and pick another overload.
	JP_TRACE("set hints");
	JPPyObject hints = JPPyObject::call(PyObject_Call(_JClassHints, args.get(), nullptr));
	cls->setHints(hints.get());

	// Attach the cache  (adds reference, thus wrapper lives to end of JVM)
	JP_TRACE("set host");
	cls->setHost((PyObject*) self);

	// Call the post load routine to attach inner classes
	JP_TRACE("call post");
	args = JPPyTuple_Pack(self);
	try
	{
		JPPyObject rc2 = JPPyObject::call(PyObject_Call(_JClassPost, args.get(), nullptr));
	} catch (...)
	{
		// The wrapper is cached and cannot be withdrawn, so mark it failed
		// for every later lookup.
		cls->setHostFailed();
		throw;
	}
}
