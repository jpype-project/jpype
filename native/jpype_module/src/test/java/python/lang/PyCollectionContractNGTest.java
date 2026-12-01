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
import java.util.Arrays;
import java.util.Collections;
import java.util.Iterator;
import java.util.Map;
import java.util.NoSuchElementException;
import java.util.Set;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

/**
 * Java collection and iterator contracts of the python.lang wrappers:
 * iteration termination, None elements, tee, self-insertion, entry-set
 * membership, frozenset as a read-only Set, and bulk membership with
 * unhashable elements.
 */
public class PyCollectionContractNGTest extends PyTestHarness
{

  /**
   * A list whose elements raise from {@code ==}, so any equality test against
   * the end-of-iteration sentinel fails loudly.
   */
  private PyList listWithRaisingEq()
  {
    context.exec(
            "class _RaisingEq:\n"
            + "    def __eq__(self, other): raise RuntimeError('__eq__ called')\n"
            + "    __hash__ = object.__hash__\n"
            + "_raising_list = [_RaisingEq(), _RaisingEq(), _RaisingEq()]\n");
    return (PyList) context.eval("_raising_list");
  }

  @Test
  public void testIteratorDoesNotCallElementEq()
  {
    PyList list = listWithRaisingEq();
    int count = 0;
    for (PyObject o : list)
      count++;
    assertEquals(count, 3);
  }

  @Test
  public void testIterNextDoesNotCallElementEq()
  {
    PyIter<PyObject> it = listWithRaisingEq().iter();
    it.next();
    it.next();
    it.next();
    assertThrows(NoSuchElementException.class, it::next);
  }

  @Test
  public void testIterNextReturnsNullForNone()
  {
    PyIter<PyObject> it = ((PyList) context.eval("[None, 1]")).iter();
    assertNull(it.next());
    assertEquals(it.next().toString(), "1");
    assertThrows(NoSuchElementException.class, it::next);
  }

  @Test
  public void testIteratorYieldsNone()
  {
    PyList list = (PyList) context.eval("[1, None, 2]");
    Iterator<PyObject> it = list.iterator();
    assertEquals(it.next().toString(), "1");
    assertTrue(it.hasNext());
    assertNull(it.next());
    assertEquals(it.next().toString(), "2");
    assertFalse(it.hasNext());
  }

  @Test
  public void testIterToSet()
  {
    PySet set = ((PyList) context.eval("[1, 1, 2]")).iter().toSet();
    assertEquals(set.size(), 2);
    assertTrue(set.contains(context.eval("2")));
  }

  @Test
  @SuppressWarnings("unchecked")
  public void testTeeGivesIndependentIterators()
  {
    PyIter<PyObject> original = context.listFromObjects(1, 2, 3).iter();
    PyTuple pair = original.tee();
    assertEquals(pair.size(), 2);
    PyIter<PyObject> first = (PyIter<PyObject>) pair.get(0);
    PyIter<PyObject> second = (PyIter<PyObject>) pair.get(1);
    assertEquals(first.next().toString(), "1");
    assertEquals(first.next().toString(), "2");
    assertEquals(second.next().toString(), "1");
    assertEquals(first.next().toString(), "3");
    assertEquals(second.next().toString(), "2");
    assertEquals(second.next().toString(), "3");
    assertThrows(NoSuchElementException.class, first::next);
    assertThrows(NoSuchElementException.class, second::next);
  }

  @Test(timeOut = 10000)
  public void testListAddAllSelfAtIndex()
  {
    PyList list = context.listFromObjects("a", "b");
    assertTrue(list.addAll(1, list));
    assertEquals(list.toString(), "['a', 'a', 'b', 'b']");
  }

  private PyMapping<PyObject, PyObject> customMapping()
  {
    context.exec(
            "import _jpype, jpype, collections.abc\n"
            + "class _EntryMap(collections.abc.Mapping):\n"
            + "    def __init__(self): self._d = {'a': 1, 'b': 2, 'c': 3}\n"
            + "    def __getitem__(self, k): return self._d[k]\n"
            + "    def __setitem__(self, k, v): self._d[k] = v\n"
            + "    def __delitem__(self, k): del self._d[k]\n"
            + "    def __iter__(self): return iter(self._d)\n"
            + "    def __len__(self): return len(self._d)\n"
            + "    def clear(self): self._d.clear()\n"
            + "_entry_map = _jpype.pyobject(jpype.JClass('python.lang.PyMapping'), _EntryMap())\n");
    @SuppressWarnings("unchecked")
    PyMapping<PyObject, PyObject> map = (PyMapping<PyObject, PyObject>) context.eval("_entry_map");
    return map;
  }

  private Map.Entry<PyObject, PyObject> entry(String key, String value)
  {
    return new AbstractMap.SimpleEntry<>(context.str(key), context.eval(value));
  }

