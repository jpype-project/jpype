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
package python.io;

import static org.testng.Assert.*;
import org.testng.annotations.Test;
import python.lang.PyString;
import python.lang.PyTestHarness;

public class PyStringIONGTest extends PyTestHarness
{

  @Test
  public void testCreateEmpty()
  {
    PyStringIO instance = IO.using(context).stringIO();

    assertNotNull(instance);
    assertFalse(instance.closed());
  }

  @Test
  public void testWriteAndGetvalue()
  {
    PyStringIO instance = IO.using(context).stringIO();

    int written = instance.write("hello");

    assertEquals(written, 5);
    PyString value = instance.getvalue();
    assertEquals(value.toString(), "hello");
  }

  @Test
  public void testCreateWithInitialString()
  {
    PyStringIO instance = IO.using(context).stringIO("abc");

    PyString value = instance.getvalue();
    assertEquals(value.toString(), "abc");
  }

  @Test
  public void testReadAll()
  {
    PyStringIO instance = IO.using(context).stringIO("abcdef");

    PyString read = instance.read();

    assertEquals(read.toString(), "abcdef");
  }

  @Test
  public void testReadWithSize()
  {
    PyStringIO instance = IO.using(context).stringIO("abcdef");

    PyString read = instance.read(3);

    assertEquals(read.toString(), "abc");
  }

  @Test
  public void testReadline()
  {
    PyStringIO instance = IO.using(context).stringIO("first\nsecond\n");

    PyString line = instance.readline();

    assertEquals(line.toString(), "first\n");
  }

  @Test
  public void testSeekAndTell()
  {
    PyStringIO instance = IO.using(context).stringIO("abcdef");

    instance.seek(2);

    assertEquals(instance.tell(), 2L);
    assertEquals(instance.read().toString(), "cdef");
  }

  @Test
  public void testClose()
  {
    PyStringIO instance = IO.using(context).stringIO();

    instance.close();

    assertTrue(instance.closed());
  }
}
