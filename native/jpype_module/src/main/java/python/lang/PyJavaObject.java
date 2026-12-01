// --- file: python/lang/PyJavaObject.java ---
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
package python.lang;

import java.util.Objects;
import org.jpype.MainInterpreter;

/**
 * Java front end for a Python wrapped Java object.
 */
public class PyJavaObject implements PyObject
{

  Object obj_;

  public PyJavaObject(Object obj)
  {
    this.obj_ = obj;
  }

  /**
   * Returns the builtins of the main interpreter.
   *
   * <p>
   * A wrapper is created by the bridge when a Java object is passed where a
   * Python object is expected, and does not record which interpreter created
   * it, so the main interpreter's builtins are used.</p>
   *
   * @return the main interpreter's builtins.
   * @throws IllegalStateException if the main interpreter is not started.
   */
  @Override
  public PyBuiltIn builtin()
  {
    PyBuiltIn builtin = MainInterpreter.getInstance().getBuiltIn();
    if (builtin == null)
      throw new IllegalStateException("Python interpreter is not started");
    return builtin;
  }

  /**
   * Returns the Python type of the wrapped Java object.
   *
   * @return the Python type of the wrapped object, which is
   * {@code NoneType} when wrapping {@code null}.
   */
  @Override
  public PyType getType()
  {
    return builtin().type(obj_);
  }

  @Override
  public PyAttributes getAttributes()
  {
    // Java objects don't support Python attributes directly.
    throw new UnsupportedOperationException();
  }

  public Object get()
  {
    return obj_;
  }

  @Override
  public int hashCode()
  {
    return Objects.hashCode(obj_);
  }

  @Override
  public boolean equals(Object obj)
  {
    if (this == obj)
      return true;
    if (obj == null)
      return false;
    if (getClass() != obj.getClass())
      return false;
    final PyJavaObject other = (PyJavaObject) obj;
    return Objects.equals(this.obj_, other.obj_);
  }

  @Override
  public String toString()
  {
    if (this.obj_ == null)
      return "null";
    return obj_.toString();
  }
  
  @SuppressWarnings("unused")
  private static Object wrap(Object obj)
  {
    return new PyJavaObject(obj);
  }

}
