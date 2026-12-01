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
import java.io.OutputStream;
import org.testng.annotations.Test;
import python.lang.PyTestHarness;

public class PyIOStreamAdapterNGTest extends PyTestHarness
{

  @Test
  public void testInputStreamReadsWholeContent() throws IOException
  {
    PyBytesIO instance = IO.using(context).bytesIO(context.bytesFromHex("68656c6c6f"));

    InputStream in = instance.asInputStream();
    byte[] buf = new byte[5];
    int n = in.read(buf);

    assertEquals(n, 5);
    assertEquals(new String(buf, "UTF-8"), "hello");
    assertEquals(in.read(), -1);
  }

  @Test
  public void testInputStreamSingleByteReads() throws IOException
  {
    PyBytesIO instance = IO.using(context).bytesIO(context.bytesFromHex("616263"));

    InputStream in = instance.asInputStream();

    assertEquals(in.read(), 'a');
    assertEquals(in.read(), 'b');
    assertEquals(in.read(), 'c');
    assertEquals(in.read(), -1);
  }

  @Test
  public void testInputStreamCloseClosesStream() throws IOException
  {
    PyBytesIO instance = IO.using(context).bytesIO();

    instance.asInputStream().close();

    assertTrue(instance.closed());
  }

  @Test
  public void testOutputStreamWriteBulk() throws IOException
  {
    PyBytesIO instance = IO.using(context).bytesIO();

    OutputStream out = instance.asOutputStream();
    out.write("hello".getBytes("UTF-8"));
    out.flush();

    assertEquals(instance.getvalue().decode("utf-8", null).toString(), "hello");
  }

  @Test
  public void testOutputStreamWriteSingleBytes() throws IOException
  {
    PyBytesIO instance = IO.using(context).bytesIO();

    OutputStream out = instance.asOutputStream();
    out.write('a');
    out.write('b');
    out.write('c');
    out.flush();

    assertEquals(instance.getvalue().decode("utf-8", null).toString(), "abc");
  }

  @Test
  public void testOutputStreamFlushAndClose() throws IOException
  {
    PyBytesIO instance = IO.using(context).bytesIO();

    OutputStream out = instance.asOutputStream();
    out.write('x');
    out.flush();
    out.close();

    assertTrue(instance.closed());
  }

  @Test
  public void testRoundTripThroughBothAdapters() throws IOException
  {
    PyBytesIO source = IO.using(context).bytesIO(context.bytesFromHex("74657374"));
    PyBytesIO dest = IO.using(context).bytesIO();

    InputStream in = source.asInputStream();
    OutputStream out = dest.asOutputStream();
    byte[] buf = new byte[4096];
    int n;
    while ((n = in.read(buf)) != -1)
      out.write(buf, 0, n);
    out.flush();

    assertEquals(dest.getvalue().decode("utf-8", null).toString(), "test");
  }

  @Test
  public void testInputStreamBadBoundsThrowWithoutConsuming() throws IOException
  {
    InputStream in = IO.using(context).bytesIO(context.bytesFromHex("616263")).asInputStream();
    byte[] buf = new byte[4];

    assertThrows(IndexOutOfBoundsException.class, () -> in.read(buf, 3, 2));
    assertThrows(IndexOutOfBoundsException.class, () -> in.read(buf, -1, 1));
    assertThrows(IndexOutOfBoundsException.class, () -> in.read(buf, 0, -1));
    assertEquals(in.read(buf, 4, 0), 0);
    assertEquals(in.read(buf, 0, 4), 3);
    assertEquals(new String(buf, 0, 3, java.nio.charset.StandardCharsets.US_ASCII), "abc");
  }

  @Test
  public void testOutputStreamBadBoundsThrow() throws IOException
  {
    OutputStream out = IO.using(context).bytesIO().asOutputStream();

    assertThrows(IndexOutOfBoundsException.class, () -> out.write(new byte[4], 3, 2));
  }
}
