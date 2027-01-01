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
#ifndef JP_MATCH_H
#define JP_MATCH_H

#include <memory>

class JPConversion;

class JPMatch
{
public:

	enum Type
	{
		_none = 0,
		_explicit = 1,
		_implicit = 2,
		_derived = 3,
		_exact = 4
	} ;

public:
	JPMatch();
	JPMatch(JPJavaFrame *frame, PyObject *object);

	/**
	 * Get the JPClass associated with the Python object, if any.
	 *
	 * Cached alongside getJValue() -- both are resolved together on first
	 * use since some JPConversion::matches() implementations (e.g.
	 * JPConversionUnbox) read the cached jvalue directly, relying on an
	 * earlier matches() call on the same argument having already resolved
	 * it.
	 *
	 * @return the class, or nullptr if not a Java value.
	 */
	JPClass *getJPClass();

	/**
	 * Get the jvalue associated with the Python object.
	 *
	 * Only meaningful once getJPClass() is non-null.
	 */
	jvalue getJValue();

	jvalue convert();

private:
	void resolveSlot();

public:
	JPMatch::Type type;
	// Set by a conversion that looked at this object's contents (length,
	// elements, attributes, ...) rather than only its type.  A match
	// depending on contents must not be cached by type.
	bool contentDependent{false};
	JPConversion *conversion;
	JPJavaFrame *frame;
	PyObject *object;
	void *closure;
	// The int that __index__ gives.  The copies of a match share it, so that
	// the choice between overloads runs this user code only once.
	std::shared_ptr<JPPyObject> index;

private:
	bool m_SlotResolved;
	JPClass *m_SlotClass;
	jvalue m_SlotValue;
} ;

class JPMethodMatch
{
public:

	JPMethodMatch(JPJavaFrame &frame, JPPyObjectVector& args, bool callInstance);

	JPMatch& operator[](size_t i)
	{
		return m_Arguments[i];
	}

	const JPMatch& operator[](size_t i) const
	{
		return m_Arguments[i];
	}

	std::vector<JPMatch> m_Arguments;
	JPMatch::Type m_Type;
	bool m_IsVarIndirect;
	// Each argument is exactly of the type of its parameter.  The object that
	// an instance method is called on does not count.
	bool m_IsExactArguments{false};
	char m_Offset;
	char m_Skip;
	long m_Hash{-1};
	JPMethod* m_Overload{nullptr};

	/** True if no conversion tried so far depended on an argument's
	 * contents, so the result is decided by the argument types. */
	bool isCacheable() const
	{
		for (const auto& arg : m_Arguments)
			if (arg.contentDependent)
				return false;
		return true;
	}

	/** Take over what another copy of this match found to depend on the
	 * contents of an argument. */
	void addContentDependent(const JPMethodMatch& other)
	{
		for (size_t i = 0; i < m_Arguments.size(); i++)
			m_Arguments[i].contentDependent |= other.m_Arguments[i].contentDependent;
	}

	/** Become a copy of another match.  Both keep what either of them found to
	 * depend on the contents of an argument. */
	void take(JPMethodMatch& other)
	{
		other.addContentDependent(*this);
		*this = other;
	}
} ;

#endif /* JP_MATCH_H */
