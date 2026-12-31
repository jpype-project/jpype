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

import java.io.Serializable;
import java.lang.annotation.Annotation;
import java.lang.reflect.Array;
import java.lang.reflect.Constructor;
import java.lang.reflect.Executable;
import java.lang.reflect.Field;
import java.lang.reflect.Member;
import java.lang.reflect.Method;
import java.lang.reflect.Modifier;
import java.lang.reflect.Proxy;
import java.util.ArrayList;
import java.util.Arrays;
import java.nio.Buffer;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedList;
import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.concurrent.ConcurrentHashMap;
import org.jpype.JPypeContext;
import org.jpype.JPypeUtilities;
import org.jpype.proxy.JPypeProxy;

/**
 * The list of the Java classes that JPype knows, with their C++ resources.
 * <p>
 * Reflection on a class can call its class loader, which may be user code that
 * waits for another thread. So the monitor of this object is never held while
 * a class is examined. Each step first reads what it needs with no lock and
 * keeps it, then takes the monitor to check that no other thread was faster,
 * to define the C++ resources and to store them. The factory methods called
 * at that point run no other Java code and do not need the GIL.
 */
public class TypeManager
{

  public long context = 0;
  public boolean isStarted = false;
  public volatile boolean isShutdown = false;
  // Read without the monitor, changed only with it.
  public final ConcurrentHashMap<Class, ClassDescriptor> classMap = new ConcurrentHashMap<>();
  public TypeFactory typeFactory = null;
  public TypeAudit audit = null;
  private ClassDescriptor java_lang_Object;
  // For reasons that are less than clear, this object cannot be created
  // during shutdown
  private Destroyer destroyer = new Destroyer();

  public TypeManager()
  {
  }

  public TypeManager(long context, TypeFactory typeFactory)
  {
    this.context = context;
    this.typeFactory = typeFactory;
  }

//<editor-fold desc="interface">
  public void init()
  {
    try
    {
      synchronized (this)
      {
        if (isStarted)
          throw new RuntimeException("Cannot be restarted");
        isStarted = true;
        isShutdown = false;
      }

      // Create the required minimum classes
      this.java_lang_Object = createClass(Object.class, true);

      // Note that order is very important when creating these initial wrapper
      // types. If something inherits from another type then the super class
      // will be created without the special flag and the type system won't
      // be able to handle the duplicate type properly.
      Class[] cls =
      {
        Class.class, Number.class, CharSequence.class, Throwable.class,
        Void.class, Boolean.class, Byte.class, Character.class,
        Short.class, Integer.class, Long.class, Float.class, Double.class,
        String.class, JPypeProxy.class,
        Method.class, Field.class
      };
      for (Class c : cls)
      {
        createClass(c, true);
      }

      // Create the primitive types
      // Link boxed and primitive types so that the wrappers can find them.
      createPrimitive("void", Void.TYPE, Void.class);
      createPrimitive("boolean", Boolean.TYPE, Boolean.class);
      createPrimitive("byte", Byte.TYPE, Byte.class);
      createPrimitive("char", Character.TYPE, Character.class);
      createPrimitive("short", Short.TYPE, Short.class);
      createPrimitive("int", Integer.TYPE, Integer.class);
      createPrimitive("long", Long.TYPE, Long.class);
      createPrimitive("float", Float.TYPE, Float.class);
      createPrimitive("double", Double.TYPE, Double.class);
    } catch (Throwable ex)
    {
      // We can't get debugging information at this point in the process.
      ex.printStackTrace();
      throw ex;
    }
  }

  /**
   * Find the wrapper of a class that is already known.
   * <p>
   * This runs no class loader and waits for no lock, so it may be called with
   * the GIL held.
   *
   * @param cls
   * @return the JPClass, or 0 if {@link #findClass} has to be asked.
   */
  public long findKnownClass(Class<?> cls)
  {
    if (cls == null)
      return 0;
    ClassDescriptor desc = this.classMap.get(cls);
    if (desc == null && isLambda(cls))
      desc = this.classMap.get(cls.getInterfaces()[0]);
    // An anonymous class that is named by a member has a wrapper of its own,
    // but its objects use another one.
    if (desc == null || desc.isAnonymousClass)
      return 0;
    return desc.classPtr;
  }

  /**
   * Find a wrapper for a class.
   * <p>
   * Creates one if needed. This a front end used by JPype. It can run the class
   * loader of the class, so it must not be called with a lock or the GIL held.
   *
   * @param cls
   * @return the JPClass, or 0 it one cannot be created.
   */
  public long findClass(Class<?> cls)
  {
    long out = findKnownClass(cls);
    if (out != 0 || cls == null)
      return out;

    try
    {
      if (isLambda(cls))
      {
        // If is it lambda, we need a special wrapper
        // we don't want to create a class each time in that case.
        // Thus use the parent interface for this class
        return getClass(cls.getInterfaces()[0]).classPtr;
      }

      if (cls.isAnonymousClass())
      {
        // This one is more of a burden.  It depends what whether is was
        // anonymous extends or implements.
        if (cls.getInterfaces().length == 1)
          return getClass(cls.getInterfaces()[0]).classPtr;
        return createAnonymous(getClass(cls.getSuperclass()));
      }

      // Just a regular class
      return getClass(cls).classPtr;
    } catch (ShutdownException ex)
    {
      return 0;
    }
  }

