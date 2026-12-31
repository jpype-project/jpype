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
package org.jpype.manager;

import java.io.BufferedInputStream;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.util.ArrayList;
import java.util.List;

/**
 * Reads the names of the public inner classes from a class file.
 * <p>
 * Class.getDeclaredClasses() loads all inner classes and fails if one of them
 * can't be loaded.  This loads none.
 */
class InnerClassReader
{

  private static final int ACC_PUBLIC = 1;

  private final DataInputStream in;
  // The text of a Utf8 constant, or the index of the name of a Class constant.
  private Object[] constants;

  private InnerClassReader(InputStream in)
  {
    this.in = new DataInputStream(new BufferedInputStream(in));
  }

  /**
   * Read the inner classes that a class declares.
   *
   * @return the name and the binary name of each inner class in turn, or null if
   * there is no class file to read, as on Android or for a generated class.
   */
  static List<String> read(Class<?> cls)
  {
    String name = cls.getName();
    try (InputStream file = cls.getResourceAsStream(
            name.substring(name.lastIndexOf('.') + 1) + ".class"))
    {
      if (file == null)
        return null;
      return new InnerClassReader(file).read(name.replace('.', '/'));
    } catch (IOException | RuntimeException ex)
    {
      // The file is damaged or the class loader failed.  The error that Java
      // gave for the inner class is of more use.
      return null;
    }
  }

  private List<String> read(String name) throws IOException
  {
    if (in.readInt() != 0xCAFEBABE)
      throw new IOException("Not a class file");
    skip(4); // version
    readConstants();
    skip(2); // access flags
    if (!name.equals(getClassName(in.readUnsignedShort())))
      throw new IOException("Another class");
    skip(2); // super class
    skip(2L * in.readUnsignedShort()); // interfaces
    skipMembers(); // fields
    skipMembers(); // methods

    List<String> out = new ArrayList<>();
    for (int n = in.readUnsignedShort(); n > 0; --n)
    {
      Object attribute = constants[in.readUnsignedShort()];
      long length = in.readInt() & 0xffffffffL;
      if (!"InnerClasses".equals(attribute))
      {
        skip(length);
        continue;
      }
      // This lists all inner classes that the class file mentions.
      for (int i = in.readUnsignedShort(); i > 0; --i)
      {
        String inner = getClassName(in.readUnsignedShort());
        String outer = getClassName(in.readUnsignedShort());
        Object simple = constants[in.readUnsignedShort()];
        int access = in.readUnsignedShort();
        if (simple == null || !name.equals(outer) || (access & ACC_PUBLIC) == 0)
          continue;
        out.add((String) simple);
        out.add(inner.replace('/', '.'));
      }
    }
    return out;
  }

  private void readConstants() throws IOException
  {
    constants = new Object[in.readUnsignedShort()];
    for (int i = 1; i < constants.length; ++i)
    {
      int tag = in.readUnsignedByte();
      switch (tag)
      {
        case 1: // Utf8
          constants[i] = in.readUTF();
          break;
        case 7: // Class
          constants[i] = in.readUnsignedShort();
          break;
        case 8: // String
        case 16: // MethodType
        case 19: // Module
        case 20: // Package
          skip(2);
          break;
        case 15: // MethodHandle
          skip(3);
          break;
        case 3: // Integer
        case 4: // Float
        case 9: // Fieldref
        case 10: // Methodref
        case 11: // InterfaceMethodref
        case 12: // NameAndType
        case 17: // Dynamic
        case 18: // InvokeDynamic
          skip(4);
          break;
        case 5: // Long
        case 6: // Double
          skip(8);
          ++i; // takes two entries
          break;
        default:
          throw new IOException("Unknown constant " + tag);
      }
    }
  }

  private String getClassName(int index)
  {
    return index == 0 ? null : (String) constants[(Integer) constants[index]];
  }

  private void skipMembers() throws IOException
  {
    for (int n = in.readUnsignedShort(); n > 0; --n)
    {
      skip(6); // access flags, name, descriptor
      for (int i = in.readUnsignedShort(); i > 0; --i)
      {
        skip(2); // name
        skip(in.readInt() & 0xffffffffL);
      }
    }
  }

  private void skip(long count) throws IOException
  {
    while (count > 0)
    {
      int n = in.skipBytes((int) Math.min(count, Integer.MAX_VALUE));
      if (n <= 0)
        throw new EOFException();
      count -= n;
    }
  }
}
