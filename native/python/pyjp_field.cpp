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
#include "jp_field.h"

#ifdef __cplusplus
extern "C"
{
#endif

struct PyJPField
{
	PyObject_HEAD
	JPField* m_Field;
} ;

static void PyJPField_dealloc(PyJPField *self)
{
	PyTypeObject *type = Py_TYPE(self);
	self->m_Field = nullptr;
	type->tp_free(self);
	// Instances of a heap type hold a reference to it, which a custom
	// dealloc must release.  Every JPype type is created from a spec,
	// so it is a heap type.
	Py_DECREF(type);
}

// A field cannot be read or written through a null object; raise the
// NullPointerException that Java itself would.
static jobject requireInstance(JPJavaFrame &frame, PyObject *obj)
{
	jobject inst = PyJPValue_getJValue(frame, obj).l;
	if (inst == nullptr)
	{
		frame.ThrowNew(frame.FindClass("java/lang/NullPointerException"),
				"Cannot access a field of a null object");
		frame.check();
	}
	return inst;
}

// JNI does not check that an object holds the field: it reads or writes
// whatever is at the field's offset, and takes a primitive value for an
// object reference.  So the object must be an instance of the field's class.
static void checkInstance(JPJavaFrame &frame, JPField *field, PyObject *obj)
{
	JPClass *oc = PyJPValue_getJPClass(obj);
	if (oc == nullptr || oc == field->getClass())
		return;
	if (oc->isPrimitive())
		JP_RAISE(PyExc_TypeError, "Field requires an object, not a primitive value");
	jobject inst = PyJPValue_getJValue(frame, obj).l;
	if (inst != nullptr && !frame.IsInstanceOf(inst, field->getClass()->getJavaClass()))
	{
		JPPyObject fname = JPPyString::fromNameUTF8(field->getName());
		JPPyObject fcls = JPPyString::fromClassNameUTF8(field->getClass()->getCanonicalName());
		JPPyObject ocls = JPPyString::fromClassNameUTF8(oc->getCanonicalName());
		PyErr_Format(PyExc_TypeError, "Field '%U' requires an instance of '%U', not '%U'",
				fname.get(), fcls.get(), ocls.get());
		JP_RAISE_PYTHON();
	}
}

static PyObject *PyJPField_get(PyJPField *self, PyObject *obj, PyObject *type)
{
	JP_PY_TRY("PyJPField_get");
	JPJavaFrame frame = JPJavaFrame::outer();
	// Clear any pending interrupts if we are on the main thread.
	if (hasInterrupt())
		frame.clearInterrupt(false);
	if (self->m_Field->isStatic())
		return self->m_Field->getStaticField().keep();
	if (obj == nullptr)
		JP_RAISE(PyExc_AttributeError, "Field is not static");
	checkInstance(frame, self->m_Field, obj);
	if (PyJPValue_getJPClass(obj) == nullptr)
		JP_RAISE(PyExc_AttributeError, "Field requires instance value");

	return self->m_Field->getField(requireInstance(frame, obj)).keep();
	JP_PY_CATCH(nullptr);
}

static int PyJPField_set(PyJPField *self, PyObject *obj, PyObject *pyvalue)
{
	JP_PY_TRY("PyJPField_set");
	// A delete arrives here with no value; a Java field can't be removed.
	if (pyvalue == nullptr)
	{
		JPPyObject fname = JPPyString::fromNameUTF8(self->m_Field->getName());
		PyErr_Format(PyExc_AttributeError, "Java field '%U' can't be deleted", fname.get());
		return -1;
	}
	JPJavaFrame frame = JPJavaFrame::outer();
	if (self->m_Field->isFinal())
	{
		PyErr_SetString(PyExc_AttributeError, "Field is final");
		return -1;
	}
	if (self->m_Field->isStatic())
	{
		self->m_Field->setStaticField(pyvalue);
		return 0;
	}
	if (obj == Py_None || PyJPClass_Check(obj))
	{
		PyErr_SetString(PyExc_AttributeError, "Field is not static");
		return -1;
	}
	checkInstance(frame, self->m_Field, obj);
	if (PyJPValue_getJPClass(obj) == nullptr)
	{
		PyErr_Format(PyExc_AttributeError, "Field requires instance value, not '%s'", Py_TYPE(obj)->tp_name);
		return -1;
	}
	self->m_Field->setField(requireInstance(frame, obj), pyvalue);
	return 0;
	JP_PY_CATCH(-1);
}

static PyObject *PyJPField_repr(PyJPField *self)
{
	JP_PY_TRY("PyJPField_repr");
	JPJavaFrame frame = JPJavaFrame::outer();
	JPPyObject fname = JPPyString::fromNameUTF8(self->m_Field->getName());
	JPPyObject fcls = JPPyString::fromClassNameUTF8(self->m_Field->getClass()->getCanonicalName());
	return PyUnicode_FromFormat("<java field '%U' of '%U'>", fname.get(), fcls.get());
	JP_PY_CATCH(nullptr);
}

static PyGetSetDef fieldGetSets[] = {
	{nullptr}
};

// Fields are made by JPype for each Java field (PyJPField_create).  Without
// this, object.__new__ would make one with no field behind it (JField()).
static PyObject *PyJPField_new(PyTypeObject *type, PyObject *args, PyObject *kwargs)
{
	PyErr_Format(PyExc_TypeError, "cannot create '%s' instances", type->tp_name);
	return nullptr;
}

static PyType_Slot fieldSlots[] = {
	{ Py_tp_new,       (void*) PyJPField_new},
	{ Py_tp_dealloc,   (void*) PyJPField_dealloc},
	{ Py_tp_descr_get, (void*) PyJPField_get},
	{ Py_tp_descr_set, (void*) PyJPField_set},
	{ Py_tp_repr,      (void*) &PyJPField_repr},
	{ Py_tp_getset,    (void*) &fieldGetSets},
	{0}
};

PyTypeObject *PyJPField_Type = nullptr;
PyType_Spec PyJPFieldSpec = {
	"_jpype._JField",
	sizeof (PyJPField),
	0,
	Py_TPFLAGS_DEFAULT | Py_TPFLAGS_BASETYPE,
	fieldSlots
};

#ifdef __cplusplus
}
#endif

void PyJPField_initType(PyObject* module)
{
	PyJPField_Type = (PyTypeObject*) PyType_FromSpec(&PyJPFieldSpec);
	JP_PY_CHECK();
	PyModule_AddObject(module, "_JField", (PyObject*) PyJPField_Type);
	JP_PY_CHECK();
}

JPPyObject PyJPField_create(JPField* m)
{
	JP_TRACE_IN("PyJPField_create");
	auto* self = (PyJPField*) PyJPField_Type->tp_alloc(PyJPField_Type, 0);
	JP_PY_CHECK();
	self->m_Field = m;
	return JPPyObject::claim((PyObject*) self);
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}
