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
#include "jp_monitor.h"
#include "jp_stringtype.h"
#include <atomic>

#ifdef __cplusplus
extern "C"
{
#endif

struct PyJPMonitor
{
	PyObject_HEAD
	// Set once by __init__ and never changed until dealloc.  enter() releases
	// the GIL while it blocks, so the object must stay valid for as long as
	// the Python object lives; replacing it would free it under a waiter.
	std::atomic<JPMonitor*> m_Monitor;
} ;

static int PyJPMonitor_init(PyJPMonitor *self, PyObject *args)
{
	JP_PY_TRY("PyJPMonitor_init");
	if (self->m_Monitor.load() != nullptr)
	{
		PyErr_SetString(PyExc_TypeError, "Java monitor is already initialized");
		return -1;
	}
	JPContext *context = PyJPModule_getContext();
	JPJavaFrame frame = JPJavaFrame::outer();

	PyObject* value;

	if (!PyArg_ParseTuple(args, "O", &value))
		return -1;

	JPClass *cls1 = PyJPValue_getJPClass(value);
	if (cls1 == nullptr)
	{
		PyErr_SetString(PyExc_TypeError, "Java object is required.");
		return -1;
	}

	if (cls1 == context->_java_lang_String)
	{
		PyErr_SetString(PyExc_TypeError, "Java strings cannot be used to synchronize.");
		return -1;
	}

	if (cls1->isPrimitive())
	{
		PyErr_SetString(PyExc_TypeError, "Java primitives cannot be used to synchronize.");
		return -1;
	}

	jobject jval1 = PyJPValue_getJValue(frame, value).l;
	if (jval1 == nullptr)
	{
		PyErr_SetString(PyExc_TypeError, "Java null cannot be used to synchronize.");
		return -1;
	}

	auto *monitor = new JPMonitor(jval1);
	JPMonitor *expected = nullptr;
	if (!self->m_Monitor.compare_exchange_strong(expected, monitor))
	{
		// Another thread initialized it first.
		delete monitor;
		PyErr_SetString(PyExc_TypeError, "Java monitor is already initialized");
		return -1;
	}
	return 0;
	JP_PY_CATCH(-1);
}

static void PyJPMonitor_dealloc(PyJPMonitor *self)
{
	JP_PY_TRY("PyJPMonitor_dealloc");
	PyTypeObject *type = Py_TYPE(self);
	delete self->m_Monitor.load();
	type->tp_free(self);
	// Instances of a heap type hold a reference to it, which a custom
	// dealloc must release.  Every JPype type is created from a spec,
	// so it is a heap type.
	Py_DECREF(type);
	JP_PY_CATCH(); // GCOVR_EXCL_LINE
}

static PyObject *PyJPMonitor_str(PyJPMonitor *self)
{
	JP_PY_TRY("PyJPMonitor_str");
	return PyUnicode_FromFormat("<java monitor>");
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPMonitor_enter(PyJPMonitor *self, PyObject *args)
{
	JP_PY_TRY("PyJPMonitor_enter");
	JPJavaFrame frame = JPJavaFrame::outer();
	JPMonitor *monitor = self->m_Monitor.load();
	if (monitor == nullptr)
	{
		PyErr_SetString(PyExc_TypeError, "Java monitor is not initialized");
		return nullptr;
	}
	monitor->enter();
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

static PyObject *PyJPMonitor_exit(PyJPMonitor *self, PyObject *args)
{
	JP_PY_TRY("PyJPMonitor_exit");
	JPJavaFrame frame = JPJavaFrame::outer();
	JPMonitor *monitor = self->m_Monitor.load();
	if (monitor == nullptr)
	{
		PyErr_SetString(PyExc_TypeError, "Java monitor is not initialized");
		return nullptr;
	}
	monitor->exit();
	Py_RETURN_NONE;
	JP_PY_CATCH(nullptr);
}

static PyMethodDef monitorMethods[] = {
	{"__enter__", (PyCFunction) (&PyJPMonitor_enter), METH_NOARGS, ""},
	{"__exit__", (PyCFunction) (&PyJPMonitor_exit), METH_VARARGS, ""},
	{nullptr},
};

static PyType_Slot monitorSlots[] = {
	{ Py_tp_init,     (void*) PyJPMonitor_init},
	{ Py_tp_dealloc,  (void*) PyJPMonitor_dealloc},
	{ Py_tp_str,      (void*) PyJPMonitor_str},
	{ Py_tp_methods,  (void*) &monitorMethods},
	{0}
};

PyType_Spec PyJPMonitorSpec = {
	"_jpype._JMonitor",
	sizeof (PyJPMonitor),
	0,
	Py_TPFLAGS_DEFAULT,
	monitorSlots
};

PyTypeObject* PyJPMonitor_Type = nullptr;

#ifdef __cplusplus
}
#endif

void PyJPMonitor_initType(PyObject* module)
{
	PyJPMonitor_Type = (PyTypeObject*) PyType_FromSpec(&PyJPMonitorSpec);
	JP_PY_CHECK(); // GCOVR_EXCL_LINE
	PyModule_AddObject(module, "_JMonitor", (PyObject*) PyJPMonitor_Type);
	JP_PY_CHECK(); // GCOVR_EXCL_LINE
}
