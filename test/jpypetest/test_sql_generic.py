# This file is Public Domain and may be used without restrictions.
import jpype
import jpype.dbapi2 as dbapi2
import common
import time
import unittest.mock as mock



class ConnectionIsolationLevelTestCase(common.JPypeTestCase):

    def _connection(self):
        cx = object.__new__(dbapi2.Connection)
        cx._closed = False
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        return cx

    def test_isolation_level_get_set(self):
        cx = self._connection()
        cx._jcx.getTransactionIsolation.return_value = dbapi2.TRANSACTION_READ_COMMITTED
        self.assertEqual(cx.isolation_level, dbapi2.TRANSACTION_READ_COMMITTED)
        cx.isolation_level = dbapi2.TRANSACTION_SERIALIZABLE
        cx._jcx.setTransactionIsolation.assert_called_once_with(dbapi2.TRANSACTION_SERIALIZABLE)

    def test_isolation_level_unsupported_raises(self):
        cx = self._connection()
        cx._jcx.setTransactionIsolation.side_effect = dbapi2._SQLException("nope")
        with self.assertRaises(dbapi2.NotSupportedError):
            cx.isolation_level = dbapi2.TRANSACTION_SERIALIZABLE


class ConnectionCommitRollbackErrorTestCase(common.JPypeTestCase):

    def _connection(self):
        cx = object.__new__(dbapi2.Connection)
        cx._closed = False
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        cx._jcx.getAutoCommit.return_value = False
        return cx

    def test_commit_wraps_driver_exception(self):
        # Autocommit is off (the normal case), but the driver itself
        # rejects the commit -- this must surface as OperationalError
        # rather than the raw java.sql.SQLException.
        cx = self._connection()
        cx._jcx.commit.side_effect = dbapi2._SQLException("boom")
        with self.assertRaises(dbapi2.OperationalError):
            cx.commit()

    def test_rollback_wraps_driver_exception(self):
        cx = self._connection()
        cx._jcx.rollback.side_effect = dbapi2._SQLException("boom")
        with self.assertRaises(dbapi2.OperationalError):
            cx.rollback()


class ConnectionTypeinfoTestCase(common.JPypeTestCase):

    def test_typeinfo_unknown_data_type_raises(self):
        # A driver reporting a JDBC type code that isn't in the module's
        # type registry must surface as DatabaseError, not a raw KeyError.
        cx = object.__new__(dbapi2.Connection)
        cx._closed = False
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False

        rs = mock.MagicMock()
        rs.next.side_effect = [True, False]
        rs.getString.return_value = "WEIRDTYPE"
        rs.getInt.return_value = -999999  # not a registered JDBC type code

        type_info_cm = mock.MagicMock()
        type_info_cm.__enter__.return_value = rs
        type_info_cm.__exit__.return_value = False
        cx._jcx.getMetaData.return_value.getTypeInfo.return_value = type_info_cm

        with self.assertRaises(dbapi2.DatabaseError):
            cx.typeinfo


class CursorExecuteManyRepeatTestCase(common.JPypeTestCase):

    def _cursor(self, batch):
        cx = mock.MagicMock(spec=dbapi2.Connection)
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        cx._batch = batch
        cx._setters = mock.MagicMock()
        cur = dbapi2.Cursor(cx)
        stmt = mock.MagicMock()
        stmt.execute.return_value = False
        stmt.getParameterMetaData.return_value.getParameterCount.return_value = 0
        cx._jcx.prepareStatement.return_value = stmt
        return cur, stmt

    def test_executemany_uses_repeat_fallback_when_batch_unsupported(self):
        # When the driver doesn't support batch updates, executemany()
        # must fall back to executing each parameter set individually
        # via _executeRepeat rather than addBatch()/executeBatch().
        cur, stmt = self._cursor(batch=False)
        stmt.getUpdateCount.side_effect = [1, 1]
        cur.executemany("insert into t values (?)", [(), ()])
        self.assertEqual(cur.rowcount, 2)
        self.assertEqual(stmt.execute.call_count, 2)
        stmt.addBatch.assert_not_called()
        stmt.executeBatch.assert_not_called()

    def test_executemany_uses_batch_when_supported(self):
        cur, stmt = self._cursor(batch=True)
        stmt.executeBatch.return_value = [1, 1]
        cur.executemany("insert into t values (?)", [(), ()])
        self.assertEqual(cur.rowcount, 2)
        self.assertEqual(stmt.addBatch.call_count, 2)
        stmt.executeBatch.assert_called_once()


