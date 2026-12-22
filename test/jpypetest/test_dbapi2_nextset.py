from unittest.mock import Mock

import pytest

from jpype.dbapi2 import Cursor


@pytest.mark.parametrize(
    'update_counts, has_result',
    [((), True), ((5,), True), ((0, 3), True), ((), False), ((5, 0), False)],
)
def test_nextset_advances_past_update_counts(update_counts, has_result):
    old_result = Mock(spec=['close'])
    next_result = object()
    statement = Mock(spec=['getMoreResults', 'getUpdateCount', 'getResultSet'])
    statement.getMoreResults.side_effect = [False] * len(update_counts) + [has_result]
    statement.getUpdateCount.side_effect = list(update_counts) + (
        [] if has_result else [-1]
    )
    statement.getResultSet.return_value = next_result

    cursor = Mock(spec=['_resultSet', '_statement', '_onResultSet', '_rowcount',
                        '_validate'])
    cursor._resultSet = old_result
    cursor._statement = statement
    cursor._rowcount = -1

    outcome = Cursor.nextset(cursor)

    old_result.close.assert_called_once_with()
    assert statement.getMoreResults.call_count == len(update_counts) + 1
    assert statement.getUpdateCount.call_count == len(update_counts) + (not has_result)
    if has_result:
        assert outcome is True
        statement.getResultSet.assert_called_once_with()
        cursor._onResultSet.assert_called_once_with(next_result)
    else:
        assert outcome is None
        assert cursor._rowcount == -1
        statement.getResultSet.assert_not_called()
        cursor._onResultSet.assert_not_called()
