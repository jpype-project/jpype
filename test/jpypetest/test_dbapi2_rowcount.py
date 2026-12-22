from unittest.mock import Mock

import pytest

from jpype.dbapi2 import Cursor


@pytest.mark.parametrize('execution', [Cursor._executeBatch, Cursor._executeRepeat])
@pytest.mark.parametrize('counts, expected', [
    ([1, 0, 2], 3),
    ([1, -2, 2], -1),  # JDBC SUCCESS_NO_INFO
    ([2, -3, 4], -1),  # JDBC EXECUTE_FAILED
])
def test_executemany_does_not_sum_unknown_counts(execution, counts, expected):
    statement = Mock(spec=['addBatch', 'executeBatch'])
    statement.executeBatch.return_value = counts
    cursor = Mock(spec=['_setParams', '_statement', '_executeone', '_rowcount'])
    cursor._statement = statement
    cursor._executeone.side_effect = counts

    assert execution(cursor, [(i,) for i in range(len(counts))]) is cursor
    assert cursor._rowcount == expected
