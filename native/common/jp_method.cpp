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
#include <cmath>
#include <cstdint>
#include <cstring>
#include "jpype.h"
#include "jp_arrayclass.h"
#include "jp_numbertype.h"
#include "jp_boxedtype.h"
#include "jp_method.h"
#include "jp_stringtype.h"
#include "pyjp.h"

JPMethod::JPMethod(JPJavaFrame& frame,
		JPClass* claz,
		const string& name,
		jobject mth,
		jmethodID mid,
		jint modifiers)
: m_Method(frame, mth)
{
	m_Class = claz;
	m_Name = name;
	m_MethodID = mid;
	m_Modifiers = modifiers;
	m_ReturnType = (JPClass*) (-1);
}

JPMethod::~JPMethod()
= default;

void JPMethod::setParameters(
		JPClass *returnType,
		JPClassList&& parameterTypes)
{
	// Called under the TypeManager monitor, so population is serialized.
	// Two threads can still both find the types missing and populate in
	// turn; the second must not replace the list the first one published,
	// a reader may be iterating it.
	if (m_ParametersReady.load(std::memory_order_acquire))
		return;
	m_ReturnType = returnType;
	m_ParameterTypes = parameterTypes;
	// The method id of a proxy class method belongs to an interface or
	// Object, but the receiver must still be the proxy class.
	if (isProxy() && !isStatic() && !m_ParameterTypes.empty())
		m_ParameterTypes[0] = m_Class;
	// Publish the completed type cache only after both fields are set.
	m_ParametersReady.store(true, std::memory_order_release);
}

string JPMethod::toString() const
{
	return m_Name;
}

JPMatch::Type matchVars(JPJavaFrame &frame, JPMethodMatch& match, JPPyObjectVector &arg, size_t start, JPClass *vartype)
{
	JP_TRACE_IN("JPMethod::matchVars");
	auto *arraytype = dynamic_cast<JPArrayClass*>( vartype);
	JPClass *type = arraytype->getComponentType();
	size_t len = arg.size();

	JPMatch::Type lastMatch = JPMatch::_exact;
	for (size_t i = start; i < len; i++)
	{
		JPMatch::Type quality = type->findJavaConversion(match[i]);

		if (quality < JPMatch::_implicit)
		{
			return JPMatch::_none;
		}
		if (quality < lastMatch)
		{
			lastMatch = quality;
		}
	}

	return lastMatch;
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}

JPMatch::Type JPMethod::matches(JPJavaFrame &frame, JPMethodMatch& methodMatch, bool callInstance,
		JPPyObjectVector& arg)
{
	ensureTypeCache();

	JP_TRACE_IN("JPMethod::matches");
	methodMatch.m_Overload = this;
	methodMatch.m_Offset = 0;
	methodMatch.m_Skip = 0;
	methodMatch.m_IsVarIndirect = false;
	methodMatch.m_Type = JPMatch::_exact;

	size_t len = arg.size();
	size_t tlen = m_ParameterTypes.size();
	JP_TRACE("Flags", isStatic(), isInstance(), callInstance);
	JP_TRACE("arguments length", len);
	JP_TRACE("types length", tlen);
	if (callInstance && isStatic())
	{
		JP_TRACE("Skip this");
		len--;
		methodMatch.m_Offset = 1;
	}

	if (callInstance || isInstance())
	{
		JP_TRACE("Take this");
		methodMatch.m_Skip = 1;
	}

	if (!JPModifier::isVarArgs(m_Modifiers))
	{
		// Bypass if length does not match
		if (len != tlen)
		{
			JP_TRACE("Argument length mismatch", len, tlen);
			return methodMatch.m_Type = JPMatch::_none;
		}
	} else
	{
		JP_TRACE("Match vargs");
		methodMatch.m_Type = JPMatch::_none;
		if (len < tlen - 1)
		{
			return methodMatch.m_Type;
		}

		JPClass* type = m_ParameterTypes[tlen - 1];
		// Hard, could be direct array or an array.
		if (len == tlen)
		{
			// Try direct
			size_t last = tlen - 1 + methodMatch.m_Offset;
			methodMatch.m_Type = type->findJavaConversion(methodMatch.m_Arguments[last]);
			JP_TRACE("Direct vargs", methodMatch.m_Type);
		}

		if (methodMatch.m_Type < JPMatch::_implicit && len >= tlen)
		{
			// Must match the array type
			methodMatch.m_Type = matchVars(frame, methodMatch, arg, tlen - 1 + methodMatch.m_Offset, type);
			methodMatch.m_IsVarIndirect = true;
			JP_TRACE("Indirect vargs", methodMatch.m_Type);
		} else if (len < tlen)
		{
			methodMatch.m_IsVarIndirect = true;
			methodMatch.m_Type = JPMatch::_exact;
			JP_TRACE("Empty vargs");
		}
		len = tlen - 1;

		if (methodMatch.m_Type < JPMatch::_implicit)
		{
			return methodMatch.m_Type;
		}
	}

	JP_TRACE("Match args");
	methodMatch.m_IsExactArguments = methodMatch.m_Type == JPMatch::_exact;
	for (size_t i = 0; i < len; i++)
	{
		size_t j = i + methodMatch.m_Offset;
		JPClass *type = m_ParameterTypes[i];
		JPMatch::Type ematch = type->findJavaConversion(methodMatch.m_Arguments[j]);
		JP_TRACE("Result", ematch);
		if ((i > 0 || !isInstance()) && ematch != JPMatch::_exact)
			methodMatch.m_IsExactArguments = false;
		if (ematch < methodMatch.m_Type)
		{
			methodMatch.m_Type = ematch;
		}
		if (methodMatch.m_Type < JPMatch::_implicit)
		{
			return methodMatch.m_Type;
		}
	}

	return methodMatch.m_Type;
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}

