// --- file: python/io/PyIOWriter.java ---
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

import java.io.Writer;
import java.util.Objects;

/**
 * Adapts a {@link PyTextIOBase} to {@link java.io.Writer}, backing
 * {@link PyTextIOBase#asWriter()}.
 *
 * Writes accumulate in an internal buffer (default 8KB chars) and are
 * flushed to a single bulk {@link PyTextIOBase#write(CharSequence)} call
 * when the buffer fills, on {@link #flush()}, or on {@link #close()} — so
 * single-char {@code write(int)} calls (via {@link Writer}'s default
 * {@code write(int)}, which delegates to {@code write(char[], int, int)})
 * and small bulk requests no longer cost one bridge round trip each. A
 * pending write must be flushed (explicitly, or via {@code close()})
 * before its characters are visible to the underlying Python stream. A
 * request at least as large as the buffer flushes what's pending and is
 * written directly.
 *
 * A trailing high surrogate is held back rather than sent, so a surrogate
 * pair split across two writes (or a write and a {@link #flush()}) still
 * reaches Python as one character instead of two lone surrogates. Only
 * {@link #close()} sends a held surrogate that never got its pair.
 */
final class PyIOWriter extends Writer
{

  static final int DEFAULT_BUFFER_SIZE = 8192;

  private final PyTextIOBase stream;
  private final char[] buffer;
  private int count;

  PyIOWriter(PyTextIOBase stream)
  {
    this(stream, DEFAULT_BUFFER_SIZE);
  }

  PyIOWriter(PyTextIOBase stream, int bufferSize)
  {
    this.stream = stream;
    this.buffer = new char[bufferSize];
  }

  /**
   * Sends the buffered characters to Python.
   *
   * @param all if {@code false}, a trailing high surrogate is kept in the
   * buffer to be sent together with its low surrogate.
   */
  private void flushBuffer(boolean all)
  {
    if (count == 0)
      return;
    int n = count;
    if (!all && Character.isHighSurrogate(buffer[n - 1]))
      n--;
    if (n == 0)
      return;
    stream.write(new String(buffer, 0, n));
    if (n < count)
      buffer[0] = buffer[n];
    count -= n;
  }

  @Override
  public void write(char[] cbuf, int off, int len)
  {
    Objects.checkFromIndexSize(off, len, cbuf.length);
    if (len == 0)
      return;
    if (len >= buffer.length)
    {
      // Leaves at most one held high surrogate, which leads this write.
      flushBuffer(false);
      int end = off + len;
      boolean hold = Character.isHighSurrogate(cbuf[end - 1]);
      if (hold)
        end--;
      String text = (count == 0)
              ? new String(cbuf, off, end - off)
              : new StringBuilder(count + end - off)
                      .append(buffer, 0, count).append(cbuf, off, end - off).toString();
      if (!text.isEmpty())
        stream.write(text);
      count = 0;
      if (hold)
        buffer[count++] = cbuf[end];
      return;
    }
    // After a flush at most one held surrogate remains, and len is below
    // the buffer size, so the copy always fits.
    if (count + len > buffer.length)
      flushBuffer(false);
    System.arraycopy(cbuf, off, buffer, count, len);
    count += len;
  }

  @Override
  public void flush()
  {
    flushBuffer(false);
    stream.flush();
  }

  @Override
  public void close()
  {
    flushBuffer(true);
    stream.close();
  }

}