  private static boolean isLambda(Class<?> cls)
  {
    // Lambda classes are named Outer$$Lambda$N/0x... up to JDK 20 and
    // Outer$$Lambda/0x... from JDK 21, so only match the common "$$Lambda".
    return cls.isSynthetic() && cls.getName().contains("$$Lambda")
            && cls.getInterfaces().length > 0;
  }

  /**
   * Get a class by name.
   *
   * @param name is the class name.
   * @return the C++ portion.
   */
  public long findClassByName(String name)
  {
    Class<?> cls = lookupByName(name);
    if (cls == null)
      return 0;
    return this.findClass(cls);
  }

  public Class<?> lookupByName(String name)
  {
    ClassLoader classLoader = JPypeContext.getInstance().getClassLoader();

    // Handle arrays
    if (name.endsWith("[]"))
    {
      int dims = 0;
      while (name.endsWith("[]"))
      {
        dims++;
        name = name.substring(0, name.length() - 2);
      }
      Class<?> cls = lookupByName(name);
      if (cls == null)
        return null;
      return Array.newInstance(cls, new int[dims]).getClass();
    }

    try
    {
      // Attempt direct lookup
      return Class.forName(name, true, classLoader);
    } catch (ClassNotFoundException ex)
    {
    }

    // Deal with JNI style names
    if (name.contains("/"))
    {
      try
      {
        return Class.forName(name.replaceAll("/", "."), true, classLoader);
      } catch (ClassNotFoundException ex)
      {
      }
    }

    // Special case for primitives
    if (!name.contains("."))
    {
      if ("boolean".equals(name))
        return Boolean.TYPE;
      if ("byte".equals(name))
        return Byte.TYPE;
      if ("char".equals(name))
        return Character.TYPE;
      if ("short".equals(name))
        return Short.TYPE;
      if ("long".equals(name))
        return Long.TYPE;
      if ("int".equals(name))
        return Integer.TYPE;
      if ("float".equals(name))
        return Float.TYPE;
      if ("double".equals(name))
        return Double.TYPE;
    }

    // Attempt to find an inner class
    String[] parts = name.split("\\.");
    StringBuilder sb = new StringBuilder();
    sb.append(parts[0]);
    for (int i = 1; i < parts.length; ++i)
    {
      try
      {
        sb.append(".");
        sb.append(parts[i]);
        // Probe whether the prefix names a class; a ClassNotFoundException
        // moves on to the next, longer prefix. The JPype class loader must
        // be named explicitly: the one-argument form only searches the
        // system loader, so classes added with addClassPath() after startup
        // would not be found.
        Class.forName(sb.toString(), true, classLoader);
        for (int j = i + 1; j < parts.length; ++j)
        {
          sb.append("$");
          sb.append(parts[j]);
        }
        return Class.forName(sb.toString(), true, classLoader);
      } catch (ClassNotFoundException ex)
      {
      }
    }
    return null;
  }

  public void populateMethod(long wrapper, Executable method)
  {
    if (method == null)
      return;

    try
    {
      ClassDescriptor returnType = null;
      if (method instanceof Method)
        returnType = getClass(((Method) method).getReturnType());

      Class<?>[] params = method.getParameterTypes();
      int i = 0;
      ClassDescriptor[] paramTypes;
      if (!Modifier.isStatic(method.getModifiers()) && !(method instanceof Constructor))
      {
        paramTypes = new ClassDescriptor[params.length + 1];
        paramTypes[0] = getClass(method.getDeclaringClass());
        i++;
      } else
      {
        paramTypes = new ClassDescriptor[params.length];
      }

      // Copy in the parameters
      for (Class<?> p : params)
      {
        paramTypes[i] = getClass(p);
        i++;
      }

      synchronized (this)
      {
        // The shutdown takes the wrapper, so it must not be used after it.
        checkRunning();
        typeFactory.populateMethod(context, wrapper,
                returnType == null ? 0 : returnType.classPtr,
                getPointers(paramTypes));
      }
    } catch (ShutdownException ex)
    {
      // The caller finds the JVM stopped.
    }
  }

  /**
   * Returns the number of arguments an interface only unimplemented method
   * accept.
   *
   * @param interfaceClass The class of the interface
   * @return the number of arguments the only unimplemented method of the
   * interface accept.
   */
  public int interfaceParameterCount(Class<?> interfaceClass)
  {
    ClassDescriptor classDescriptor = classMap.get(interfaceClass);
    return classDescriptor.functional_interface_parameter_count;
  }

  /**
   * Get a class for an object.
   *
   * @param object is the object to interrogate.
   * @return the C++ portion or null if the object is null.
   * @throws java.lang.InterruptedException
   */
  public long findClassForObject(Object object) throws InterruptedException
  {
    JPypeContext.clearInterrupt(true);
    return this.findClass(getWrappedClass(object));
  }

