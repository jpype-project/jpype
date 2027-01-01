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
#include "jp_boxedtype.h"

JPBoxedType::JPBoxedType(JPJavaFrame& frame, jclass clss,
		const string& name,
		JPClass* super,
		JPClassList& interfaces,
		jint modifiers,
		JPPrimitiveType* primitiveType)
: JPClass(frame, clss, name, super, interfaces, modifiers),
m_PrimitiveType(primitiveType)
{
	if (name != "java.lang.Void")
	{
		// Box with valueOf, as Java's autoboxing does, so Boolean gives the
		// Boolean.TRUE/FALSE singletons and small integers give Java's cached
		// objects.  Code that compares boxed values by identity relies on it.
		string s = string("(") + primitiveType->getTypeCode() + ")L" + name + ";";
		for (char &c : s)
			if (c == '.')
				c = '/';
		m_ValueOfID = frame.GetStaticMethodID(clss, "valueOf", s.c_str());
	}

	m_DoubleValueID = nullptr;
	m_FloatValueID = nullptr;
	m_LongValueID = nullptr;
	m_IntValueID = nullptr;
	m_BooleanValueID = nullptr;
	m_CharValueID = nullptr;

	if (name != "java.lang.Void" && name != "java.lang.Boolean" && name != "java.lang.Character" )
	{
		m_DoubleValueID = frame.GetMethodID(clss, "doubleValue", "()D");
		m_FloatValueID = frame.GetMethodID(clss, "floatValue", "()F");
		m_IntValueID = frame.GetMethodID(clss, "intValue", "()I");
		m_LongValueID = frame.GetMethodID(clss, "longValue", "()J");
	}

	if (name == "java.lang.Boolean")
	{
		m_BooleanValueID = frame.GetMethodID(clss, "booleanValue", "()Z");
	}

	if (name == "java.lang.Character")
	{
		m_CharValueID = frame.GetMethodID(clss, "charValue", "()C");
	}

}

JPBoxedType::~JPBoxedType()
= default;

// An explicit cast to a boxed type converts as the cast to the primitive
// does (narrowing, truncating), then boxes the result.  The boxed
// constructor would only accept what converts implicitly.
class JPConversionBoxExplicit : public JPConversion
{
public:
	// GCOVR_EXCL_START

	JPMatch::Type matches(JPClass *cls, JPMatch &match) override
	{
		return match.type = JPMatch::_none; // Not used
	}

	void getInfo(JPClass *cls, JPConversionInfo &info) override
	{
		// Not used
	}
	// GCOVR_EXCL_STOP

	jvalue convert(JPMatch &match) override
	{
		auto *cls = (JPBoxedType*) match.closure;
		JPMatch prim(match.frame, match.object);
		cls->getPrimitive()->findJavaConversion(prim);
		jvalue v = prim.convert();
		jvalue res;
		res.l = cls->box(*match.frame, v);
		return res;
	}
} boxExplicitConversion;

JPMatch::Type JPBoxedType::findJavaConversion(JPMatch &match)
{
	JP_TRACE_IN("JPBoxedType::findJavaConversion");
	JPClass::findJavaConversion(match);
	if (match.type != JPMatch::_none)
		return match.type;
	if (m_PrimitiveType->findJavaConversion(match) != JPMatch::_none)
	{
		JP_TRACE("Primitive", match.type);
		match.conversion = boxBooleanConversion;
		match.closure = this;
		// Issue #1098: Downgrade match quality by one level for boxing conversion
		// This allows Python int/float to implicitly convert to boxed types
		// while preserving the ability to disambiguate with explicit casts
		if (match.type == JPMatch::_exact)
			return match.type = JPMatch::_derived;
		if (match.type > JPMatch::_explicit)
			return match.type = JPMatch::_implicit;
		match.conversion = &boxExplicitConversion;
		return match.type = JPMatch::_explicit;
	}
	return match.type = JPMatch::_none;
	JP_TRACE_OUT;
}

void JPBoxedType::getConversionInfo(JPConversionInfo &info)
{
	JP_TRACE_IN("JPBoxedType::getConversionInfo");
	JPJavaFrame frame = JPJavaFrame::outer();
	m_PrimitiveType->getConversionInfo(info);
	JPPyObject::call(PyObject_CallMethod(info.expl, "extend", "O", info.implicit));
	JPPyObject::call(PyObject_CallMethod(info.implicit, "clear", ""));
	JPPyObject::call(PyObject_CallMethod(info.implicit, "extend", "O", info.exact));
	JPPyObject::call(PyObject_CallMethod(info.exact, "clear", ""));
	JPClass::getConversionInfo(info);
	JP_TRACE_OUT;
}

jobject JPBoxedType::box(JPJavaFrame &frame, jvalue v)
{
	return frame.CallStaticObjectMethodA(m_Class.get(), m_ValueOfID, &v);
}

JPPyObject JPBoxedType::convertToPythonObject(JPJavaFrame& frame, jvalue value, bool cast)
{
	JPClass *cls = this;
	if (!cast)
	{
		// This loses type
		if (value.l == nullptr)
		{
			return JPPyObject::getNone();
		}

		cls = frame.findClassForObject(value.l);
		if (cls != this)
			return cls->convertToPythonObject(frame, value, true);
	}

	JPPyObject wrapper = PyJPClass_create(frame, cls);
	auto *wrapperType = (PyTypeObject*) wrapper.get();
	JPContext *context = JPContext_global;

	// Reconstructing families (Long/Boolean/Char) keep no per-instance Java
	// value at all -- a real Java null needs a dedicated singleton instance
	// instead, since there's no slot left on an ordinary instance to mark
	// "this one's null". Built once per class and cached; Double/Float (no
	// tp_jvalue yet) fall through to the ordinary path below, unchanged.
	if (cast && value.l == nullptr && PyJPClass_GetJValueFn(wrapperType) != nullptr)
	{
		PyObject *nullBoxed = PyJPClass_GetNullBoxed(wrapperType);
		if (nullBoxed != nullptr)
			return JPPyObject::use(nullBoxed);
		JPPyObject built;
		if (this->getPrimitive() == context->_char)
			built = JPPyObject::call(PyJPChar_Create(wrapperType, 0));
		else
			built = PyJPNumber_create(frame, wrapper, JPValue(cls, value));
		// Another thread may have installed the singleton while we were
		// building ours.  Always use the first one published.
		return JPPyObject::claim(PyJPClass_GetOrSetNullBoxed(wrapperType, built.get()));
	}

	JPPyObject obj;
	if (this->getPrimitive() == context->_char)
	{
		jchar value2 = 0;
		// Not null get the char value
		if (value.l != nullptr)
			value2 = context->_char->getValueFromObject(frame, JPValue(this, value)).getValue().c;
		// Create a char string object
		obj = JPPyObject::call(PyJPChar_Create(wrapperType, value2));
	} else
		obj = PyJPNumber_create(frame, wrapper, JPValue(cls, value));
	PyJPValue_assignJavaSlot(frame, obj.get(), JPValue(cls, value));
	return obj;
}