// Find how Java passes a value of one type to a parameter of another (JLS 5.3).
static JPMethod::Invocation getConversion(JPJavaFrame &frame, JPClass* from, JPClass* to)
{
	JPMethod::Invocation phase = JPMethod::_strict;
	auto* prim = dynamic_cast<JPPrimitiveType*>( from);
	auto* toPrim = dynamic_cast<JPPrimitiveType*>( to);
	if (toPrim == nullptr)
	{
		if (prim != nullptr)
		{
			phase = JPMethod::_loose;
			from = prim->getBoxedClass(frame);
		}
		return from->isAssignableFrom(frame, to) ? phase : JPMethod::_variable;
	}
	if (prim == nullptr)
	{
		auto* boxed = dynamic_cast<JPBoxedType*>( from);
		if (boxed == nullptr)
			return JPMethod::_variable;
		phase = JPMethod::_loose;
		prim = boxed->getPrimitive();
	}
	if (prim == toPrim)
		return phase;
	// Each type widens to those after it.  A char widens as a short does, but
	// not to one, and nothing widens to char.
	static const string order = "BSIJFD";
	size_t i = order.find(prim->getTypeCode() == 'C' ? 'S' : prim->getTypeCode());
	size_t j = order.find(toPrim->getTypeCode());
	return i != string::npos && j != string::npos && i < j ? phase : JPMethod::_variable;
}

static bool isNumber(PyObject* obj)
{
	// A weak proxy has the methods of any object.
	if (PyWeakref_CheckProxy(obj))
		return false;
	PyNumberMethods* number = Py_TYPE(obj)->tp_as_number;
	return PyIndex_Check(obj) || (number != nullptr && number->nb_float != nullptr);
}

// Get the int that an argument stands for.  This is null for a numpy array that
// does not hold one int, which its type can not tell.
static JPPyObject getIndex(JPMatch& arg)
{
	if (arg.index != nullptr && !arg.index->isNull())
		return *arg.index;
	PyObject* result = PyNumber_Index(arg.object);
	if (result == nullptr)
	{
		// Only an array may fail.  Pass on an error of a user's __index__.
		if (!PyObject_CheckBuffer(arg.object) || !PyErr_ExceptionMatches(PyExc_TypeError))
			JP_RAISE_PYTHON();
		PyErr_Clear();
		return JPPyObject();
	}
	JPPyObject index = JPPyObject::claim(result);
	if (arg.index != nullptr)
		*arg.index = index;
	return index;
}

// Get the value of an int, or return false if it does not fit in a long.
static bool getLong(JPMatch& arg, long long& value)
{
	JPPyObject index = getIndex(arg);
	if (index.isNull())
		return false;
	int overflow;
	value = PyLong_AsLongLongAndOverflow(index.get(), &overflow);
	return overflow == 0;
}

// Check if an argument is an int that a float or double would round.
static bool isRounded(JPContext* context, JPMatch& arg, JPClass* to)
{
	if ((to != context->_float && to != context->_double) || !PyIndex_Check(arg.object)
			|| PyWeakref_CheckProxy(arg.object))
		return false;
	arg.addSizeDependent();
	if (getIndex(arg).isNull())
		return false;
	long long value;
	if (getLong(arg, value))
		return !JPMatch::isWhole(value, to == context->_float ? 24 : 53);
	// This may hold the int, but that depends on its digits.
	return true;
}

// Get the Java type with the size of a numpy scalar, or null if there is none.
// An unsigned one needs the next larger type.  One of 64 bits is a long if the
// value fits.
static JPClass* getScalarType(JPContext* context, JPMatch& arg)
{
	PyObject* obj = arg.object;
	Py_buffer view;
	if (PyObject_GetBuffer(obj, &view, PyBUF_FULL_RO) == -1)
	{
		// Numpy raises these for a type that has no buffer.
		if (!PyErr_ExceptionMatches(PyExc_BufferError) && !PyErr_ExceptionMatches(PyExc_ValueError))
			JP_RAISE_PYTHON();
		PyErr_Clear();
		return nullptr;
	}
	string format = view.ndim == 0 && view.format != nullptr ? view.format : "";
	Py_ssize_t size = view.itemsize;
	PyBuffer_Release(&view);
	if (format.size() != 1)
		return nullptr;
	if (format.find_first_of("efdg") == 0)
		return size <= 4 ? (JPClass*) context->_float : context->_double;
	if (format.find_first_of("BHILQ") == 0)
		size *= 2;
	else if (format.find_first_of("bhilq") != 0)
		return nullptr;
	if (size == 1)
		return context->_byte;
	if (size == 2)
		return context->_short;
	long long value;
	if (size > 8)
	{
		arg.contentDependent = true;
		if (!getLong(arg, value))
			return nullptr;
	}
	return size == 4 ? (JPClass*) context->_int : context->_long;
}