  /**
   * Get the class for an object if it is already known.
   *
   * @param object is the object to interrogate.
   * @return the C++ portion, or 0 if {@link #findClassForObject} has to be
   * asked.
   * @throws java.lang.InterruptedException
   * @see #findKnownClass
   */
  public long findKnownClassForObject(Object object) throws InterruptedException
  {
    JPypeContext.clearInterrupt(true);
    return this.findKnownClass(getWrappedClass(object));
  }

  private static Class<?> getWrappedClass(Object object)
  {
    if (object == null)
      return null;
    Class<?> cls = object.getClass();
    if (Proxy.isProxyClass(cls)
            && (Proxy.getInvocationHandler(object) instanceof JPypeProxy))
      return JPypeProxy.class;
    return cls;
  }

  /**
   * Called to delete all C++ resources
   */
  public synchronized void shutdown()
  {
    // First and most important, we can't operate from this
    // point forward.
    this.isShutdown = true;

    // Destroy all the resources held in C++
    for (ClassDescriptor entry : this.classMap.values())
    {
      destroyer.add(entry.constructorDispatch);
      destroyer.add(entry.constructors);
      destroyer.add(entry.methodDispatch);
      destroyer.add(entry.methods);
      destroyer.add(entry.fields);
      destroyer.add(entry.anonymous);
      destroyer.add(entry.classPtr);

      // The same wrapper can appear more than once so blank as we go.
      entry.constructorDispatch = 0;
      entry.constructors = null;
      entry.methodDispatch = null;
      entry.methods = null;
      entry.fields = null;
      entry.anonymous = 0;
      entry.classPtr = 0;
    }
    destroyer.flush();

    // FIXME. If someone attempts to shutdown the JVM within a Python
    // proxy, everything will crash here.  We would lose the class
    // that is calling things and the ability to throw exceptions.
    // Most likely this will go splat. We need to catch this
    // from within JPype and hard fault our way to safety.
    this.classMap.clear();
  }
//</editor-fold>
//<editor-fold desc="classes" defaultstate="defaultstate">

  /**
   * Thrown to leave the creation of a class or its members when the C++
   * resources have been given up.
   */
  private static class ShutdownException extends RuntimeException
  {
    ShutdownException()
    {
      super("JPype is shut down", null, false, false);
    }
  }

  // Made in advance, as it is thrown with the monitor held and loading its
  // class can call a class loader.
  private static final ShutdownException SHUTDOWN = new ShutdownException();

  // Call with the monitor held.
  private void checkRunning()
  {
    if (this.isShutdown)
      throw SHUTDOWN;
  }

  // Call with the monitor held, as the shutdown clears the pointers.
  private static long[] getPointers(ClassDescriptor[] classes)
  {
    long[] out = new long[classes.length];
    for (int i = 0; i < classes.length; ++i)
      out[i] = classes[i].classPtr;
    return out;
  }

  // The parents and the component type of a class are made known before the
  // class itself.  They never lead back to it, so this ends.
  private ClassDescriptor getClass(Class cls)
  {
    if (cls == null)
      return null;

    // Look up the current description
    ClassDescriptor ptr = this.classMap.get(cls);
    if (ptr != null)
      return ptr;

    // If we can't find it create a new class
    return createClass(cls, false);
  }

  /**
   * Allocate a new wrapper for a java class.
   * <p>
   * Boxed types require special handlers, as does java.lang.String
   *
   * @param cls is the Java class to wrap.
   * @param special marks class as requiring a specialized C++ wrapper.
   * @return a C++ wrapper handle for a jp_classtype
   */
  private ClassDescriptor createClass(Class<?> cls, boolean special)
  {
    if (cls.isArray())
      return this.createArrayClass(cls);

    return createOrdinaryClass(cls, special);
  }

  private ClassDescriptor createOrdinaryClass(Class<?> cls, boolean special)
  {
    // Verify the class will be loadable prior to creating the class.
    // If we fail to do this then the class may end up crashing later when the
    // members get populated which could leave us in a bad state.
    cls.getMethods();
    cls.getFields();

    // Object classes are more work as we need the super information as well.
    // Make sure all base classes are loaded
    ClassDescriptor superClass = this.getClass(cls.getSuperclass());

    // Make sure all interfaces are loaded.
    Class<?>[] interfaces = cls.getInterfaces();
    ClassDescriptor[] parents = new ClassDescriptor[interfaces.length];
    for (int i = 0; i < interfaces.length; ++i)
      parents[i] = this.getClass(interfaces[i]);

    // Set up the modifiers
    int modifiers = cls.getModifiers() & 0xffff;
    if (special)
      modifiers |= ModifierCode.SPECIAL.value;
    if (Throwable.class.isAssignableFrom(cls))
      modifiers |= ModifierCode.THROWABLE.value;
    if (Serializable.class.isAssignableFrom(cls))
      modifiers |= ModifierCode.SERIALIZABLE.value;
    if (Arrays.asList(interfaces).contains(Comparable.class))
      modifiers |= ModifierCode.COMPARABLE.value;
    if (Buffer.class.isAssignableFrom(cls))
      modifiers |= ModifierCode.BUFFER.value | ModifierCode.SPECIAL.value;

    // Check if is Functional class
    Method method = JPypeUtilities.getFunctionalInterfaceMethod(cls);
    if (method != null)
      modifiers |= ModifierCode.FUNCTIONAL.value | ModifierCode.SPECIAL.value;

    // FIXME watch out for anonyous and lambda here.
    String name = getCanonicalName(cls);
    if (name == null)
      name = cls.getName();

    boolean anonymous = cls.isAnonymousClass();

    synchronized (this)
    {
      checkRunning();
      ClassDescriptor out = this.classMap.get(cls);
      if (out != null)
        return out;

      // Create the JPClass
      long superClassPtr = superClass == null ? 0 : superClass.classPtr;
      long classPtr;
      if (method != null)
        classPtr = typeFactory.defineFunctionalClass(context, cls, name,
                superClassPtr,
                getPointers(parents),
                modifiers,
                method.getName());
      else
        classPtr = typeFactory.defineObjectClass(context, cls, name,
                superClassPtr,
                getPointers(parents),
                modifiers);

      // Cache the wrapper.
      out = new ClassDescriptor(cls, classPtr, method);
      out.isAnonymousClass = anonymous;
      this.classMap.put(cls, out);
      return out;
    }
  }

