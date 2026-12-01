/*
 *  Licensed under the Apache License, Version 2.0 (the "License"); you may not
 *  use this file except in compliance with the License. You may obtain a copy of
 *  the License at
 * 
 *  http://www.apache.org/licenses/LICENSE-2.0
 * 
 *  Unless required by applicable law or agreed to in writing, software
 *  distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
 *  WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
 *  License for the specific language governing permissions and limitations under
 *  the License.
 * 
 *  See NOTICE file for details.
 */
package org.jpype.internal;

import org.jpype.Reflector;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;

/**
 * Implementation of {@link Reflector} loaded during bootstrapping.
 *
 * Due to restrictions in the Java module system the reflector must be loaded
 * in the unnamed module by a dedicated class loader, so this class must not
 * appear in the jar as an ordinary class. Instead it is compiled into
 * {@code META-INF/versions/0}, as if it were a class for Java version 0, where
 * the normal class path never finds it. During startup JPype fetches the class
 * from the jar and loads it with the required access privileges.
 */
public class Reflector0 implements Reflector
{

  public Reflector0()
  {
  }

  /**
   * Call a method using reflection.
   *
   * This method creates a stackframe so that caller sensitive methods will
   * execute properly.
   *
   * @param method is the method to call.
   * @param obj is the object to operate on, it will be null if the method is
   * static.
   * @param args the arguments to method.
   * @return the object that results from the invocation.
   * @throws java.lang.Throwable throws whatever type the called method
   * produces.
   */
  @Override
  public Object callMethod(Method method, Object obj, Object[] args)
          throws Throwable
  {
    try
    {
      return method.invoke(obj, args);
    } catch (InvocationTargetException ex)
    {
      throw ex.getCause();
    }
  }
}
