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
package jpype.method;

import jdk.internal.reflect.CallerSensitive;

/**
 * Caller sensitive interface methods, so that a Python implementation is
 * called through the reflective path, both bound and as an unbound receiver.
 */
public interface CallerInterface
{

  @CallerSensitive
  int callInt(int v);

  @CallerSensitive
  String callObject(String v);

  @CallerSensitive
  void callVoid();

  @CallerSensitive
  default int callDefault(int v)
  {
    return callInt(v) + 1;
  }
}