  /**
   * Get the name of a class as Java code writes it.
   *
   * @return the name, or null if it has none.
   */
  private static String getCanonicalName(Class<?> cls)
  {
    try
    {
      return cls.getCanonicalName();
    } catch (LinkageError ex)
    {
      // JDK 11 can load the other inner classes of the outer class here, which
      // this class does not need.
      if (cls.isArray())
        return getCanonicalName(cls.getComponentType()) + "[]";
      return cls.getName().replace('$', '.');
    }
  }

  private long createAnonymous(ClassDescriptor parent)
  {
    long out = parent.anonymous;
    if (out != 0)
      return out;

    String name = parent.cls.getCanonicalName() + "$Anonymous";
    synchronized (this)
    {
      checkRunning();
      if (parent.anonymous == 0)
        parent.anonymous = typeFactory.defineObjectClass(context,
                parent.cls, name,
                parent.classPtr,
                null,
                ModifierCode.ANONYMOUS.value);
      return parent.anonymous;
    }
  }

  ClassDescriptor createArrayClass(Class cls)
  {
    // Array classes are simple, we just need the component type
    Class componentType = cls.getComponentType();
    long componentTypePtr = this.getClass(componentType).classPtr;

    int modifiers = cls.getModifiers() & 0xffff;
    String name = cls.getName();
    if (!name.endsWith(";"))
      modifiers |= ModifierCode.PRIMITIVE_ARRAY.value;

    String arrayName = getCanonicalName(cls);
    synchronized (this)
    {
      checkRunning();
      ClassDescriptor out = this.classMap.get(cls);
      if (out != null)
        return out;

      long classPtr = typeFactory
              .defineArrayClass(context, cls,
                      arrayName,
                      this.java_lang_Object.classPtr,
                      componentTypePtr,
                      modifiers);

      out = new ClassDescriptor(cls, classPtr, null);
      this.classMap.put(cls, out);
      return out;
    }
  }

  /**
   * Tell JPype to make a primitive Class.
   *
   * @param name
   * @param cls
   * @param boxed
   */
  private void createPrimitive(String name, Class cls, Class boxed)
  {
    ClassDescriptor boxedClass = this.getClass(boxed);
    synchronized (this)
    {
      checkRunning();
      long classPtr = typeFactory.definePrimitive(context,
              name,
              cls,
              boxedClass.classPtr,
              cls.getModifiers() & 0xffff);
      this.classMap.put(cls, new ClassDescriptor(cls, classPtr, null));
    }
  }

//</editor-fold>
//<editor-fold desc="members" defaultstate="collapsed">
  /**
   * Fill in the members of a class and of all the classes it inherits from.
   * <p>
   * Like {@link #findClass}, this can run a class loader.
   *
   * @param cls is a class that is known.
   */
  public void populateMembers(Class cls)
  {
    ClassDescriptor desc = this.classMap.get(cls);
    if (desc == null)
    {
      // After the shutdown the caller finds the JVM stopped.
      if (this.isShutdown)
        return;
      throw new RuntimeException("Class not loaded");
    }
    try
    {
      populateMembers(desc);
    } catch (ShutdownException ex)
    {
      // The caller finds the JVM stopped.
    } catch (Exception ex)
    {
      ex.printStackTrace(System.out);
      throw ex;
    }
  }

  private void populateMembers(ClassDescriptor desc)
  {
    if (desc.isPopulated)
      return;

    // The Python wrapper of a class needs the members of all its parents, and
    // the overloads of this class refer to the ones it inherits.
    Class<?> superClass = desc.cls.getSuperclass();
    if (superClass != null)
      populateMembers(getClass(superClass));
    for (Class<?> intf : desc.cls.getInterfaces())
      populateMembers(getClass(intf));

    // Reflecting on members can fail part way, for example with
    // NoClassDefFoundError when a signature names a class that can't be
    // loaded.  Nothing has been defined then, and the next use tries again.
    MemberList members = readMembers(desc);
    prepareMembers(members);

    synchronized (this)
    {
      checkRunning();
      if (desc.isPopulated)
        return;
      boolean done = false;
      try
      {
        createMembers(desc, members);
        desc.innerClasses = members.innerClasses;
        desc.isPopulated = true;
        done = true;
      } finally
      {
        if (!done)
          discardMembers(desc);
      }
    }
  }

