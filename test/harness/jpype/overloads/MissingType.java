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
package jpype.overloads;

import java.util.List;

/**
 * Two classes for {@link DeclaringType.PartialLoader}. Use them only through
 * that loader, so that there is one class of each name.
 */
public class MissingType
{
  public static class Absent
  {
  }

  public static class Partial
  {
    public String list(List<Absent> v)
    {
      return "Partial.list(List)";
    }
  }

  public static class PartialSub extends Partial
  {
    public String list(Object v)
    {
      return "PartialSub.list(Object)";
    }
  }
}
