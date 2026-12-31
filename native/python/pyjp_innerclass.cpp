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
#include <atomic>
#include "jpype.h"
#include "pyjp.h"
#include "jp_typemanager.h"

#ifdef __cplusplus
extern "C"
{
#endif

/**
 * Stands for a public inner class in the dictionary of the outer class.
 *
 * The wrapper of the inner class is built when the attribute is first read, so
 * that the outer class does not depend on it.  The entry in the dictionary
 * never changes.
 */
struct PyJPInnerClass
{
	PyObject_HEAD
	JPClass* m_Outer;
	PyObject* m_Name; // binary name
	// The finished wrapper.  Published once and never replaced.
	std::atomic<PyObject*> m_Wrapper;
} ;

static void PyJPInnerClass_dealloc(PyJPInnerClass *self)
{
	PyTypeObject *type = Py_TYPE(self);
	Py_CLEAR(self->m_Name);
	Py_XDECREF(self->m_Wrapper.exchange(nullptr));
	type->tp_free(self);
	// Instances of a heap type hold a reference to it.
	Py_DECREF(type);
}

static PyObject *PyJPInnerClass_get(PyJPInnerClass *self, PyObject *obj, PyObject *type)
{
	JP_PY_TRY("PyJPInnerClass_get");
	PyObject *wrapper = self->m_Wrapper.load(std::memory_order_acquire);
	if (wrapper != nullptr)
	{
		Py_INCREF(wrapper);
		return wrapper;
	}

	JPJavaFrame frame = JPJavaFrame::outer();
	JPTypeManager *manager = frame.getContext()->getTypeManager();
	JPClass *cls = frame.findClass(manager->findInnerClass(frame, self->m_Outer,
			JPPyString::asStringUTF8(self->m_Name)));
	JPPyObject out = PyJPClass_create(frame, cls);

	// The customizers of the inner class may still be running, in this thread or
	// in another.  If they fail, every later use has to raise the error.
	if (cls->isHostReady())
	{
		PyObject *expected = nullptr;
		Py_INCREF(out.get());
		// A class has one wrapper, so a thread that was faster stored the same.
		if (!self->m_Wrapper.compare_exchange_strong(expected, out.get(),
				std::memory_order_acq_rel))
			Py_DECREF(out.get());
	}
	return out.keep();
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPInnerClass_repr(PyJPInnerClass *self)
{
	return PyUnicode_FromFormat("<java inner class '%U'>", self->m_Name);
}

// Only JPype makes these; without this object.__new__ would make an empty one.
static PyObject *PyJPInnerClass_new(PyTypeObject *type, PyObject *args, PyObject *kwargs)
{
	PyErr_Format(PyExc_TypeError, "cannot create '%s' instances", type->tp_name);
	return nullptr;
}

static PyType_Slot innerClassSlots[] = {
	{ Py_tp_new,       (void*) PyJPInnerClass_new},
	{ Py_tp_dealloc,   (void*) PyJPInnerClass_dealloc},
	{ Py_tp_descr_get, (void*) PyJPInnerClass_get},
	{ Py_tp_repr,      (void*) PyJPInnerClass_repr},
	{0}
};

static PyTypeObject *PyJPInnerClass_Type = nullptr;
static PyType_Spec innerClassSpec = {
	"_jpype._JInnerClass",
	sizeof (PyJPInnerClass),
	0,
	Py_TPFLAGS_DEFAULT,
	innerClassSlots
};

#ifdef __cplusplus
}
#endif

void PyJPInnerClass_initType(PyObject* module)
{
	PyJPInnerClass_Type = (PyTypeObject*) PyType_FromSpec(&innerClassSpec);
	JP_PY_CHECK();
	PyModule_AddObject(module, "_JInnerClass", (PyObject*) PyJPInnerClass_Type);
	JP_PY_CHECK();
}

JPPyObject PyJPInnerClass_create(JPClass* outer, const string& name)
{
	JP_TRACE_IN("PyJPInnerClass_create");
	JPPyObject self = JPPyObject::call(PyJPInnerClass_Type->tp_alloc(PyJPInnerClass_Type, 0));
	auto *inner = (PyJPInnerClass*) self.get();
	inner->m_Outer = outer;
	inner->m_Name = JPPyString::fromStringUTF8(name).keep();
	return self;
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}