  /**
   * What was read from Java about the members of a class.
   */
  private static class MemberList
  {

    List<Field> fields;
    ClassDescriptor[] fieldTypes;
    List<MethodResolution> constructors;
    int declaredMethods;
    List<DispatchEntry> dispatches = new ArrayList<>();
    String[] innerClasses;
  }

  /**
   * The methods that share a name.
   */
  private static class DispatchEntry
  {

    String name;
    int modifiers;
    List<MethodResolution> overloads;
  }

  private MemberList readMembers(ClassDescriptor desc)
  {
    MemberList members = new MemberList();
    readFields(desc.cls, members);
    readConstructors(desc.cls, members);
    readMethods(desc.cls, members);
    readInnerClasses(desc.cls, members);
    return members;
  }

  // Defining a member makes the JVM run the static initializer of its class,
  // which can run a class loader.  Let that happen before the monitor is taken.
  private void prepareMembers(MemberList members)
  {
    Set<Class<?>> done = new HashSet<>();
    for (Field field : members.fields)
      if (done.add(field.getDeclaringClass()))
        typeFactory.prepareMember(context, field, true);
    for (MethodResolution ov : members.constructors)
      if (done.add(ov.target.getDeclaringClass()))
        typeFactory.prepareMember(context, ov.target, false);
    for (DispatchEntry entry : members.dispatches)
      for (MethodResolution ov : entry.overloads)
        // A method of a parent has been defined, and has no target here.
        if (ov.target != null && done.add(ov.target.getDeclaringClass()))
          typeFactory.prepareMember(context, ov.target, false);
  }

  private void discardMembers(ClassDescriptor desc)
  {
    // Defining a member can still fail part way, for example for want of
    // memory.  Nothing else points at these: assignMembers is the last step
    // of createMembers, and other classes only borrow this class's overloads
    // after it populates successfully.  They are freed at the shutdown.
    long[] head = {desc.constructorDispatch};
    long[][] lists =
    {
      head, desc.constructors, desc.methodDispatch, desc.methods, desc.fields
    };
    int n = 0;
    for (long[] list : lists)
      if (list != null)
        n += list.length;
    long[] resources = new long[n];
    n = 0;
    for (long[] list : lists)
    {
      if (list == null)
        continue;
      System.arraycopy(list, 0, resources, n, list.length);
      n += list.length;
    }
    typeFactory.destroy(context, resources, n);
    desc.constructorDispatch = 0;
    desc.constructors = null;
    desc.methodDispatch = null;
    desc.methods = null;
    desc.methodIndex = null;
    desc.methodCounter = 0;
    desc.fields = null;
  }

  // Called with the monitor held.
  private void createMembers(ClassDescriptor desc, MemberList members)
  {
    this.createFields(desc, members);
    this.createConstructorDispatch(desc, members);
    this.createMethodDispatches(desc, members);

    // Verify integrity
    if (audit != null)
      audit.verifyMembers(desc);

    // Pass this to JPype
    this.typeFactory.assignMembers(context,
            desc.classPtr,
            desc.constructorDispatch,
            desc.methodDispatch,
            desc.fields);
  }

//<editor-fold desc="fields" defaultstate="collapsed">
  private void readFields(Class<?> cls, MemberList members)
  {
    // We only need declared fields as the wrappers for previous classes hold
    // members declared earlier
    members.fields = filterPublic(cls.getDeclaredFields());
    members.fieldTypes = new ClassDescriptor[members.fields.size()];
    int i = 0;
    for (Field field : members.fields)
      members.fieldTypes[i++] = getClass(field.getType());
  }

  private void createFields(ClassDescriptor desc, MemberList members)
  {
    // Record each field as it is defined so a failure part way can discard it.
    long[] fieldPtr = new long[members.fields.size()];
    desc.fields = fieldPtr;
    int i = 0;
    for (Field field : members.fields)
    {
      fieldPtr[i] = this.typeFactory.defineField(context,
              desc.classPtr,
              field.getName(),
              field,
              members.fieldTypes[i].classPtr,
              field.getModifiers() & 0xffff);
      i++;
    }
    desc.fields = fieldPtr;
  }
//</editor-fold>
//<editor-fold desc="inner classes" defaultstate="collapsed">
  private static void readInnerClasses(Class<?> cls, MemberList members)
  {
    List<String> names = new ArrayList<>();
    try
    {
      for (Class<?> inner : cls.getDeclaredClasses())
      {
        if (!Modifier.isPublic(inner.getModifiers()))
          continue;
        names.add(inner.getSimpleName());
        names.add(inner.getName());
      }
    } catch (LinkageError ex)
    {
      // Java gives no inner class if one of them can't be loaded.  The names
      // are in the class file; the error is for the user of that inner class.
      names = InnerClassReader.read(cls);
      if (names == null)
        throw ex;
    }
    if (!names.isEmpty())
      members.innerClasses = names.toArray(new String[0]);
  }

