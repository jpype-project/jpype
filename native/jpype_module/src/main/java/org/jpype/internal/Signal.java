// --- file: org/jpype/internal/Signal.java ---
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
package org.jpype.internal;

import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

/**
 * Java wants to make this action nearly impossible.
 *
 * Thus the have warnings against it that cannot be disabled. So we will skin
 * this cat another way.
 */
public class Signal
{

  static long address =0;
  private final NativeContext context;

  Signal(NativeContext context)
  {
    this.context = context;
  }
  
  static Thread main;

  static Object getSignalHandler(Class signalHandlerClazz, int signal) throws ClassNotFoundException
  {
    return Proxy.newProxyInstance(DynamicClassLoader.getSystemClassLoader(), new Class[]
    {
      signalHandlerClazz
    }, (proxy, method, args) ->
    {
      if (address==0)
        return null;
      // Record the signal for Python and wake the main thread.  Both happen
      // in one native call, under the GIL.  The order matters in both
      // directions: if the main thread is blocked in Thread.sleep() or
      // Object.wait() and wakes first, JPJavaError::toPython() can convert
      // the InterruptedException before the signal is recorded and Python
      // sees InterruptedException instead of KeyboardInterrupt; if the signal
      // is recorded and handled first, the interrupt can land on the next,
      // unrelated Java call of the main thread.
      interruptPy(address, signal, main);
      return null;
    });
  }

  void installHandlers()
  {
    try
    {
      if (main!=null)
        return;
      Class<?> Signal = Class.forName("sun.misc.Signal");
      Class<?> SignalHandler = Class.forName("sun.misc.SignalHandler");
      main = Thread.currentThread();
      Method method = Signal.getMethod("handle", Signal, SignalHandler);
      Object intr = Signal.getDeclaredConstructor(String.class).newInstance("INT");
      method.invoke(null, intr, getSignalHandler(SignalHandler, 2));
      Object intrTerm = Signal.getDeclaredConstructor(String.class).newInstance("TERM");
      method.invoke(null, intrTerm, getSignalHandler(SignalHandler, 15));
      address = context.address();
    } catch (InvocationTargetException | IllegalArgumentException | IllegalAccessException | InstantiationException | ClassNotFoundException | NoSuchMethodException | SecurityException ex)
    {
      // If we don't get the signal handler run without it.  (ANDROID)
    }
  }

  native static void interruptPy(long ctx, int signal, Thread main);

  native static void acknowledgePy(long ctx);
}
