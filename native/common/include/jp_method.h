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
			JPMethodList& moreSpecific,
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
	JPPyObject invoke(JPJavaFrame &frame, JPMethodMatch& match, JPPyObjectVector& arg, bool instance);
	JPPyObject invokeCallerSensitive(JPMethodMatch& match, JPPyObjectVector& arg, bool instance);
	jobject getReceiver(JPJavaFrame& frame, JPMethodMatch& match);
	JPValue invokeConstructor(JPJavaFrame &frame, JPMethodMatch& match, JPPyObjectVector& arg);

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

	bool isErased() const
	{
		return JPModifier::isErased(m_Modifiers);
	}

	/** Check if a match boxes an argument to another class than Java does, such
	 * as a small int to a Long.  Java would not call the method.
	 *
	 * The choice is not cached if this depends on the value of an argument.
	 */
	bool isOtherBox(JPJavaFrame &frame, JPMethodMatch& match) const;

	/** Check if a match rounds an int from Python to a float or double, or makes
	 * a boolean or char of it. */
	bool isChangedInt(JPJavaFrame &frame, JPMethodMatch& match) const;

	/** Check if this method takes each argument as the same type as another
	 * method does, or as a superclass of it.
	 *
	 * @param match is the match of this method.
	 * @param otherMatch is the match of the other method.
	 */
	bool isMoreGeneral(JPJavaFrame &frame, const JPMethodMatch& match, const JPMethodMatch& otherMatch) const;

	string toString() const;

	string matchReport(JPPyObjectVector& args);
	bool checkMoreSpecificThan(JPMethod* other) const;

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

	JPMethod(const JPMethod& o);

private:
	JPClass*                 m_Class{};
	string                   m_Name;
	JPObjectRef              m_Method;
	jmethodID                m_MethodID{};
	JPClass*                 m_ReturnType{};
	JPClassList              m_ParameterTypes;
	std::atomic<bool>        m_ParametersReady{false};
	JPMethodList             m_MoreSpecificOverloads;
	jint                     m_Modifiers{};
} ;

#endif // _JPMETHOD_H_