  /**
   * Get the public inner classes that a class declares.
   * <p>
   * This runs no class loader and waits for no lock.
   *
   * @param cls is a class with its members filled in.
   * @return the name and the binary name of each inner class in turn, or null if
   * there is none.
   */
  public String[] getInnerClasses(Class<?> cls)
  {
    ClassDescriptor desc = this.classMap.get(cls);
    return desc == null ? null : desc.innerClasses;
  }

  /**
   * Load an inner class.
   * <p>
   * Like {@link #findClass}, this can run a class loader.
   *
   * @param outer is the class that declares it.
   * @param name is the binary name.
   * @return the inner class, which is not initialized.
   */
  public Class<?> findInnerClass(Class<?> outer, String name)
  {
    try
    {
      // The JVM resolves the name with the same loader.
      return Class.forName(name, false, outer.getClassLoader());
    } catch (ClassNotFoundException ex)
    {
      // What Java code that uses the class gets.
      NoClassDefFoundError err = new NoClassDefFoundError(name.replace('.', '/'));
      err.initCause(ex);
      throw err;
    }
  }
//</editor-fold>
//<editor-fold desc="ctor" defaultstate="collapsed">

  private static void readConstructors(Class<?> cls, MemberList members)
  {
    // Get the list of declared constructors and sort them by precedence order
    members.constructors = MethodResolution.sortMethods(
            filterPublic(cls.getDeclaredConstructors()));
    for (MethodResolution ov : members.constructors)
    {
      ov.name = ov.executable.toString();
      ov.target = ov.executable;
      ov.modifiers = (ov.executable.getModifiers() & 0xffff)
              | ModifierCode.CTOR.value;
    }
  }

  /**
   * Load the constructors for a class.
   *
   * @param desc
   */
  private void createConstructorDispatch(ClassDescriptor desc, MemberList members)
  {
    if (members.constructors.isEmpty())
      return;

    // Convert overload list to a list of overloads pointers.  Record each
    // constructor as it is defined so a failure part way can discard it.
    int n = members.constructors.size();
    desc.constructors = new long[n];
    for (MethodResolution ov : members.constructors)
      desc.constructors[--n] = createOverload(desc, ov);

    // Create the dispatch for it
    desc.constructorDispatch = typeFactory
            .defineMethodDispatch(context,
                    desc.classPtr,
                    "<init>",
                    desc.constructors,
                    ModifierCode.PUBLIC.value | ModifierCode.CTOR.value);
  }

  /**
   * Define a constructor or a method that this class declares.
   * <p>
   * The overloads that it takes precedence over have been defined before.
   */
  private long createOverload(ClassDescriptor desc, MethodResolution ov)
  {
    // Determine what takes precedence
    int i = 0;
    long[] precedencePtrs = new long[ov.children.size()];
    for (MethodResolution ch : ov.children)
    {
      precedencePtrs[i++] = ch.ptr;
    }

    ov.ptr = typeFactory.defineMethod(context,
            desc.classPtr,
            ov.name,
            ov.target,
            precedencePtrs,
            ov.modifiers);
    return ov.ptr;
  }

//</editor-fold>
//<editor-fold desc="methods" defaultstate="collapsed">
  private void readMethods(Class<?> cls, MemberList members)
  {
    // Get the list of all public, non-overrided methods we will process
    LinkedList<Method> methods = filterOverridden(cls, cls.getMethods());

    // Get the number of public declared methods
    members.declaredMethods = filterOverridden(cls, cls.getDeclaredMethods()).size();

    // We only need one dispatch per name
    // Use all methods (including inherited) not just declared methods (issue #844)
    TreeSet<String> resolve = new TreeSet<>();
    for (Method method : methods)
    {
      resolve.add(method.getName());
    }

    for (String name : resolve)
    {
      members.dispatches.add(this.readMethodDispatch(cls, name, methods));
    }
  }

  /**
   * Load the methods for a class.
   *
   * @param desc
   */
  private void createMethodDispatches(ClassDescriptor desc, MemberList members)
  {
    // Reserve memory for our lookup table
    desc.methods = new long[members.declaredMethods];
    desc.methodIndex = new Method[members.declaredMethods];
    desc.methodDispatch = new long[members.dispatches.size()];

    int i = 0;
    for (DispatchEntry entry : members.dispatches)
    {
      desc.methodDispatch[i++] = typeFactory.defineMethodDispatch(context,
              desc.classPtr,
              entry.name,
              this.createMethods(desc, entry.overloads),
              entry.modifiers);
    }
  }

  /**
   * Find the method a proxy class method implements: java.lang.Object's for
   * equals, hashCode and toString (as Proxy does), otherwise an interface
   * method with the same name, parameters and return type.
   *
   * A proxy class declares one method for each distinct return type when its
   * interfaces declare a method with different (covariant) return types. The
   * return type selects which of them a call reaches, and that method chooses
   * the Method its InvocationHandler receives.
   */
  static Method proxyTarget(Class<?> cls, Method method)
  {
    Method target = findPublicMethod(Object.class, method);
    if (target != null)
      return target;
    for (Class<?> intf : cls.getInterfaces())
    {
      target = findPublicMethod(intf, method);
      if (target != null)
        return target;
    }
    return method;
  }