  @Test
  public void testEntrySetContains()
  {
    Set<Map.Entry<PyObject, PyObject>> entries = customMapping().entrySet();
    assertTrue(entries.contains(entry("a", "1")));
    assertFalse(entries.contains(entry("a", "2")));
    assertFalse(entries.contains(entry("z", "1")));
    assertFalse(entries.contains("a"));
    assertTrue(entries.containsAll(Arrays.asList(entry("a", "1"), entry("b", "2"))));
    assertFalse(entries.containsAll(Arrays.asList(entry("a", "1"), entry("b", "3"))));
  }

  @Test
  public void testEntrySetRemove()
  {
    PyMapping<PyObject, PyObject> map = customMapping();
    Set<Map.Entry<PyObject, PyObject>> entries = map.entrySet();
    assertFalse(entries.remove(entry("a", "2")));
    assertTrue(map.containsKey(context.str("a")));
    assertTrue(entries.remove(entry("a", "1")));
    assertFalse(map.containsKey(context.str("a")));
    assertFalse(entries.remove(entry("a", "1")));

    assertTrue(entries.removeAll(Arrays.asList(entry("b", "2"), entry("c", "9"))));
    assertEquals(map.size(), 1);
    assertTrue(map.containsKey(context.str("c")));
    assertFalse(entries.removeAll(Collections.singletonList(entry("c", "9"))));
  }

  @Test
  public void testEntrySetRemoveAllSelf()
  {
    PyMapping<PyObject, PyObject> map = customMapping();
    Set<Map.Entry<PyObject, PyObject>> entries = map.entrySet();
    assertTrue(entries.removeAll(entries));
    assertTrue(map.isEmpty());
  }

  @Test
  public void testFrozenSetQueries()
  {
    PyFrozenSet empty = (PyFrozenSet) context.eval("frozenset()");
    PyFrozenSet fs = (PyFrozenSet) context.eval("frozenset([1, 2, 3])");
    assertTrue(empty.isEmpty());
    assertFalse(fs.isEmpty());
    assertTrue(fs.containsAll(Arrays.asList(context.eval("1"), context.eval("3"))));
    assertFalse(fs.containsAll(Arrays.asList(context.eval("1"), context.eval("4"))));
  }

  @Test
  public void testFrozenSetMutatorsUnsupported()
  {
    PyFrozenSet fs = (PyFrozenSet) context.eval("frozenset([1, 2, 3])");
    PyObject one = context.eval("1");
    assertThrows(UnsupportedOperationException.class, () -> fs.add(one));
    assertThrows(UnsupportedOperationException.class, () -> fs.addAll(Arrays.asList(one)));
    assertThrows(UnsupportedOperationException.class, () -> fs.remove(one));
    assertThrows(UnsupportedOperationException.class, () -> fs.removeAll(Arrays.asList(one)));
    assertThrows(UnsupportedOperationException.class, () -> fs.retainAll(Arrays.asList(one)));
    assertThrows(UnsupportedOperationException.class, fs::clear);
    assertEquals(fs.size(), 3);
  }

  @Test
  public void testListContainsAllUnhashable()
  {
    PyList list = (PyList) context.eval("[[1], [2], 3]");
    assertTrue(list.containsAll((PyList) context.eval("[[1], 3]")));
    assertFalse(list.containsAll((PyList) context.eval("[[1], [4]]")));
    assertTrue(list.containsAll((PyList) context.eval("[3]")));
    assertFalse(((PyList) context.eval("[1, 2]")).containsAll((PyList) context.eval("[[1]]")));
  }

  @Test
  public void testTupleContainsAllUnhashable()
  {
    PyTuple tuple = (PyTuple) context.eval("([1], {'k': 2}, 3)");
    assertTrue(tuple.containsAll((PyList) context.eval("[{'k': 2}, 3]")));
    assertFalse(tuple.containsAll((PyList) context.eval("[[2]]")));
  }

  @Test
  public void testListRemoveAllRetainAllUnhashable()
  {
    PyList list = (PyList) context.eval("[[1], [2], 3, 4]");
    assertTrue(list.removeAll((PyList) context.eval("[[2], 4]")));
    assertEquals(list.toString(), "[[1], 3]");

    list = (PyList) context.eval("[[1], [2], 3, 4]");
    assertTrue(list.retainAll((PyList) context.eval("[[2], 4]")));
    assertEquals(list.toString(), "[[2], 4]");

    // Hashable argument, unhashable elements in the list.
    list = (PyList) context.eval("[[1], 3, 4]");
    assertTrue(list.removeAll((PyList) context.eval("[3]")));
    assertEquals(list.toString(), "[[1], 4]");
    assertFalse(list.retainAll((PyList) context.eval("[[1], 4]")));
  }
}
