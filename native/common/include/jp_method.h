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
#ifndef _JPMETHOD_H_
#define _JPMETHOD_H_
#include <atomic>
#include "jp_modifier.h"
class JPMethod;

class JPMethod : public JPResource
{
	friend class JPMethodDispatch;
public:
	JPMethod() = default;
	JPMethod(JPJavaFrame& frame,
			JPClass* claz,
			const string& name,
			jobject mth,
			jmethodID mid,
			jint modifiers);

	~JPMethod() override;

	void setParameters(
			JPClass *returnType,
			JPClassList&& parameterTypes);

	/** Check if the return and parameter types have been resolved.
	 *
	 * Type resolution is lazy and happens on the first call. Several
	 * threads may reach a method at the same time, so the flag is
	 * published with release/acquire ordering after the types are set.
	 */
	bool hasParameters() const
	{
		return m_ParametersReady.load(std::memory_order_acquire);
	}

	/** Check to see if this overload matches the argument list.
	 *
	 * @param frame is the scope to hold Java local variables.
	 * @param match holds the details of the match that is found.
	 * @param isInstance is true if the first argument is an instance object.
	 * @param args is a list of arguments including the instance.
	 *
	 * @return the quality of the match.
	 *
	 */
	JPMatch::Type matches(JPJavaFrame &frame, JPMethodMatch& match, bool isInstance, JPPyObjectVector& args);

	/** The phases in which Java looks for a method (JLS 15.12.2), the first
	 * one highest. */
	enum Invocation
	{
		_variable = 0, // by packing arguments into a variable arity array
		_loose = 1, // with boxing or unboxing
		_strict = 2 // by subtyping and widening alone
	} ;

	/** Get the phase in which Java finds this method for the arguments of a
	 * successful match.
	 *
	 * JPype converts more than Java does, such as an int to a byte.  Such a
	 * match gives _variable.  An int, float, bool or str has the type that
	 * the same literal has in Java, and a numpy scalar that of its size.  An
	 * int of either has none if it does not fit in a long, or would lose digits.
	 */
	Invocation getInvocation(JPJavaFrame &frame, JPMethodMatch& match);

	/** Check that every parameter of this method could be passed on to
	 * another method with as many.
	 *
	 * @param none is true if the last argument is None.  It is a null array for
	 * a T..., but counts as one T here, and of two methods with the same types
	 * the one without the array is more specific.
	 */
	bool isMoreSpecificInvocation(JPJavaFrame &frame, JPMethod* other, bool none = false);

	/** The same for two methods that pack their last arguments into an array.
	 *
	 * @param count is the number of arguments without the object.
	 */
	bool isMoreSpecificPacked(JPJavaFrame &frame, JPMethod* other, size_t count);

	/** Check if Java has a type for each argument. */
	static bool hasJavaTypes(JPJavaFrame &frame, JPMethodMatch& match, size_t start);

	/** Check if a match rounds an int from Python to a float or double.
	 *
	 * @param record is the working copy, which records that this depends on
	 * the value.
	 */
	bool isRounding(JPMethodMatch& match, JPMethodMatch& record);

	/** Check if a match makes Infinity of a Python number that is too large
	 * for a float. */
	bool isInfinite(JPMethodMatch& match);

	/** Check if a match turns an int from Python into a boolean. */
	bool isIntToBoolean(JPMethodMatch& match);

	/** Check if a match rounds an int from Python, or makes a boolean or a
	 * character of it. */
	bool isChangingInt(JPMethodMatch& match);

	/** Check if a match rounds an int or a float, or changes the values of an
	 * array. */
	bool isLosingDigits(JPMethodMatch& match);

	/** Check if a match loses digits, changes an int, or makes another kind of
	 * number of an int or a boolean. */
	bool isChangingValue(JPMethodMatch& match);

	/** Get which arguments a match changes, or can not convert because the
	 * value is out of range. */
	std::vector<bool> getChanges(JPMethodMatch& match);

	/** Check if a match makes floats or doubles of an array of ints, which do
	 * not change otherwise. */
	bool isArrayToFloating(JPMethodMatch& match);