class CursorSetParamsTestCase(common.JPypeTestCase):

    def _cursor(self):
        cx = mock.MagicMock(spec=dbapi2.Connection)
        cx._jcx = mock.MagicMock()
        cur = dbapi2.Cursor(cx)
        cur._statement = mock.MagicMock()
        return cx, cur

    def test_setParams_skips_metadata_when_no_params(self):
        # Some strict JDBC drivers raise on getParameterMetaData() when the
        # statement has no parameter markers, so it must not be called for
        # parameterless statements (see gh #1489).
        _, cur = self._cursor()
        cur._setParams(())
        cur._statement.getParameterMetaData.assert_not_called()

    def test_setParams_uses_metadata_when_params_given(self):
        cx, cur = self._cursor()
        cx._adapters = mock.MagicMock()
        cx._adapters.get.return_value = None
        cx._setters = mock.MagicMock()
        cx._setters.return_value = mock.MagicMock()
        cur._statement.getParameterMetaData.return_value.getParameterCount.return_value = 1
        cur._setParams((1,))
        cur._statement.getParameterMetaData.assert_called_once()


class CursorFetchSizeTestCase(common.JPypeTestCase):

    def test_fetchmany_restores_user_fetch_size(self):
        cx = mock.MagicMock(spec=dbapi2.Connection)
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        cur = dbapi2.Cursor(cx)
        rs = mock.MagicMock()
        rs.getFetchSize.return_value = 7
        rs.next.return_value = False
        cur._resultSet = rs
        cur.fetchmany(2)
        self.assertEqual(rs.setFetchSize.call_args_list,
                         [mock.call(2), mock.call(7)])


class CursorMissingParamsTestCase(common.JPypeTestCase):
    """ A statement with markers executed without parameters (#1646). """

    def _cursor(self, markers):
        cx = mock.MagicMock(spec=dbapi2.Connection)
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        cx._batch = True
        cur = dbapi2.Cursor(cx)
        stmt = mock.MagicMock()
        stmt.getUpdateCount.return_value = 1
        stmt.executeBatch.return_value = [1]
        meta = stmt.getParameterMetaData
        if markers is None:
            # A strict driver that raises for a statement without markers.
            meta.side_effect = jpype.JClass("java.sql.SQLException")("no markers")
        elif markers == "unsupported":
            # A driver that does not implement the lookup.
            meta.side_effect = jpype.JClass("java.lang.UnsupportedOperationException")()
        elif markers == "null":
            # A driver that returns null rather than raising.
            meta.return_value = None
        else:
            meta.return_value.getParameterCount.return_value = markers
        cx._jcx.prepareStatement.return_value = stmt
        return cur, stmt

    def test_without_question_mark_skips_metadata(self):
        cur, stmt = self._cursor(None)
        stmt.execute.return_value = False
        cur.execute("insert into t values (1)", ())
        cur.executemany("insert into t values (1)", [(), ()])
        stmt.getParameterMetaData.assert_not_called()

    def test_execute_with_markers(self):
        cur, stmt = self._cursor(2)
        with self.assertRaisesRegex(dbapi2.ProgrammingError, r"\(2!=0\)"):
            cur.execute("insert into t values (?, ?)", ())
        stmt.execute.assert_not_called()

    def test_execute_question_mark_without_markers(self):
        # A "?" that is not a marker, such as in a literal, costs one lookup.
        # A strict driver raising from the lookup means no markers.
        for markers in (0, None, "unsupported", "null"):
            cur, stmt = self._cursor(markers)
            stmt.execute.return_value = False
            cur.execute("insert into t values ('?')", ())
            stmt.getParameterMetaData.assert_called_once()
            stmt.execute.assert_called_once()

    def test_null_metadata_runs_statement(self):
        # Null metadata means the driver reports nothing, so the statement
        # runs as it would for any parameterless statement.
        cur, stmt = self._cursor("null")
        stmt.execute.return_value = False
        cur.execute("insert into t values ('?')", ())
        stmt.getParameterMetaData.assert_called_once()
        stmt.execute.assert_called_once()
        cur, stmt = self._cursor("null")
        cur.executemany("insert into t values ('?')", [(), ()])
        stmt.getParameterMetaData.assert_called_once()
        self.assertEqual(stmt.addBatch.call_count, 2)

    def test_executemany_with_markers(self):
        cur, stmt = self._cursor(1)
        with self.assertRaisesRegex(dbapi2.ProgrammingError, r"\(1!=0\)"):
            cur.executemany("insert into t values (?)", [()])
        stmt.addBatch.assert_not_called()

    def test_executemany_checks_once(self):
        for markers in (0, None):
            cur, stmt = self._cursor(markers)
            cur.executemany("insert into t values ('?')", [(), (), ()])
            self.assertEqual(stmt.addBatch.call_count, 3)
            stmt.getParameterMetaData.assert_called_once()


