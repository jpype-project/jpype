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
package jpype.proxy;

/**
 * One method per argument and return kind, implemented in Python to check
 * calls on a proxy.
 */
public interface ProxyCalls
{

  boolean callBoolean(boolean v);

  byte callByte(byte v);

  char callChar(char v);

  short callShort(short v);

  int callInt(int v);

  long callLong(long v);

  float callFloat(float v);

  double callDouble(double v);

  void callVoid(int v);

  String callObject(String v);

  int[] callArray(int[] v);

  int callVarArgs(int first, String... rest);

  Object callThrows(String message) throws Exception;

  default int callDefault(int v)
  {
    return callInt(v) + 1;
  }

  static ProxyCalls identity(ProxyCalls calls)
  {
    return calls;
  }
}
