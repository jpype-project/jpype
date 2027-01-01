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
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.FutureTask;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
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

  /**
   * Virtual threads (JDK 21 and later) are the one kind of caller for which
   * running Python on the calling thread is unsafe.  The call into Python goes
   * through a native frame, which pins the virtual thread to its carrier for as
   * long as the Python code runs.  A callback that waits for anything another
   * virtual thread has to provide then waits forever when the carriers are all
   * pinned, and every carrier that is waiting for the GIL is one fewer for the
   * code that would release it.  Such a call is therefore made on a platform
   * thread, and the virtual thread parks (and unmounts) until it returns.
   *
   * The price is a thread handoff, and the callback no longer runs on the
   * thread that made the call, so locks and other state bound to that thread
   * are not visible to it.  Set the system property
   * {@code jpype.virtual.handoff} to {@code false} to run the callback
   * on the calling thread as for any other thread.
   */
  private final static Method isVirtual = findIsVirtual();
  private final static boolean handoff = isVirtual != null
          && !"false".equalsIgnoreCase(System.getProperty("jpype.virtual.handoff"));

  // Reflection and not a method handle: invoking a MethodHandle compiles to an
  // invoke-polymorphic instruction, which the Android dexer rejects below API
  // level 26.
  private static Method findIsVirtual()
  {
    try
    {
      return Thread.class.getMethod("isVirtual");
    } catch (ReflectiveOperationException | RuntimeException ex)
    {
      return null;  // Before JDK 21, and on Android.
    }
  }

  /**
   * Handoffs in flight.  The pool has no upper bound, because a bound can be
   * reached by callbacks that all wait for work a parked virtual thread has to
   * produce.  A count is kept so that runaway use is reported instead.
   */
  private final static AtomicInteger inFlight = new AtomicInteger();
  private final static AtomicBoolean warned = new AtomicBoolean();
  private final static int warnAt = Integer.getInteger("jpype.virtual.warn_threads", 1024);
  private final static int max = Integer.getInteger("jpype.virtual.max_threads", 0);

  private static boolean onVirtualThread()
  {
    if (!handoff)
      return false;
    try
    {
      return (Boolean) isVirtual.invoke(Thread.currentThread());
    } catch (Throwable ex)
    {
      return false;
    }
  }

  /**
   * The platform threads that run callbacks for virtual threads.
   *
   * The pool grows as needed, so a callback that blocks never keeps another one
   * from starting, and threads that are idle for a minute exit.
   */
  private static final class Handoff
  {

    static final ThreadGroup group = new ThreadGroup("JPype-proxy");

    static final ExecutorService pool = new ThreadPoolExecutor(0, Integer.MAX_VALUE,
            60L, TimeUnit.SECONDS, new SynchronousQueue<Runnable>(), new ThreadFactory()
    {
      private final AtomicInteger count = new AtomicInteger();

      @Override
      public Thread newThread(Runnable task)
      {
        // The thread is created on behalf of whichever virtual thread happened
        // to need one, so nothing may be inherited from it: not the inheritable
        // thread locals, not the group, and not the context class loader.
        Thread thread = new Thread(group, task, "JPype-proxy-" + count.incrementAndGet(), 0, false);
        thread.setDaemon(true);
        thread.setContextClassLoader(ClassLoader.getSystemClassLoader());
        return thread;
      }
    });
  }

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
    // Proxies must point to the correct class loader.  For most cases the
    // system classloader is find.  But if the class is in a custom classloader
    // we need to use that one instead
    for (Class cls : interfaces)
    {
      ClassLoader icl = cls.getClassLoader();
      if (icl != null && icl != proxy.cl)
        proxy.cl = icl;
    }
    return proxy;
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
    Object result = callHost(method.getName(), returnType, parameterTypes, args);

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

  private Object callHost(final String name, final long returnType,
          final long[] parameterTypes, final Object[] args) throws Throwable
  {
    if (!onVirtualThread())
      return hostInvoke(context.getContext(), name, instance, returnType, parameterTypes, args, missing);

    int count = inFlight.incrementAndGet();
    try
    {
      if (max > 0 && count > max)
        throw new RejectedExecutionException("JPype: more than " + max
                + " Python calls from virtual threads are in flight"
                + " (jpype.virtual.max_threads)");
      if (warnAt > 0 && count >= warnAt && warned.compareAndSet(false, true))
        Logger.getLogger(JPypeProxy.class.getName()).log(Level.WARNING,
                "JPype: " + count + " Python calls from virtual threads are in flight, each on its own platform thread");
      return callOnPool(name, returnType, parameterTypes, args);
    } finally
    {
      inFlight.decrementAndGet();
    }
  }

  private Object callOnPool(final String name, final long returnType,
          final long[] parameterTypes, final Object[] args) throws Throwable
  {
    // The callback sees the context class loader of the caller, as it would
    // on the calling thread (ServiceLoader and similar depend on it).
    final ClassLoader loader = Thread.currentThread().getContextClassLoader();
    FutureTask<Object> task = new FutureTask<>(new Callable<Object>()
    {
      @Override
      public Object call()
      {
        Thread worker = Thread.currentThread();
        ClassLoader previous = worker.getContextClassLoader();
        worker.setContextClassLoader(loader);
        try
        {
          return hostInvoke(context.getContext(), name, instance, returnType, parameterTypes, args, missing);
        } finally
        {
          worker.setContextClassLoader(previous);
        }
      }
    });
    Handoff.pool.execute(task);

    // The callback cannot be abandoned half way, so an interrupt of the
    // waiting thread is kept and restored once the callback has returned.
    boolean interrupted = false;
    try
    {
      while (true)
      {
        try
        {
          return task.get();
        } catch (InterruptedException ex)
        {
          interrupted = true;
        } catch (ExecutionException ex)
        {
          throw ex.getCause();
        }
      }
    } finally
    {
      if (interrupted)
        Thread.currentThread().interrupt();
    }
  }

  private static native Object hostInvoke(long context, String name, long pyObject,
          long returnType, long[] argsTypes, Object[] args, Object bad);
}
