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
package jpype.array;

// One overload per primitive array type, each reporting which was chosen
// and the elements it received, for matching Python buffers (#1645).
public class BufferOverloads
{
  public static String take(boolean[] a)
  {
    return "boolean" + java.util.Arrays.toString(a);
  }

  public static String take(byte[] a)
  {
    return "byte" + java.util.Arrays.toString(a);
  }

  public static String take(char[] a)
  {
    int[] v = new int[a.length];
    for (int i = 0; i < a.length; i++)
      v[i] = a[i];
    return "char" + java.util.Arrays.toString(v);
  }

  public static String take(short[] a)
  {
    return "short" + java.util.Arrays.toString(a);
  }

  public static String take(int[] a)
  {
    return "int" + java.util.Arrays.toString(a);
  }

  public static String take(long[] a)
  {
    return "long" + java.util.Arrays.toString(a);
  }

  public static String take(float[] a)
  {
    return "float" + java.util.Arrays.toString(a);
  }

  public static String take(double[] a)
  {
    return "double" + java.util.Arrays.toString(a);
  }

  // Two overloads without an exact match for a bytearray.
  public static String pair(short[] a)
  {
    return "short";
  }

  public static String pair(double[] a)
  {
    return "double";
  }
}