// Find how Java passes an argument to a parameter.  A Python number, bool or str
// has the type of the same literal.
static JPMethod::Invocation getArgumentInvocation(JPJavaFrame &frame, JPMatch& arg, JPClass* to, bool rounding = false)
{
	JPContext* context = frame.getContext();
	if (arg.object == Py_None)
		return JPMethod::_strict;

	// Find the Java type of the argument.
	JPClass* from = arg.getJPClass();
	if (from == nullptr && PyUnicode_Check(arg.object))
		from = context->_java_lang_String;
	if (from == nullptr)
	{
		JPMatch literal(&frame, arg.object);
		if (context->_boolean->findJavaConversion(literal) == JPMatch::_exact)
			from = context->_boolean;
	}
	if (from == nullptr && isNumber(arg.object) && PyObject_CheckBuffer(arg.object))
	{
		// A numpy array also has the methods of a number.  It is one only if it
		// has no dimensions, which its type does not tell.
		if (PySequence_Check(arg.object))
			arg.contentDependent = true;
		from = getScalarType(context, arg);
		if (from == nullptr)
			return JPMethod::_variable;
		// Java has no array without dimensions, so this is not boxed to one type.
		if (PySequence_Check(arg.object) && from != context->_float && from != context->_double
				&& dynamic_cast<JPBoxedType*>( to) != nullptr)
			return JPMethod::_variable;
		// Any array claims to be an int, so JPype can not box one of a float.
		if ((from == context->_float || from == context->_double) && PyIndex_Check(arg.object)
				&& dynamic_cast<JPPrimitiveType*>( to) == nullptr && dynamic_cast<JPBoxedType*>( to) == nullptr)
			return JPMethod::_variable;
	} else if (from == nullptr && PyIndex_Check(arg.object) && !PyWeakref_CheckProxy(arg.object))
	{
		// One that does not fit in an int is a long, or nothing that Java has.
		arg.addSizeDependent();
		long long value;
		if (!getLong(arg, value))
			return JPMethod::_variable;
		from = value < INT32_MIN || value > INT32_MAX ? (JPClass*) context->_long : context->_int;
		// Nor does it have other objects that are an int.
		if (!PyLong_Check(arg.object) && dynamic_cast<JPBoxedType*>( to) != nullptr)
			return JPMethod::_variable;
	} else if (from == nullptr && isNumber(arg.object))
		from = context->_double;

	if (from != nullptr)
	{
		JPMethod::Invocation phase = getConversion(frame, from, to);
		// Java rounds its own values, but one from Python must not change silently.
		if (!rounding && phase != JPMethod::_variable && arg.getJPClass() == nullptr && isRounded(context, arg, to))
			return JPMethod::_variable;
		return phase;
	}
	// Other Python objects have no Java type, and a sequence may be meant for
	// the variable arity array.
	return to->isArray() ? JPMethod::_variable : JPMethod::_strict;
}

JPMethod::Invocation JPMethod::getInvocation(JPJavaFrame &frame, JPMethodMatch& match)
{
	Invocation phase = _strict;
	for (size_t i = isInstance() ? 1 : 0; i < m_ParameterTypes.size(); i++)
		phase = std::min(phase, getArgumentInvocation(frame, match[i + match.m_Offset], m_ParameterTypes[i]));
	return phase;
}

JPClass* JPMethod::getComparedType(size_t i, bool none) const
{
	JPClass* type = m_ParameterTypes[i];
	if (!none || !isVarArgs() || i + 1 != m_ParameterTypes.size())
		return type;
	JPClass* component = dynamic_cast<JPArrayClass*>( type)->getComponentType();
	return component->isPrimitive() ? type : component;
}

bool JPMethod::isMoreSpecificInvocation(JPJavaFrame &frame, JPMethod* other, bool none)
{
	size_t skip = isInstance() ? 1 : 0;
	size_t otherSkip = other->isInstance() ? 1 : 0;
	bool same = true;
	for (size_t i = skip; i < m_ParameterTypes.size(); ++i)
	{
		JPClass* type = getComparedType(i, none);
		JPClass* otherType = other->getComparedType(i - skip + otherSkip, none);
		same = same && type == otherType;
		if (getConversion(frame, type, otherType) != _strict)
			return false;
	}
	return !(none && same && isVarArgs() && !other->isVarArgs());
}

