// --- file: python/lang/PyIter.java ---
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

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.jpype.MainInterpreter;
import org.jpype.annotation.Bypass;

/**
 * Represents the Python concept of an iterator in Java.
 * <p>
 * This interface provides methods to work with Python-style iterators in a Java
 * environment. It can be converted to a Java {@link java.util.Iterator} by
 * calling {@link #iterator()}.
 * </p>
 *
 * @param <T> the type of elements returned by this iterator.
 */
public interface PyIter<T> extends PyObject
{

  /**
   * Split this iterator into two independent iterators.
   * <p>
   * This uses Python's {@code itertools.tee()}. Both returned iterators yield
   * the remaining elements of this iterator, and advancing one does not
   * affect the other; elements consumed by only one of them are buffered.
   * </p>
   * <p>
   * As in Python, this iterator becomes the shared source of the two results
   * and must not be advanced after the call, or elements will be lost to
   * both copies. Use the returned iterators in its place.
   * </p>
   *
   * <h4>Usage Example:</h4>
   * <pre>
   * PyBuiltIn builtin = ...;
   * PyIter&lt;PyObject&gt; original = builtin.listFromObjects(1, 2, 3).iter();
   * PyTuple pair = original.tee();
   * PyIter&lt;PyObject&gt; first = (PyIter&lt;PyObject&gt;) pair.get(0);
   * PyIter&lt;PyObject&gt; second = (PyIter&lt;PyObject&gt;) pair.get(1);
   *
   * // Use both iterators independently
   * PyObject a = first.next();   // 1
   * PyObject b = second.next();  // 1
   * </pre>
   *
   * @return a {@link PyTuple} holding two independent {@link PyIter}
   * instances over the remaining elements of this iterator.
   */
  PyTuple tee();

  /**
   * Filters the elements of the iterator based on the provided callable
   * function.
   * <p>
   * The callable should return a boolean value indicating whether an element
   * should be included in the filtered iterator.
   * </p>
   *
   * @param callable the {@link PyCallable} object representing the filtering
   * function.
   * @return a new {@link PyIter} containing only the elements that satisfy the
   * filtering condition.
   */
  PyIter<T> filter(PyCallable callable);

  /**
   * Converts the Python iterator into a standard Java
   * {@link java.util.Iterator}.
   * <p>
   * This allows the Python-style iterator to be used in Java's enhanced
   * {@code for} loops and other iteration constructs.
   * </p>
   * <p>
   * <strong>Implementation note:</strong> the implementation uses
   * {@link PyIterator} to wrap the Python iterator. The decision to "tee"
   * (duplicate) the iterator has not been finalized.
   * </p>
   *
   * @return a {@link java.util.Iterator} instance that wraps the Python
   * iterator.
   */
    @Bypass
  default Iterator<T> iterator()
  {
    // It is not clear if we should tee the iterator here or not.
    //   return new PyIterator(backend.tee(this));    
    return new PyIterator<>(this);
  }

  /**
   * Retrieves the next element in the iterator.
   * <p>
   * If there are no more elements, a {@link java.util.NoSuchElementException}
   * is thrown.
   * </p>
   * <p>
   * <strong>Implementation note:</strong> internally, this method calls
   * {@code backend.next(this, Interpreter.stop)} to fetch the next element.
   * If the backend returns the special {@code Interpreter.stop} object, it
   * indicates the end of the iteration.
   * </p>
   *
   * @return the next element in the iterator.
   * @throws NoSuchElementException if the iterator has no more elements.
   */
  @SuppressWarnings("unchecked")
  @Bypass
  default T next()
  {
    PyBuiltIn builtin = builtin();
    PyObject out = builtin.backend.next(this, MainInterpreter.stop);
    if (PyIterator.isStop(builtin, out))
      throw new NoSuchElementException();
    return (T) out;
  }

  /**
   * Retrieves the next element in the iterator, or returns the provided default
   * value if the iterator has no more elements.
   *
   * <p>
   * <strong>Implementation note:</strong> internally, this method calls
   * {@code backend.next(this, defaults)} to fetch the next element.
   * </p>
   *
   * @param defaults the {@link PyObject} to return when the iterator is
   * exhausted.
   * @return the next element in the iterator, or the provided default value if
   * the iterator has no more elements.
   */
    @Bypass
    @SuppressWarnings("unchecked")
  default T next(PyObject defaults)
  {
    return (T) builtin().backend.next(this, defaults);
  }

  /**
   * Retrieves all remaining items from the iterator as a list.
   *
   * This method consumes all remaining items from the iterator and returns them
   * in a PyList, similar to Python's `list(iter(...))`.
   *
   * @return a PyList containing all remaining items.
   */
  PyList toList();

  /**
   * Retrieves all remaining items from the iterator as a set.
   *
   * This method consumes all remaining items from the iterator and returns them
   * in a PySet, similar to Python's `set(iter(...))`.
   *
   * @return a PySet containing all remaining items.
   */
  PySet toSet();

}
