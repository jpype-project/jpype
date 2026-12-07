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

import java.io.IOException;
import java.io.ObjectInputStream;

public class Decoder
{

  ByteBufferInputStream bb;
  ObjectInputStream ois = null;

  private final ClassLoader loader;

  public Decoder() throws IOException
  {
    this(null);
  }

  /**
   * Creates a decoder that finds classes with the given loader, so classes
   * added to JPype's class loader after the JVM started can be read.
   *
   * @param loader the loader, or null for ObjectInputStream's own choice.
   * @throws IOException never.
   */
  public Decoder(ClassLoader loader) throws IOException
  {
    this.loader = loader;
    bb = new ByteBufferInputStream();
  }

  public Object unpack(byte[] data) throws IOException, ClassNotFoundException
  {
    bb.put(data);
    if (ois == null)
      ois = loader == null ? new ObjectInputStream(bb) : new LoaderInputStream(bb, loader);
    return ois.readObject();
  }

  private static final class LoaderInputStream extends ObjectInputStream
  {

    private final ClassLoader loader;

    LoaderInputStream(java.io.InputStream in, ClassLoader loader) throws IOException
    {
      super(in);
      this.loader = loader;
    }

    @Override
    protected Class<?> resolveClass(java.io.ObjectStreamClass desc) throws IOException, ClassNotFoundException
    {
      try
      {
        return Class.forName(desc.getName(), false, loader);
      } catch (ClassNotFoundException ex)
      {
        // Primitive types, and anything only the default lookup finds.
        return super.resolveClass(desc);
      }
    }
  }
}
