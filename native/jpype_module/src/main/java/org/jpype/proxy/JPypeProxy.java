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
package org.jpype.proxy;

import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodHandles.Lookup;
import java.lang.invoke.MethodType;
import java.lang.reflect.Constructor;
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.jpype.JPypeContext;
import org.jpype.manager.TypeManager;
import org.jpype.ref.JPypeReferenceQueue;

/**
 *
 * @author Karl Einar Nelson
 */
public class JPypeProxy implements InvocationHandler
{

  private final static Constructor<Lookup> constructor;
  private final static JPypeReferenceQueue referenceQueue = JPypeReferenceQueue.getInstance();
  JPypeContext context;
  public long instance;
  public long cleanup;
  Class<?>[] interfaces;
  ClassLoader cl = ClassLoader.getSystemClassLoader();
  public static Object missing = new Object();

  // See following link for Java 8 default access implementation
  //   https://blog.jooq.org/correct-reflective-access-to-interface-default-methods-in-java-8-9-10/
  static
  {
    Constructor<Lookup> c = null;
    if (System.getProperty("java.version").startsWith("1."))
    {
      try
      {
        c = Lookup.class
                .getDeclaredConstructor(Class.class);
        c.setAccessible(true);
      } catch (NoSuchMethodException | SecurityException ex)
      {
        Logger.getLogger(JPypeProxy.class.getName()).log(Level.SEVERE, null, ex);
      }
    }
    constructor = c;
  }

  public static JPypeProxy newProxy(JPypeContext context,
          long instance,
          long cleanup,
          Class<?>[] interfaces)
  {
    JPypeProxy proxy = new JPypeProxy();
    proxy.context = context;
    proxy.instance = instance;
    proxy.interfaces = interfaces;
    proxy.cleanup = cleanup;
    proxy.cl = findLoader(interfaces, proxy.cl);
    return proxy;
  }

  /**
   * Find the class loader to define the proxy class in.
   *
   * Java requires one that finds every interface. That is the loader of one of
   * the interfaces where the others belong to its parents, whatever their
   * order. The loaders of the interfaces go before the system one because a
   * non-public interface can only be implemented in its own loader.
   *
   * @param interfaces are the interfaces of the proxy.
   * @param system is the loader for interfaces that have none of their own.
   * @return the class loader. If none finds every interface it is that of the
   * last interface, and Java reports which one is not visible.
   */
  private static ClassLoader findLoader(Class<?>[] interfaces, ClassLoader system)
  {
    ClassLoader last = null;
    for (Class<?> cls : interfaces)
    {
      ClassLoader icl = cls.getClassLoader();
      if (icl == null || icl == last)
        continue;
      if (findsAll(icl, interfaces))
        return icl;
      last = icl;
    }
    return last == null || findsAll(system, interfaces) ? system : last;
  }

  private static boolean findsAll(ClassLoader loader, Class<?>[] interfaces)
  {
    for (Class<?> cls : interfaces)
    {
      if (cls.getClassLoader() == loader)
        continue;
      try
      {
        if (Class.forName(cls.getName(), false, loader) != cls)
          return false;
      } catch (ClassNotFoundException | LinkageError | RuntimeException ex)
      {
        // A user's loader can throw anything for a name it does not know.
        return false;
      }
    }
    return true;
  }

  public Object newInstance()
  {
    Object out = Proxy.newProxyInstance(cl, interfaces, this);
    referenceQueue.registerRef(out, instance, cleanup);
    return out;
  }

  @Override
  public Object invoke(Object proxy, Method method, Object[] args)
          throws Throwable
  {

    if (context.isShutdown())
      throw new RuntimeException("Proxy called during shutdown");

    // We can save a lot of effort on the C++ side by doing all the
    // type lookup work here.
    TypeManager typeManager = context.getTypeManager();
    long returnType;
    long[] parameterTypes;
    synchronized (typeManager)
    {
      returnType = typeManager.findClass(method.getReturnType());
      Class<?>[] types = method.getParameterTypes();
      parameterTypes = new long[types.length];
      for (int i = 0; i < types.length; ++i)
      {
        parameterTypes[i] = typeManager.findClass(types[i]);
      }
    }

    // Check first to see if Python has implementated it
    Object result = hostInvoke(context.getContext(), method.getName(), instance, returnType, parameterTypes, args, missing);

    // If we get a good result than return it
    if (result != missing)
      return result;

    // If it is a default method in the interface then we have to invoke it using special reflection.
    if (method.isDefault())
    {
      try
      {
        Class<?> cls = method.getDeclaringClass();

        // Java 8
        if (constructor != null)
        {
          return constructor.newInstance(cls)
                  .findSpecial(cls,
                          method.getName(),
                          MethodType.methodType(method.getReturnType(), method.getParameterTypes()),
                          cls)
                  .bindTo(proxy)
                  .invokeWithArguments(args);
        }

        return MethodHandles.lookup()
                .findSpecial(cls,
                        method.getName(),
                        MethodType.methodType(method.getReturnType(), method.getParameterTypes()),
                        cls)
                .bindTo(proxy)
                .invokeWithArguments(args);
      } catch (java.lang.IllegalAccessException ex)
      {
        throw new RuntimeException(ex);
      }
    }

    // Else throw... (this should never happen as proxies are checked when created.)
    throw new NoSuchMethodError(method.getName());
  }

  private static native Object hostInvoke(long context, String name, long pyObject,
          long returnType, long[] argsTypes, Object[] args, Object bad);
}
