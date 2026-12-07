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

  public static Class<?> load() throws Exception
  {
    URL where = MissingDependency.class.getProtectionDomain().getCodeSource().getLocation();
    ClassLoader loader = new URLClassLoader(new URL[]
    {
      where
    }, null)  // the bootstrap loader; getPlatformClassLoader is not on Android
    {
      @Override
      protected Class<?> loadClass(String name, boolean resolve) throws ClassNotFoundException
      {
        if (name.equals(Missing.class.getName()))
          throw new ClassNotFoundException(name);
        return super.loadClass(name, resolve);
      }
    };
    return Class.forName(Needs.class.getName(), false, loader);
  }
}
