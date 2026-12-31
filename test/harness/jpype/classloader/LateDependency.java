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
package jpype.classloader;

/**
 * A class that loads once MissingDependency.Missing can be loaded.
 *
 * It is a top level class that nothing refers to, so only the loader given to
 * MissingDependency.late() ever loads it, and a test that wraps it does not
 * leave a second Python class of the same name behind.
 */
public class LateDependency
{

  public LateDependency()
  {
  }

  public int ok()
  {
    return 1;
  }

  private void needs(MissingDependency.Missing m)
  {
  }
}