  private static Method findPublicMethod(Class<?> cls, Method method)
  {
    for (Method m : cls.getMethods())
    {
      if (m.getName().equals(method.getName())
              && m.getReturnType() == method.getReturnType()
              && Arrays.equals(m.getParameterTypes(), method.getParameterTypes()))
        return m;
    }
    return null;
  }

  private DispatchEntry readMethodDispatch(
          Class<?> cls,
          String key,
          LinkedList<Method> candidates)
  {
    // Find all the methods that match the key
    LinkedList<Method> methods = new LinkedList<>();
    Iterator<Method> iter = candidates.iterator();

    int modifiers = 0;
    while (iter.hasNext())
    {
      Method next = iter.next();
      if (!next.getName().equals(key))
        continue;
      iter.remove();
      methods.add(next);
      if (Modifier.isStatic(next.getModifiers()))
        modifiers |= ModifierCode.STATIC.value;
      if (isBeanAccessor(next))
        modifiers |= ModifierCode.BEAN_ACCESSOR.value;
      if (isBeanMutator(next))
        modifiers |= ModifierCode.BEAN_MUTATOR.value;
    }

    DispatchEntry entry = new DispatchEntry();
    entry.name = key;
    entry.modifiers = modifiers;
    entry.overloads = MethodResolution.sortMethods(methods);
    for (MethodResolution ov : entry.overloads)
      readMethod(cls, ov);
    return entry;
  }

  private void readMethod(Class<?> cls, MethodResolution ov)
  {
    Method method = (Method) ov.executable;

    // The class that declares the method defines the overload.
    Class<?> decl = method.getDeclaringClass();
    if (decl != cls)
    {
      ov.declaring = getClass(decl);
      populateMembers(ov.declaring);
      return;
    }

    int modifiers = method.getModifiers() & 0xffff;
    if (isBeanMutator(method))
      modifiers |= ModifierCode.BEAN_MUTATOR.value;
    if (isBeanAccessor(method))
      modifiers |= ModifierCode.BEAN_ACCESSOR.value;
    // A method generated on a proxy class is called through the id of
    // the method it implements; ART rejects JNI calls through the ids of
    // proxy methods.
    Method target = method;
    if (Proxy.isProxyClass(cls))
    {
      target = proxyTarget(cls, method);
      modifiers |= ModifierCode.PROXY.value;
    }
    if (isCallerSensitive(target))
      modifiers |= ModifierCode.CALLER_SENSITIVE.value;

    ov.name = method.toString();
    ov.target = target;
    ov.modifiers = modifiers;
  }

  /**
   * Convert a list of executable overload resolutions into a executable
   * overload list.
   * <p>
   * These will be added to the shutdown destruction list.
   *
   * @param desc
   * @param overloads
   * @return a list of method overload wrappers.
   */
  private long[] createMethods(
          ClassDescriptor desc,
          List<MethodResolution> overloads)
  {
    int n = overloads.size();
    long[] overloadPtrs = new long[overloads.size()];
    for (MethodResolution ov : overloads)
    {
      Method method = (Method) ov.executable;

      // We may already have built a methodoverload for this
      if (ov.declaring != null)
      {
        ov.ptr = ov.declaring.getMethod(method);
        if (ov.ptr == 0)
        {
          if (audit != null)
            audit.failFindMethod(desc, method);
          throw new RuntimeException("Fail");
        }
        overloadPtrs[--n] = ov.ptr;
        continue;
      }

      overloadPtrs[--n] = createOverload(desc, ov);
      desc.methods[desc.methodCounter] = ov.ptr;
      desc.methodIndex[desc.methodCounter] = method;
      desc.methodCounter++;
    }
    return overloadPtrs;
  }

  static boolean hasCallerSensitive = false;

  static
  {
    try
    {
      java.lang.reflect.Method method = java.lang.Class.class.getDeclaredMethod("forName", String.class);
      for (Annotation annotation : method.getAnnotations())
      {
        if ("@jdk.internal.reflect.CallerSensitive()".equals(annotation.toString()))
        {
          hasCallerSensitive = true;
        }
      }
    } catch (NoSuchMethodException | SecurityException ex)
    {
    }
  }