bool JPMethod::isMoreSpecificPacked(JPJavaFrame &frame, JPMethod* other, size_t count)
{
	size_t skip = isInstance() ? 1 : 0;
	size_t otherSkip = other->isInstance() ? 1 : 0;
	// An array that the other method has for no argument counts too.
	if (other->m_ParameterTypes.size() - otherSkip == count + 1)
		count++;
	auto get = [](JPMethod* method, size_t i)
	{
		size_t last = method->m_ParameterTypes.size() - 1;
		return i < last ? method->m_ParameterTypes[i]
				: dynamic_cast<JPArrayClass*>( method->m_ParameterTypes[last])->getComponentType();
	};
	for (size_t i = 0; i < count; ++i)
	{
		if (getConversion(frame, get(this, i + skip), get(other, i + otherSkip)) != _strict)
			return false;
	}
	return true;
}

bool JPMethod::hasJavaTypes(JPJavaFrame &frame, JPMethodMatch& match, size_t start)
{
	JPContext* context = frame.getContext();
	for (size_t i = start; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match[i];
		if (arg.object == Py_None || arg.getJPClass() != nullptr || PyUnicode_Check(arg.object))
			continue;
		// Another object with __float__, such as a Fraction, may lose digits.
		if (!isNumber(arg.object) || (!PyIndex_Check(arg.object) && !PyFloat_Check(arg.object)
				&& !PyObject_CheckBuffer(arg.object)))
			return false;
		// A numpy array has the methods of a number too.
		if (PySequence_Check(arg.object) && PyObject_CheckBuffer(arg.object))
		{
			arg.contentDependent = true;
			if (getScalarType(context, arg) == nullptr)
				return false;
		}
	}
	return true;
}

bool JPMethod::isRounding(JPMethodMatch& match, JPMethodMatch& record)
{
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		if (match.m_Arguments[i].getJPClass() == nullptr
				&& isRounded(JPContext_global, record.m_Arguments[i], getUnboxedType(match, i)))
			return true;
	}
	return false;
}

bool JPMethod::isInfinite(JPMethodMatch& match)
{
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		if (arg.getJPClass() != nullptr || !(PyFloat_Check(arg.object) || PyLong_Check(arg.object))
				|| getUnboxedType(match, i) != JPContext_global->_float)
			continue;
		// An int that fits in a long is far from Infinity.
		arg.addSizeDependent();
		// Neither of these runs user code.  An int may be too large.
		double value = PyFloat_Check(arg.object) ? PyFloat_AS_DOUBLE(arg.object) : PyLong_AsDouble(arg.object);
		PyErr_Clear();
		if (std::isfinite(value) && std::isinf((float) value))
			return true;
	}
	return false;
}

bool JPMethod::isIntToBoolean(JPMethodMatch& match)
{
	return isIntTo(match, JPContext_global->_boolean);
}

bool JPMethod::isChangingInt(JPMethodMatch& match)
{
	return isRounding(match, match) || isIntToBoolean(match) || isIntTo(match, JPContext_global->_char);
}

bool JPMethod::isLosingDigits(JPMethodMatch& match)
{
	bool floating;
	return isRounding(match, match) || isFloatRounded(match) || isArrayChanged(match, floating);
}

bool JPMethod::isChangingValue(JPMethodMatch& match)
{
	return isLosingDigits(match) || isChangingInt(match) || isIntToFloatBox(match) || isBooleanToNumber(match);
}

std::vector<bool> JPMethod::getChanges(JPMethodMatch& match)
{
	std::vector<bool> changes(match.m_Arguments.size());
	// Look at one argument after the other, from the last one.
	JPMethodMatch part = match;
	for (size_t i = match.m_Arguments.size(); i > match.m_Skip; i--)
	{
		part.m_Skip = i - 1;
		changes[i - 1] = isOutOfRange(part) || isChangingValue(part) || isInfinite(part);
		match.m_Arguments[i - 1].contentDependent |= part.m_Arguments.back().contentDependent;
		part.m_Arguments.pop_back();
	}
	return changes;
}

bool JPMethod::isIntToFloatBox(JPMethodMatch& match)
{
	JPContext* context = JPContext_global;
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		if (arg.getJPClass() != nullptr || !PyIndex_Check(arg.object) || PyWeakref_CheckProxy(arg.object))
			continue;
		// Java widens an int, but does not box it to one of these.
		JPClass* type = getArgumentType(match, i);
		if (type != context->_java_lang_Float && type != context->_java_lang_Double)
			continue;
		arg.contentDependent |= PyObject_CheckBuffer(arg.object) != 0;
		if (!getIndex(arg).isNull())
			return true;
	}
	return false;
}

bool JPMethod::isFloatRounded(JPMethodMatch& match)
{
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		// This includes float64 of numpy.
		if (arg.getJPClass() != nullptr || !PyFloat_Check(arg.object)
				|| getUnboxedType(match, i) != JPContext_global->_float)
			continue;
		arg.contentDependent = true;
		double value = PyFloat_AS_DOUBLE(arg.object);
		if ((double) (float) value != value && !std::isnan(value))
			return true;
	}
	return false;
}