class CursorCallprocTestCase(common.JPypeTestCase):

    def _cursor(self):
        cx = mock.MagicMock(spec=dbapi2.Connection)
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        cx._adapters = mock.MagicMock()
        cx._setters = mock.MagicMock()
        cur = dbapi2.Cursor(cx)
        stmt = mock.MagicMock()
        stmt.execute.return_value = False
        stmt.getUpdateCount.return_value = -1
        cx._jcx.prepareCall.return_value = stmt
        return cx, cur, stmt

    def test_callproc_skips_metadata_when_no_params(self):
        # Same issue as parameterless execute(): a zero-argument
        # "{CALL proc()}" must not trigger getParameterMetaData() either
        # (see gh #1489).
        _, cur, stmt = self._cursor()
        cur.callproc("myproc")
        stmt.getParameterMetaData.assert_not_called()

    def test_callproc_uses_metadata_when_params_given(self):
        cx, cur, stmt = self._cursor()
        cx._adapters = mock.MagicMock()
        cx._adapters.get.return_value = None
        cx._setters = mock.MagicMock()
        cx._setters.return_value = mock.MagicMock()
        stmt.getParameterMetaData.return_value.getParameterCount.return_value = 1
        stmt.getParameterMetaData.return_value.getParameterMode.return_value = 1
        cur.callproc("myproc", (1,))
        stmt.getParameterMetaData.assert_called_once()


