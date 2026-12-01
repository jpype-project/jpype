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
package python.collections;

import static org.testng.Assert.*;
import org.testng.annotations.Test;
import python.lang.PyTestHarness;

public class PyDefaultDictNGTest extends PyTestHarness
{

  @Test
  public void testCreateWithoutFactory()
  {
    PyDefaultDict dd = PyCollections.using(context).defaultDict();

    assertNotNull(dd);
    assertTrue(dd.isEmpty());
    assertNull(dd.defaultFactory());
  }

  @Test
  public void testDefaultFactoryAccessor()
  {
    PyDefaultDict dd = PyCollections.using(context).defaultDict(context.eval("int"));

    assertNotNull(dd.defaultFactory());
    assertEquals(dd.defaultFactory().toString(), "<class 'int'>");
  }

  @Test
  public void testInheritedDictOperations()
  {
    PyDefaultDict dd = PyCollections.using(context).defaultDict(context.eval("int"));

    dd.put(context.str("a"), context.$int(5));

    assertEquals(dd.size(), 1);
    assertEquals(dd.get(context.str("a")).toString(), "5");
    assertNull(dd.get(context.str("missing")));
  }
}