// Get the range of the type of an array.
static void readArrayType(PyObject* obj, JPArrayValues& values)
{
	values.kind = JPArrayValues::_other;
	JPPyBuffer buffer(obj, PyBUF_FULL_RO);
	if (!buffer.valid())
	{
		PyErr_Clear();
		return;
	}
	Py_buffer& view = buffer.getView();
	string format = view.format != nullptr ? view.format : "B";
	if (format.size() > 1 && strchr("@=<>!", format[0]) != nullptr)
		format = format.substr(1);
	if (format.size() != 1 || view.itemsize > 8)
		return;
	int bits = (int) view.itemsize * 8;
	if (format == "?")
		values.kind = JPArrayValues::_boolean;
	else if (strchr("bhilqn", format[0]) != nullptr)
	{
		values.kind = JPArrayValues::_integer;
		values.high = (1ULL << (bits - 1)) - 1;
		values.low = -(long long) values.high - 1;
	} else if (strchr("BHILQN", format[0]) != nullptr)
	{
		values.kind = JPArrayValues::_integer;
		values.high = bits == 64 ? UINT64_MAX : (1ULL << bits) - 1;
	} else if (strchr("efd", format[0]) != nullptr)
	{
		values.kind = JPArrayValues::_floating;
		values.single = format != "d";
	}
}

// Get the range of the values of an array.
static void readArrayValues(PyObject* obj, JPArrayValues& values)
{
	values.exact = true;
	JPPyBuffer buffer(obj, PyBUF_FULL_RO);
	if (!buffer.valid())
	{
		PyErr_Clear();
		return;
	}
	Py_buffer& view = buffer.getView();
	bool isSigned = values.low < 0;
	bool isFloat = values.kind == JPArrayValues::_floating;
	jconverter conv = getConverter(view.format, (int) view.itemsize, isFloat ? "d" : "j");
	values.low = 0;
	values.high = 0;
	values.single = true;
	if (view.len == 0)
		return;
	std::vector<Py_ssize_t> indices(view.ndim);
	Py_ssize_t count = view.len / view.itemsize;
	for (Py_ssize_t i = 0; i < count; i++)
	{
		jvalue value = conv(buffer.getBufferPtr(indices));
		if (isFloat)
			values.single = values.single && (std::isnan(value.d) || (double) (float) value.d == value.d);
		else if (isSigned && value.j < 0)
			values.low = std::min(values.low, (long long) value.j);
		else
			values.high = std::max(values.high, (unsigned long long) value.j);
		for (int k = view.ndim - 1; k >= 0 && ++indices[k] == view.shape[k]; k--)
			indices[k] = 0;
	}
}

// Check if the values of an array do not fit in the type of the elements, or
// become another kind of value.
static bool isElementChanged(JPContext* context, JPMatch& arg, JPClass* type)
{
	JPArrayValues& values = *arg.values;
	if (values.kind == JPArrayValues::_unread)
		readArrayType(arg.object, values);
	if (values.kind == JPArrayValues::_boolean)
		return type != context->_boolean;
	if (values.kind == JPArrayValues::_floating)
	{
		if (type == context->_float && !values.single && !values.exact)
			readArrayValues(arg.object, values);
		return type != context->_double && (type != context->_float || !values.single);
	}
	long long high;
	bool isFloat = type == context->_float || type == context->_double;
	if (type == context->_byte)
		high = INT8_MAX;
	else if (type == context->_short)
		high = INT16_MAX;
	else if (type == context->_int)
		high = INT32_MAX;
	else if (type == context->_long)
		high = INT64_MAX;
	else if (type == context->_float)
		high = 1LL << 24;
	else if (type == context->_double)
		high = 1LL << 53;
	else
		return true;
	if (values.kind != JPArrayValues::_integer)
		return true;
	auto fits = [&]()
	{
		return values.low >= (isFloat ? -high : -high - 1) && values.high <= (unsigned long long) high;
	};
	if (!fits() && !values.exact)
		readArrayValues(arg.object, values);
	return !fits();
}

bool JPMethod::isArrayChanged(JPMethodMatch& match, bool& floating)
{
	floating = false;
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		JPClass* type = getArgumentType(match, i);
		// The bytes of these two have no sign.
		if (arg.values == nullptr || arg.getJPClass() != nullptr || PyBytes_Check(arg.object)
				|| PyByteArray_Check(arg.object) || dynamic_cast<JPArrayClass*>( type) == nullptr)
			continue;
		while (auto* array = dynamic_cast<JPArrayClass*>( type))
			type = array->getComponentType();
		if (auto* boxed = dynamic_cast<JPBoxedType*>( type))
			type = boxed->getPrimitive();
		if (!type->isPrimitive())
			continue;
		arg.contentDependent = true;
		if (isElementChanged(JPContext_global, arg, type))
			return true;
		floating = floating || (arg.values->kind == JPArrayValues::_integer
				&& (type == JPContext_global->_float || type == JPContext_global->_double));
	}
	return false;
}

bool JPMethod::isArrayToFloating(JPMethodMatch& match)
{
	bool floating;
	return !isArrayChanged(match, floating) && floating;
}

