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
package jpype.classloader;

import java.net.URL;
import java.net.URLClassLoader;

/**
 * Loads a class whose private method names a class its loader cannot find,
 * so reflecting on its members fails with NoClassDefFoundError.
 */
public class MissingDependency
{

  public static class Missing
  {
  }

  public static class Needs
  {

    public Needs()
    {
    }

    public int ok()
    {
      return 1;
    }

    private void needs(Missing m)
    {
    }
  }

  /**
   * A loader that refuses to find Missing until told otherwise.
   */
  public static class Loader extends URLClassLoader
  {

    public volatile boolean refuse = true;

    public Loader(URL where)
    {
      // the bootstrap loader; getPlatformClassLoader is not on Android
      super(new URL[]
      {
        where
      }, null);
    }

    @Override
    protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException
    {
      if (refuse && name.equals(Missing.class.getName()))
        throw new ClassNotFoundException(name);
      return super.loadClass(name, resolve);
    }
  }

  public static Loader newLoader() throws Exception
  {
    URL where = MissingDependency.class.getProtectionDomain().getCodeSource().getLocation();
    return new Loader(where);
  }

  public static Class<?> needs(Loader loader) throws Exception
  {
    return Class.forName(Needs.class.getName(), false, loader);
  }

  public static Class<?> late(Loader loader) throws Exception
  {
    return Class.forName(LateDependency.class.getName(), false, loader);
  }

  public static Class<?> load() throws Exception
  {
    return needs(newLoader());
  }
}
