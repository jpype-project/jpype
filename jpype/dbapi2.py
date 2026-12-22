import datetime
import decimal
import functools
import threading
import time
import typing

import _jpype

from . import _jcustomizer
from . import _jinit
from . import types as _jtypes

# TODO
#  - A complete testbench
#  - Documentation

# This a generic implementation of PEP-249
__all__ = ['ARRAY', 'ASCII_STREAM', 'BIGINT', 'BINARY', 'BINARY_STREAM', 'BIT',
           'BLOB', 'BOOLEAN', 'Binary', 'CHAR', 'CHARACTER_STREAM', 'CLOB',
           'Connection', 'Cursor', 'DATE', 'DATETIME', 'DECIMAL', 'DOUBLE',
           'DataError', 'DatabaseError', 'Date', 'DateFromTicks', 'Error',
           'FLOAT', 'GETTERS_BY_NAME', 'GETTERS_BY_TYPE', 'INTEGER',
           'IntegrityError', 'InterfaceError', 'InternalError', 'JDBCType',
           'LONGNVARCHAR', 'LONGVARBINARY', 'LONGVARCHAR', 'NCHAR',
           'NCHARACTER_STREAM', 'NCLOB', 'NULL', 'NUMBER', 'NUMERIC', 'NVARCHAR',
           'NotSupportedError', 'OBJECT', 'OTHER', 'OperationalError',
           'ProgrammingError', 'REAL', 'REF', 'RESULTSET', 'ROWID',
           'SETTERS_BY_META', 'SETTERS_BY_TYPE', 'SMALLINT', 'SQLXML', 'STRING',
           'TEXT', 'TIME', 'TIMESTAMP', 'TIMESTAMP_WITH_TIMEZONE',
           'TIME_WITH_TIMEZONE', 'TINYINT', 'Time', 'TimeFromTicks', 'Timestamp',
           'TimestampFromTicks', 'TRANSACTION_NONE', 'TRANSACTION_READ_COMMITTED',
           'TRANSACTION_READ_UNCOMMITTED', 'TRANSACTION_REPEATABLE_READ',
           'TRANSACTION_SERIALIZABLE', 'URL', 'VARBINARY', 'VARCHAR', 'Warning',
           'apilevel', 'connect', 'paramstyle', 'threadsafety']

apilevel = "2.0"
threadsafety = 2
paramstyle = 'qmark'

# (extension) Transaction isolation levels for Connection.isolation_level,
# matching the java.sql.Connection.TRANSACTION_* constants.
TRANSACTION_NONE = 0
TRANSACTION_READ_UNCOMMITTED = 1
TRANSACTION_READ_COMMITTED = 2
TRANSACTION_REPEATABLE_READ = 4
TRANSACTION_SERIALIZABLE = 8


class JDBCTypeProtocol(typing.Protocol):
    # codeql[py/ineffectual-statement]
    def get(self, rs, column, st):...
    # codeql[py/ineffectual-statement]
    def set(self, ps, column, value):...

_SQLException = None
# java.lang.Exception and ClassNotFoundException, set when the JVM starts
_JavaException = None
_ClassNotFoundException = None
# not currently used, kept paired with _SQLException above
# codeql[py/unused-global-variable]
_SQLTimeoutException = None
_registry: typing.Dict[str, JDBCTypeProtocol] = {}
_types: typing.List[JDBCTypeProtocol] = []


def _nop(x):
    return x

###############################################################################
# Exceptions


class Warning(Exception):
    """Exception raised for important warnings like data truncations while
    inserting, etc. """
    pass


class Error(Exception):
    """Exception that is the base class of all other error exceptions. You can use
    this to catch all errors with one single except statement. Warnings are not
    considered errors and thus should not use this class as base.

    (extension) An error raised for a ``java.sql.SQLException`` has the Java
    exception as its ``__cause__`` and as ``java_exception``, and the
    exception's SQLState and vendor error code as ``sqlstate`` and
    ``errorcode``.  These are None for other errors.
    """
    sqlstate = None
    errorcode = None
    java_exception = None


class InterfaceError(Error, TypeError):
    """ Exception raised for errors that are related to the database interface
    rather than the database itself."""
    pass


class DatabaseError(Error):
    """ Exception raised for errors that are related to the database."""
    pass


class DataError(DatabaseError):
    """ Exception raised for errors that are due to problems with the processed
    data like division by zero, numeric value out of range, etc."""
    pass


class OperationalError(DatabaseError):
    """ Exception raised for errors that are related to the database's operation
    and not necessarily under the control of the programmer, e.g. an unexpected
    disconnect occurs, the data source name is not found, a transaction could not
    be processed, a memory allocation error occurred during processing, etc."""
    pass


class IntegrityError(DatabaseError):
    """ Exception raised when the relational integrity of the database is affected,
    e.g. a foreign key check fails."""
    pass


class InternalError(DatabaseError):
    """ Exception raised when the database encounters an internal error, e.g. the
    cursor is not valid anymore, the transaction is out of sync, etc."""
    pass


class ProgrammingError(DatabaseError):
    """ Exception raised for programming errors, e.g. table not found or already
    exists, syntax error in the SQL statement, wrong number of parameters
    specified, etc."""
    pass


class NotSupportedError(DatabaseError):
    """ Exception raised in case a method or database API was used which is not
    supported by the database, e.g. requesting a .rollback() on a connection that
    does not support transaction or has transactions turned off.
    """
    pass


class _UnsupportedTypeError(InterfaceError, TypeError):
    pass


# The DB-API exception for each SQLState class (its first two characters).
# Based on the table psycopg2 uses, which follows the SQL standard classes.
_SQLSTATE_CLASSES = {
    "08": OperationalError,   # connection exception
    "07": ProgrammingError,   # dynamic SQL error (e.g. wrong number of parameters)
    "0A": NotSupportedError,  # feature not supported
    "20": ProgrammingError,   # case not found for case statement
    "21": ProgrammingError,   # cardinality violation
    "22": DataError,          # data exception
    "23": IntegrityError,     # integrity constraint violation
    "24": InternalError,      # invalid cursor state
    "25": InternalError,      # invalid transaction state
    "26": OperationalError,   # invalid SQL statement name
    "27": OperationalError,   # triggered data change violation
    "28": OperationalError,   # invalid authorization specification
    "2B": InternalError,      # dependent privilege descriptors still exist
    "2D": InternalError,      # invalid transaction termination
    "2F": InternalError,      # SQL routine exception
    "34": OperationalError,   # invalid cursor name
    "38": InternalError,      # external routine exception
    "39": InternalError,      # external routine invocation exception
    "3B": InternalError,      # savepoint exception
    "3D": ProgrammingError,   # invalid catalog name
    "3F": ProgrammingError,   # invalid schema name
    "40": OperationalError,   # transaction rollback
    "42": ProgrammingError,   # syntax error or access rule violation
    "44": ProgrammingError,   # with check option violation
    "53": OperationalError,   # insufficient resources
    "54": OperationalError,   # program limit exceeded
    "55": OperationalError,   # object not in prerequisite state
    "57": OperationalError,   # operator intervention
    "58": OperationalError,   # system error
    "F0": InternalError,      # configuration file error
    "HV": OperationalError,   # foreign data wrapper error
    "P0": InternalError,      # procedural language error
    "XX": InternalError,      # internal error
}

# Full SQLStates that differ from their class.  Several drivers (H2 among
# them) use the ODBC "HY" states, which are mostly a general error.
_SQLSTATE_CODES = {
    "HYC00": NotSupportedError,  # optional feature not implemented
    "HYT00": OperationalError,   # timeout expired
    "HYT01": OperationalError,   # connection timeout expired
    # ODBC 2 states some older drivers still use
    "S0001": ProgrammingError,   # table already exists
    "S0002": ProgrammingError,   # table not found
    "S0011": ProgrammingError,   # index already exists
    "S0012": ProgrammingError,   # index not found
    "S0021": ProgrammingError,   # column already exists
    "S0022": ProgrammingError,   # column not found
}

