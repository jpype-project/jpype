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

import static org.testng.Assert.*;
import org.testng.annotations.Test;

public class TypeManagerNGTest
{

  @Test
  public void testIsLambdaClassNameNull()
  {
    assertFalse(TypeManager.isLambdaClassName(null));
  }

  @Test
  public void testIsLambdaClassNameJvmLambda()
  {
    assertTrue(TypeManager.isLambdaClassName("pkg.Outer$$Lambda$14/0x0000000800c03000"));
    assertTrue(TypeManager.isLambdaClassName("pkg.Outer$$Lambda/0x0000000800c03000"));
  }

  @Test
  public void testIsLambdaClassNameD8Lambda()
  {
    assertTrue(TypeManager.isLambdaClassName("pkg.Outer$$ExternalSyntheticLambda3"));
  }

  @Test
  public void testIsLambdaClassNameOrdinary()
  {
    assertFalse(TypeManager.isLambdaClassName("java.lang.String"));
    assertFalse(TypeManager.isLambdaClassName("pkg.Outer$Inner"));
  }
}