bool JPMethod::isBooleanToNumber(JPMethodMatch& match)
{
	JPContext* context = JPContext_global;
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		if (arg.getJPClass() != nullptr)
			continue;
		JPClass* type = getUnboxedType(match, i);
		if (type == context->_boolean || (!type->isPrimitive() && dynamic_cast<JPNumberType*>( type) == nullptr))
			continue;
		JPMatch literal(arg.frame, arg.object);
		if (context->_boolean->findJavaConversion(literal) == JPMatch::_exact)
			return true;
	}
	return false;
}

bool JPMethod::isIntTo(JPMethodMatch& match, JPClass* type)
{
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		if (arg.getJPClass() == nullptr && PyIndex_Check(arg.object) && !PyBool_Check(arg.object)
				&& !PyWeakref_CheckProxy(arg.object)
				&& getUnboxedType(match, i) == type)
			return true;
	}
	return false;
}

bool JPMethod::isOutOfRange(JPMethodMatch& match, bool boxed)
{
	JPContext* context = JPContext_global;
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		JPMatch& arg = match.m_Arguments[i];
		if (arg.getJPClass() != nullptr || !PyIndex_Check(arg.object) || PyWeakref_CheckProxy(arg.object))
			continue;
		JPClass* type = getUnboxedType(match, i);
		if (boxed && type == getArgumentType(match, i))
			continue;
		long long low;
		long long high;
		if (type == context->_byte)
		{
			low = INT8_MIN;
			high = INT8_MAX;
		} else if (type == context->_char)
		{
			low = 0;
			high = UINT16_MAX;
		} else if (type == context->_short)
		{
			low = INT16_MIN;
			high = INT16_MAX;
		} else if (type == context->_int)
		{
			low = INT32_MIN;
			high = INT32_MAX;
		} else if (type == context->_float || type == context->_double)
		{
			// An array is a number only if it has no dimensions.
			if (!PySequence_Check(arg.object) || !PyObject_CheckBuffer(arg.object))
				continue;
			arg.contentDependent = true;
			if (getScalarType(context, arg) == nullptr)
				return true;
			continue;
		} else if (type == context->_boolean)
		{
			continue;
		} else
		{
			// An object is made of a long, unless it takes an array as it is.
			if (type != context->_long
					&& (arg.conversion == nullptr || !arg.conversion->isFromIndex(arg.object)))
				continue;
			low = INT64_MIN;
			high = INT64_MAX;
		}
		// The size is known only for the types that Java has for an int.
		if (high >= INT32_MAX)
			arg.addSizeDependent();
		else
			arg.contentDependent = true;
		if (boxed && getIndex(arg).isNull())
			continue;
		// Any numpy array has __index__, but it may not be an int.
		long long value;
		if (!getLong(arg, value) || value < low || value > high)
			return true;
	}
	return false;
}

JPClass* JPMethod::getArgumentType(const JPMethodMatch& match, size_t i) const
{
	size_t last = m_ParameterTypes.size() - 1;
	size_t j = i - match.m_Offset;
	if (match.m_IsVarIndirect && j >= last)
		return dynamic_cast<JPArrayClass*>( m_ParameterTypes[last])->getComponentType();
	return m_ParameterTypes[j];
}

JPClass* JPMethod::getUnboxedType(JPMethodMatch& match, size_t i) const
{
	JPClass* type = getArgumentType(match, i);
	auto* boxed = dynamic_cast<JPBoxedType*>( type);
	return boxed != nullptr ? boxed->getPrimitive() : type;
}

// Use the int that the choice of the overload got from __index__, so that this
// user code runs only once for a call.
static bool useIndex(JPMatch& arg)
{
	// A numpy scalar is converted by its type.
	if (arg.index == nullptr || arg.index->isNull() || PyObject_CheckBuffer(arg.object)
			|| arg.conversion == nullptr || !arg.conversion->isFromIndex(arg.object))
		return false;
	arg.object = arg.index->get();
	return true;
}

void JPMethod::packArgs(JPJavaFrame &frame, JPMethodMatch &match,
		vector<jvalue> &v, JPPyObjectVector &arg)
{
	JP_TRACE_IN("JPMethod::packArgs");
	size_t len = arg.size();
	size_t tlen = m_ParameterTypes.size();
	JP_TRACE("skip", match.m_Skip == 1);
	JP_TRACE("offset", match.m_Offset == 1);
	JP_TRACE("arguments length", len);
	JP_TRACE("types length", tlen);
	if (match.m_IsVarIndirect)
	{
		JP_TRACE("Pack indirect varargs");
		// Python arguments before the varargs: the fixed parameters plus
		// the instance when a static method is called through one.
		len = tlen - 1 + match.m_Offset;
		auto* type = dynamic_cast<JPArrayClass*>( m_ParameterTypes[tlen - 1]);
		bool replaced = false;
		for (size_t i = len; i < arg.size(); i++)
			replaced = useIndex(match.m_Arguments[i]) || replaced;
		if (replaced)
		{
			JPPyObject args = JPPyObject::call(PyTuple_New((Py_ssize_t) arg.size()));
			for (size_t i = 0; i < arg.size(); i++)
			{
				PyObject* item = match.m_Arguments[i].object;
				Py_INCREF(item);
				PyTuple_SET_ITEM(args.get(), (Py_ssize_t) i, item);
			}
			JPPyObjectVector vector(args.get());
			v[len - match.m_Skip] = type->convertToJavaVector(frame, vector, (jsize) len, (jsize) arg.size());
		} else
			v[len - match.m_Skip] = type->convertToJavaVector(frame, arg, (jsize) len, (jsize) arg.size());
	}

	JP_TRACE("Pack fixed total=", len - match.m_Skip);
	for (size_t i = match.m_Skip; i < len; i++)
	{
		useIndex(match.m_Arguments[i]);
		v[i - match.m_Skip] = match.m_Arguments[i].convert();
	}
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}

