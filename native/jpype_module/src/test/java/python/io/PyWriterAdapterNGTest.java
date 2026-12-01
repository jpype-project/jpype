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
import java.io.Writer;
import org.testng.annotations.Test;
import python.lang.PyTestHarness;

public class PyWriterAdapterNGTest extends PyTestHarness
{

  @Test
  public void testWriterWriteBulk() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO();

    Writer out = instance.asWriter();
    out.write("hello");
    out.flush();

    assertEquals(instance.getvalue().toString(), "hello");
  }

  @Test
  public void testWriterWriteSingleChars() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO();

    Writer out = instance.asWriter();
    out.write('a');
    out.write('b');
    out.write('c');
    out.flush();

    assertEquals(instance.getvalue().toString(), "abc");
  }

  @Test
  public void testWriterNonAsciiRoundTrip() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO();

    Writer out = instance.asWriter();
    out.write("café été");
    out.flush();

    assertEquals(instance.getvalue().toString(), "café été");
  }

  @Test
  public void testWriterFlushAndClose() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO();

    Writer out = instance.asWriter();
    out.write('x');
    out.flush();
    out.close();

    assertTrue(instance.closed());
  }

  @Test
  public void testRoundTripThroughBothAdapters() throws IOException
  {
    PyStringIO source = IO.using(context).stringIO("test");
    PyStringIO dest = IO.using(context).stringIO();

    java.io.Reader in = source.asReader();
    Writer out = dest.asWriter();
    char[] buf = new char[4096];
    int n;
    while ((n = in.read(buf)) != -1)
      out.write(buf, 0, n);
    out.flush();

    assertEquals(dest.getvalue().toString(), "test");
  }

  @Test
  public void testWriterSurrogatePairAcrossBufferBoundary() throws IOException
  {
    PyStringIO real = IO.using(context).stringIO();
    Writer out = new PyIOWriter(real, 4);
    String text = "abc\uD83D\uDE00d";
    for (int i = 0; i < text.length(); i++)
      out.write(text.charAt(i));
    out.flush();

    assertEquals(real.getvalue().toString(), text);
    // Python length in code points: a joined pair counts once.
    assertEquals(context.len(real.getvalue()), 5);
  }

  @Test
  public void testWriterSurrogatePairAcrossFlush() throws IOException
  {
    PyStringIO real = IO.using(context).stringIO();
    Writer out = new PyIOWriter(real, 8);
    out.write("a\uD83D");
    out.flush();

    assertEquals(real.getvalue().toString(), "a");

    out.write("\uDE00");
    out.flush();

    assertEquals(real.getvalue().toString(), "a\uD83D\uDE00");
    // Python length in code points: a joined pair counts once.
    assertEquals(context.len(real.getvalue()), 2);
  }

  @Test
  public void testWriterSurrogatePairAcrossLargeWrites() throws IOException
  {
    PyStringIO real = IO.using(context).stringIO();
    Writer out = new PyIOWriter(real, 2);
    out.write("x\uD83D");
    out.write("\uDE00y");
    out.write("\uD83D");
    out.write("\uDE01");
    out.flush();

    assertEquals(real.getvalue().toString(), "x\uD83D\uDE00y\uD83D\uDE01");
    // Python length in code points: a joined pair counts once.
    assertEquals(context.len(real.getvalue()), 4);
  }

  @Test
  public void testWriterBadBoundsThrow() throws IOException
  {
    PyStringIO real = IO.using(context).stringIO();
    Writer out = real.asWriter();
    char[] buf = new char[4];

    assertThrows(IndexOutOfBoundsException.class, () -> out.write(buf, 3, 2));
    assertThrows(IndexOutOfBoundsException.class, () -> out.write(buf, -1, 1));
    out.flush();
    assertEquals(real.getvalue().toString(), "");
  }
}
