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
import java.io.Reader;
import org.testng.annotations.Test;
import python.lang.PyTestHarness;

public class PyReaderAdapterNGTest extends PyTestHarness
{

  @Test
  public void testReaderReadsWholeContent() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO("hello");

    Reader in = instance.asReader();
    char[] buf = new char[5];
    int n = in.read(buf);

    assertEquals(n, 5);
    assertEquals(new String(buf), "hello");
    assertEquals(in.read(), -1);
  }

  @Test
  public void testReaderSingleCharReads() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO("abc");

    Reader in = instance.asReader();

    assertEquals(in.read(), 'a');
    assertEquals(in.read(), 'b');
    assertEquals(in.read(), 'c');
    assertEquals(in.read(), -1);
  }

  @Test
  public void testReaderNonAsciiRoundTrip() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO("café été");

    Reader in = instance.asReader();
    char[] buf = new char[16];
    int n = in.read(buf);

    assertEquals(new String(buf, 0, n), "café été");
  }

  @Test
  public void testReaderCloseClosesStream() throws IOException
  {
    PyStringIO instance = IO.using(context).stringIO();

    instance.asReader().close();

    assertTrue(instance.closed());
  }

  private static String readAll(Reader in) throws IOException
  {
    StringBuilder sb = new StringBuilder();
    char[] buf = new char[3];
    int n;
    while ((n = in.read(buf, 0, buf.length)) != -1)
      sb.append(buf, 0, n);
    return sb.toString();
  }

  @Test
  public void testReaderNonBmpBulkRead() throws IOException
  {
    String text = "\uD83D\uDE00ab";
    Reader in = IO.using(context).stringIO(text).asReader();
    char[] buf = new char[16];
    int n = in.read(buf);

    assertEquals(new String(buf, 0, n), text);
    assertEquals(in.read(), -1);
  }

  @Test
  public void testReaderNonBmpThroughSmallBuffer() throws IOException
  {
    String text = "x\uD83D\uDE00\uD83D\uDE01yz\uD83D\uDE02";
    assertEquals(readAll(new PyIOReader(IO.using(context).stringIO(text), 1)), text);
    assertEquals(readAll(new PyIOReader(IO.using(context).stringIO(text), 2)), text);
  }

  @Test
  public void testReaderNonBmpLargeRead() throws IOException
  {
    String text = "\uD83D\uDE00\uD83D\uDE01\uD83D\uDE02\uD83D\uDE03";
    Reader in = new PyIOReader(IO.using(context).stringIO(text), 4);
    char[] buf = new char[4];
    StringBuilder sb = new StringBuilder();
    int n;
    while ((n = in.read(buf, 0, buf.length)) != -1)
      sb.append(buf, 0, n);

    assertEquals(sb.toString(), text);
  }

  @Test
  public void testReaderBadBoundsThrowWithoutConsuming() throws IOException
  {
    Reader in = IO.using(context).stringIO("abc").asReader();
    char[] buf = new char[4];

    assertThrows(IndexOutOfBoundsException.class, () -> in.read(buf, 3, 2));
    assertThrows(IndexOutOfBoundsException.class, () -> in.read(buf, -1, 1));
    assertThrows(IndexOutOfBoundsException.class, () -> in.read(buf, 0, -1));
    assertEquals(in.read(buf, 4, 0), 0);
    assertEquals(readAll(in), "abc");
  }
}