jobject JPMethod::getReceiver(JPJavaFrame& frame, JPMethodMatch& match)
{
	// A Java object the match found to be of the method's class (or a
	// subclass) is used as it is.  Anything else goes through the
	// conversion the match chose: a Python object implementing an
	// interface, a user conversion, or a JPype primitive, which is boxed
	// even when the match ranks it as derived (an Integer method called
	// with a JInt).  A primitive's raw value is the number itself, not an
	// object.  An array slice's wrapper holds the whole array; a method
	// called on the slice runs on that array.
	JPMatch& m = match.m_Arguments[0];
	JPClass* cls = m.getJPClass();
	jobject self;
	if (m.type >= JPMatch::_derived && cls != nullptr && !cls->isPrimitive())
		self = PyJPValue_getJValue(frame, m.object).l;
	else
		self = m.convert().l;
	if (self != nullptr)
		return self;

	// JNI does not allow a null receiver.  Report it as Java would.
	if (!m_ReturnType->isPrimitive())
		JP_RAISE(PyExc_ValueError, "method called on null object");
	frame.ThrowNew(frame.FindClass("java/lang/NullPointerException"),
			"method called on null object");
	frame.check();
	return nullptr; // GCOVR_EXCL_LINE
}

JPPyObject JPMethod::invoke(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg, bool instance)
{
	JP_TRACE_IN("JPMethod::invoke");
	// Check if it is caller sensitive
	if (isCallerSensitive())
		return invokeCallerSensitive(match, arg, instance);

	size_t alen = m_ParameterTypes.size();
	JPClass* retType = m_ReturnType;

	// Pack the arguments
	vector<jvalue> v(alen + 1);
	packArgs(frame, match, v, arg);

	// Invoke the method (arg[0] = this)
	if (JPModifier::isStatic(m_Modifiers))
	{
		JP_TRACE("invoke static", m_Name);
		jclass claz = m_Class->getJavaClass();
		return retType->invokeStatic(frame, claz, m_MethodID, &v[0]);
	} else
	{
		jobject c = getReceiver(frame, match);

		jclass clazz = nullptr;
		// Issue #880: Interface and annotation methods must always use virtual calls
		// even when called with a specific class, as they don't have non-virtual form in JNI.
		// A proxy class method has no body of its own; only a virtual call
		// reaches its invocation handler.
		if (!isAbstract() && !isProxy() && !instance && !m_Class->isInterface())
		{
			clazz = m_Class->getJavaClass();
			JP_TRACE("invoke nonvirtual", m_Name);
		} else
		{
			JP_TRACE("invoke virtual", m_Name);
		}
		return retType->invoke(frame, c, clazz, m_MethodID, &v[0]);
	}
	JP_TRACE_OUT; // GCOVR_EXCL_LINE
}

JPPyObject JPMethod::invokeCallerSensitive(JPMethodMatch& match, JPPyObjectVector& arg, bool instance)
{
	JP_TRACE_IN("JPMethod::invokeCallerSensitive");
	size_t alen = m_ParameterTypes.size();
	JPJavaFrame frame = JPJavaFrame::outer((int) (8 + alen));
	JPContext *context = frame.getContext();
	JPClass* retType = m_ReturnType;

	// Pack the arguments
	vector<jvalue> v(alen + 1);
	packArgs(frame, match, v, arg);

	//Proxy the call to
	//   public static Object callMethod(Method method, Object obj, Object[] args)
	jobject self = nullptr;
	size_t len = alen;
	if (!isStatic())
	{
		JP_TRACE("Call instance");
		len--;
		self = getReceiver(frame, match);
	}

	// Convert arguments
	jobjectArray ja = frame.NewObjectArray((jsize) len, context->_java_lang_Object->getJavaClass(), nullptr);
	for (jsize i = 0; i < (jsize) len; ++i)
	{
		JPClass *cls = m_ParameterTypes[i + match.m_Skip - match.m_Offset];
		if (cls->isPrimitive())
		{
			auto* type = dynamic_cast<JPPrimitiveType*>( cls);
			PyObject *u = arg[i + match.m_Skip];
			JPMatch conv(&frame, u);
			JPClass *boxed = type->getBoxedClass(frame);
			boxed->findJavaConversion(conv);
			jvalue boxedVal = conv.convert();
			frame.SetObjectArrayElement(ja, i, boxedVal.l);
		} else
		{
			frame.SetObjectArrayElement(ja, i, v[i].l);
		}
	}

	// Call the method
	jobject o;
	{
		JPPyCallRelease call;
		o =	 frame.callMethod(m_Method.get(), self, ja);
	}


	JP_TRACE("ReturnType", retType->getCanonicalName());

	// Deal with the return
	if (retType->isPrimitive())
	{
		JP_TRACE("Return primitive");
		JPClass *boxed = (dynamic_cast<JPPrimitiveType*>( retType))->getBoxedClass(frame);
		JPValue out = retType->getValueFromObject(frame, JPValue(boxed, o));
		return retType->convertToPythonObject(frame, out.getValue(), false);
	} else
	{
		JP_TRACE("Return object");
		jvalue rv;
		rv.l = o;
		return retType->convertToPythonObject(frame, rv, false);
	}
	JP_TRACE_OUT;
}

