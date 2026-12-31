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
package jpype.sql;

import java.sql.Connection;
import java.sql.Driver;
import java.sql.DriverManager;
import java.sql.DriverPropertyInfo;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Properties;
import java.util.logging.Logger;

/**
 * A JDBC driver loaded from the application's own classes, which registers
 * itself when the class is initialized.
 * <p>
 * connect() fails with a recognizable message, so a caller can tell
 * "DriverManager reached this driver" from "No suitable driver".
 */
public class HarnessDriver implements Driver
{

  public static final String PREFIX = "jdbc:jpypeharness:";

  static
  {
    try
    {
      DriverManager.registerDriver(new HarnessDriver());
    } catch (SQLException ex)
    {
      throw new RuntimeException(ex);
    }
  }

  @Override
  public Connection connect(String url, Properties info) throws SQLException
  {
    if (!acceptsURL(url))
      return null;
    throw new SQLException("HarnessDriver reached: " + url);
  }

  @Override
  public boolean acceptsURL(String url)
  {
    return url != null && url.startsWith(PREFIX);
  }

  @Override
  public DriverPropertyInfo[] getPropertyInfo(String url, Properties info)
  {
    return new DriverPropertyInfo[0];
  }

  @Override
  public int getMajorVersion()
  {
    return 1;
  }

  @Override
  public int getMinorVersion()
  {
    return 0;
  }

  @Override
  public boolean jdbcCompliant()
  {
    return false;
  }

  // No @Override: Android's java.sql.Driver predates JDBC 4.1, which added
  // this method.
  public Logger getParentLogger() throws SQLFeatureNotSupportedException
  {
    throw new SQLFeatureNotSupportedException();
  }
}
