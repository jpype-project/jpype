# *****************************************************************************
#
#   Licensed under the Apache License, Version 2.0 (the "License");
#   you may not use this file except in compliance with the License.
#   You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
#   Unless required by applicable law or agreed to in writing, software
#   distributed under the License is distributed on an "AS IS" BASIS,
#   WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#   See the License for the specific language governing permissions and
#   limitations under the License.
#
#   See NOTICE file for details.
#
# *****************************************************************************
import typing

import typing_extensions

import _jpype


__all__ = ['JArray']


T = typing.TypeVar('T')
U = typing.TypeVar('U')


class JArray(_jpype._JObject, typing.Generic[T]):

    # Returns an array *type*, e.g. JArray(JInt)(5) is a new int[5].  mypy
    # requires __new__ to return an instance, so the type can't be spelled
    # as type[JArray[T]].
    def __new__(cls, tp: typing.Union[typing.Type[T], str, _jpype._JClass], dims: int = 1) -> typing.Any:
        ...

    @classmethod
    def of(cls, array: typing_extensions.Buffer, dtype: typing.Union[typing.Type[U], str, _jpype._JClass, None] = None) -> JArray[U]:
        ...

    def __len__(self) -> int:
        ...

    def __iter__(self) -> typing.Iterator[T]:
        ...

    def __reversed__(self) -> typing.Iterator[T]:
        ...

    @typing.overload
    def __getitem__(self, key: int) -> T:
        ...

    @typing.overload
    def __getitem__(self, key: slice) -> JArray[T]:
        ...

    @typing.overload
    def __setitem__(self, index: int, value: T):
        ...

    @typing.overload
    def __setitem__(self, index: slice, value: typing.Sequence[T]):
        ...
