// --- file: python/io/PyIOReader.java ---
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

import java.io.Reader;
import java.util.Objects;

/**
 * Adapts a {@link PyTextIOBase} to {@link java.io.Reader}, backing
 * {@link PyTextIOBase#asReader()}.
 *
 * Lets a {@code python.io} text object stand in wherever Java code expects a
 * real {@code Reader}. Reads are served out of the text returned by the
 * last bulk {@link PyTextIOBase#read(int)} call, which asks for at least
 * the buffer size (default 8K) characters, so single-char {@code read()}
 * calls (via {@link Reader}'s default {@code read()}, which delegates to
 * {@code read(char[], int, int)}) and small bulk requests do not cost one
 * bridge round trip each; a request at least as large as the buffer is
 * served by a single call sized to the request.
 *
 * Python counts string length in code points while Java counts UTF-16
 * units, so a chunk holding non-BMP characters can be longer than the
 * number of characters requested. The undelivered remainder is kept and
 * returned by the following calls.
 */
final class PyIOReader extends Reader
{

  static final int DEFAULT_BUFFER_SIZE = 8192;

  private final PyTextIOBase stream;
  private final int bufferSize;
  private String pending = "";
  private int pos;

  PyIOReader(PyTextIOBase stream)
  {
    this(stream, DEFAULT_BUFFER_SIZE);
  }

  PyIOReader(PyTextIOBase stream, int bufferSize)
  {
    this.stream = stream;
    this.bufferSize = bufferSize;
  }

  @Override
  public int read(char[] cbuf, int off, int len)
  {
    Objects.checkFromIndexSize(off, len, cbuf.length);
    if (len == 0)
      return 0;
    if (pos >= pending.length())
    {
      String chunk = stream.read(Math.max(len, bufferSize)).toString();
      if (chunk.isEmpty())
        return -1;
      pending = chunk;
      pos = 0;
    }
    int n = Math.min(len, pending.length() - pos);
    pending.getChars(pos, pos + n, cbuf, off);
    pos += n;
    return n;
  }

  @Override
  public void close()
  {
    stream.close();
  }

}
