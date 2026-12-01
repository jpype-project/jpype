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

import java.util.HashMap;
import java.util.Map;
import static org.testng.Assert.*;
import org.testng.annotations.Test;

public class PyAttributesNGTest extends PyTestHarness
{


  private PyObject newObjectWithAttributes()
  {
    context.exec(
            "class AttrTest:\n"
            + "    pass\n"
            + "obj = AttrTest()\n"
            + "obj.name = 'alice'\n"
            + "obj.value = 42\n");
    return (PyObject) context.eval("obj");
  }

  // Attributes inherited from the type cannot be removed through the
  // instance, so the map cannot be emptied.
  @Test(expectedExceptions = UnsupportedOperationException.class)
  public void testClear()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    attrs.clear();
  }

  @Test
  public void testContainsAttribute()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertTrue(attrs.contains("name"));
    assertFalse(attrs.contains("missing"));
  }

  @Test
  public void testContainsKey()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertTrue(attrs.containsKey(context.str("name")));
    assertFalse(attrs.containsKey(context.str("missing")));
  }

  @Test
  public void testContainsValue()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertTrue(attrs.containsValue(context.str("alice")));
    assertFalse(attrs.containsValue(context.str("nobody")));
  }

  @Test
  public void testSizeReflectsAttributeCount()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    int size = attrs.size();
    assertEquals(size, attrs.dir().size());

    attrs.put(context.str("extra"), context.$int(1));
    assertEquals(attrs.size(), size + 1);
  }

  @Test
  public void testDirContainsKnownAttributes()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    PyList dir = attrs.dir();

    assertNotNull(dir);
    assertTrue(dir.contains(context.str("name")));
  }

  @Test
  public void testEntrySetNotEmpty()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertFalse(attrs.entrySet().isEmpty());
  }

  @Test
  public void testGetExistingAttribute()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    PyObject result = attrs.get("name");

    assertNotNull(result);
    assertEquals(result.toString(), "alice");
  }

  @Test
  public void testGetOrDefaultExistingAttribute()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    PyObject result = attrs.getOrDefault("name", context.str("default"));

    assertEquals(result.toString(), "alice");
  }

  @Test
  public void testGetOrDefaultMissingAttribute()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);
    PyObject defaultValue = context.str("default");

    PyObject result = attrs.getOrDefault("missing", defaultValue);

    assertEquals(result, defaultValue);
  }

  @Test
  public void testKeySetReflectsAttributes()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertTrue(attrs.keySet().toString().contains("name"));
    assertTrue(attrs.keySet().toString().contains("value"));
  }

  @Test
  public void testPutAll()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    Map<PyObject, PyObject> map = new HashMap<>();
    map.put(context.str("x"), context.$int(1));
    map.put(context.str("y"), context.$int(2));

    attrs.putAll(map);

    assertEquals(attrs.get("x").toString(), "1");
    assertEquals(attrs.get("y").toString(), "2");
  }

  @Test
  public void testPutAttribute()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    attrs.put(context.str("city"), context.str("Paris"));

    assertTrue(attrs.contains("city"));
    assertEquals(attrs.get("city").toString(), "Paris");
  }

  @Test
  public void testRemoveAttribute()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    PyObject removed = attrs.remove("name");

    assertNotNull(removed);
    assertEquals(removed.toString(), "alice");
    assertFalse(attrs.contains("name"));
  }

  @Test
  public void testSizeAndIsEmpty()
  {
    context.exec(
            "class EmptyAttrTest:\n"
            + "    pass\n"
            + "emptyObj = EmptyAttrTest()\n");
    PyObject obj = (PyObject) context.eval("emptyObj");
    PyAttributes attrs = new PyAttributes(obj);

    // Attributes inherited from the type, such as __class__, are included.
    assertFalse(attrs.isEmpty());
    assertTrue(attrs.size() > 0);
  }

  @Test
  public void testValuesReflectAttributes()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    String values = attrs.values().toString();
    assertTrue(values.contains("alice"));
    assertTrue(values.contains("42"));
  }

  @Test
  public void testGetMissingReturnsNull()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertNull(attrs.get("missing"));
    assertNull(attrs.get(42));
  }

  @Test
  public void testPutReturnsPreviousValue()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertNull(attrs.put(context.str("fresh"), context.str("first")));
    PyObject previous = attrs.put(context.str("fresh"), context.str("second"));
    assertNotNull(previous);
    assertEquals(previous.toString(), "first");
    assertEquals(attrs.get("fresh").toString(), "second");
  }

  @Test
  public void testRemoveMissingReturnsNull()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    assertNull(attrs.remove("missing"));
  }

  @Test
  public void testKeysAgreeWithLookups()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    // Methods inherited from the type are attributes too.
    assertTrue(attrs.containsKey(context.str("__class__")));
    assertTrue(attrs.keySet().contains(context.str("__class__")));
    assertTrue(attrs.keySet().contains(context.str("name")));
    for (PyObject key : attrs.keySet())
      assertTrue(attrs.containsKey(key), key.toString());
  }

  @Test
  public void testObjectWithSlots()
  {
    context.exec(
            "class SlotsAttrTest:\n"
            + "    __slots__ = ('a',)\n"
            + "slotsObj = SlotsAttrTest()\n"
            + "slotsObj.a = 5\n");
    PyObject obj = (PyObject) context.eval("slotsObj");
    PyAttributes attrs = new PyAttributes(obj);

    assertTrue(attrs.containsKey(context.str("a")));
    assertEquals(attrs.get("a").toString(), "5");
    assertTrue(attrs.keySet().contains(context.str("a")));
    assertTrue(attrs.size() > 0);
    PyObject previous = attrs.put(context.str("a"), context.$int(6));
    assertEquals(previous.toString(), "5");
    assertEquals(attrs.remove("a").toString(), "6");
    assertFalse(attrs.containsKey(context.str("a")));
  }

  @Test
  public void testBuiltinObject()
  {
    PyObject obj = context.listFromObjects(1, 2);
    PyAttributes attrs = new PyAttributes(obj);

    assertTrue(attrs.containsKey(context.str("append")));
    assertNotNull(attrs.get("append"));
    assertTrue(attrs.keySet().contains(context.str("append")));
    assertNull(attrs.get("missing"));
  }

  @Test
  public void testEntrySetIteratorRemove()
  {
    PyObject obj = newObjectWithAttributes();
    PyAttributes attrs = new PyAttributes(obj);

    attrs.entrySet().removeIf(e -> e.getKey().toString().equals("name"));

    assertFalse(attrs.containsKey(context.str("name")));
  }

}