JPValue JPMethod::invokeConstructor(JPJavaFrame& frame, JPMethodMatch& match, JPPyObjectVector& arg)
{
	JP_TRACE_IN("JPMethod::invokeConstructor");
	size_t alen = m_ParameterTypes.size();
	vector<jvalue> v(alen + 1);
	packArgs(frame, match, v, arg);
	JPPyCallRelease call;
	return JPValue(m_Class, frame.NewObjectA(m_Class->getJavaClass(), m_MethodID, &v[0]));
	JP_TRACE_OUT;  // GCOVR_EXCL_LINE
}

int JPMethod::getJavaPhase(JPJavaFrame &frame, JPMethodMatch& match, bool rounding) const
{
	int phase = match.m_IsVarIndirect ? 3 : 1;
	size_t last = m_ParameterTypes.size() - 1;
	for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
	{
		size_t j = i - match.m_Offset;
		JPClass *type = match.m_IsVarIndirect && j >= last
				? dynamic_cast<JPArrayClass*>( m_ParameterTypes[last])->getComponentType()
				: m_ParameterTypes[j];
		Invocation p = getArgumentInvocation(frame, match[i], type, rounding);
		if (p == _variable)
			return 0;
		phase = std::max(phase, p == _strict ? 1 : 2);
	}
	return phase;
}

// Check if Java has a type for an argument, which it does not for a Python
// sequence. A numpy array is a sequence with the methods of a number.
static bool hasJavaType(JPMatch& arg)
{
	return arg.object == Py_None || arg.getJPClass() != nullptr || PyUnicode_Check(arg.object)
			|| (isNumber(arg.object) && !PySequence_Check(arg.object));
}

bool JPMethod::isJavaCall(JPJavaFrame &frame, JPMethodMatch& match, JPMethodMatch& otherMatch) const
{
	JPMethod *other = otherMatch.m_Overload;
	// Java can not tell what a Python sequence or the like would be, so the
	// instance method stays before the static one.
	if (isStatic() != other->isStatic())
	{
		for (size_t i = match.m_Skip; i < match.m_Arguments.size(); i++)
		{
			if (!hasJavaType(match[i]))
				return false;
		}
	}
	int phase = getJavaPhase(frame, match);
	int otherPhase = other->getJavaPhase(frame, otherMatch);
	if (phase == 0 || (otherPhase != 0 && otherPhase < phase))
		return false;
	// A Java array is the array of a variable arity method before it is an
	// object.  None is not, or x.equals(None) could run equals(Object...),
	// but it is between a static and an instance method, as in Java.
	return isVarArgs() || !other->isVarArgs() || otherMatch.m_IsVarIndirect
			|| m_ParameterTypes.empty() || m_ParameterTypes.back()->isArray()
			|| (match.m_Arguments.back().getJPClass() == nullptr && isStatic() == other->isStatic());
}

string JPMethod::matchReport(JPPyObjectVector& args)
{
	ensureTypeCache();
	JPJavaFrame frame = JPJavaFrame::outer();
	std::stringstream res;

	res << m_ReturnType->getCanonicalName() << " (";

	bool isFirst = true;
	for (auto & m_ParameterType : m_ParameterTypes)
	{
		if (isFirst && !isStatic())
		{
			isFirst = false;
			continue;
		}
		isFirst = false;
		res << m_ParameterType->getCanonicalName();
	}

	res << ") ==> ";

	JPMethodMatch methodMatch(frame, args, false);
	matches(frame, methodMatch, !isStatic(), args);
	// GCOVR_EXCL_START
	switch (methodMatch.m_Type)
	{
		case JPMatch::_none:
			res << "NONE";
			break;
		case JPMatch::_explicit:
			res << "EXPLICIT";
			break;
		case JPMatch::_implicit:
			res << "IMPLICIT";
			break;
		case JPMatch::_exact:
			res << "EXACT";
			break;
		default:
			res << "UNKNOWN";
			break;
	}
	// GCOVR_EXCL_STOP
	res << std::endl;
	return res.str();
}

void JPMethod::ensureTypeCache()
{
	if (m_ParametersReady.load(std::memory_order_acquire))
		return;

	JPContext_global->getTypeManager()->populateMethod(this, m_Method.get());
}
