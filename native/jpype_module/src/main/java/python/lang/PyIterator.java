// --- file: python/lang/PyIterator.java ---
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

/**
 * Adapts a Python iterator ({@link PyIter}) to Java's {@link Iterator},
 * backing the {@code iterator()} methods of the collection types in this
 * package (e.g. {@link PyAbstractSet#iterator()}). Each element is pulled
 * from Python lazily, one {@link Iterator#next()} call at a time.
 */
public class PyIterator<T> implements Iterator<T>
{

  private final PyBuiltIn builtin;
  private final PyIter<T> iter;
  private T yield;
  private boolean done = false;
  private boolean check = false;

  public PyIterator(PyIter<T> iter)
  {
    this.builtin = iter.builtin();
    this.iter = iter;
  }

  @Override
  @SuppressWarnings("unchecked")
  public boolean hasNext()
  {
    if (done)
      return false;
    if (check)
      return !done;
    check = true;
    if (yield == null)
      yield = (T) builtin.next(iter, MainInterpreter.stop);
    done = isStop(builtin, yield);
    return !done;
  }

  /**
   * Tests whether a value returned by {@code next(iter, stop)} is the
   * end-of-iteration sentinel.
   * <p>
   * Each Python-to-Java round trip allocates a fresh proxy wrapper, so Java
   * reference identity never matches, and {@code equals()} would run the
   * element's Python {@code ==}, which may raise or return a non-bool (numpy
   * arrays, SQL expression objects). The test is Python {@code is} instead,
   * skipped when the proxy classes differ (the sentinel is a plain
   * {@code object()}, so any other type cannot be it).
   *
   * @param builtin the interpreter's builtins.
   * @param value the value returned by {@code next}; null is Python None.
   * @return true if the value is the sentinel.
   */
  static boolean isStop(PyBuiltIn builtin, Object value)
  {
    PyObject stop = MainInterpreter.stop;
    return value != null
            && value.getClass() == stop.getClass()
            && builtin.backend.isSame(value, stop);
  }

  @Override
  public T next() throws NoSuchElementException
  {
    if (!check)
      hasNext();
    if (done)
      throw new NoSuchElementException();
    check = false;
    T result = yield;
    yield = null;
    return result;
  }

}
