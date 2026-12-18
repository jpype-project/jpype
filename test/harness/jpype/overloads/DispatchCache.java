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

/**
 * Overloads split between a class and its subclasses.  Each pair is used
 * by one test, so that the dispatch caches start empty.
 */
public class DispatchCache
{

  public static class StaticBase
  {
    public static String g(Object o)
    {
      return "StaticBase.g(Object)";
    }
  }

  public static class StaticSub extends StaticBase
  {
    public static String g(String s)
    {
      return "StaticSub.g(String)";
    }
  }

  public static class MemberBase
  {
    public String f(Object o)
    {
      return "MemberBase.f(Object)";
    }
  }

  public static class MemberSub extends MemberBase
  {
    public String f(String s)
    {
      return "MemberSub.f(String)";
    }
  }

  public static class Level1
  {
    public static String h(Object o)
    {
      return "Level1.h(Object)";
    }
  }

  public static class Level2 extends Level1
  {
    public static String h(CharSequence s)
    {
      return "Level2.h(CharSequence)";
    }
  }

  public static class Level3 extends Level2
  {
    public static String h(String s)
    {
      return "Level3.h(String)";
    }
  }

  public static class Inherited extends StaticSub
  {
  }
}
