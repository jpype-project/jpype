/* ****************************************************************************
  Licensed under the Apache License, Version 2.0 (the "License");
  you may not use this file except in compliance with the License.
  You may obtain a copy of the License at

       http://www.apache.org/licenses/LICENSE-2.0

  Unless required by applicable law or agreed to in writing, software
  distributed under the License is distributed on an "AS IS" BASIS,
  WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
  See the License for the specific language governing permissions and
  limitations under the License.

  See NOTICE file for details.
**************************************************************************** */
package org.jpype.pickle;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectOutputStream;
import java.util.Arrays;

/**
 *
 * @author Karl Einar Nelson
 */
public class Encoder
{

  ByteArrayOutputStream baos;
  ObjectOutputStream oos;

  public Encoder() throws IOException
  {
    baos = new ByteArrayOutputStream();
    oos = new ObjectOutputStream(baos);
  }

  public byte[] pack(Object obj) throws IOException
  {
    // Bytes not yet packed (the stream header, a reset marker) stay.
    oos.flush();
    int start = baos.size();
    try
    {
      oos.writeObject(obj);
    } catch (IOException | RuntimeException | Error ex)
    {
      // An IOException leaves a record of the failure, which the reader
      // would raise for every later object; any failure leaves part of an
      // object, and handles the reader never saw.  Drop what this call
      // wrote, and send a reset marker with the next object so both sides
      // forget the handles.
      try
      {
        oos.flush();
      } catch (IOException | RuntimeException flushFailed)
      {
        ex.addSuppressed(flushFailed);
      }
      byte[] kept = Arrays.copyOf(baos.toByteArray(), start);
      baos.reset();
      baos.write(kept);
      try
      {
        oos.reset();
      } catch (IOException | RuntimeException resetFailed)
      {
        ex.addSuppressed(resetFailed);
      }
      throw ex;
    }
    oos.flush();
    byte[] out = baos.toByteArray().clone();
    baos.reset();
    return out;
  }

  /**
   * Forget the objects written so far.
   *
   * All the Java objects in one pickle stream share a single
   * ObjectOutputStream, so an object written again is stored as a reference
   * to its first copy. After a reset it is written in full, with its current
   * state. The reset marker goes out with the next packed object, and the
   * Decoder's ObjectInputStream forgets its references when it reads it.
   *
   * @throws IOException if the stream fails.
   */
  public void reset() throws IOException
  {
    oos.reset();
  }
}
