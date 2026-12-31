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
package jpype.proxy;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

/**
 * Java proxies whose handler records the Method it receives.
 */
public class JavaProxies
{

  public interface Wide
  {
    Object get();
  }

  public interface Narrow
  {
    String get();
  }

  public interface Base
  {
    Object get();
  }

  public interface Derived extends Base
  {
    @Override
    String get();
  }

  /** Static methods with the signatures of Narrow.get() and Hidden.hidden(). */
  public interface StaticGet
  {
    static String get()
    {
      return "static";
    }

    static int hidden(int v)
    {
      return -1;
    }
  }

  interface Hidden
  {
    int hidden(int v);
  }

  public static final StringBuilder log = new StringBuilder();

  static final InvocationHandler handler = (proxy, method, args) ->
  {
    log.append(method.getDeclaringClass().getSimpleName())
            .append('.').append(method.getName())
            .append('/').append(method.getReturnType().getSimpleName());
    if (method.getReturnType() == int.class)
      return ((Integer) args[0]) + 1;
    return "value";
  };

  public static Object create(Class<?>... interfaces)
  {
    log.setLength(0);
    return Proxy.newProxyInstance(JavaProxies.class.getClassLoader(), interfaces, handler);
  }

  public static Object hidden()
  {
    return create(Hidden.class);
  }

  public static Object staticAndHidden()
  {
    return create(StaticGet.class, Hidden.class);
  }

  /** What a Java call through Narrow passes to the handler. */
  public static String viaNarrow(Object proxy)
  {
    log.setLength(0);
    ((Narrow) proxy).get();
    return take();
  }

  /** What a Java call through Wide passes to the handler. */
  public static String viaWide(Object proxy)
  {
    log.setLength(0);
    ((Wide) proxy).get();
    return take();
  }

  public static String take()
  {
    String out = log.toString();
    log.setLength(0);
    return out;
  }
}
