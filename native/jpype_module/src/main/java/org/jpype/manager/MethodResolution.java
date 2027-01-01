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
package org.jpype.manager;

import java.lang.reflect.Executable;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.BitSet;
import java.util.HashMap;
import java.util.LinkedList;
import java.util.List;

/**
 * Sort out which methods hide other methods.
 * <p>
 * When resolving method overloads there may be times in which more than one
 * overload applies. JPype requires that the methods appear in order from most
 * to least specific. And each method overload requires a list of methods that
 * are more general. If two or more methods match and one is not more specific
 * than the other.
 *
 * @author nelson85
 */
public class MethodResolution
{

  long ptr = 0;
  boolean covered = false;
  Executable executable;
  List<MethodResolution> children = new ArrayList<>();
  // The same between a static and an instance method in a call on an object.
  List<MethodResolution> objectChildren = new ArrayList<>();
  // The same between variable arity methods in a call without arguments for
  // the array. Both fit exactly then, and the first one in the list is taken.
  List<MethodResolution> emptyChildren = new ArrayList<>();
  private int index = -1;
  // The method takes more than it does in Java source, where a type variable
  // of the class stands for the type that a subclass gives it.
  private boolean erased = false;

  MethodResolution(Executable method)
  {
    this.executable = method;
  }

  private boolean isCovered(boolean all)
  {
    for (MethodResolution ov : this.children)
    {
      if (!ov.covered)
        return false;
    }
    for (MethodResolution ov : this.objectChildren)
    {
      if (all && !ov.covered)
        return false;
    }
    for (MethodResolution ov : this.emptyChildren)
    {
      if (all && !ov.covered)
        return false;
    }
    covered = true;
    return true;
  }

  /**
   * Order methods from least to most specific.
   *
   * @param <T>
   * @param methods
   * @return
   */
  public static <T extends Executable>
          List<MethodResolution> sortMethods(List<T> methods)
  {
    // Create a method resolution for each method
    LinkedList<MethodResolution> unsorted = new LinkedList<>();
    for (T m1 : methods)
    {
      unsorted.add(new MethodResolution(m1));
    }
    for (MethodResolution m1 : unsorted)
    {
      m1.erased = m1.executable instanceof Method
              && TypeManager.isErased(TypeManager.findSource((Method) m1.executable));
    }

    for (MethodResolution m1 : unsorted)
    {
      for (MethodResolution m2 : unsorted)
      {
        if (m1 == m2)
          continue;

        if (isMoreSpecificThan(m1.executable, m2.executable)
                && !isMoreSpecificThan(m2.executable, m1.executable)
                && isComparable(m1, m2))
        {
          m1.children.add(m2);
        }

        if (isStatic(m1.executable) != isStatic(m2.executable)
                && isMoreSpecificOnObject(m1.executable, m2.executable)
                && !isMoreSpecificOnObject(m2.executable, m1.executable)
                && isJavaOrder(m1, m2))
        {
          m1.objectChildren.add(m2);
        }

        if (isMoreSpecificEmpty(m1.executable, m2.executable) && isJavaOrder(m1, m2))
        {
          m1.emptyChildren.add(m2);
        }
      }
    }

    // Execute a graph sort problem so that the most specific are always on the front
    LinkedList<MethodResolution> out = new LinkedList<>();
    int failed = 0;
    while (!unsorted.isEmpty())
    {
      // Remove the first unsorted element
      MethodResolution front = unsorted.pop();
      // Check to see if all dependencies are already ordered.  The order of the
      // children can form a circle with the others.  If no method is left that
      // can go next, then do without them.
      boolean good = front.isCovered(failed <= unsorted.size());

      // If all dependencies are included
      if (good)
      {
        front.covered = true;
        out.add(front);
        failed = 0;
      } else
      {
        unsorted.add(front);
        failed++;
      }
    }
    return out;
  }

  /**
   * Get which overloads are more specific than which others.
   * <p>
   * This belongs to the class the methods are called on, as an inherited
   * method does not know the overloads that a subclass adds.
   *
   * @param overloads is a sorted list, from least to most specific. Methods
   * may have been left out since it was sorted.
   * @return null if there is nothing to choose, or a set of bits. With n
   * overloads numbered from most to least specific, the bit i*n+j is set if i
   * is more specific than j. The next n*n bits do the same between a static
   * and an instance method in a call on an object.
   */
  static long[] getPrecedence(List<MethodResolution> overloads)
  {
    int n = overloads.size();
    if (n < 2)
      return null;
    int i = n;
    for (MethodResolution ov : overloads)
      ov.index = --i;
    BitSet bits = new BitSet(2 * n * n);
    for (MethodResolution ov : overloads)
    {
      for (MethodResolution ch : ov.children)
      {
        // One that was left out of the list has no number.
        if (ch.index >= 0)
          bits.set(ov.index * n + ch.index);
      }
      for (MethodResolution ch : ov.objectChildren)
      {
        if (ch.index >= 0)
          bits.set(n * n + ov.index * n + ch.index);
      }
    }
    return bits.toLongArray();
  }