# JDBC 4 subclasses of SQLException and their DB-API exception.  The class a
# driver chose is checked before the SQLState.
_JAVA_ERRORS = (
    ("java.sql.SQLIntegrityConstraintViolationException", IntegrityError),
    ("java.sql.SQLDataException", DataError),
    ("java.sql.SQLFeatureNotSupportedException", NotSupportedError),
    ("java.sql.SQLSyntaxErrorException", ProgrammingError),
    ("java.sql.SQLInvalidAuthorizationSpecException", OperationalError),
    ("java.sql.SQLNonTransientConnectionException", OperationalError),
    ("java.sql.SQLTransientConnectionException", OperationalError),
    ("java.sql.SQLTimeoutException", OperationalError),
    ("java.sql.SQLTransactionRollbackException", OperationalError),
    ("java.sql.SQLRecoverableException", OperationalError),
)
_javaErrors: typing.List[typing.Tuple[typing.Any, type]] = []


def _classify(ex):
    """ (internal) Find the DB-API exception for a java.sql.SQLException.

    The exception is checked first, then the exceptions chained to it with
    getNextException() (a batch update reports the failing statement there)
    and getCause().  Returns the class and the exception that decided it, or
    (None, ex) if nothing is recognized.
    """
    pending = [ex]
    # Bounded, in case a driver chains exceptions in a cycle
    for _ in range(16):
        if not pending:
            break
        e = pending.pop(0)
        for jcls, cls in _javaErrors:
            if isinstance(e, jcls):
                return cls, e
        if isinstance(e, _SQLException):
            state = e.getSQLState()
            if state is not None:
                state = str(state).upper()
                cls = _SQLSTATE_CODES.get(state) or _SQLSTATE_CLASSES.get(state[:2])
                if cls is not None:
                    return cls, e
            nxt = e.getNextException()
            if nxt is not None:
                pending.append(nxt)
        cause = e.getCause()
        if cause is not None:
            pending.append(cause)
    return None, ex


def _dbapiError(ex, cls=None, message=None, default=DatabaseError):
    """ (internal) Create the DB-API exception to raise for a Java exception.

    The class is ``cls`` if given, otherwise the one found by ``_classify``,
    otherwise ``InterfaceError`` for a driver class that cannot be loaded,
    otherwise ``default``.  Raise the result ``from ex``.
    """
    found, source = _classify(ex)
    if cls is None:
        cls = found
    if cls is None:
        cls = InterfaceError if isinstance(ex, _ClassNotFoundException) else default
    # Report the exception that decided the class (for a batch, the failing
    # statement rather than the batch); java_exception keeps the whole chain.
    if not isinstance(source, _SQLException):
        source = ex
    if message is None:
        message = source.getMessage()
        message = str(message) if message is not None else str(source.getClass().getName())
    err = cls(message)
    if isinstance(source, _SQLException):
        state = source.getSQLState()
        err.sqlstate = str(state) if state is not None else None
        err.errorcode = int(source.getErrorCode())
    err.java_exception = ex
    return err


class _SQLErrors(object):
    """ (internal) Raise a Java exception leaving the block as a DB-API exception.

    Every public entry point that calls JDBC goes through this, so the module
    only raises the PEP 249 exceptions.  Subclasses of java.lang.Exception are
    translated; a java.lang.Error (such as OutOfMemoryError) is not, as it is
    not a database error.  ``default`` is used when the
    exception is not recognized, and ``remap`` replaces a class found for it
    where the call documents a different one.
    """
    __slots__ = ("_default", "_remap")

    def __init__(self, default=DatabaseError, remap=None):
        self._default = default
        self._remap = remap

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc is not None and _JavaException is not None and isinstance(exc, _JavaException):
            cls = None
            if self._remap:
                found, _ = _classify(exc)
                cls = self._remap.get(found)
            raise _dbapiError(exc, cls, default=self._default) from exc
        return False


def _translated(func):
    """ (internal) Decorate a public function so it raises DB-API exceptions only. """
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as ex:
            if _JavaException is not None and isinstance(ex, _JavaException):
                raise _dbapiError(ex) from ex
            raise
    return wrapper


###############################################################################
# Types


class JDBCType(JDBCTypeProtocol):
    def __init__(self, name, code=None, getter=None, setter=None):
        """ (internal) Create a new JDBC type. """
        if isinstance(name, (str, type(None))):
            self._name = name
            self._values = [name]
        else:
            self._name = name[0]
            self._values = name
        self._code = code
        self._getter = getter
        self._setter = setter
        if code is not None:
            _registry[code] = self
        if name is not None:
            _registry[self._name.upper()] = self
        _types.append(self)
        if _jpype.isStarted():
            java = _jpype._JPackage("java")
            self._initialize(java.sql.CallableStatement,
                             java.sql.PreparedStatement, java.sql.ResultSet)

    def _initialize(self, cs, ps, rs):
        """ Called after the JVM starts initialize Java resources """
        if self._getter is None:
            self._getter = "getObject"
        self._rsget = getattr(rs, self._getter)
        self._csget = getattr(cs, self._getter, None)
        if self._setter is None:
            self._setter = "setObject"
        self._psset = getattr(ps, self._setter)

    def get(self, rs, column, st):
        """ A method to retrieve a specific JDBC type.

        To use a getter add the fetch method to the JDBC type matching the
        column type to be pulled.  For example, to set the getter for FLOAT to
        use the OBJECT getter, use  ``cx.getter[FLOAT] = OBJECT.get``.

        Not all getters are available on all database drivers.  Consult the
        database driver documentation for details.
        """
        try:
            if st:
                return self._csget(rs, column)
            return self._rsget(rs, column)
        except _JavaException as ex:
            raise _dbapiError(ex, message="Unable to get '%s' using '%s'" %
                              (self._name, self._getter)) from ex

    def set(self, ps, column, value):
        """ A method used to set a parameter to a query.

        To use a setter place the set method in the setter dict corresponding.
        For example, if the database supports Blob types, the default handler
        for BLOB can be changed from OBJECT to BLOB with
        ``cx.setter[BLOB] = BLOB.set``.

        Not all setters are available on all database drivers.  Consult the
        database driver documentation for details.
        """
        # Set the column with the specialized method
        try:
            if self._psset._matches(ps, column, value):
                return self._psset(ps, column, value)
            # Otherwise, try to set with the generic method
            return ps.setObject(column, value)
        except _JavaException as ex:
            raise _dbapiError(ex) from ex
        except TypeError as ex:
            raise InterfaceError("Unable to convert '%s' into '%s'" % (
                type(value).__name__, self._name)) from ex
        except OverflowError as ex:
            raise InterfaceError("Unable to convert '%s' into '%s' calling '%s'" % (
                type(value).__name__, self._name, self._setter)) from ex

    def __repr__(self):
        if self._name is None:
            return ""
        return self._name

    def __eq__(self, other):
        return other in self._values

    def __hash__(self):
        return hash(self._name)


class _JDBCTypePrimitive(JDBCType):
    def get(self, rs, column, st):
        try:
            if st:
                rc = self._csget(rs, column)
            else:
                rc = self._rsget(rs, column)
            if rc == 0 and rs.wasNull():
                return None
            return rc
        except _JavaException as ex:
            raise _dbapiError(ex, message="Unable to get '%s' using '%s'" %
                              (self._name, self._getter)) from ex


