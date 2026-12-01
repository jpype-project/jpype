// --- file: python/io/PyLazySpiNGTest.java ---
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
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import org.testng.annotations.BeforeMethod;
import org.testng.annotations.Test;
import python.lang.PyObject;
import python.lang.PyString;
import python.lang.PyTestHarness;

/**
 * Proves the lazy SPI hook fires with no
 * explicit invocation: {@code _io.StringIO} is registered under
 * {@code python.io.PyIOWrapperService#getResources()} with
 * {@code lazy: true}, so nothing on the Java side ever calls
 * {@code IO.using(context).stringIO()} here - a raw Python value built
 * entirely on the Python side is cast straight to {@link PyStringIO}, and
 * the {@code _jpype._cache} probe-miss hook must resolve it on its own the
 * first time it crosses into Java.
 *
 * <p>
 * The interpreter is shared by the whole suite, and any earlier test that
 * passes an {@code _io} object to Java drains the pending registration.
 * Each test therefore re-arms {@code StringIO} as pending first (using the
 * same stash function and resource body as startup) and checks that it is
 * pending, so the lazy path is exercised regardless of test order.</p>
 */
public class PyLazySpiNGTest extends PyTestHarness
{

  private static final String RESOURCE = "/python/io/spi/_io.StringIO.pyspi";

  @BeforeMethod
  public void rearmLazyStringIO() throws IOException
  {
    String text;
    try (InputStream in = PyIOWrapperService.class.getResourceAsStream(RESOURCE))
    {
      assertNotNull(in, "missing resource " + RESOURCE);
      text = new String(in.readAllBytes(), StandardCharsets.UTF_8);
    }
    String body = text.substring(text.indexOf("---\n") + 4);
    String literal = "'" + body.replace("\\", "\\\\").replace("'", "\\'")
            .replace("\n", "\\n").replace("\r", "\\r") + "'";
    context.exec("import _io, _jpype\n"
            + "from jpype import _jbridge\n"
            + "_jpype._concrete.pop(_io.StringIO, None)\n"
            + "_jpype._cache.pop(_io.StringIO, None)\n"
            + "_jbridge._installer_register_lazy_class('_io', 'StringIO', "
            + "'python.io.PyStringIO', " + literal + ")\n");
    assertTrue(isPending(), "StringIO should be pending before the cast");
  }

  private boolean isPending()
  {
    return context.eval("'StringIO' in __import__('_jpype')._lazy_pending.get('_io', {})")
            .toString().equals("True");
  }

  private boolean isResolved()
  {
    return context.eval("__import__('_io').StringIO in __import__('_jpype')._concrete")
            .toString().equals("True");
  }

  @Test
  public void testRawPythonStringIOResolvesLazily()
  {
    PyObject raw = context.eval("__import__('io').StringIO('hello')");

    PyStringIO instance = (PyStringIO) raw;

    assertNotNull(instance);
    assertFalse(isPending(), "the probe-miss hook should drain the pending entry");
    assertTrue(isResolved(), "the probe-miss hook should register StringIO");
    PyString value = instance.getvalue();
    assertEquals(value.toString(), "hello");
  }

  @Test
  public void testLazilyResolvedInstanceBehavesNormally()
  {
    PyStringIO instance = (PyStringIO) context.eval("__import__('io').StringIO('abcdef')");

    assertFalse(isPending(), "the probe-miss hook should drain the pending entry");
    instance.seek(2);

    assertEquals(instance.tell(), 2L);
    assertEquals(instance.read().toString(), "cdef");
  }
}
