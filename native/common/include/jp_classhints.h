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
#ifndef JP_CLASSHINTS_H
#define JP_CLASSHINTS_H

#include <atomic>
#include <memory>
#include <mutex>
#include <vector>

class JPConversion
{
public:
	virtual ~JPConversion();

	virtual JPMatch::Type matches(JPClass *cls, JPMatch &match) = 0;

	virtual void getInfo(JPClass *cls, JPConversionInfo &info) = 0;

	virtual jvalue convert(JPMatch &match) = 0;

	/** True if this converts the int of an object that has __index__. */
	virtual bool isFromIndex(PyObject* object) const
	{
		return false;
	}

	/** True if this was added from Python, such as by a JConversion. */
	virtual bool isCustom() const
	{
		return false;
	}
} ;

class JPIndexConversion : public JPConversion
{
public:

	void getInfo(JPClass *cls, JPConversionInfo &info) override;

} ;

class JPNumberConversion : public JPIndexConversion
{
public:

	void getInfo(JPClass *cls, JPConversionInfo &info) override;

} ;

class JPConversionJavaValue : public JPConversion
{
public:
	JPMatch::Type matches(JPClass *cls, JPMatch &match) override;
	void getInfo(JPClass *cls, JPConversionInfo &info) override;
	jvalue convert(JPMatch &match) override;
} ;

class JPClassHints
{
public:
	JPClassHints();
	~JPClassHints();

	/** Get the conversion of this type.
	 *
	 * Searches the list for a conversion. The first conversion better than
	 * explicit is returned immediately.
	 *
	 * @returns the quality of the match
	 */
	JPMatch::Type getConversion(JPMatch& match, JPClass *cls);

	/**
	 * Add a conversion based on a specified attribute.
	 *
	 * If the attribute is found in in the object, it is assumed to be a match.
	 * This is for "duck type" conversions.  The Python routine must return
	 * something that holds a __javavalue__ which will be used as the converted
	 * object.
	 *
	 * @param attribute is the attribute to search for.
	 * @param method is a Python routine to call to complete the conversion
	 * process.
	 */
	void addAttributeConversion(const string& attribute, PyObject* method);

	/**
	 * Add a type conversion based on the Python type.
	 *
	 * The Python routine must return something that holds a __javavalue__
	 * which will be used as the converted object.
	 *
	 * @param type is a Python type object
	 * @param method is a Python routine to call to complete the conversion
	 * process.
	 * @param exact require the type to be an exact match.
	 */
	void addTypeConversion(PyObject* type, PyObject* method, bool exact);

	void excludeConversion(PyObject* type);

	void getInfo(JPClass *cls, JPConversionInfo &info);

	std::atomic<bool> m_ConvertJava{false};
private:
	/** An append-only array of conversions that readers walk without a lock.
	 *
	 * The list is read on every overload resolution, possibly while another
	 * thread registers a JConversion.  A reader loads the current block and
	 * its size with acquire loads and reads the first size entries; those
	 * entries are never written again.  A writer holds m_Lock, stores the new
	 * entry past the end and then publishes the larger size.  When a block is
	 * full it copies it into one of twice the capacity and publishes that.
	 *
	 * A reader may still walk a replaced block, so blocks are only freed with
	 * the hints.  Their capacities double, so all blocks together take at
	 * most twice the final one: memory stays linear in the number of
	 * registrations.  The conversions live as long as the hints too
	 * (m_Owned), so every pointer in an old block stays valid.
	 */
	struct Block
	{
		explicit Block(size_t capacity)
		: m_Capacity(capacity), m_Items(new JPConversion*[capacity])
		{
		}
		const size_t m_Capacity;
		std::atomic<size_t> m_Size{0};
		std::unique_ptr<JPConversion*[]> m_Items;
	} ;

	struct Lane
	{
		std::atomic<Block*> m_Current{nullptr};    // the published block, one of m_Blocks
		std::vector<std::unique_ptr<Block>> m_Blocks; // every block, guarded by m_Lock
	} ;

	/** Append a conversion to a lane and take ownership of it. */
	void append(Lane &lane, JPConversion *conversion);

	/** Visit the conversions in match order: exclusions first, newest first,
	 * then the other conversions in registration order.  Stops when visit
	 * returns true.
	 */
	template <class Visit>
	void forEach(Visit visit) const;

	JPMutex m_Lock;
	std::vector<std::unique_ptr<JPConversion>> m_Owned; // owns every conversion, guarded by m_Lock
	Lane m_Excludes;    // excludeConversion, matched before all others
	Lane m_Conversions; // type and attribute conversions
} ;

extern JPConversion *hintsConversion;
extern JPConversion *charArrayConversion;
extern JPConversion *byteArrayConversion;
extern JPConversion *bufferConversion;
extern JPConversion *sequenceConversion;
extern JPConversion *nullConversion;
extern JPConversion *classConversion;
extern JPConversion *objectConversion;
extern JPConversion *javaObjectAnyConversion;
extern JPConversion *javaNumberAnyConversion;
extern JPConversion *javaValueConversion;
extern JPConversion *stringConversion;
extern JPConversion *boxConversion;
extern JPConversion *boxBooleanConversion;
extern JPConversion *boxLongConversion;
extern JPConversion *boxDoubleConversion;
extern JPConversion *unboxConversion;
extern JPConversion *proxyConversion;

#endif /* JP_CLASSHINTS_H */
