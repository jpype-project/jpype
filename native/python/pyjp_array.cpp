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
#include <limits>
#include <memory>
#include "jpype.h"
#include "pyjp.h"
#include <exception>
#include "jp_array.h"
#include "jp_arrayclass.h"

#ifdef __cplusplus
extern "C"
{
#endif

/**
 * Create a new object.
 *
 * This is only called from the Python side.
 *
 * @param type
 * @param args
 * @param kwargs
 * @return
 */
static PyObject *PyJPArray_new(PyTypeObject *type, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPArray_new");
	auto* self = (PyJPArray*) type->tp_alloc(type, 0);
	JP_PY_CHECK();
	self->m_Array = nullptr;
	return (PyObject*) self;
	JP_PY_CATCH(nullptr);
}

// Attach the array to a new object.  Only the first __init__ of an object may
// do so: two threads initializing the same object must not both find it empty
// and replace an array that is already in use.  The check and both
// assignments happen together, in the object's critical section.
static void PyJPArray_adopt(JPJavaFrame &frame, PyObject *self,
		std::unique_ptr<JPArray> &array, const JPValue &value)
{
	auto *arr = (PyJPArray*) self;
	bool taken = false;
	std::exception_ptr error;
	Py_BEGIN_CRITICAL_SECTION(self);
	try
	{
		if (arr->m_Array == nullptr)
		{
			PyJPValue_assignJavaSlot(frame, self, value);
			arr->m_Array = array.release();
			taken = true;
		}
	} catch (...)
	{
		error = std::current_exception();
	}
	Py_END_CRITICAL_SECTION();
	if (error)
		std::rethrow_exception(error);
	if (!taken)
		JP_RAISE(PyExc_TypeError, "Java array is already initialized");
}

static int PyJPArray_init(PyObject *self, PyObject *args, PyObject *kwargs)
{
	JP_PY_TRY("PyJPArray_init");

	// Cases here.
	//  -  We got here with a JPValue
	//  -  We get an integer. Just create a new array with desired size.
	//  -  We get a sequence. Allocate with desired size and call setItems.
	//  -  We get something else.... ???

	PyObject* v;
	if (!PyArg_ParseTuple(args, "O", &v))
		return -1;

	// Calling __init__ again would replace the array without releasing it.
	// This refuses it early; PyJPArray_adopt decides when two threads race.
	if (((PyJPArray*) self)->m_Array != nullptr)
		JP_RAISE(PyExc_TypeError, "Java array is already initialized");

	// The frame first: it raises after shutdownJVM(), which frees the class.
	JPJavaFrame frame = JPJavaFrame::outer();
	JPClass *cls = PyJPClass_getJPClass((PyObject*) Py_TYPE(self));
	auto* arrayClass = dynamic_cast<JPArrayClass*> (cls);
	if (arrayClass == nullptr)
		JP_RAISE(PyExc_TypeError, "Class must be array type");

	JPClass *valueCls = PyJPValue_getJPClass(v);
	if (valueCls != nullptr)
	{
		auto* arrayClass2 = dynamic_cast<JPArrayClass*> (valueCls);
		if (arrayClass2 == nullptr)
			JP_RAISE(PyExc_TypeError, "Class must be array type");
		if (arrayClass2 != arrayClass)
			JP_RAISE(PyExc_TypeError, "Array class mismatch");
		// A _JArray made with __new__ but never initialized has no array.
		if (PyObject_IsInstance(v, (PyObject*) PyJPArray_Type) && ((PyJPArray*) v)->m_Array == nullptr)
			JP_RAISE(PyExc_TypeError, "Java array is not initialized");

		// Check if the input is a PyJPArray and if it's a slice
		// If so, we need to clone it to get the actual sliced elements.
		// A Java array value is always wrapped as a PyJPArray, so the false
		// branch is unreachable.
		if (PyObject_TypeCheck(v, PyJPArray_Type)) // GCOVR_EXCL_BR_LINE
		{
			JPArray* srcArray = ((PyJPArray*) v)->m_Array;
			if (srcArray->isSlice())
			{
				// Create a new array with the correct length and copy elements
				jsize sliceLength = srcArray->getLength();
				JPValue newArray = arrayClass->newArray(frame, sliceLength);
				std::unique_ptr<JPArray> array(new JPArray(newArray));
				array->setRange(0, sliceLength, 1, v);
				PyJPArray_adopt(frame, self, array, newArray);
				return 0;
			}
		}

		JPValue value(valueCls, PyJPValue_getJValue(frame, v));
		std::unique_ptr<JPArray> array(new JPArray(value));
		PyJPArray_adopt(frame, self, array, value);
		return 0;
	}

	if (PySequence_Check(v))
	{
		JP_TRACE("Sequence");
		jlong length =  PySequence_Size(v);
		if (length < 0 || length > 2147483647)
			JP_RAISE(PyExc_ValueError, "Array size invalid");
		JPValue newArray = arrayClass->newArray(frame, (int) length);
		// Attach the array only once it is filled, so a failed copy leaves
		// this object uninitialized rather than half-built.
		std::unique_ptr<JPArray> array(new JPArray(newArray));
		array->setRange(0, (jsize) length, 1, v);
		PyJPArray_adopt(frame, self, array, newArray);
		return 0;
	}

	if (PyIndex_Check(v))
	{
		JP_TRACE("Index");
		long long length = PyLong_AsLongLong(v);
		if (length < 0 || length > 2147483647)
			JP_RAISE(PyExc_ValueError, "Array size invalid");
		JPValue newArray = arrayClass->newArray(frame, (int) length);
		std::unique_ptr<JPArray> array(new JPArray(newArray));
		PyJPArray_adopt(frame, self, array, newArray);
		return 0;
	}

	JP_FAULT_RETURN("PyJPArray_init.null", 0);
	JP_RAISE(PyExc_TypeError, "Invalid type");
	JP_PY_CATCH(-1);
}

static void PyJPArray_dealloc(PyJPArray *self)
{
	JP_PY_TRY("PyJPArray_dealloc");
	PyTypeObject *type = Py_TYPE(self);
	delete self->m_Array;
	type->tp_free(self);
	// Instances of a heap type hold a reference to it, which a custom
	// dealloc must release.  Every JPype type is created from a spec,
	// so it is a heap type.
	Py_DECREF(type);
	JP_PY_CATCH(); // GCOVR_EXCL_LINE
}

static PyObject *PyJPArray_repr(PyJPArray *self)
{
	JP_PY_TRY("PyJPArray_repr");
	return PyUnicode_FromFormat("<java array '%s'>", Py_TYPE(self)->tp_name);
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPArray_compare(PyObject *self, PyObject *other, int op)
{
	JP_PY_TRY("PyJPArray_compare");
	if (op == Py_EQ || op == Py_NE)
	{
		JPArray *arr0 = PyObject_TypeCheck(self, PyJPArray_Type) ? ((PyJPArray*) self)->m_Array : nullptr;
		JPArray *arr1 = PyObject_TypeCheck(other, PyJPArray_Type) ? ((PyJPArray*) other)->m_Array : nullptr;
		bool slice0 = (arr0 != nullptr && arr0->isSlice());
		bool slice1 = (arr1 != nullptr && arr1->isSlice());
		if (slice0 || slice1)
		{
			bool eq = false;
			if (arr0 != nullptr && arr1 != nullptr)
			{
				JPJavaFrame frame = JPJavaFrame::outer();
				eq = arr0->sameView(frame, arr1);
			}
			return PyBool_FromLong(op == Py_EQ ? eq : !eq);
		}
	}
	return PyJPObject_Type->tp_richcompare(self, other, op);
	JP_PY_CATCH(nullptr);
}

static Py_ssize_t PyJPArray_len(PyJPArray *self)
{
	JP_PY_TRY("PyJPArray_len");
	JPJavaFrame frame = JPJavaFrame::outer();
	if (self->m_Array == nullptr)
		JP_RAISE(PyExc_ValueError, "Null array"); // GCOVR_EXCL_LINE
	return self->m_Array->getLength();
	JP_PY_CATCH(-1);
}

static PyObject* PyJPArray_length(PyJPArray *self, PyObject *closure)
{
	Py_ssize_t len = PyJPArray_len(self);
	if (len < 0)
		return nullptr;
	return PyLong_FromSsize_t(len);
}

static PyObject *PyJPArray_getItem(PyJPArray *self, PyObject *item)
{
	JP_PY_TRY("PyJPArray_getArrayItem");
	JPJavaFrame frame = JPJavaFrame::outer();
	if (self->m_Array == nullptr)
		JP_RAISE(PyExc_ValueError, "Null array");

	if (PyIndex_Check(item))
	{
		Py_ssize_t i = PyNumber_AsSsize_t(item, PyExc_IndexError);
		if (i == -1 && PyErr_Occurred())
			return nullptr;  // GCOVR_EXCL_LINE
		// Java indexes with an int; a larger index must not wrap around.
		if (i > (std::numeric_limits<jsize>::max)() || i < -(Py_ssize_t) (std::numeric_limits<jsize>::max)())
			JP_RAISE(PyExc_IndexError, "array index out of bounds");
		return self->m_Array->getItem((jsize) i).keep();
	}

	if (PySlice_Check(item))
	{
		Py_ssize_t start, stop, step, slicelength;
		auto length = (Py_ssize_t) self->m_Array->getLength();

		if (PySlice_Unpack(item, &start, &stop, &step) < 0)
			return nullptr;

		slicelength = PySlice_AdjustIndices(length, &start, &stop, step);

		if (slicelength <= 0)
		{
			// This should point to a null array so we don't hold worthless
			// memory, but this is a low priority
			start = stop = 0;
			step = 1;
		} else if (slicelength == 1)
		{
			// One element; the step is unused but could be too large for
			// a Java int (a[::2**32]).  A longer slice has |step| < length.
			stop = start + 1;
			step = 1;
		}

		JPPyObject tuple = JPPyObject::call(PyTuple_New(0));

		JPPyObject newArray = JPPyObject::claim(Py_TYPE(self)->tp_new(Py_TYPE(self), tuple.get(), nullptr));

		// Copy over the JPValue
		PyJPValue_assignJavaSlot(frame, newArray.get(),
				JPValue(PyJPValue_getJPClass((PyObject*) self), PyJPValue_getJValue(frame, (PyObject*) self)));

		// Set up JPArray as slice
		JPArray *array = self->m_Array;
		reinterpret_cast<PyJPArray *>(newArray.get())->m_Array = new JPArray(array,
		                                                                     (jsize) start, (jsize) stop, (jsize) step);
		return newArray.keep();
	}

	JP_RAISE(PyExc_TypeError, "Unsupported getItem type");
	JP_PY_CATCH(nullptr);
}

static int PyJPArray_assignSubscript(PyJPArray *self, PyObject *item, PyObject *value)
{
	JP_PY_TRY("PyJPArray_assignSubscript");
	JPJavaFrame frame = JPJavaFrame::outer();
	// Verified with numpy that item deletion on immutable should
	// be ValueError
	if ( value == nullptr)
		JP_RAISE(PyExc_ValueError, "item deletion not supported");
	if (self->m_Array == nullptr)
		JP_RAISE(PyExc_ValueError, "Null array");

	// Watch out for self assignment
	if (PyObject_TypeCheck(value, PyJPArray_Type))
	{
		jobject v1 = PyJPValue_getJValue(frame, (PyObject *)self).l;
		jobject v2 = PyJPValue_getJValue(frame, value).l;
		if (frame.equals(v1, v2))
			JP_RAISE(PyExc_ValueError, "self assignment not support currently");
	}

	if (PyIndex_Check(item))
	{
		Py_ssize_t i = PyNumber_AsSsize_t(item, PyExc_IndexError);
		if (i == -1 && PyErr_Occurred())
			return -1;  // GCOVR_EXCL_LINE
		// Java indexes with an int; a larger index must not wrap around.
		if (i > (std::numeric_limits<jsize>::max)() || i < -(Py_ssize_t) (std::numeric_limits<jsize>::max)())
			JP_RAISE(PyExc_IndexError, "java array assignment out of bounds");
		self->m_Array->setItem((jsize) i, value);
		return 0;
	}

	if (PySlice_Check(item))
	{
		Py_ssize_t start, stop, step, slicelength;
		auto length = (Py_ssize_t) self->m_Array->getLength();

		if (PySlice_Unpack(item, &start, &stop, &step) < 0)
			return -1;

		slicelength = PySlice_AdjustIndices(length, &start, &stop, step);

		if (slicelength <= 0)
			return 0;
		if (slicelength == 1)
			step = 1;

		self->m_Array->setRange((jsize) start, (jsize) slicelength, (jsize) step,  value);
		return 0;
	}
	PyErr_Format(PyExc_TypeError,
			"Java array indices must be integers or slices, not '%s'",
			Py_TYPE(item)->tp_name);
	JP_PY_CATCH(-1);
}

static void PyJPArray_releaseBuffer(PyJPArray *self, Py_buffer *view)
{
	JP_PY_TRY("PyJPArrayPrimitive_releaseBuffer");
	JPContext* context = JPContext_global;
	// Each export has a view of its own: a copy of the array taken when the
	// export was made.  One that failed while being created has none.
	auto *arrayView = (JPArrayView*) view->internal;
	if (arrayView == nullptr)
		return;
	view->internal = nullptr;
	bool last;
	if (context->isRunning())
	{
		JPJavaFrame frame = JPJavaFrame::outer();
		last = arrayView->unreference();
	} else
	{
		// The JVM is gone so nothing can be released to it.
		last = arrayView->unreference(false);
	}
	if (last)
		delete arrayView;
	// bf_releasebuffer returns void, so an error here cannot be reported.
	// Leaving it set would make the next unrelated C call fail with
	// "returned a result with an exception set".  Swallow it, as the
	// deallocators do.
	JP_PY_CATCH_NONE(); // GCOVR_EXCL_LINE
}

int PyJPArray_getBuffer(PyJPArray *self, Py_buffer *view, int flags)
{
	JP_PY_TRY("PyJPArray_getBuffer");
	view->internal = nullptr;
	JPJavaFrame frame = JPJavaFrame::outer();
	if (self->m_Array == nullptr || self->m_Array->getJava() == nullptr)
		JP_RAISE(PyExc_ValueError, "Null array");

	if (!self->m_Array->getClass()->isPrimitiveArray())
	{
		PyErr_SetString(PyExc_BufferError, "Java array is not primitive array");
		return -1;
	}

	if ((flags & PyBUF_WRITEABLE) == PyBUF_WRITEABLE)
	{
		PyErr_SetString(PyExc_BufferError, "Java array buffer is not writable");
		return -1;
	}

	//Check to see if we are a slice and clone it if necessary
	jarray obj = self->m_Array->getJava();
	if (self->m_Array->isSlice())
		obj = self->m_Array->clone(frame, (PyObject*) self);

	jobject result;
	try
	{
		// Collect the members into a rectangular array if possible.
		result = frame.collectRectangular(obj);
	} catch (...)
	{
		// No matter what happens we are only allowed to throw BufferError
		PyErr_SetString(PyExc_BufferError, "Problem in Java buffer extraction");
		return -1;
	}

	if (result == nullptr)
	{
		PyErr_SetString(PyExc_BufferError, "Java array buffer is not rectangular primitives");
		return -1;
	}

	// If it is rectangular so try to create a view
	try
	{
		// A view of its own, so it shows the array as it is now, even
		// while an earlier export is still open.
		auto *arrayView = new JPArrayView(self->m_Array, result);
		arrayView->reference();
		*view = arrayView->m_Buffer;
		view->internal = arrayView;
		JP_PY_CHECK();

		// If strides are not requested and this is a slice then fail
		if ((flags & PyBUF_STRIDES) != PyBUF_STRIDES)
			view->strides = nullptr;

		// If shape is not requested
		if ((flags & PyBUF_ND) != PyBUF_ND)
			view->shape = nullptr;

		// If format is not requested
		if ((flags & PyBUF_FORMAT) != PyBUF_FORMAT)
			view->format = nullptr;

		// Okay all successful so reference the parent object
		view->obj = reinterpret_cast<PyObject *>(self);
		Py_INCREF(view->obj);
		return 0;
	} catch (...) // GCOVR_EXCL_LINE
	{
		// GCOVR_EXCL_START
		// Release the partial buffer so we don't leak
		PyJPArray_releaseBuffer(self, view);

		// We are only allowed to raise BufferError
		PyErr_SetString(PyExc_BufferError, "Java array view failed");
		return -1;
		// GCOVR_EXCL_STOP
	}
	JP_PY_CATCH(-1); // GCOVR_EXCL_LINE
}

int PyJPArrayPrimitive_getBuffer(PyJPArray *self, Py_buffer *view, int flags)
{
	JP_PY_TRY("PyJPArrayPrimitive_getBuffer");
	view->internal = nullptr;
	JPJavaFrame frame = JPJavaFrame::outer();
	if (self->m_Array == nullptr || self->m_Array->getJava() == nullptr)
		JP_RAISE(PyExc_ValueError, "Null array");
	try
	{
		if ((flags & PyBUF_WRITEABLE) == PyBUF_WRITEABLE)
		{
			PyErr_SetString(PyExc_BufferError, "Java array buffer is not writable");
			return -1;
		}

		// A view of its own, so it shows the array as it is now, even
		// while an earlier export is still open.
		auto *arrayView = new JPArrayView(self->m_Array);
		arrayView->reference();
		*view = arrayView->m_Buffer;
		view->internal = arrayView;

		// We are always contiguous so no need to check that here.
		view->readonly = 1;

		// If strides are not requested and this is a slice then fail
		if ((flags & PyBUF_STRIDES) != PyBUF_STRIDES)
		{
			if (view->strides[0] != view->itemsize)
				JP_RAISE(PyExc_BufferError, "slices required strides");
			view->strides = nullptr;
		}

		// If shape is not requested
		if ((flags & PyBUF_ND) != PyBUF_ND)
		{
			view->shape = nullptr;
		}

		// If format is not requested
		if ((flags & PyBUF_FORMAT) != PyBUF_FORMAT)
			view->format = nullptr;

		// Okay all successful so reference the parent object
		view->obj = (PyObject*) self;
		Py_INCREF(view->obj);
		return 0;
	} catch (...)
	{
		PyJPArray_releaseBuffer(self, view);

		// We are only allowed to raise BufferError
		PyErr_SetString(PyExc_BufferError, "Java array view failed");
		return -1;
	}
	JP_PY_CATCH(-1);
}

static const char *length_doc =
		"Get the length of a Java array\n"
		"\n"
		"This method is provided for compatibility with Java syntax.\n"
		"Generally, the Python style ``len(array)`` should be preferred.\n";

static PyMethodDef arrayMethods[] = {
	{"__getitem__", (PyCFunction) (&PyJPArray_getItem), METH_O | METH_COEXIST, ""},
	{nullptr},
};

static PyGetSetDef arrayGetSets[] = {
	{"length", (getter) (&PyJPArray_length), nullptr, (length_doc)},
	{nullptr}
};

static Py_hash_t PyJPArray_hash(PyObject *self)
{
	// A type with its own comparison does not inherit the hash.
	return PyJPObject_Type->tp_hash(self);
}

static PyType_Slot arraySlots[] = {
	{ Py_tp_new,	  (void*) PyJPArray_new},
	{ Py_tp_init,	 (void*) PyJPArray_init},
	{ Py_tp_dealloc,  (void*) PyJPArray_dealloc},
	{ Py_tp_repr,	 (void*) PyJPArray_repr},
	{ Py_tp_richcompare, (void*) PyJPArray_compare},
	{ Py_tp_hash,	 (void*) PyJPArray_hash},
	{ Py_tp_methods,  (void*) &arrayMethods},
	{ Py_mp_subscript, (void*) &PyJPArray_getItem},
	{ Py_sq_length,   (void*) &PyJPArray_len},
	{ Py_tp_getset,   (void*) &arrayGetSets},
	{ Py_mp_ass_subscript, (void*) &PyJPArray_assignSubscript},
#if PY_VERSION_HEX >= 0x03090000
	{ Py_bf_getbuffer, (void*) &PyJPArray_getBuffer},
	{ Py_bf_releasebuffer, (void*) &PyJPArray_releaseBuffer},
#endif
	{0}
};

#if PY_VERSION_HEX < 0x03090000
static PyBufferProcs arrayBuffer = {
	(getbufferproc) & PyJPArray_getBuffer,
	(releasebufferproc) & PyJPArray_releaseBuffer
};
#endif

PyTypeObject *PyJPArray_Type = nullptr;
static PyType_Spec arraySpec = {
	"_jpype._JArray",
	sizeof (PyJPArray),
	0,
	Py_TPFLAGS_DEFAULT  | Py_TPFLAGS_BASETYPE,
	arraySlots
};

#if PY_VERSION_HEX < 0x03090000
static PyBufferProcs arrayPrimBuffer = {
	(getbufferproc) & PyJPArrayPrimitive_getBuffer,
	(releasebufferproc) & PyJPArray_releaseBuffer
};
#endif

static PyType_Slot arrayPrimSlots[] = {
#if PY_VERSION_HEX >= 0x03090000
	{ Py_bf_getbuffer, (void*) &PyJPArrayPrimitive_getBuffer},
	{ Py_bf_releasebuffer, (void*) &PyJPArray_releaseBuffer},
#endif
	{0}
};

PyTypeObject *PyJPArrayPrimitive_Type = nullptr;
static PyType_Spec arrayPrimSpec = {
	"_jpype._JArrayPrimitive",
	0,
	0,
	Py_TPFLAGS_DEFAULT  | Py_TPFLAGS_BASETYPE,
	arrayPrimSlots
};

#ifdef __cplusplus
}
#endif

void PyJPArray_initType(PyObject * module)
{
	// Array has a real, compile-time-known C layout (struct PyJPArray) and is
	// always single-inheritance below Object, so it goes straight to
	// concrete -- same reasoning as Exception, see pyjp_object.cpp.
	Py_ssize_t offset = offsetof (struct PyJPArray, extra);

	JPPyObject tuple = JPPyTuple_Pack(PyJPObject_Type);
	PyJPArray_Type = (PyTypeObject*) PyJPClass_FromSpecWithBases(&arraySpec, tuple.get(), offset);
	JP_PY_CHECK();
#if PY_VERSION_HEX < 0x03090000
	PyJPArray_Type->tp_as_buffer = &arrayBuffer;
#endif
	PyModule_AddObject(module, "_JArray", (PyObject*) PyJPArray_Type);
	JP_PY_CHECK();

	// ArrayPrimitive adds no new fields (arrayPrimSpec.basicsize == 0, so it
	// inherits PyJPArray's basicsize as-is) -- same slot location, so pass
	// the identical offset rather than 0 (which would mean legacy).
	tuple = JPPyTuple_Pack(PyJPArray_Type);
	PyJPArrayPrimitive_Type = (PyTypeObject*)
			PyJPClass_FromSpecWithBases(&arrayPrimSpec, tuple.get(), offset);
#if PY_VERSION_HEX < 0x03090000
	PyJPArrayPrimitive_Type->tp_as_buffer = &arrayPrimBuffer;
#endif
	JP_PY_CHECK();
	PyModule_AddObject(module, "_JArrayPrimitive",
			(PyObject*) PyJPArrayPrimitive_Type);
	JP_PY_CHECK();
}

JPPyObject PyJPArray_create(JPJavaFrame &frame, PyTypeObject *type, const JPValue & value)
{
	PyObject *obj = type->tp_alloc(type, 0);
	JP_PY_CHECK();
	((PyJPArray*) obj)->m_Array = new JPArray(value);
	PyJPValue_assignJavaSlot(frame, obj, value);
	return JPPyObject::claim(obj);
}
