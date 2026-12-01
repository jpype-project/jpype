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
package org.jpype;

import java.lang.reflect.Constructor;
import org.testng.annotations.Test;
import static org.testng.Assert.assertFalse;

public class MainInterpreterCloseNGTest
{

  private static MainInterpreter newInterpreter() throws Exception
  {
    Constructor<MainInterpreter> ctor = MainInterpreter.class.getDeclaredConstructor();
    ctor.setAccessible(true);
    return ctor.newInstance();
  }

  @Test
  public void testCloseWithoutStartIsNoOp() throws Exception
  {
    // An interpreter this object did not start, including one owned by a
    // Python process hosting the JVM, must not be finalized by close().
    MainInterpreter interpreter = newInterpreter();
    interpreter.close();
    interpreter.close();
    assertFalse(interpreter.isJava());
  }
}
