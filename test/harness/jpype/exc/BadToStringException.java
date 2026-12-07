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

/**
 * Exceptions whose toString() throws, for reporting the original exception.
 */
public class BadToStringException extends RuntimeException
{

  @Override
  public String toString()
  {
    throw new IllegalStateException("from toString");
  }

  public static void raise()
  {
    throw new BadToStringException();
  }

  /** An exception whose getMessage(), and so toString(), throws. */
  public static class BadMessage extends RuntimeException
  {

    @Override
    public String getMessage()
    {
      throw new IllegalStateException("from getMessage");
    }

    public static void raise()
    {
      throw new BadMessage();
    }
  }

  /** An exception whose toString() throws another of its kind. */
  public static class Always extends RuntimeException
  {

    @Override
    public String toString()
    {
      throw new Always();
    }

    public static void raise()
    {
      throw new Always();
    }
  }
}
