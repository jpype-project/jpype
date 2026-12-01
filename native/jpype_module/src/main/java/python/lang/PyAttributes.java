// --- file: python/lang/PyAttributes.java ---
/*
 *  Licensed under the Apache License, Version 2.0 (the "License"); you may not
 *  use this file except in compliance with the License. You may obtain a copy of
 *  the License at
 * 
 *  http://www.apache.org/licenses/LICENSE-2.0
 * 
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
 *  WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
 *  License for the specific language governing permissions and limitations under
 *  the License.
 * 
 *  See NOTICE file for details.
 */
package python.lang;

import java.util.AbstractMap;
import java.util.AbstractSet;
import java.util.Iterator;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Set;

/**
 * A {@link Map} view of the attributes of a Python object.
 *
 * <p>
 * Every operation goes through Python's attribute protocol, so the map is
 * consistent with itself and works for any object, including objects with
 * {@code __slots__} and builtins that have no {@code __dict__}:</p>
 * <ul>
 * <li>{@code get()} is {@code getattr(obj, key, None)} and returns
 * {@code null} for a missing attribute.</li>
 * <li>{@code containsKey()} is {@code hasattr(obj, key)}.</li>
 * <li>{@code put()} is {@code setattr(obj, key, value)} and returns the
 * previous value.</li>
 * <li>{@code remove()} is {@code delattr(obj, key)} and returns the removed
 * value.</li>
 * <li>The keys are the names listed by {@code dir(obj)}, so they include
 * attributes inherited from the type, such as methods.</li>
 * </ul>
 *
 * <p>
 * Keys must be strings; other keys are never contained in the map.
 * {@link #clear()} is not supported because attributes inherited from the
 * type cannot be removed through the object. Use {@link #asDict()} to work
 * with the instance dictionary directly.</p>
 *
 * <p>
 * Usage Example:</p>
 * <pre>
 * PyAttributes attributes = obj.getAttributes();
 *
 * // Access attributes
 * PyObject value = attributes.get("key");
 *
 * // Set attributes
 * attributes.put(BuiltIn.str("key"), BuiltIn.str("value"));
 *
 * // Check existence
 * boolean exists = attributes.contains("key");
 * </pre>
 *
 */
public class PyAttributes extends AbstractMap<PyObject, PyObject>
{

  /**
   * Backend implementation for interacting with Python objects.
   */
  private final PyBuiltIn builtin;

  /**
   * The Python object whose attributes are being managed.
   */
  private final PyObject obj;

  /**
   * Constructs a new {@code PyAttributes} instance for the given Python object.
   *
   * @param obj is the Python object whose attributes are to be accessed and
   * manipulated.
   */
  public PyAttributes(PyObject obj)
  {
    this.obj = obj;
    this.builtin = obj.builtin();
  }

  /**
   * Returns the instance dictionary of the object.
   *
   * <p>
   * This is Python's {@code vars(obj)}. It holds only the attributes stored
   * on the instance itself, not those inherited from its type.</p>
   *
   * @return a {@link PyDict} containing the object's instance attributes.
   * @throws python.exceptions.PyTypeError if the object has no
   * {@code __dict__}.
   */
  public PyDict asDict()
  {
    return builtin.vars(obj);
  }

  /**
   * Unsupported, as attributes inherited from the type cannot be deleted
   * through the object.
   *
   * @throws UnsupportedOperationException always.
   */
  @Override
  public void clear()
  {
    throw new UnsupportedOperationException("Python object attributes cannot be cleared");
  }

  /**
   * Checks whether the Python object has an attribute with the specified name.
   *
   * <p>
   * This method is equivalent to Python's {@code hasattr(obj, key)}.</p>
   *
   * @param key is the name of the attribute to check.
   * @return {@code true} if the attribute exists, {@code false} otherwise.
   */
  public boolean contains(CharSequence key)
  {
    return builtin.hasattr(obj, key);
  }

  /**
   * Checks whether the Python object has an attribute with the specified key.
   *
   * @param key is the name of the attribute to check.
   * @return {@code true} if the attribute exists, {@code false} otherwise.
   */
  @Override
  public boolean containsKey(Object key)
  {
    if (!(key instanceof CharSequence))
      return false;
    return builtin.hasattr(obj, (CharSequence) key);
  }

  /**
   * Returns a list of all attribute names of the Python object.
   *
   * <p>
   * This method uses Python's {@code dir()} function to retrieve the list
   * of attribute names.</p>
   *
   * @return a {@link PyList} containing the names of all attributes.
   */
  public PyList dir()
  {
    return builtin.dir(obj);
  }