# From https://www.cis.upenn.edu/~bcpierce/courses/629/jdkdocs/guide/jdbc/getstart/mapping.doc.html
# DATALINK = JDBCType('DATALINK',70)
# DISTINCT= JDBCType('DISTINCT',2001)
# REF_CURSOR = JDBCType('REF_CURSOR',2012)
# STRUCT = JDBCType('STRUCT',2002)
ARRAY = JDBCType('ARRAY', 2003, 'getArray', 'setArray')
BIGINT = _JDBCTypePrimitive('BIGINT', -5, 'getLong', 'setLong')
BIT = JDBCType('BIT', -7, 'getBoolean', 'setBoolean')
BLOB = JDBCType('BLOB', 2004, 'getBlob', 'setBlob')
BOOLEAN = _JDBCTypePrimitive('BOOLEAN', 16, 'getBoolean', 'setBoolean')
CHAR = JDBCType('CHAR', 1, 'getString', 'setString')
CLOB = JDBCType('CLOB', 2005, 'getClob', 'setClob')
DATE = JDBCType('DATE', 91, 'getDate', 'setDate')
DOUBLE = _JDBCTypePrimitive('DOUBLE', 8, 'getDouble', 'setDouble')
INTEGER = _JDBCTypePrimitive('INTEGER', 4, 'getInt', 'setInt')
OBJECT = JDBCType('OBJECT', 2000)
LONGNVARCHAR = JDBCType('LONGNVARCHAR', -16, 'getString', 'setString')
LONGVARBINARY = JDBCType('LONGVARBINARY', -4, 'getBytes', 'setBytes')
LONGVARCHAR = JDBCType('LONGVARCHAR', -1, 'getString', 'setString')
NCHAR = JDBCType('NCHAR', -15, 'getString', 'setString')
NCLOB = JDBCType('NCLOB', 2011, 'getNClob', 'setNClob')
NULL = JDBCType('NULL', 0)
NUMERIC = JDBCType('NUMERIC', 2, 'getBigDecimal', 'setBigDecimal')
NVARCHAR = JDBCType('NVARCHAR', -9, 'getClob', 'setClob')
OTHER = JDBCType('OTHER', 1111)
REAL = _JDBCTypePrimitive('REAL', 7, 'getFloat', 'setFloat')
REF = JDBCType('REF', 2006, 'getRef', 'setRef')
ROWID = JDBCType('ROWID', -8, 'getRowId', 'setRowId')
RESULTSET = JDBCType('RESULTSET', -10, 'getObject', 'setObject')
SMALLINT = _JDBCTypePrimitive('SMALLINT', 5, 'getShort', 'setShort')
SQLXML = JDBCType('SQLXML', 2009, 'getSQLXML', 'setSQLXML')
TIME = JDBCType('TIME', 92, 'getTime', 'setTime')
TIME_WITH_TIMEZONE = JDBCType('TIME_WITH_TIMEZONE', 2013, 'getTime', 'setTime')
TIMESTAMP = JDBCType('TIMESTAMP', 93, 'getTimestamp', 'setTimestamp')
TIMESTAMP_WITH_TIMEZONE = JDBCType(
    'TIMESTAMP_WITH_TIMEZONE', 2014, 'getTimestamp', 'setTimestamp')
TINYINT = _JDBCTypePrimitive('TINYINT', -6, 'getShort', 'setShort')
VARBINARY = JDBCType('VARBINARY', -3, 'getBytes', 'setBytes')
VARCHAR = JDBCType('VARCHAR', 12, 'getString', 'setString')

# Aliases required by DBAPI2
STRING = JDBCType(['STRING', 'CHAR', 'NCHAR', 'NVARCHAR', 'VARCHAR', 'OTHER'], None,
                  'getString', 'setString')
TEXT = JDBCType(['TEXT', 'CLOB', 'LONGVARCHAR', 'LONGNVARCHAR', 'NCLOB', 'SQLXML'], None,
                'getString', 'setString')
BINARY = JDBCType(['BINARY', 'BLOB', 'LONGVARBINARY', 'VARBINARY'], -2,
                  'getBytes', 'setBytes')
NUMBER = JDBCType(['NUMBER', 'BOOLEAN', 'BIGINT', 'BIT', 'INTEGER', 'SMALLINT', 'TINYINT'], None,
                  'getObject', 'setObject')
FLOAT = _JDBCTypePrimitive(['FLOAT', 'REAL', 'DOUBLE'], 6,
                           'getDouble', 'setDouble')
DECIMAL = JDBCType(['DECIMAL', 'NUMERIC'], 3,
                   'getBigDecimal', 'setBigDecimal')
DATETIME = TIMESTAMP

# Special types
ASCII_STREAM = JDBCType(None, None, 'getAsciiStream', 'setAsciiStream')
BINARY_STREAM = JDBCType(None, None, 'getBinaryStream', 'setBinaryStream')
CHARACTER_STREAM = JDBCType(
    None, None, 'getCharacterStream', 'setCharacterStream')
NCHARACTER_STREAM = JDBCType(
    None, None, 'getNCharacterStream', 'setNCharacterStream')
URL = JDBCType(None, None, 'getURL', 'setURL')

# The converters are defined in a customizer


def _asPython(x):
    return x._py()


