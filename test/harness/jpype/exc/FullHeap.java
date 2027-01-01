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
package jpype.exc;

import java.util.ArrayList;
import java.util.List;

/**
 * Throws an exception while the Java heap is full.
 */
public class FullHeap
{

  private static final List<Object> held = new ArrayList<>(1000000);
  // Made before the heap is full.  Python has not seen its class yet.
  private static final RuntimeException exception = new UnseenException();

  public static void fill()
  {
    int size = 1 << 20;
    while (size > 0)
    {
      try
      {
        held.add(new byte[size]);
      } catch (OutOfMemoryError ex)
      {
        size /= 2;
      }
    }
  }

  public static void free()
  {
    held.clear();
  }

  public static void throwUnseen(boolean really)
  {
    if (really)
      throw exception;
  }

  public static Object allocate()
  {
    return new byte[1 << 20];
  }
}