  /**
   * Returns a view of the attributes, keyed by the names listed by
   * {@code dir(obj)}.
   *
   * <p>
   * Values are fetched when requested. Removing through the iterator deletes
   * the attribute, and {@code Entry.setValue} sets it.</p>
   *
   * @return a set of the attributes of the object.
   */
  @Override
  public Set<Entry<PyObject, PyObject>> entrySet()
  {
    return new AbstractSet<Entry<PyObject, PyObject>>()
    {
      @Override
      public int size()
      {
        return dir().size();
      }

      @Override
      public Iterator<Entry<PyObject, PyObject>> iterator()
      {
        // dir() returns a new list, so this iterates over a snapshot of the
        // names and stays valid while attributes are removed.
        Iterator<PyObject> names = dir().iterator();
        return new Iterator<Entry<PyObject, PyObject>>()
        {
          private PyObject last;

          @Override
          public boolean hasNext()
          {
            return names.hasNext();
          }

          @Override
          public Entry<PyObject, PyObject> next()
          {
            if (!names.hasNext())
              throw new NoSuchElementException();
            last = names.next();
            return new AttributeEntry(last);
          }

          @Override
          public void remove()
          {
            if (last == null)
              throw new IllegalStateException();
            PyAttributes.this.remove(last);
            last = null;
          }
        };
      }
    };
  }

  /**
   * Retrieves the value of the specified attribute.
   *
   * <p>
   * This method is equivalent to Python's {@code getattr(obj, key, None)}.</p>
   *
   * @param key is the name of the attribute to retrieve.
   * @return the value of the attribute, or {@code null} if the attribute does
   * not exist or the key is not a string.
   */
  @Override
  public PyObject get(Object key)
  {
    if (!(key instanceof CharSequence))
      return null;
    return builtin.getattrDefault(obj, key, null);
  }

  /**
   * Retrieves the value of the specified attribute, or a default value if the
   * attribute does not exist.
   *
   * <p>
   * This method is equivalent to Python's
   * {@code getattr(obj, key, defaultValue)}.</p>
   *
   * @param key is the name of the attribute to retrieve.
   * @param defaultValue The default value to return if the attribute does not
   * exist.
   * @return the value of the attribute, or {@code defaultValue} if the
   * attribute does not exist.
   */
  @Override
  public PyObject getOrDefault(Object key, PyObject defaultValue)
  {
    if (!(key instanceof CharSequence))
      return defaultValue;
    return builtin.getattrDefault(obj, key, defaultValue);
  }

  /**
   * Sets the value of the specified attribute.
   *
   * <p>
   * This method is equivalent to Python's {@code setattr(obj, key, value)}.</p>
   *
   * @param key is the name of the attribute to set.
   * @param value is the value to associate with the attribute.
   * @return the previous value of the attribute, or {@code null} if no
   * previous value existed.
   */
  @Override
  public PyObject put(PyObject key, PyObject value)
  {
    return builtin.backend.setattrReturn(obj, key, value);
  }

  /**
   * Removes the specified attribute.
   *
   * <p>
   * This method is equivalent to Python's {@code delattr(obj, key)}.</p>
   *
   * @param key is the name of the attribute to remove.
   * @return the removed value, or {@code null} if the attribute did not
   * exist.
   */
  @Override
  public PyObject remove(Object key)
  {
    if (!containsKey(key))
      return null;
    return builtin.backend.delattrReturn(this.obj, key);
  }

  /**
   * Returns the number of attributes listed by {@code dir(obj)}.
   *
   * @return the number of attributes.
   */
  @Override
  public int size()
  {
    return dir().size();
  }

  /**
   * An entry whose value is read from and written to the object on demand.
   */
  private class AttributeEntry implements Entry<PyObject, PyObject>
  {

    private final PyObject key;

    AttributeEntry(PyObject key)
    {
      this.key = key;
    }

    @Override
    public PyObject getKey()
    {
      return key;
    }

    @Override
    public PyObject getValue()
    {
      return get(key);
    }

    @Override
    public PyObject setValue(PyObject value)
    {
      return put(key, value);
    }

    @Override
    public boolean equals(Object o)
    {
      if (!(o instanceof Entry))
        return false;
      Entry<?, ?> e = (Entry<?, ?>) o;
      return key.equals(e.getKey()) && java.util.Objects.equals(getValue(), e.getValue());
    }

    @Override
    public int hashCode()
    {
      PyObject value = getValue();
      return key.hashCode() ^ (value == null ? 0 : value.hashCode());
    }

    @Override
    public String toString()
    {
      return key + "=" + getValue();
    }
  }
}