  /**
   * Check if the first method may go before the second one, if its parameters
   * are more specific.
   * <p>
   * Java never puts a variable arity method before a fixed one, it compares
   * the type that a type variable stands for, and in a call on the class it
   * takes only static methods. isMoreSpecificThan does not know this, so do
   * not let such a method go before one that a subclass or an unrelated type
   * declares.
   */
  private static boolean isComparable(MethodResolution m1, MethodResolution m2)
  {
    return m2.executable.getDeclaringClass().isAssignableFrom(m1.executable.getDeclaringClass())
            || (isStatic(m1.executable) == isStatic(m2.executable) && isJavaOrder(m1, m2));
  }

  private static boolean isJavaOrder(MethodResolution m1, MethodResolution m2)
  {
    return !((m1.executable.isVarArgs() && !m2.executable.isVarArgs())
            || m1.erased || m2.erased);
  }

  private static boolean isStatic(Executable method)
  {
    return Modifier.isStatic(method.getModifiers());
  }

  // Table for primitive rules
  static Class[] of(Class... l)
  {
    return l;
  }
  static HashMap<Class, Class[]> CONVERSION = new HashMap<>();

  
  {
    CONVERSION.put(Byte.TYPE,
            of(Byte.TYPE, Byte.class, Short.TYPE, Short.class,
                    Integer.TYPE, Integer.class, Long.TYPE, Long.class,
                    Float.TYPE, Float.class, Double.TYPE, Double.class));
    CONVERSION.put(Character.TYPE,
            of(Character.TYPE, Character.class, Short.TYPE, Short.class,
                    Integer.TYPE, Integer.class, Long.TYPE, Long.class,
                    Float.TYPE, Float.class, Double.TYPE, Double.class));
    CONVERSION.put(Short.TYPE,
            of(Short.TYPE, Short.class,
                    Integer.TYPE, Integer.class, Long.TYPE, Long.class,
                    Float.TYPE, Float.class, Double.TYPE, Double.class));
    CONVERSION.put(Integer.TYPE,
            of(Integer.TYPE, Integer.class, Long.TYPE, Long.class,
                    Float.TYPE, Float.class, Double.TYPE, Double.class));
    CONVERSION.put(Long.TYPE,
            of(Long.TYPE, Long.class,
                    Float.TYPE, Float.class, Double.TYPE, Double.class));
    CONVERSION.put(Float.TYPE,
            of(Float.TYPE, Float.class, Double.TYPE, Double.class));
    CONVERSION.put(Double.TYPE,
            of(Double.TYPE, Double.class));
    CONVERSION.put(Boolean.TYPE,
            of(Boolean.TYPE, Boolean.class));
  }

  static boolean isAssignableTo(Class c1, Class c2)
  {
    if (!c1.isPrimitive())
      return c2.isAssignableFrom(c1);
    Class[] cl = CONVERSION.get(c1);
    if (cl == null)
      return false;
    for (Class c3 : cl)
      if (c2.equals(c3))
        return true;
    return false;
  }

  /**
   * Determine is a executable is more specific than another.
   * <p>
   * Of two instance methods only the parameters count, as in Java (JLS
   * 15.12.2.5), and not the classes that declare them. A static method is
   * compared with the object as the first parameter of the instance method,
   * as in a call on the class.
   * <p>
   * This is public so that we can debug from within jpype.
   *
   * @param method1
   * @param method2
   * @return
   */
  public static boolean isMoreSpecificThan(Executable method1, Executable method2)
  {
    List<Class<?>> param1 = new ArrayList<>(Arrays.asList(method1.getParameterTypes()));
    List<Class<?>> param2 = new ArrayList<>(Arrays.asList(method2.getParameterTypes()));

    if (isStatic(method1) != isStatic(method2))
    {
      if (!isStatic(method1))
        param1.add(0, method1.getDeclaringClass());
      if (!isStatic(method2))
        param2.add(0, method2.getDeclaringClass());
    }

    return isMoreSpecificThan(method1, param1, method2, param2);
  }

  /**
   * Compare the parameters alone. In a call on an object a static method gets
   * the same arguments as an instance method.
   */
  private static boolean isMoreSpecificOnObject(Executable method1, Executable method2)
  {
    return isMoreSpecificThan(method1, Arrays.asList(method1.getParameterTypes()),
            method2, Arrays.asList(method2.getParameterTypes()));
  }

