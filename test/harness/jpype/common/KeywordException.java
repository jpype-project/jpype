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
package jpype.common;

/**
 * Only used by the keyword argument tests, which count how many times the
 * constructor ran.
 */
public class KeywordException extends RuntimeException
{

  public static int created = 0;

  public KeywordException(String message)
  {
    super(message);
    created++;
  }
}