class SQLErrorMappingTestCase(common.JPypeTestCase):
    """ java.sql.SQLException is raised as the matching DB-API exception (#1519). """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.sql = jpype.JPackage("java").sql

    def assertMaps(self, ex, cls):
        err = dbapi2._dbapiError(ex)
        self.assertIs(type(err), cls)
        self.assertNotIsInstance(err, dbapi2._SQLException)
        self.assertIs(err.java_exception, ex)
        return err

    def test_sqlstate(self):
        for state, cls in [
                ("23505", dbapi2.IntegrityError),
                ("22012", dbapi2.DataError),
                ("0A000", dbapi2.NotSupportedError),
                ("08006", dbapi2.OperationalError),
                ("40001", dbapi2.OperationalError),
                ("42P01", dbapi2.ProgrammingError),
                ("42000", dbapi2.ProgrammingError),
                ("07001", dbapi2.ProgrammingError),
                ("S0002", dbapi2.ProgrammingError),
                ("25P02", dbapi2.InternalError),
                ("XX000", dbapi2.InternalError),
                ("HYC00", dbapi2.NotSupportedError),
                ("HYT00", dbapi2.OperationalError),
                ("hyc00", dbapi2.NotSupportedError)]:
            with self.subTest(state=state):
                err = self.assertMaps(self.sql.SQLException("m", state, 7), cls)
                self.assertEqual(err.sqlstate, state)
                self.assertEqual(err.errorcode, 7)
                self.assertEqual(str(err), "m")

    def test_unrecognizedIsDatabaseError(self):
        for state in ("HY000", "S1000", "99999", None):
            with self.subTest(state=state):
                err = self.assertMaps(self.sql.SQLException("m", state, 0),
                                      dbapi2.DatabaseError)
                self.assertEqual(err.sqlstate, state)

    def test_javaClassBeforeSQLState(self):
        self.assertMaps(self.sql.SQLSyntaxErrorException("m", "23505"),
                        dbapi2.ProgrammingError)
        self.assertMaps(self.sql.SQLTransactionRollbackException("m"),
                        dbapi2.OperationalError)
        self.assertMaps(self.sql.SQLIntegrityConstraintViolationException("m"),
                        dbapi2.IntegrityError)

    def test_batchNextException(self):
        # A batch update reports the failing statement in the next exception
        bue = self.sql.BatchUpdateException("batch failed", None, 0,
                                            jpype.JArray(jpype.JInt)(0))
        bue.setNextException(self.sql.SQLException("duplicate", "23505", 3))
        err = self.assertMaps(bue, dbapi2.IntegrityError)
        # The details are those of the statement that failed
        self.assertEqual(err.sqlstate, "23505")
        self.assertEqual(err.errorcode, 3)
        self.assertEqual(str(err), "duplicate")

    def test_cause(self):
        outer = self.sql.SQLException("outer", self.sql.SQLTimeoutException("t"))
        self.assertMaps(outer, dbapi2.OperationalError)

    def test_javaClassBases(self):
        # Each Java class in the table also has its DB-API exception as a base
        for name, cls in dbapi2._JAVA_ERRORS:
            with self.subTest(name=name):
                self.assertTrue(issubclass(jpype.JClass(name), cls))

    def test_otherJavaException(self):
        # A driver's RuntimeException is a DatabaseError, with no SQLState
        lang = jpype.JPackage("java").lang
        err = dbapi2._dbapiError(lang.RuntimeException("driver bug"))
        self.assertIs(type(err), dbapi2.DatabaseError)
        self.assertEqual(str(err), "driver bug")
        self.assertIsNone(err.sqlstate)
        self.assertIsNone(err.errorcode)

    def test_wrappedSQLException(self):
        # ... unless it wraps a SQLException that classifies
        lang = jpype.JPackage("java").lang
        wrapped = lang.RuntimeException("wrapper", self.sql.SQLException("dup", "23505", 1))
        err = self.assertMaps(wrapped, dbapi2.IntegrityError)
        self.assertEqual(err.sqlstate, "23505")
        self.assertEqual(str(err), "dup")

    def test_classNotFound(self):
        lang = jpype.JPackage("java").lang
        self.assertMaps(lang.ClassNotFoundException("no.such.Driver"),
                        dbapi2.InterfaceError)

    def test_noMessage(self):
        err = self.assertMaps(self.sql.SQLException(), dbapi2.DatabaseError)
        self.assertEqual(str(err), "java.sql.SQLException")