  /**
   * Compare two methods of variable arity by the primitive type of their
   * arrays. Java does so, but as types int[] and long[] are unrelated.
   */
  private static boolean isMoreSpecificEmpty(Executable method1, Executable method2)
  {
    if (!method1.isVarArgs() || !method2.isVarArgs())
      return false;
    List<Class<?>> param1 = new ArrayList<>(Arrays.asList(method1.getParameterTypes()));
    List<Class<?>> param2 = new ArrayList<>(Arrays.asList(method2.getParameterTypes()));
    Class<?> type1 = param1.remove(param1.size() - 1).getComponentType();
    Class<?> type2 = param2.remove(param2.size() - 1).getComponentType();
    return type1 != type2 && type1.isPrimitive() && type2.isPrimitive()
            && isAssignableTo(type1, type2) && isMoreSpecificThan(param1, param2);
  }

  private static boolean isMoreSpecificThan(Executable method1, List<Class<?>> param1,
          Executable method2, List<Class<?>> param2)
  {
    // Special handling is needed for varargs as it may chop or expand.
    // we have 4 cases for a varargs methods
    //    foo(Arg0, Arg1...) as
    //       foo(Arg0)
    //       foo(Arg0, Arg1)
    //       foo(Arg0, Arg1[])
    //       foo(Arg0, Arg1, Arg1+)
    if (method1.isVarArgs() && method2.isVarArgs())
    {
      return isMoreSpecificThan(param1, param2);
    }

    if (method1.isVarArgs())
    {
      int n1 = param1.size();
      int n2 = param2.size();

      // Last element is an array
      Class<?> cls = param1.get(n1 - 1);
      Class<?> cls2 = cls.getComponentType();

      // Less arguments, chop the list 
      if (n1 - 1 == n2)
      {
        return false;
      }

      // Same arguments
      if (n1 == n2)
      {
        List<Class<?>> q = new ArrayList<>(param1);
        q.set(n1 - 1, cls2);

        // Check both ways
        boolean isMoreSpecific = isMoreSpecificThan(param1, param2) || isMoreSpecificThan(q, param2);

        // If the varargs array is of the single-variable's type (or they are primitive-equivalent),
        // the single-variable signature should win specificity
        Class<?> svCls = param2.get(n2 - 1);
        return isMoreSpecific && !(isAssignableTo(cls2, svCls) && isAssignableTo(svCls, cls2));
      }

      // More arguments
      if (n1 < n2)
      {
        return false;
      }
    }
    
    if (method2.isVarArgs())
    {
      int n1 = param1.size();
      int n2 = param2.size();

      // Last element is an array
      Class<?> cls = param2.get(n2 - 1);
      Class<?> cls2 = cls.getComponentType();

      // Case 1: Fixed method has fewer params
      if (n1 < n2 - 1)
        return false;

      // Case 2: Fixed method has exactly minimum params (excluding varargs)
      if (n1 == n2 - 1)
        return isMoreSpecificThan(param1, param2.subList(0, n1));

      // Case 3: Same number of params
      if (n1 == n2)
      {
        // Compare all fixed params except last
        for (int i = 0; i < n1 - 1; ++i)
        {
          if (!isAssignableTo(param1.get(i), param2.get(i)))
            return false;
        }

        Class<?> lastFixed = param1.get(n1 - 1);

        // The fixed method is more specific if its last parameter
        // is assignable to the varargs component type
        // This means foo(String, String) is more specific than foo(String, String...)
        boolean canMatchExpanded = isAssignableTo(lastFixed, cls2);

        // Also check if it can match as array: foo(String, String[]) vs foo(String, String...)
        boolean canMatchArray = isAssignableTo(lastFixed, cls);

        // Fixed method is more specific if it can match either way
        return canMatchExpanded || canMatchArray;
      }

      // Case 4: Fixed method has more params.
      //
      // Cases 1-3 above are an exhaustive, mutually exclusive partition of
      // all (n1, n2) pairs (n1 < n2-1, n1 == n2-1, n1 == n2) and each
      // returns unconditionally, so n1 > n2 is the only possibility left
      // by the time we get here (CodeQL flagged the old redundant guard;
      // verified unconditionally true via an instrumented torture test -
      // see TestVarArgsHierarchy.java / VarArgsHierarchyTestCase - before
      // removing it).

      // Check fixed params up to varargs position
      for (int i = 0; i < n2 - 1; ++i)
      {
        if (!isAssignableTo(param1.get(i), param2.get(i)))
          return false;
      }

      // All remaining fixed params must be assignable to component type
      for (int i = n2 - 1; i < n1; ++i)
      {
        if (!isAssignableTo(param1.get(i), cls2))
          return false;
      }

      return true;
    }
 
    return isMoreSpecificThan(param1, param2);
  }

  public static boolean isMoreSpecificThan(List<Class<?>> param1, List<Class<?>> param2)
  {
    if (param1.size() != param2.size())
      return false;

    for (int i = 0; i < param1.size(); ++i)
    {
      if (!isAssignableTo(param1.get(i), param2.get(i)))
        return false;
    }
    return true;
  }
}