def _offsetTimeToPy(v):
    """ Convert a java.time.OffsetTime (the default getObject() result for
    TIME_WITH_TIMEZONE on drivers that support java.time natively) into a
    timezone-aware datetime.time. """
    offset = datetime.timezone(datetime.timedelta(seconds=v.getOffset().getTotalSeconds()))
    return datetime.time(v.getHour(), v.getMinute(), v.getSecond(),
                         v.getNano() // 1000, offset)


def _offsetDateTimeToPy(v):
    """ Convert a java.time.OffsetDateTime (the default getObject() result
    for TIMESTAMP_WITH_TIMEZONE on drivers that support java.time natively)
    into a timezone-aware datetime.datetime. """
    offset = datetime.timezone(datetime.timedelta(seconds=v.getOffset().getTotalSeconds()))
    d = v.toLocalDate()
    t = v.toLocalTime()
    return datetime.datetime(d.getYear(), d.getMonthValue(), d.getDayOfMonth(),
                             t.getHour(), t.getMinute(), t.getSecond(),
                             t.getNano() // 1000, offset)


# This maps the types reported by the columns to the type used for the getter
# and converter
_default_map = {ARRAY: OBJECT, OBJECT: OBJECT, NULL: OBJECT,
                REF: OBJECT, ROWID: OBJECT, RESULTSET: OBJECT,
                TIME_WITH_TIMEZONE: OBJECT, TIMESTAMP_WITH_TIMEZONE: OBJECT,
                NVARCHAR: STRING, CHAR: STRING,
                NCHAR: STRING, VARCHAR: STRING, BINARY: BINARY,
                BLOB: BINARY, LONGVARBINARY: BINARY, VARBINARY: BINARY,
                NUMBER: NUMBER, BOOLEAN: BOOLEAN, BIGINT: BIGINT,
                BIT: BIT, INTEGER: INTEGER, SMALLINT: SMALLINT,
                TINYINT: TINYINT, FLOAT: FLOAT, REAL: REAL,
                DECIMAL: DECIMAL, NUMERIC: NUMERIC,
                DATE: DATE, TIMESTAMP: TIMESTAMP, TIME: TIME,
                CLOB: STRING, NCLOB: STRING, STRING: STRING,
                TEXT: STRING, SQLXML: STRING, LONGVARCHAR: STRING,
                LONGNVARCHAR: STRING, DOUBLE: DOUBLE, OTHER: OBJECT
                }

_default_setters: typing.Dict[typing.Any, typing.Union[JDBCType, _JDBCTypePrimitive]] = {}

# Fallback for SETTERS_BY_TYPE: (java interface, JDBCType) pairs checked
# with issubclass() when the exact-type lookup in _default_setters misses.
_default_setters_by_interface: typing.List[typing.Tuple[typing.Any, JDBCTypeProtocol]] = []

_default_converters : typing.Dict[typing.Any, typing.Callable] = {}

_default_adapters : typing.Dict[typing.Any, typing.Any] = {}


# Setters take (connection, meta, col, type) -> JDBCTYPE
def SETTERS_BY_META(cx, meta, col, ptype):
    """ Option for setters to use the metadata of the parameters.

    On some databases this option is useless as they do not track parameter
    types.  This method can be cached for faster performance when the are lots
    of parameters.  Usually types can only be determined accurately on inserts
    into defined columns.
    """
    return _default_map[_registry[meta.getParameterType(col + 1)]]


SETTERS_BY_META._cachable = True  # type: ignore[attr-defined]


def SETTERS_BY_TYPE(cx, meta, col, ptype):
    """ Option for setters to use the type of the object passed.

    This option looks at the type of the parameter being passed
    from Python after adapters have been applied to determine the
    best setter.
    """
    s = _default_setters.get(ptype, None)
    if s is not None:
        return s
    # A value fetched from the database (java.sql.Array/Blob/Clob/...)
    # always comes back as some vendor-specific concrete class
    # implementing the interface, never the interface itself, so it will
    # never match the exact-type lookup above.  Fall back to checking
    # against the JDBC interfaces those getters can return.
    for jtype, jdbctype in _default_setters_by_interface:
        if issubclass(ptype, jtype):
            return jdbctype
    return None


# Getters take (connection, meta, col) -> JDBCTYPE
def GETTERS_BY_TYPE(cx, meta, idx):
    """ Option for getters to determine column type by the JDBC type.

    This option is the default option that uses the type code supplied in
    the metadata.  On some databases it is better to use the name.
    If the type code is OTHER, it will attempt to find a type by name.
    New types can be created with JDBCType for database specific types.
    """
    tp = _registry[meta.getColumnType(idx + 1)]
    if tp == OTHER:
        # Other may be found by name
        name = str(meta.getColumnTypeName(idx + 1)).upper()
        return _registry.get(name, tp)
    return _default_map[tp]


def GETTERS_BY_NAME(cx, meta, idx):
    """ Option for getters to determine column type by the column name.

    This option uses the column name to select the type.  It looks up
    the column type name, converts it to uppercase, and then searches
    for a matching type.  It falls back to the type code meta information if
    the type name cannot be found in the registry.  New types can be created
    using JDBCType for database specific types such as ``JSON``.
    """
    name = str(meta.getColumnTypeName(idx + 1)).upper()
    tp = _registry.get(name, None)
    if tp is None:
        tp = _registry[meta.getColumnType(idx + 1)]
    return _default_map.get(tp, tp)


###############################################################################
# Connection

_default = object()


@_translated
def connect(dsn, *, driver=None, driver_args=None,
            adapters=_default, converters=_default,
            getters=GETTERS_BY_TYPE, setters=SETTERS_BY_TYPE, **kwargs):
    """ Create a connection to a database.

    Arguments to the driver depend on the database type.

    Args:
       dsn (str): The database connection string for JDBC.
       driver (str, optional): A JDBC driver to load.
       driver_args: Arguments to the driver.  This may either be a dict,
          java.util.Properties.  If not supplied, kwargs are used as the
          parameters for the JDBC connection.
       *kwargs: Arguments to the driver if not supplied as
          driver_args.

    Raises:
       Error if the connection cannot be established.

    Returns:
       A new connection if successful.
    """
    Properties = _jpype.JClass("java.util.Properties")
    if driver:
        _jpype.JClass('java.lang.Class').forName(
            driver, True, _jpype.JPypeClassLoader).newInstance()
    DM = _jpype.JClass('java.sql.DriverManager')
    # DM.setLogStream(_jpype.JClass("java.lang.System").out)

    # User is supplying Java properties
    if isinstance(driver_args, Properties):
        connection = DM.getConnection(dsn, driver_args)

    # User is supplying a mapping that can be converted Properties
    elif isinstance(driver_args, typing.Mapping):
        info = Properties()
        for k, v in driver_args.items():
            info.setProperty(k, v)
        connection = DM.getConnection(dsn, info)

    # User supplied nothing: use the kwargs, if any, as the driver properties
    elif driver_args is None:
        if kwargs:
            info = Properties()
            for k, v in kwargs.items():
                info.setProperty(k, v)
            connection = DM.getConnection(dsn, info)
        else:
            connection = DM.getConnection(dsn)

    else:
        raise _UnsupportedTypeError(
            "driver_args must be a mapping or java.util.Properties, not '%s'"
            % type(driver_args).__name__)

    return Connection(connection, adapters, converters, setters, getters)


class Connection(object):
    """ Connection provides access to a JDBC database.

    Connections are managed and can be used as part of a Python 'with' statement.
    Connections close automatically when they are garbage collected, at the
    end of a with statement scope, or when manually closed.  Once a connection
    is closed all operations using the database will raise an Error.
    """
    Error = Error
    Warning = Warning
    InterfaceError = InterfaceError
    DatabaseError = DatabaseError
    InternalError = InternalError
    OperationalError = OperationalError
    ProgrammingError = ProgrammingError
    IntegrityError = IntegrityError
    DataError = DataError
    NotSupportedError = NotSupportedError

    def __init__(self, jconnection, adapters, converters, setters, getters):
        self._jcx = jconnection
        # Required by PEP 249
        # https://www.python.org/dev/peps/pep-0249/#commit
        try:
            # Some driver do not support this feature.
            # https://github.com/jpype-project/jpype/issues/1003
            self._jcx.setAutoCommit(False)
        except _SQLException as ex:
            if not isinstance(ex, _jpype.JClass("java.sql.SQLFeatureNotSupportedException")):
                raise

        # Handle defaults
        if adapters is _default:
            adapters = dict(_default_adapters)
        if adapters is None:
            adapters = {}
        if converters is _default:
            converters = dict(_default_converters)
        if converters is None:
            converters = {}

        self._closed = False
        self._batch = jconnection.getMetaData().supportsBatchUpdates()
        self._adapters = adapters
        self._converters = converters
        self._getters = getters
        self._setters = setters

    @property
    def adapters(self):
        """ Adapters are used to convert Python types into JDBC types.

        Adapters are stored in a mapping from incoming type to an adapter
        function.  Adapters set on a connection apply only to that connection.
        Adapters can be overridden when calling the ``.execute*()`` method.

        Adapters can also be set on the JDBC types directly.
        """
        return self._adapters

    @adapters.setter
    def adapters(self, v):
        if v is None:
            v = {}
        if not isinstance(v, typing.Mapping):
            raise _UnsupportedTypeError("Mapping is required")
        self._adapters = v

    @property
    def converters(self):
        """Converters are applied when retrieving a JDBC type from the database."""
        return self._converters

    @converters.setter
    def converters(self, v):
        if v is None:
            v = {}
        if not isinstance(v, typing.Mapping):
            raise _UnsupportedTypeError("Mapping is required")
        self._converters = v

    @property
    def getters(self):
        """Getters are used to retrieve JDBC types from the database following
        a ``.fetch*()``.

        Getters should be a function taking (connection, meta, col) -> JDBCTYPE
        """
        return self._getters

# Setters take (connection, meta, col, type) -> JDBCTYPE
    @getters.setter
    def getters(self, v):
        self._getters = v

    @property
    def setters(self):
        """ Setters are used to set parameters to ``.execute*()`` methods.

        Setters should be a function taking (connection, meta, col, type) -> JDBCTYPE
        """
        return self._setters

    @setters.setter
    def setters(self, v):
        self._setters = v

    def __setattr__(self, name, value):
        if isinstance(vars(type(self)).get(name, None), property):
            super().__setattr__(name, value)
            return
        if not name.startswith("_"):
            raise AttributeError("'%s' cannot be set" % name)
        super().__setattr__(name, value)

    def _close(self):
        if self._closed or not _jpype.isStarted():
            return
        if not self._jcx.isClosed():
            self._jcx.close()
        self._closed = True

    def __enter__(self):
        return self

    @_translated
    def __exit__(self, exception_type, exception_value, traceback):
        self._close()

    def __del__(self):
        # fixme: Python will not behave well under garbage collection, e.g. some attributes of the instance could already be gone.
        # only the context manager protocol will handle clean up correctly.
        try:
            self._close()
        except Exception:  # pragma: no cover
            pass

    @_translated
    def close(self):
        """ Close the connection immediately (rather than whenever .__del__() is called).

        The connection will be unusable from this point forward; an Error (or
        subclass) exception will be raised if any operation is attempted with
        the connection. The same applies to all cursor objects trying to use
        the connection. Note that closing a connection without committing the
        changes first will cause an implicit rollback to be performed.  """
        self._validate()
        self._close()

    @_translated
    def commit(self):
        """Commit any pending transaction to the database.

        Calling commit on a connection that does not support the operation
        will raise NotSupportedError.
        """
        self._validate()
        if self._jcx.getAutoCommit():
            raise NotSupportedError("Autocommit is enabled")
        with _SQLErrors(OperationalError):
            self._jcx.commit()

    @_translated
    def rollback(self):
        """Rollback the transaction.

        This method is optional since not all databases provide transaction
        support.  Calling rollback on a connection that does not support it 
        will raise NotSupportedError.

        In case a database does provide transactions this method causes the
        database to roll back to the start of any pending transaction. Closing
        a connection without committing the changes first will cause an
        implicit rollback to be performed.
        """
        self._validate()
        if self._jcx.getAutoCommit():
            raise NotSupportedError("Autocommit is enabled", self.autocommit)
        with _SQLErrors(OperationalError):
            self._jcx.rollback()

    @_translated
    def cursor(self):
        """ Return a new Cursor Object using the connection. """
        self._validate()
        return Cursor(self)

    def _validate(self):
        if self._closed or self._jcx.isClosed():
            raise ProgrammingError

    @property
    def connection(self):
        """ Get the JDBC connection that is backing this Python
        Connection object.

        This can be used to retrieve additional metadata and other features
        that are outside the scope of the DBAPI driver.
        """
        return self._jcx

    @property
    @_translated
    def autocommit(self):
        """ bool: Property controlling autocommit behavior.

        By default, connects are not autocommit.  Setting autocommit
        will result in commit and rollback producing a ProgrammingError.
        """
        self._validate()
        return self._jcx.getAutoCommit()

    @autocommit.setter
    @_translated
    def autocommit(self, enabled):
        self._validate()
        self._jcx.setAutoCommit(enabled)

    @property
    @_translated
    def isolation_level(self):
        """ (extension) Property controlling the transaction isolation level.

        The value is one of ``TRANSACTION_NONE``, ``TRANSACTION_READ_UNCOMMITTED``,
        ``TRANSACTION_READ_COMMITTED``, ``TRANSACTION_REPEATABLE_READ``, or
        ``TRANSACTION_SERIALIZABLE``.  Not every level is supported by every
        database; consult the JDBC driver documentation for details.  Setting
        an unsupported level will raise NotSupportedError.
        """
        self._validate()
        return self._jcx.getTransactionIsolation()

    @isolation_level.setter
    @_translated
    def isolation_level(self, level):
        self._validate()
        # An unsupported level is documented as NotSupportedError, whether
        # the driver reports it as unsupported or as an invalid value.
        with _SQLErrors(NotSupportedError, remap={DataError: NotSupportedError}):
            self._jcx.setTransactionIsolation(level)

    @property
    @_translated
    def typeinfo(self):
        """ list: The list of types that are supported by this driver.

        This is useful to find out the capabilities of the driver.
        """
        self._validate()
        out = {}
        metadata = self._jcx.getMetaData()
        with metadata.getTypeInfo() as resultSet:
            while resultSet.next():
                try:
                    key = str(resultSet.getString("TYPE_NAME"))
                    out[key] = _registry[resultSet.getInt("DATA_TYPE")]
                except KeyError as ex:  # pragma: no cover
                    raise DatabaseError("Unknown data type '%s'" % key) from ex
        return out


###############################################################################
# Cursor


class Cursor(object):
    """ Cursors are used to execute queries and retrieve results.

    Part PreparedStatement, part ResultSet,  Cursors are a mixture of
    both.  The native resultSet can be accessed with ``resultSet``.

    Cursors are managed and can be as part of a Python with statement.
    Cursors close automatically when they are garbage collected, at the
    end of a with statement scope, or when manually closed.  Once a cursor
    is closed all operations using the database will raise an Error.
    """

    def __init__(self, connection):
        if not isinstance(connection, Connection):
            raise TypeError
        self._connection = connection
        self._jcx = connection._jcx
        self._resultSet = None
        self._statement = None
        self._mayHaveMarkers = False
        self._rowcount = -1
        self._arraysize = 1
        self._description = None
        self._closed = False
        self._resultGetters = None
        self._thread = threading.get_ident()
        self._last = None
        self._parameterTypes = None
        self._getters = None
        self._setters = None
        self._converters = None
        self._columnTypes = None
        self._code = None
        self._adapters = None

    def _close(self):
        if self._closed or not _jpype.isStarted():
            return
        self._finish()
        self._closed = True

    def _setParams(self, params):
        cx = self._connection

        if isinstance(params, str):
            raise _UnsupportedTypeError(
                "parameters must be a sequence of values")
        elif isinstance(params, typing.Mapping):
            raise _UnsupportedTypeError("mapping parameters not supported")
        elif not isinstance(params, typing.Iterable):
            raise _UnsupportedTypeError("'%s' parameters not supported" % type(params).__name__)  # pragma: no cover

        param_tuple = tuple(params)

        # A parameterless statement is only checked for qmark style markers,
        # when its text contains "?", so other statements skip the metadata lookup,
        # which costs a round trip on some drivers and raises on some strict
        # drivers.  Some drivers execute a statement whose markers were
        # never set, so the check cannot wait for a failure (#1646).
        if not param_tuple:
            if self._mayHaveMarkers:
                self._checkNoMarkers()
            return

        meta = self._statement.getParameterMetaData()
        count = meta.getParameterCount()

        if len(param_tuple) != count:
            raise ProgrammingError(
                "incorrect number of parameters (%d!=%d)" % (count, len(param_tuple)))
        # Filled in below for this row only; the types given are left alone.
        if self._parameterTypes:
            types = list(self._parameterTypes)
        else:
            types = [None] * count

        for i, p in enumerate(param_tuple):
            # Find and apply the adapter
            a = cx._adapters.get(type(p), None)
            if a:
                p = a(p)

            # Get or create setter
            s = types[i]
            if s is None:
                s = cx._setters(cx, meta, i, type(p))
                types[i] = s
            if s is None:
                raise _UnsupportedTypeError(
                    "no setter found for '%s'" % type(p).__name__)
            s.set(self._statement, i + 1, p)

        # Cache
        if hasattr(cx._setters, "_cachable"):
            self._parameterTypes = types

    def _checkNoMarkers(self):
        """ Raise ProgrammingError if the statement has parameter markers. """
        # Checked once per prepared statement, such as for each set of an
        # executemany.
        self._mayHaveMarkers = False
        try:
            meta = self._statement.getParameterMetaData()
            # Some drivers return null rather than raising.
            if meta is None:
                return
            count = meta.getParameterCount()
        except _jpype._JException:
            # A strict driver raises here for a statement with no markers,
            # and an old one may not implement the lookup at all.
            return
        if count:
            raise ProgrammingError(
                "incorrect number of parameters (%d!=0)" % count)

    def _onResultSet(self, rs):
        meta = rs.getMetaData()
        self._resultSet = rs
        self._resultSetMeta = meta
        self._resultSetCount = meta.getColumnCount()
        self._columnTypes = None

    def _fetchRow(self, converters, types=None):
        cx = self._connection
        count = self._resultSetCount
        meta = self._resultSetMeta

        byPosition = False
        if converters is _default:
            converters = cx._converters
        if isinstance(converters, typing.Sequence):
            if len(converters) != count:
                raise ProgrammingError("converter list size incorrect")
            byPosition = True

        # types= given to a fetch apply to that call only
        if types is None:
            if self._columnTypes is None:
                gk = cx._getters
                # We need the type information for the columns
                self._columnTypes = [gk(cx, meta, i) for i in range(count)]
            types = self._columnTypes
        if len(types) != count:
            raise ProgrammingError("incorrect number of columns")
        try:
            row = []
            for idx in range(count):
                tp = types[idx]
                # Fetch the value
                value = tp.get(self._resultSet, idx + 1, False)
                if value is None or converters is None:
                    row.append(value)
                elif byPosition:
                    # find the column converter by type
                    converter = converters[idx]
                    row.append(converter(value))
                else:
                    # find the column converter by type
                    converter = converters.get(type(value), _nop)
                    row.append(converter(value))
            return row
        except Error:
            # Already a DB-API error, e.g. from a getter
            raise
        except TypeError as ex:
            raise _UnsupportedTypeError(str(ex)) from ex

    def _validate(self):
        """ Called before any method that requires the statement to be open. """
        if self._closed or self._jcx.isClosed():
            raise ProgrammingError("Cursor is closed")
        if threading.get_ident() != self._thread:
            raise ProgrammingError("Threading error")

    def _check_executed(self):
        """ Called before any method that requires the resultSet to be open. """
        if self._closed or self._jcx.isClosed() or threading.get_ident() != self._thread:
            raise ProgrammingError("Cursor is closed")
        if self._resultSet is None:
            raise ProgrammingError("execute() first")

    def _finish(self):
        if self._resultSet is not None:
            self._resultSet.close()
            self._resultSet = None
        if self._statement is not None:
            self._statement.close()
            self._statement = None
        self._rowcount = -1
        self._description = None
        self._last = None

    @property
    def resultSet(self):
        """ Get the Java result set if available.

        The object will be closed on the next call to ``.execute*()``.
        """
        return self._resultSet

    @property
    @_translated
    def parameters(self):
        """ (extension) Parameters is a read-only attribute. It is a sequence
        of 6-item sequences.

        Each of these sequences contains information describing one result
        column:

        - type_name
        - jdbc_type
        - parameter_mode (1=in, 2=in/out, 4=out)
        - precision
        - scale
        - null_ok

        This can only be used after execute or callproc.
        """
        desc = []
        if not self._statement:
            raise ProgrammingError("No statement")
        meta = self._statement.getParameterMetaData()
        for i in range(1, meta.getParameterCount() + 1):
            desc.append((str(meta.getParameterTypeName(i)),
                         _registry[meta.getParameterType(i)],
                         meta.getParameterMode(i),
                         meta.getPrecision(i),
                         meta.getScale(i),
                         meta.isNullable(i),))
        return desc

    @property
    @_translated
    def description(self):
        """ Description is a read-only attribute. It is a sequence of 7-item
        sequences.

        Each of these sequences contains information describing one result
        column:

        - name (the column's ``AS`` alias if the query specified one,
          otherwise its plain name)
        - type_code
        - display_size
        - internal_size
        - precision
        - scale
        - null_ok

        This can only be used if the last query produced a result set.
        """
        if self._description is not None:
            return self._description
        desc = []
        if not self._resultSet:
            return None
        meta = self._resultSet.getMetaData()
        for i in range(1, meta.getColumnCount() + 1):
            size = meta.getColumnDisplaySize(i)
            desc.append((str(meta.getColumnLabel(i)),
                         str(meta.getColumnTypeName(i)),
                         size,
                         size,
                         meta.getPrecision(i),
                         meta.getScale(i),
                         meta.isNullable(i),))
        self._description = desc
        return desc

    @property
    def rowcount(self):
        """ This read-only attribute specifies the number of rows that the last
        .execute*() affected (for DML statements like UPDATE or INSERT).

        The attribute is -1 in case no .execute*() has been performed on the
        cursor or the rowcount of the last operation cannot be determined by
        the interface.  JDBC does not support getting the number of rows
        returned from SELECT, so for most drivers rowcount will be -1 after a
        SELECT statement.
        """
        return self._rowcount

    @_translated
    def close(self):
        """ Close the cursor now (rather than whenever __del__ is called).

        The cursor will be unusable from this point forward; an Error (or
        subclass) exception will be raised if any operation is attempted with
        the cursor.
        """
        self._validate()
        self._close()

    @_translated
    def callproc(self, procname, parameters=(), *, types=None):
        """ Call a stored procedure.

        (Not all JDBC drivers support this method)

        Call a stored database procedure with the given name. The sequence of
        parameters must contain one entry for each argument that the procedure
        expects. The result of the call is returned as modified copy of the
        input sequence. Input parameters are left untouched, output and
        input/output parameters replaced with possibly new values.

        For type output and input/output arguments, it is best to use
        types keyword argument to select the appropriate getters for the 
        returned arguments.  Converters are applied to output parameters.

        The procedure may also provide a result set as output. This must then
        be made available through the standard .fetch*() methods. 

        The procedure name is placed directly into the ``CALL`` statement, so
        it must never come from untrusted input.
        """
        try:
            self._validate()
            self._finish()
            if not isinstance(procname, str):
                raise _UnsupportedTypeError(
                    "procname must be str, not '%s'" % type(procname).__name__)
            if not isinstance(parameters, typing.Sequence):
                raise _UnsupportedTypeError(
                    "parameters must be sequence, not '%s'" % type(procname).__name__)
            query = "{CALL %s(%s)}" % (
                procname, ",".join("?" * len(parameters)))
            with _SQLErrors(ProgrammingError):
                self._statement = self._jcx.prepareCall(query)

            # This is a special one as we need to deal with in and out arguments
            out = list(parameters)
            cx = self._connection
            # Skip inspecting parameter metadata entirely for parameterless
            # calls.  Some strict JDBC drivers raise when
            # getParameterMetaData() is called on a statement with no
            # parameter markers.
            if not parameters:
                meta = None
                count = 0
                types = []
            else:
                meta = self._statement.getParameterMetaData()
                count = meta.getParameterCount()
                if types is None:
                    types = [None] * count
                else:
                    if len(types) != count:
                        raise ProgrammingError(
                            "expected '%d' types, got '%d'" % (count, len(types)))
                    # Filled in below; the caller's sequence is left alone.
                    types = list(types)
            for i in range(count):
                # Lookup the JDBC Type
                p = parameters[i]
                a = cx._adapters.get(type(p), None)
                if a is not None:
                    p = a(p)

                if types[i] is None:
                    types[i] = cx._setters(cx, meta, i, type(p))
                jdbcType = types[i]
                if jdbcType is None:
                    raise _UnsupportedTypeError(
                        "no setter found for '%s'" % type(p).__name__)

                # OUT and INOUT are registered on the statement.  The JDBC type
                # code comes from the driver's parameter metadata because the
                # PEP 249 aliases (STRING, NUMBER, ...) have no code of their own.
                mode = meta.getParameterMode(i + 1)
                if mode in (2, 4):
                    if mode == 2:
                        jdbcType.set(self._statement, i + 1, p)
                    self._statement.registerOutParameter(
                        i + 1, meta.getParameterType(i + 1))
                else:
                    # IN (or a driver that does not report the mode)
                    jdbcType.set(self._statement, i + 1, p)
                    types[i] = None

            if self._statement.execute():
                self._onResultSet(self._statement.getResultSet())
            self._rowcount = self._statement.getUpdateCount()

            for i, t in enumerate(types):
                if t is None:
                    continue

                # Fetch the output value and apply the connection converter
                converters = cx._converters
                value = t.get(self._statement, i + 1, True)
                if value is None or converters is None:
                    out[i] = value
                else:
                    out[i] = converters.get(type(value), _nop)(value)

            return out

        # Restore the defaults
        except Exception as ex:
            self._converters = self._connection._converters
            self._getters = self._connection._getters
            raise ex
        finally:
            self._adapters = self._connection._adapters
            self._setters = self._connection._setters

    @_translated
    def execute(self, operation, parameters=None, *, types=None, keys=False):
        """
        Prepare and execute a database operation (query or command).

        Parameters may be provided as sequence and will be bound to variables
        in the operation. Variables are specified in a qmark notation.  JDBC
        does not support mapping style parameters.

        After executing a statement, the rowcount will be updated.  If the
        statement has no result set then the rowcount will be -1.  A statement
        can produce multiple result sets.  Use ``.nextset()`` to traverse the
        sets.

        Parameters:
           operation (str): A statement to be executed.
           parameters (list, optional): A list of parameters for the statement.
              The number of parameters must match the number required by the
              statement or an Error will be raised.
           keys (bool, optional): Specify if the keys should be available to 
              retrieve. (Default False) 

        Returns:
           This cursor.
        """
        self._last = None
        self._parameterTypes = types
        self._validate()
        self._finish()
        if parameters is None:
            parameters = ()
        if not isinstance(parameters, (typing.Sequence, typing.Iterable, typing.Iterator)):
            raise _UnsupportedTypeError(
                "parameters are of unsupported type '%s'" % type(parameters).__name__)
        # complete the previous operation
        self._prepare(operation, keys)
        self._mayHaveMarkers = "?" in operation
        self._executeone(parameters)
        return self

    def _prepare(self, operation, keys):
        try:
            with _SQLErrors(ProgrammingError):
                if keys:
                    self._statement = self._jcx.prepareStatement(operation, 1)
                else:
                    self._statement = self._jcx.prepareStatement(operation)
        except TypeError as ex:
            raise _UnsupportedTypeError(str(ex))

    def _executeone(self, params):
        self._setParams(params)
        if self._statement.execute():
            self._onResultSet(self._statement.getResultSet())
        self._rowcount = self._statement.getUpdateCount()
        return self._rowcount

    @_translated
    def executemany(self, operation, seq_of_parameters, *, types=None, keys=False):
        """
        Prepare a database operation (query or command) and then execute it
        against all parameter sequences or mappings found in the sequence
        seq_of_parameters.

        Modules are free to implement this method using multiple calls to the
        .execute() method or by using array operations to have the database
        process the sequence as a whole in one call.

        Use of this method for an operation which produces one or more result
        sets constitutes undefined behavior, and the implementation is
        permitted (but not required) to raise an exception when it detects that
        a result set has been created by an invocation of the operation.

        The same comments as for .execute() also apply accordingly to this
        method.

        Args:
           operation (str): A statement to be executed.
           seq_of_parameters (list, optional): A list of lists of parameters
               for the statement.  The number of parameters must match the number
               required by the statement or an Error will be raised.
           keys (bool, optional): Specify if the keys should be available to 
              retrieve. (Default False) For drivers that do not support
              batch updates only the last key will be returned.

        Returns:
           This cursor.
        """
        self._last = None
        self._parameterTypes = types
        self._validate()
        if seq_of_parameters is None:
            seq_of_parameters = ()
        # complete the previous operation
        self._finish()
        self._prepare(operation, keys)
        self._mayHaveMarkers = "?" in operation
        if self._connection._batch:
            return self._executeBatch(seq_of_parameters)
        else:  # pragma: no cover
            return self._executeRepeat(seq_of_parameters)

    def _executeBatch(self, seq_of_parameters):
        added = False
        if isinstance(seq_of_parameters, typing.Iterable):
            for params in seq_of_parameters:
                self._setParams(params)
                self._statement.addBatch()
                added = True
        else:
            raise _UnsupportedTypeError(
                "'%s' is not supported" % type(seq_of_parameters).__name__)
        if not added:
            # Some drivers reject an empty batch; there is nothing to run
            self._rowcount = 0
            return self
        counts = self._statement.executeBatch()
        # A JDBC sentinel such as SUCCESS_NO_INFO makes the total unknown.
        self._rowcount = -1 if any(count < 0 for count in counts) else sum(counts)
        return self

    def _executeRepeat(self, seq_of_parameters):
        counts = []
        if isinstance(seq_of_parameters, typing.Iterable):
            for params in seq_of_parameters:
                counts.append(self._executeone(params))
        else:
            raise _UnsupportedTypeError(
                "'%s' is not supported" % str(type(seq_of_parameters)))
        self._rowcount = -1 if any(count < 0 for count in counts) else sum(counts)
        return self

    @_translated
    def fetchone(self, *, types=None, converters=_default):
        """
        Fetch the next row of a query result set, returning a single
        sequence, or None when no more data is available.

        An Error (or subclass) exception is raised if the previous call to
        .execute*() did not produce any result set or no call was issued yet.
        """
        self._check_executed()
        if not self._resultSet.next():
            return None
        return self._fetchRow(converters, types)

    @_translated
    def fetchmany(self, size=None, *, types=None, converters=_default):
        """ Fetch multiple results.

        Fetch the next set of rows of a query result, returning a sequence of
        sequences (e.g. a list of tuples). An empty sequence is returned when
        no more rows are available.

        The number of rows to fetch per call is specified by the parameter. If it
        is not given, the cursor's arraysize determines the number of rows to be
        fetched. The method should try to fetch as many rows as indicated by the
        size parameter. If this is not possible due to the specified number of rows
        not being available, fewer rows may be returned.

        An Error (or subclass) exception is raised if the previous call to
        ``.execute*()`` did not produce any result set or no call was issued yet.

        Note there are performance considerations involved with the size parameter.
        For optimal performance, it is usually best to use the .arraysize
        attribute. If the size parameter is used, then it is best for it to retain
        the same value from one ``.fetchmany()`` call to the next.
        """
        self._check_executed()
        if size is None:
            size = self._arraysize
        # Set a fetch size, remembering the one the user had
        oldSize = self._resultSet.getFetchSize()
        self._resultSet.setFetchSize(size)
        rows = []
        try:
            for i in range(size):
                if not self._resultSet.next():
                    break
                row = self._fetchRow(converters, types)
                rows.append(row)
        finally:
            self._resultSet.setFetchSize(oldSize)
        return rows

    @_translated
    def fetchall(self, *, types=None, converters=_default):
        """ Fetch all (remaining) rows of a query result, returning them as
        a sequence of sequences (e.g. a list of tuples). Note that the cursor's
        arraysize attribute can affect the performance of this operation.

        An Error (or subclass) exception is raised if the previous call to
        ``.execute*()`` did not produce any result set or no call was issued yet.
        """
        self._check_executed()
        # Set a fetch size
        rows = []
        while self._resultSet.next():
            row = self._fetchRow(converters, types)
            rows.append(row)
        return rows

    def __iter__(self):
        """ (extension) Iterate through a cursor one record at a time.
        """
        # A generator, so the decorator would not see errors from iterating
        with _SQLErrors():
            self._check_executed()
            while self._resultSet.next():
                yield self._fetchRow(_default)

    @_translated
    def nextset(self):
        """ Get the next result set in this cursor.

        Not all databases support multiple result sets.

        This method will make the cursor skip to the next available set, discarding
        any remaining rows from the current set.

        If there are no more sets, the method returns None. Otherwise, it returns a
        true value and subsequent calls to the ``.fetch*()`` methods will return rows
        from the next result set.

        An Error (or subclass) exception is raised if the previous call to
        ``.execute*()`` did not produce any result set or no call was issued yet.
        """
        self._validate()
        if self._statement is None:
            raise ProgrammingError("execute() first")
        if self._resultSet is not None:
            self._resultSet.close()
        # JDBC returns false for both update counts and end of results.
        while not self._statement.getMoreResults():
            if self._statement.getUpdateCount() == -1:
                self._rowcount = -1
                return None
        self._onResultSet(self._statement.getResultSet())
        return True

    @property
    def arraysize(self):
        """
        Specify the number of rows to fetch with ``.fetchmany()``.

        This read/write attribute specifies the number of rows to fetch
        at a time with ``.fetchmany()``. It defaults to 1 meaning to fetch a single row
        at a time.
        """
        return self._arraysize

    @arraysize.setter
    def arraysize(self, sz):
        self._arraysize = sz

    @property
    @_translated
    def lastrowid(self):
        """ Get the id of the last row inserted.

        This is not supported on all JDBC drivers. The ``.execute*()`` must have
        been executed with keys set to True.

        Returns:
           None if there is no rowid, the rowid if only one row was inserted,
           or a list of row ids if multiple rows were inserted.
        """
        if self._last is not None:
            return self._last
        if self._statement is None:
            raise ProgrammingError("execute() first")
        with self._statement.getGeneratedKeys() as rs:
            if rs.isClosed():
                return self._last
            last = []
            while rs.next():
                last.append(rs.getLong(1))
            if len(last) == 0:
                return None
            if len(last) == 1:
                self._last = last[0]
                return last[0]
            self._last = last
            return last

    def setinputsizes(self, sizes):
        """ This can be used before a call to .execute*() to
        predefine memory areas for the operation's parameters.

        sizes is specified as a sequence — one item for each input parameter. The
        item should be a Type Object that corresponds to the input that will be
        used, or it should be an integer specifying the maximum length of a string
        parameter. If the item is None, then no predefined memory area will be
        reserved for that column (this is useful to avoid predefined areas for
        large inputs).

        This method would be used before the .execute*() method is invoked.

        (not implemented)
        """
        pass

    def setoutputsize(self, size, column=None):
        """
        Set a column buffer size for fetches of large columns (e.g. LONGs, BLOBs, etc.).

        The column is specified as an index into the result sequence. Not
        specifying the column will set the default size for all large columns
        in the cursor.

        (not implemented)
        """
        pass

    def __del__(self):
        try:
            self._close()
        except Exception:  # pragma: no cover
            pass

    def __enter__(self):
        return self

    @_translated
    def __exit__(self, exception_type, exception_value, traceback):
        self._close()

###############################################################################
# Factories


def Date(year, month, day):
    """ This function constructs an object holding a date value. """
    return _jpype.JClass('java.sql.Date')(year - 1900, month - 1, day)


def Time(hour, minute, second):
    """ This function constructs an object holding a time value. """
    return _jpype.JClass('java.sql.Time')(hour, minute, second)


def Timestamp(year, month, day, hour, minute, second, nano=0):
    """ This function constructs an object holding a timestamp value. """
    return _jpype.JClass('java.sql.Timestamp')(year - 1900, month - 1, day, hour, minute, second, nano)


def DateFromTicks(ticks):
    """
    This function constructs an object holding a date value from the given
    ticks value (number of seconds since the epoch; see the documentation of
    the standard Python time module for details).
    """
    return Date(*time.localtime(ticks)[:3])


def TimeFromTicks(ticks):
    """

    This function constructs an object holding a time value from the given
    ticks value (number of seconds since the epoch; see the documentation of
    the standard Python time module for details).
    """
    return Time(*time.localtime(ticks)[3:6])


def TimestampFromTicks(ticks):
    """
    This function constructs an object holding a timestamp value from the
    given ticks value (number of seconds since the epoch; see the documentation
    of the standard Python time module for details).
    """
    return Timestamp(*time.localtime(ticks)[:6])


def Binary(data):
    """
    This function constructs an object capable of holding a binary (long)
    string value.
    """
    return _jtypes.JArray(_jtypes.JByte)(data)


#  SQL NULL values are represented by the Python None singleton on input and output.


def _populateTypes():
    global _SQLException, _SQLTimeoutException, _JavaException, _ClassNotFoundException
    _SQLException = _jpype.JClass("java.sql.SQLException")
    _JavaException = _jpype.JClass("java.lang.Exception")
    _ClassNotFoundException = _jpype.JClass("java.lang.ClassNotFoundException")
    _javaErrors[:] = [(_jpype.JClass(name), cls) for name, cls in _JAVA_ERRORS]
    # codeql[py/unused-global-variable]
    _SQLTimeoutException = _jpype.JClass("java.sql.SQLTimeoutException")
    cs = _jpype.JClass("java.sql.CallableStatement")
    ps = _jpype.JClass("java.sql.PreparedStatement")
    rs = _jpype.JClass("java.sql.ResultSet")
    for v in _types:
        v._initialize(cs, ps, rs)

    java = _jpype._JPackage("java")

    byteArray = _jpype.JArray(_jtypes.JByte)
    _default_setters[java.lang.String] = STRING
    _default_setters[java.sql.Date] = DATE
    _default_setters[java.sql.Time] = TIME
    _default_setters[java.sql.Timestamp] = TIMESTAMP
    _default_setters[byteArray] = BINARY
    _default_setters[java.math.BigDecimal] = DECIMAL
    _default_setters[_jtypes.JFloat] = REAL
    _default_setters[_jtypes.JDouble] = DOUBLE
    _default_setters[_jtypes.JBoolean] = BOOLEAN
    _default_setters[_jtypes.JShort] = INTEGER
    _default_setters[_jtypes.JInt] = INTEGER
    _default_setters[_jtypes.JLong] = BIGINT
    _default_setters[bool] = BOOLEAN
    _default_setters[int] = BIGINT
    _default_setters[float] = DOUBLE
    _default_setters[str] = STRING
    _default_setters[memoryview] = BINARY
    _default_setters[bytes] = BINARY
    _default_setters[bytearray] = BINARY
    _default_setters[type(None)] = OBJECT
    _default_setters[java.sql.Clob] = CLOB
    _default_setters[java.sql.Blob] = BLOB
    _default_setters[datetime.datetime] = TIMESTAMP
    _default_setters[datetime.date] = DATE
    _default_setters[datetime.time] = TIME

    # A value fetched from the database as an Array/Blob/Clob/... always
    # comes back as a vendor-specific concrete class implementing the
    # interface (e.g. org.h2.jdbc.JdbcBlob), never java.sql.Blob itself,
    # so the exact-type entries above never actually match one of these
    # in practice; SETTERS_BY_TYPE falls back to this list to catch them.
    _default_setters_by_interface.append((java.sql.Array, ARRAY))
    _default_setters_by_interface.append((java.sql.Blob, BLOB))
    _default_setters_by_interface.append((java.sql.Clob, CLOB))
    _default_setters_by_interface.append((java.sql.NClob, NCLOB))
    _default_setters_by_interface.append((java.sql.SQLXML, SQLXML))
    _default_setters_by_interface.append((java.sql.Ref, REF))
    _default_setters_by_interface.append((java.sql.RowId, ROWID))

    _default_converters[java.lang.String] = str
    _default_converters[java.sql.Date] = _asPython
    _default_converters[java.sql.Time] = _asPython
    _default_converters[java.sql.Timestamp] = _asPython
    _default_converters[java.math.BigDecimal] = _asPython
    _default_converters[byteArray] = bytes
    _default_converters[type(None)] = _nop

    # decimal.Decimal has no direct setter of its own; adapt it into a
    # java.math.BigDecimal, which does (matching the read-side converter
    # above, which turns a BigDecimal back into a decimal.Decimal).
    _default_adapters[decimal.Decimal] = lambda x: java.math.BigDecimal(str(x))

    # TIME_WITH_TIMEZONE/TIMESTAMP_WITH_TIMEZONE default to OBJECT's
    # getObject(), which returns whatever Java type the driver uses to
    # represent them.  java.time.OffsetTime/OffsetDateTime are the
    # JDK-standard (JDBC 4.2) representations and are what modern drivers
    # increasingly return (e.g. HSQLDB for both; H2 for OffsetTime), so
    # they are always safe to convert here.  A driver that returns its own
    # vendor-specific class instead (e.g. H2's TIMESTAMP_WITH_TIMEZONE)
    # needs a converter registered for that class explicitly -- see the
    # dbapi2 guide's JDBC Types section for the pattern
    # (``cx.converters[SomeJClass] = ...``).
    _default_converters[java.time.OffsetTime] = _offsetTimeToPy
    _default_converters[java.time.OffsetDateTime] = _offsetDateTimeToPy

    # Adaptors can be installed after the JVM is started
    # JByteArray = _jpype.JArray(_jtypes.JByte)
    # VARCHAR.adapters[memoryview] = JByteArray


_jcustomizer.getClassHints("java.sql.SQLException").registerClassBase(Error)
# The JDBC 4 subclasses of SQLException also have their DB-API exception as a
# base, for exceptions from Java objects used directly (Connection.connection).
for _jname, _base in _JAVA_ERRORS:
    _jcustomizer.getClassHints(_jname).registerClassBase(_base)
del _jname, _base
_jinit.registerJVMInitializer(_populateTypes)