  /**
   * Checks to see if the method is caller sensitive.
   *
   * As the annotation is a private internal, we must check by name.
   *
   * @param method is the method to be probed.
   * @return true if caller sensitive.
   */
  public static boolean isCallerSensitive(Method method)
  {
    if (hasCallerSensitive)
    {
      for (Annotation annotation : method.getAnnotations())
      {
        if ("@jdk.internal.reflect.CallerSensitive()".equals(annotation.toString()))
        {
          return true;
        }
      }
    } else
    {
      // JDK prior versions prior to 9 do not annotate methods that
      // require special handling, thus we will just blanket those
      // classes known to have issues.
      Class<?> cls = method.getDeclaringClass();
      if (cls.equals(java.lang.Class.class)
              || cls.equals(java.lang.ClassLoader.class)
              || cls.equals(java.sql.DriverManager.class))
      {
        return true;
      }
    }
    return false;
  }

//</editor-fold>
//<editor-fold desc="containers" defaultstate="collapsed">
//</editor-fold>
//</editor-fold>
//<editor-fold desc="filters" defaultstate="collapsed">
  /**
   * Remove any methods that are not public from a list.
   *
   * @param <T>
   * @param methods
   * @return a new list containing only public members.
   */
  public static <T extends Member> LinkedList<T> filterPublic(T[] methods)
  {
    LinkedList<T> out = new LinkedList<>();
    for (T method : methods)
    {
      if (!Modifier.isPublic(method.getModifiers()))
        continue;
      out.add(method);
    }
    return out;
  }

  /**
   * Remove any methods that are not public and have been overridden from a
   * list.
   *
   * @param cls
   * @param methods
   * @return a new list containing only public members that are not overridden.
   */
  public static LinkedList<Method> filterOverridden(Class<?> cls, Method[] methods)
  {
    HashMap<String, List<Method>> byName = new HashMap<>();
    for (Method m : cls.getMethods())
    {
      byName.computeIfAbsent(m.getName(), k -> new ArrayList<>()).add(m);
    }
    LinkedList<Method> out = new LinkedList<>();
    for (Method method : methods)
    {
      if (!Modifier.isPublic(method.getModifiers())
              || isOverridden(cls, method, byName.get(method.getName())))
        continue;
      out.add(method);
    }
    return out;
  }

//</editor-fold>
//<editor-fold desc="utilities" defaultstate="collapsed">
  /**
   * Determines if a method is masked by another in a class.
   *
   * @param cls is the class to investigate.
   * @param method is a method that applies to the class.
   * @return true if the method is hidden by another method.
   */
  public static boolean isOverridden(Class<?> cls, Method method)
  {
    return isOverridden(cls, method, Arrays.asList(cls.getMethods()));
  }

  static boolean isOverridden(Class<?> cls, Method method, List<Method> sameName)
  {
    try
    {
      Method chosen = cls.getMethod(method.getName(), method.getParameterTypes());
      return !method.equals(narrowestReturn(chosen, sameName));
    } catch (NoSuchMethodException | SecurityException ex)
    {
      return false;
    }
  }

  /**
   * A class can declare several public methods with the same name and
   * parameters but different return types, such as a proxy whose interfaces
   * declare a method with covariant return types, or a covariant override
   * and its bridge. Of these, choose the one with the most specific return
   * type, as Java does. HotSpot's Class.getMethod makes this choice, but not
   * every JVM's does (Android's runtime can return another). Methods
   * declared by other classes are left to Class.getMethod.
   */
  static Method narrowestReturn(Method chosen, List<Method> candidates)
  {
    if (candidates == null)
      return chosen;
    for (Method m : candidates)
    {
      if (m.getDeclaringClass() == chosen.getDeclaringClass()
              && m.getName().equals(chosen.getName())
              && m.getReturnType() != chosen.getReturnType()
              && chosen.getReturnType().isAssignableFrom(m.getReturnType())
              && Arrays.equals(m.getParameterTypes(), chosen.getParameterTypes()))
        chosen = m;
    }
    return chosen;
  }

  /**
   * Bean accessor is flag is used for property module.
   * <p>
   * Accessors need
   *
   * @param method
   * @return
   */
  private boolean isBeanAccessor(Method method)
  {
    if (Modifier.isStatic(method.getModifiers()))
      return false;
    if (method.getReturnType().equals(void.class))
      return false;
    if (method.getParameterCount() > 0)
      return false;
    if (method.getName().length() < 4)
      return false;
    return (method.getName().startsWith("get"));
  }

  /**
   * Bean mutator is flag is used for property module.
   *
   * @param method
   * @return
   */
  private boolean isBeanMutator(Method method)
  {
    if (Modifier.isStatic(method.getModifiers()))
      return false;
    if (!method.getReturnType().equals(void.class))
      return false;
    if (method.getParameterCount() != 1)
      return false;
    if (method.getName().length() < 4)
      return false;
    return (method.getName().startsWith("set"));
  }

//</editor-fold>
//<editor-fold desc="inner" defaultstate="collapsed">
  private class Destroyer
  {

    final int BLOCK_SIZE = 1024;
    long[] queue = new long[BLOCK_SIZE];
    int index = 0;

    void add(long v)
    {
      if (v == 0)
        return;
      queue[index++] = v;
      if (index == BLOCK_SIZE)
        flush();
    }

    void add(long[] v)
    {
      if (v == null)
        return;
      if (v.length > BLOCK_SIZE / 2)
      {
        typeFactory.destroy(context, v, v.length);
        return;
      }
      if (index + v.length > BLOCK_SIZE)
      {
        flush();
      }
      for (int j = 0; j < v.length; ++j)
      {
        queue[index++] = v[j];
      }
      if (index == BLOCK_SIZE)
        flush();
    }

    void flush()
    {
      typeFactory.destroy(context, queue, index);
      index = 0;
    }
  }
//</editor-fold>
}