class SQLErrorEntryPointTestCase(common.JPypeTestCase):
    """ Every public entry point raises DB-API exceptions only (#1519). """

    def setUp(self):
        common.JPypeTestCase.setUp(self)
        self.SQLException = jpype.JClass("java.sql.SQLException")

    def fail08(self):
        return self.SQLException("connection lost", "08006")

    def connection(self):
        cx = object.__new__(dbapi2.Connection)
        cx._closed = False
        cx._jcx = mock.MagicMock()
        cx._jcx.isClosed.return_value = False
        cx._jcx.getAutoCommit.return_value = False
        cx._converters = {}
        cx._adapters = {}
        cx._getters = dbapi2.GETTERS_BY_TYPE
        cx._setters = dbapi2.SETTERS_BY_TYPE
        return cx

    def cursor(self):
        cu = dbapi2.Cursor(self.connection())
        cu._statement = mock.MagicMock()
        cu._resultSet = mock.MagicMock()
        return cu

    def assertOperational(self, func):
        with self.assertRaises(dbapi2.OperationalError) as ctx:
            func()
        self.assertNotIsInstance(ctx.exception, dbapi2._SQLException)
        self.assertIsInstance(ctx.exception.__cause__, dbapi2._SQLException)

    def test_connection(self):
        # Each method fails at its own JDBC call
        for name, jname, func in [
                ("close", "close", lambda cx: cx.close()),
                ("commit", "commit", lambda cx: cx.commit()),
                ("rollback", "rollback", lambda cx: cx.rollback()),
                ("autocommit", "getAutoCommit", lambda cx: cx.autocommit),
                ("isolation_level", "getTransactionIsolation",
                 lambda cx: cx.isolation_level),
                ("typeinfo", "getMetaData", lambda cx: cx.typeinfo),
                ("__exit__", "close", lambda cx: cx.__exit__(None, None, None)),
                ("cursor", "isClosed", lambda cx: cx.cursor())]:
            with self.subTest(name=name):
                cx = self.connection()
                getattr(cx._jcx, jname).side_effect = self.fail08()
                self.assertOperational(lambda: func(cx))
                getattr(cx._jcx, jname).assert_called()

    def test_connectionSetters(self):
        cx = self.connection()
        cx._jcx.setAutoCommit.side_effect = self.fail08()
        self.assertOperational(lambda: setattr(cx, "autocommit", True))
        cx._jcx.setTransactionIsolation.side_effect = self.fail08()
        self.assertOperational(lambda: setattr(cx, "isolation_level", 8))

    def test_isolationLevelInvalidValue(self):
        # Documented as NotSupportedError, even when the driver calls the
        # level an invalid value
        cx = self.connection()
        cx._jcx.setTransactionIsolation.side_effect = self.SQLException("bad", "22023")
        with self.assertRaises(dbapi2.NotSupportedError):
            cx.isolation_level = 8

    def test_commitClassified(self):
        # A deferred constraint fails on commit
        cx = self.connection()
        cx._jcx.commit.side_effect = self.SQLException("deferred", "23503")
        with self.assertRaises(dbapi2.IntegrityError):
            cx.commit()

    def test_cursorResultSet(self):
        for name in ("fetchone", "fetchmany", "fetchall", "__iter__"):
            with self.subTest(name=name):
                cu = self.cursor()
                cu._resultSet.next.side_effect = self.fail08()
                if name == "__iter__":
                    self.assertOperational(lambda: list(cu))
                else:
                    self.assertOperational(getattr(cu, name))

    def test_cursorStatement(self):
        cu = self.cursor()
        cu._statement.getMoreResults.side_effect = self.fail08()
        self.assertOperational(cu.nextset)
        cu._statement.getGeneratedKeys.side_effect = self.fail08()
        self.assertOperational(lambda: cu.lastrowid)
        cu._statement.getParameterMetaData.side_effect = self.fail08()
        self.assertOperational(lambda: cu.parameters)
        cu._resultSet.getMetaData.side_effect = self.fail08()
        self.assertOperational(lambda: cu.description)

    def test_cursorPrepare(self):
        # A connection failure while preparing is not a ProgrammingError
        for name, call in [("execute", lambda cu: cu.execute("select 1")),
                           ("executemany", lambda cu: cu.executemany("select 1", [])),
                           ("callproc", lambda cu: cu.callproc("p"))]:
            with self.subTest(name=name):
                cu = self.cursor()
                cu._jcx.prepareStatement.side_effect = self.fail08()
                cu._jcx.prepareCall.side_effect = self.fail08()
                self.assertOperational(lambda: call(cu))

    def test_cursorPrepareUnrecognized(self):
        cu = self.cursor()
        cu._jcx.prepareStatement.side_effect = self.SQLException("bad sql")
        with self.assertRaises(dbapi2.ProgrammingError):
            cu.execute("bad sql")

    def test_emptyBatchNotExecuted(self):
        # Some drivers reject an empty batch, so it is not sent
        cu = self.cursor()
        cu._connection._batch = True
        cu.executemany("insert into t values (?)", [])
        cu._statement.executeBatch.assert_not_called()
        self.assertEqual(cu.rowcount, 0)

    def test_batchFailureClassified(self):
        cu = self.cursor()
        cu._connection._batch = True
        cu._jcx.prepareStatement.return_value.executeBatch.side_effect = self.fail08()
        cu._jcx.prepareStatement.return_value.getParameterMetaData.return_value.getParameterCount.return_value = 1
        with self.assertRaises(dbapi2.OperationalError):
            cu.executemany("insert into t values (?)", [(1,)])

    def test_driverRuntimeException(self):
        cu = self.cursor()
        cu._resultSet.next.side_effect = jpype.JClass("java.lang.RuntimeException")("bug")
        with self.assertRaises(dbapi2.DatabaseError) as ctx:
            cu.fetchone()
        self.assertNotIsInstance(ctx.exception, jpype.JException)
        self.assertIsInstance(ctx.exception.java_exception,
                              jpype.JClass("java.lang.RuntimeException"))

    def test_javaErrorNotTranslated(self):
        # java.lang.Error means the JVM is in trouble; it is not a database error
        AssertionError_ = jpype.JClass("java.lang.AssertionError")
        cu = self.cursor()
        cu._resultSet.next.side_effect = AssertionError_("jvm")
        with self.assertRaises(AssertionError_) as ctx:
            cu.fetchone()
        self.assertNotIsInstance(ctx.exception, dbapi2.Error)

    def test_connectMissingDriver(self):
        with self.assertRaises(dbapi2.InterfaceError) as ctx:
            dbapi2.connect("jdbc:none:x", driver="no.such.Driver")
        self.assertIsInstance(ctx.exception.__cause__,
                              jpype.JClass("java.lang.ClassNotFoundException"))

    def test_cursorClose(self):
        cu = self.cursor()
        cu._jcx.isClosed.side_effect = self.fail08()
        self.assertOperational(cu.close)


