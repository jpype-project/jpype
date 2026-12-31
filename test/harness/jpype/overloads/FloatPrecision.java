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
package jpype.overloads;

/**
 * Overloads that differ in the precision of a floating point parameter.
 * Every method returns the types of the overload that ran.
 */
public class FloatPrecision
{

  // One parameter
  public static String only(float a) { return "float"; }

  public static String prim(int a) { return "int"; }
  public static String prim(long a) { return "long"; }
  public static String prim(float a) { return "float"; }
  public static String prim(double a) { return "double"; }

  public static String boxed(Float a) { return "Float"; }
  public static String boxed(Double a) { return "Double"; }
  public static String boxed(Object a) { return "Object"; }

  public static String boxedDouble(float a) { return "float"; }
  public static String boxedDouble(Double a) { return "Double"; }

  public static String noDouble(Float a) { return "Float"; }
  public static String noDouble(Object a) { return "Object"; }

  // Variable arity
  public static String onlyVariable(float... a) { return "float..."; }

  public static String variable(float... a) { return "float..."; }
  public static String variable(double... a) { return "double..."; }

  public static String fixed(float a) { return "float"; }
  public static String fixed(double... a) { return "double..."; }

  public static String arity(float a) { return "float"; }
  public static String arity(float... a) { return "float..."; }

  public static String list(float a, float[] b) { return "float,float[]"; }
  public static String list(double a, float[] b) { return "double,float[]"; }

  public static String either(double a) { return "double"; }
  public static String either(float... a) { return "float..."; }

  public static String beside(double a, double b) { return "double,double"; }
  public static String beside(float a, float... b) { return "float,float..."; }

  // Several parameters
  public static String two(float a, float b) { return "float,float"; }
  public static String two(double a, double b) { return "double,double"; }

  public static String first(float a, double b) { return "float,double"; }
  public static String first(double a, double b) { return "double,double"; }

  public static String wider(float a, int b) { return "float,int"; }
  public static String wider(double a, long b) { return "double,long"; }

  public static String boxedFirst(Float a, int b) { return "Float,int"; }
  public static String boxedFirst(Double a, int b) { return "Double,int"; }

  public static String second(float a, int b) { return "float,int"; }
  public static String second(float a, long b) { return "float,long"; }

  public static String traded(long a, float b) { return "long,float"; }
  public static String traded(double a, double b) { return "double,double"; }

  public static String narrower(float a, short b) { return "float,short"; }
  public static String narrower(double a, byte b) { return "double,byte"; }

  public static String crossed(float a, float b) { return "float,float"; }
  public static String crossed(double a, float b) { return "double,float"; }
  public static String crossed(float a, double b) { return "float,double"; }

  public static String opposed(double a, float b) { return "double,float"; }
  public static String opposed(float a, double b) { return "float,double"; }

  public static String undecided(float a, float b) { return "float,float"; }
  public static String undecided(double a, Double b) { return "double,Double"; }
  public static String undecided(Double a, double b) { return "Double,double"; }

  // Instance methods, one of them inherited, and constructors
  public static class Base
  {
    public String inherited(float a) { return "float"; }
    public String member(float a) { return "float"; }
    public String member(double a) { return "double"; }
  }

  public static class Derived extends Base
  {
    public final String made;

    public Derived() { made = "none"; }
    public Derived(float a) { made = "float"; }
    public Derived(double a) { made = "double"; }

    public String inherited(double a) { return "double"; }
  }
}