	JPPyObject invoke(JPJavaFrame &frame, JPMethodMatch& match, JPPyObjectVector& arg, bool instance);
	JPPyObject invokeCallerSensitive(JPMethodMatch& match, JPPyObjectVector& arg, bool instance);
	jobject getReceiver(JPJavaFrame& frame, JPMethodMatch& match);
	JPValue invokeConstructor(JPJavaFrame &frame, JPMethodMatch& match, JPPyObjectVector& arg);

	/** The class that declares this method. */
	JPClass* getClass() const
	{
		return m_Class;
	}

	bool isAbstract() const
	{
		return JPModifier::isAbstract(m_Modifiers);
	}

	bool isProxy() const
	{
		return JPModifier::isProxy(m_Modifiers);
	}

	bool isConstructor() const
	{
		return JPModifier::isConstructor(m_Modifiers);
	}

	bool isInstance() const
	{
		return !JPModifier::isStatic(m_Modifiers) && !JPModifier::isConstructor(m_Modifiers);
	}

	bool isFinal() const
	{
		return JPModifier::isFinal(m_Modifiers);
	}

	bool isStatic() const
	{
		return JPModifier::isStatic(m_Modifiers);
	}

	bool isVarArgs() const
	{
		return JPModifier::isVarArgs(m_Modifiers);
	}

	bool isCallerSensitive() const
	{
		return JPModifier::isCallerSensitive(m_Modifiers);
	}

	/** True if the parameters may take more than they do in Java. */
	bool isErased() const
	{
		return JPModifier::isErased(m_Modifiers);
	}

	bool isBridge() const
	{
		return JPModifier::isBridge(m_Modifiers);
	}

	/** Check if Java takes the arguments of a match as this method does, and
	 * in no later phase (JLS 15.12.2) than the method of another match.
	 *
	 * JPype converts more than Java does, such as an int to a Long.  An int,
	 * float, bool or str has the type that the same literal has in Java, and a
	 * numpy scalar that of its size.
	 */
	bool isJavaCall(JPJavaFrame &frame, JPMethodMatch& match, JPMethodMatch& otherMatch) const;

	/** The phase in which Java finds this method for the arguments of a match,
	 * 1 to 3, or 0 if Java does not take them.
	 *
	 * @param rounding is true to take an int for a float or double that would
	 * round it, as Java does.
	 */
	int getJavaPhase(JPJavaFrame &frame, JPMethodMatch& match, bool rounding = false) const;

	string toString() const;

	string matchReport(JPPyObjectVector& args);

	jobject getJava()
	{
		return m_Method.get();
	}

    JPMethod& operator=(const JPMethod&) = delete;

private:
	void packArgs(JPJavaFrame &frame, JPMethodMatch &match, vector<jvalue> &v, JPPyObjectVector &arg);
	void ensureTypeCache();

	/** Get the type that an argument of a match converts to. */
	JPClass* getArgumentType(const JPMethodMatch& match, size_t i) const;

	bool isIntTo(JPMethodMatch& match, JPClass* type);
	bool isIntToFloatBox(JPMethodMatch& match);
	bool isFloatRounded(JPMethodMatch& match);
	bool isArrayChanged(JPMethodMatch& match, bool& floating);
	bool isBooleanToNumber(JPMethodMatch& match);

	/** Get a parameter type for the comparison with another method, which is T
	 * for a T... that takes None.  None is not one of a primitive type. */
	JPClass* getComparedType(size_t i, bool none) const;

	JPMethod(const JPMethod& o);

private:
	JPClass*                 m_Class{};
	string                   m_Name;
	JPObjectRef              m_Method;
	jmethodID                m_MethodID{};
	/** Check if an int from Python is out of the range of the type that it
	 * converts to, or if a numpy array that is not one int converts to it.
	 *
	 * @param boxed is true to look at boxed types only.
	 */
	bool isOutOfRange(JPMethodMatch& match, bool boxed = false);

	/** Get the type that an argument of a match converts to, or the primitive
	 * type if that is a boxed one. */
	JPClass* getUnboxedType(JPMethodMatch& match, size_t i) const;

	JPClass*                 m_ReturnType{};
	JPClassList              m_ParameterTypes;
	std::atomic<bool>        m_ParametersReady{false};
	jint                     m_Modifiers{};
} ;

#endif // _JPMETHOD_H_