class SQLModuleTestCase(common.JPypeTestCase):

    def assertIsSubclass(self, a, b):
        self.assertTrue(issubclass(a, b), "`%s` is not a subclass of `%s`" % (a.__name__, b.__name__))

    def testConstants(self):
        self.assertEqual(dbapi2.apilevel, "2.0")
        self.assertEqual(dbapi2.threadsafety, 2)
        self.assertEqual(dbapi2.paramstyle, "qmark")
        self.assertEqual(dbapi2.TRANSACTION_NONE, 0)
        self.assertEqual(dbapi2.TRANSACTION_READ_UNCOMMITTED, 1)
        self.assertEqual(dbapi2.TRANSACTION_READ_COMMITTED, 2)
        self.assertEqual(dbapi2.TRANSACTION_REPEATABLE_READ, 4)
        self.assertEqual(dbapi2.TRANSACTION_SERIALIZABLE, 8)

    def testExceptions(self):
        self.assertIsSubclass(dbapi2.Warning, Exception)
        self.assertIsSubclass(dbapi2.Error, Exception)
        self.assertIsSubclass(dbapi2.InterfaceError, dbapi2.Error)
        self.assertIsSubclass(dbapi2.DatabaseError, dbapi2.Error)
        self.assertIsSubclass(dbapi2._SQLException, dbapi2.Error)
        self.assertIsSubclass(dbapi2.DataError, dbapi2.DatabaseError)
        self.assertIsSubclass(dbapi2.OperationalError, dbapi2.DatabaseError)
        self.assertIsSubclass(dbapi2.IntegrityError, dbapi2.DatabaseError)
        self.assertIsSubclass(dbapi2.InternalError, dbapi2.DatabaseError)
        self.assertIsSubclass(dbapi2.InternalError, dbapi2.DatabaseError)
        self.assertIsSubclass(dbapi2.ProgrammingError, dbapi2.DatabaseError)
        self.assertIsSubclass(dbapi2.NotSupportedError, dbapi2.DatabaseError)

    def testConnectionExceptions(self):
        cx = dbapi2.Connection
        self.assertEqual(cx.Warning, dbapi2.Warning)
        self.assertEqual(cx.Error, dbapi2.Error)
        self.assertEqual(cx.InterfaceError, dbapi2.InterfaceError)
        self.assertEqual(cx.DatabaseError, dbapi2.DatabaseError)
        self.assertEqual(cx.DataError, dbapi2.DataError)
        self.assertEqual(cx.OperationalError, dbapi2.OperationalError)
        self.assertEqual(cx.IntegrityError, dbapi2.IntegrityError)
        self.assertEqual(cx.InternalError, dbapi2.InternalError)
        self.assertEqual(cx.InternalError, dbapi2.InternalError)
        self.assertEqual(cx.ProgrammingError, dbapi2.ProgrammingError)
        self.assertEqual(cx.NotSupportedError, dbapi2.NotSupportedError)

    def test_Date(self):
        d1 = dbapi2.Date(2002, 12, 25)  # noqa F841
        d2 = dbapi2.DateFromTicks(  # noqa F841
            time.mktime((2002, 12, 25, 0, 0, 0, 0, 0, 0))
        )
        # Can we assume this? API doesn't specify, but it seems implied
        # self.assertEqual(str(d1),str(d2))

    def test_Time(self):
        t1 = dbapi2.Time(13, 45, 30)  # noqa F841
        t2 = dbapi2.TimeFromTicks(  # noqa F841
            time.mktime((2001, 1, 1, 13, 45, 30, 0, 0, 0))
        )
        # Can we assume this? API doesn't specify, but it seems implied
        # self.assertEqual(str(t1),str(t2))

    def test_Timestamp(self):
        t1 = dbapi2.Timestamp(2002, 12, 25, 13, 45, 30)  # noqa F841
        t2 = dbapi2.TimestampFromTicks(  # noqa F841
            time.mktime((2002, 12, 25, 13, 45, 30, 0, 0, 0))
        )
        # Can we assume this? API doesn't specify, but it seems implied
        # self.assertEqual(str(t1),str(t2))

    def test_Binary(self):
        b = dbapi2.Binary(b"Something")
        b = dbapi2.Binary(b"")  # noqa F841

    def test_STRING(self):
        self.assertTrue(hasattr(dbapi2, "STRING"), "module.STRING must be defined")

    def test_BINARY(self):
        self.assertTrue(
            hasattr(dbapi2, "BINARY"), "module.BINARY must be defined."
        )

    def test_NUMBER(self):
        self.assertTrue(
            hasattr(dbapi2, "NUMBER"), "module.NUMBER must be defined."
        )

    def test_DATETIME(self):
        self.assertTrue(
            hasattr(dbapi2, "DATETIME"), "module.DATETIME must be defined."
        )

    def test_ROWID(self):
        self.assertTrue(hasattr(dbapi2, "ROWID"), "module.ROWID must be defined.")


class SQLTablesTestCase(common.JPypeTestCase):

    def testStr(self):
        for i in dbapi2._types:
            self.assertIsInstance(str(i), str)

    def testRepr(self):
        for i in dbapi2._types:
            self.assertIsInstance(repr(i), str)
