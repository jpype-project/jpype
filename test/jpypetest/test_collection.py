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
import jpype
from jpype.types import *
import common
import collections.abc


class CollectionCase(common.JPypeTestCase):

    @common.requirePythonAfter((3, 6, 0))
    def testCollectionABC(self):
        JCollection = JClass('java.util.Collection')
        self.assertFalse(issubclass(JCollection, collections.abc.Sequence))
        self.assertFalse(issubclass(JCollection, collections.abc.Reversible))
        self.assertTrue(issubclass(JCollection, collections.abc.Collection))
        self.assertTrue(issubclass(JCollection, collections.abc.Iterable))
        self.assertTrue(issubclass(JCollection, collections.abc.Sized))

    def testCollectionDelItem(self):
        ja = JClass('java.util.ArrayList')(['1', '2', '3'])
        jc = JObject(ja, 'java.util.Collection')
        with self.assertRaisesRegex(TypeError, 'remove'):
            del jc[1]

    def testListAddAll(self):
        l = [1, 2, 3, 4]
        l2 = ['a', 'b']
        jlist = JClass("java.util.ArrayList")()
        jlist.addAll(l)
        jcollection = JObject(jlist, JClass("java.util.Collection"))
        jcollection.addAll(l2)
        l.extend(l2)
        self.assertEqual(l, list(jcollection))


class CollectionIteratorCase(common.JPypeTestCase):

    def testIterator(self):
        al = JClass("java.util.ArrayList")()
        itr = al.iterator()
        self.assertEqual(itr, iter(itr))


class CollectionListCase(common.JPypeTestCase):

    def testListAdd(self):
        collection = JClass("java.util.ArrayList")()
        collection.add(1)
        collection.add(2)
        self.assertEqual([1, 2], [i for i in collection])

    def testListGet(self):
        jlist = JClass("java.util.ArrayList")()
        jlist.addAll([1, 2, 3, 4])
        self.assertEqual(jlist[0], 1)
        self.assertEqual(jlist[3], 4)
        self.assertEqual(jlist[-1], 4)
        self.assertEqual(jlist[-4], 1)

    def testListSlice(self):
        jlist = JClass("java.util.ArrayList")()
        jlist.addAll([1, 2, 3, 4])
        jlist[1:3] = [5, 6]
        self.assertEqual(jlist[1], 5)
        self.assertEqual(jlist[2], 6)

    def testListSliceFromIterable(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[1:3] = (i for i in (5, 6, 7))
        self.assertEqual(list(jlist), [1, 5, 6, 7, 4])

    def testListSliceFromItself(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3])
        jlist[0:2] = jlist
        self.assertEqual(list(jlist), [1, 2, 3, 3])

    def testListSliceFromJava(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3])
        src = JClass("java.util.LinkedList")([JString("a"), JString("b")])
        jlist[0:1] = src
        self.assertEqual(list(jlist), ["a", "b", 2, 3])
        jlist[3:] = JArray(JInt)([7, 8])
        self.assertEqual(list(jlist), ["a", "b", 2, 7, 8])

    def testListSliceRefusedKeepsList(self):
        # A list that refuses the new items is left as it was.
        Collections = JClass("java.util.Collections")
        jlist = Collections.checkedList(JClass("java.util.ArrayList")([JLong(1), JLong(2), JLong(3)]),
                                        JClass("java.lang.Long"))
        with self.assertRaises(JClass("java.lang.ClassCastException")):
            jlist[0:2] = ["a"]
        self.assertEqual(list(jlist), [1, 2, 3])

    def testListSliceFailureKeepsList(self):
        # A replacement that cannot be converted leaves the list as it was.
        jlist = JClass("java.util.ArrayList")([1, 2, 3])
        with self.assertRaises(TypeError):
            jlist[0:2] = [object()]
        with self.assertRaises(TypeError):
            jlist[0:2] = 5
        self.assertEqual(list(jlist), [1, 2, 3])

    def testListSliceLooksUpClassesOnce(self):
        # Assigning a slice must not look classes up by name each time.
        import _jpype
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[0:2] = [5, 6]
        calls = []
        real = _jpype.JClass

        def counting(*args, **kwargs):
            calls.append(args)
            return real(*args, **kwargs)
        _jpype.JClass = counting
        try:
            for i in range(3):
                jlist[0:2] = [i, i]
        finally:
            _jpype.JClass = real
        self.assertEqual(calls, [])
        self.assertEqual(list(jlist), [2, 2, 3, 4])

    def testListSliceClearFailureKeepsList(self):
        # The old items cannot be removed: the list is left as it was, not
        # holding both the new and the old items.
        jlist = JClass("jpype.collection.FailingRangeList")()
        jlist.addAll([1, 2, 3, 4])
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            jlist[0:2] = [9, 9]
        self.assertEqual(list(jlist), [1, 2, 3, 4])
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            jlist[1:3] = [7, 8, 9]
        self.assertEqual(list(jlist), [1, 2, 3, 4])
        with self.assertRaises(JClass("java.lang.IllegalStateException")):
            jlist[2:] = []
        self.assertEqual(list(jlist), [1, 2, 3, 4])

    def testListSliceUndoFailureKeepsOriginalError(self):
        # The list refuses to remove the old items and then refuses the
        # attempt to take the new items out again.  The caller still sees the
        # first failure, with the second chained as its cause.
        jlist = JClass("jpype.collection.FailingRemoveList")()
        jlist.addAll([1, 2, 3, 4])
        ISE = JClass("java.lang.IllegalStateException")
        UOE = JClass("java.lang.UnsupportedOperationException")
        with self.assertRaises(ISE) as cm:
            jlist[0:2] = [9, 9]
        self.assertIsInstance(cm.exception.__cause__, UOE)

    def testListSliceFromStr(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[0:2] = "ab"
        self.assertEqual(list(jlist), ["a", "b", 3, 4])

    def testListSliceFromDict(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[0:2] = {"k": 1, "j": 2}
        self.assertEqual(list(jlist), ["k", "j", 3, 4])

    def testListSliceFromNone(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        with self.assertRaises(TypeError):
            jlist[0:2] = None
        self.assertEqual(list(jlist), [1, 2, 3, 4])

    def testListSliceFromInt(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        with self.assertRaises(TypeError):
            jlist[0:2] = 5
        self.assertEqual(list(jlist), [1, 2, 3, 4])

    @common.requireNumpy
    def testListSliceFromNumpy(self):
        import numpy as np
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[0:2] = np.array([5, 6])
        self.assertEqual(list(jlist), [5, 6, 3, 4])
        jlist[0:2] = np.array([5.5, 6.5])
        self.assertEqual(list(jlist), [5.5, 6.5, 3, 4])

    def testListSliceFromLinkedList(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[0:2] = JClass("java.util.LinkedList")([7, 8])
        self.assertEqual(list(jlist), [7, 8, 3, 4])

    def testListSliceUnconvertibleItem(self):
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        with self.assertRaises(TypeError):
            jlist[1:3] = [object(), 1]
        self.assertEqual(list(jlist), [1, 2, 3, 4])

    def testListSliceFromJavaArrayItemWidths(self):
        # The items of a Java primitive array keep their width.
        jlist = JClass("java.util.ArrayList")([1, 2, 3, 4])
        jlist[0:2] = JArray(JInt)([7, 8, 9])
        self.assertEqual(list(jlist), [7, 8, 9, 3, 4])
        self.assertEqual(str(jlist.get(0).getClass().getName()), "java.lang.Integer")
        jlist[0:3] = JArray(JByte)([5, 6])
        self.assertEqual(list(jlist), [5, 6, 3, 4])
        self.assertEqual(str(jlist.get(0).getClass().getName()), "java.lang.Byte")
        jlist[0:2] = JArray(JLong)([5, 6])
        self.assertEqual(str(jlist.get(0).getClass().getName()), "java.lang.Long")

    def testListDel(self):
        jlist = JClass("java.util.ArrayList")()
        jlist.addAll([1, 2, 3, 4])
        del jlist[0]
        self.assertEqual(len(jlist), 3)
        self.assertEqual(jlist[0], 2)

    def testListSetItemNeg(self):
        l = [1, 2, 3, 4]
        jlist = JClass("java.util.ArrayList")()
        jlist.addAll([1, 2, 3, 4])
        jlist[-1] = 5
        l[-1] = 5
        self.assertEqual(l, list(jlist))
        jlist[-2] = 6
        l[-2] = 6
        self.assertEqual(l, list(jlist))
        with self.assertRaises(IndexError):
            jlist[-5] = 6

    def testListIter(self):
        ls = JClass('java.util.ArrayList')([0, 1, 2, 3])
        for i, j in enumerate(ls):
            self.assertEqual(i, j)

    def testUnmodifiableNext(self):
        ArrayList = JClass('java.util.ArrayList')
        Collections = JClass('java.util.Collections')
        a = ArrayList()
        a.add("first")
        a.add("second")
        a.add("third")
        for i in a:
            pass
        for i in Collections.unmodifiableList(a):
            pass

    @common.requirePythonAfter((3, 6, 0))
    def testListABC(self):
        l = ['a', 'b', 'c', 'b']
        JList = JClass('java.util.ArrayList')
        al = JList(l)
        for i, j in zip(reversed(al), reversed(l)):
            self.assertEqual(i, j)
        self.assertEqual(object() in al, object() in l)
        self.assertEqual('a' in al, 'a' in l)
        self.assertEqual(al.index('b'), l.index('b'))
        self.assertEqual(al.count('b'), l.count('b'))
        with self.assertRaises(ValueError):
            al.index(object())
        self.assertEqual(al.count(object()), l.count(object()))
        self.assertIsInstance(al, collections.abc.Sequence)
        self.assertIsInstance(al, collections.abc.Reversible)
        self.assertIsInstance(al, collections.abc.Collection)
        self.assertIsInstance(al, collections.abc.Iterable)
        self.assertIsInstance(al, collections.abc.Sized)

    def testListCountNull(self):
        # count() called equals() on each element, which failed on a null.
        l = ['b', None, 'b', 'c']
        al = JClass('java.util.ArrayList')(l)
        self.assertEqual(al.count('b'), l.count('b'))
        self.assertEqual(al.count(None), l.count(None))
        self.assertEqual(al.count('x'), l.count('x'))

    def testListCountNumbers(self):
        l = [1, 2, 2, 3]
        al = JClass('java.util.ArrayList')(l)
        self.assertEqual(al.count(2), l.count(2))
        self.assertEqual(al.count(4), l.count(4))


class CollectionMapCase(common.JPypeTestCase):

    def testIterateMap(self):
        collection = JClass('java.util.HashMap')()
        collection.put('A', 1)
        collection.put('B', 2)
        asdict = dict()
        for x in collection.entrySet():
            asdict[str(x.getKey())] = x.getValue().longValue()
        self.assertEqual(asdict, {'A': 1, 'B': 2})

    def testMapPut(self):
        jmap = JClass("java.util.HashMap")()
        jmap["a"] = 1
        self.assertEqual(jmap["a"], 1)

    def testMapPutAll(self):
        jmap = JClass("java.util.HashMap")()
        dic = {"a": "1", "b": "2", "c": "3"}
        jmap.putAll(dic)
        self.assertEqual(jmap["a"], "1")
        self.assertEqual(jmap["b"], "2")
        self.assertEqual(jmap["c"], "3")
        with self.assertRaises(TypeError):
            jmap.putAll([1, 2, 3])

    def testMapKeyError(self):
        hm = JClass('java.util.HashMap')()
        with self.assertRaises(KeyError):
            hm['foo']
        hm['foo'] = None
        self.assertEqual(hm['foo'], None)

    def testHashMapEntryIter(self):
        hm = JClass('java.util.HashMap')()
        hm['alice'] = 'alice'
        hm['betty'] = 'betty'
        hm['catty'] = 'catty'
        for p, v in hm.entrySet():
            self.assertEqual(p, v)

    def testTreeMapEntryIter(self):
        hm = JClass('java.util.TreeMap')()
        hm['alice'] = 'alice'
        hm['betty'] = 'betty'
        hm['catty'] = 'catty'
        for p, v in hm.entrySet():
            self.assertEqual(p, v)

    def testMapEntry(self):
        hm = JClass('java.util.TreeMap')()
        hm['alice'] = 'alice'
        h = hm.entrySet()
        self.assertEqual(len(h.iterator().next()), 2)

    def testEnumMap(self):
        enumclass = JClass('jpype.collection.TestEnum')
        enummap = JClass('java.util.EnumMap')(enumclass)
        enummap.put(enumclass.A, 'ABC')
        enummap.put(enumclass.B, 'DEF')
        asdict = dict()
        for x in enummap.entrySet():
            asdict[str(x.getKey())] = x.getValue()
        self.assertEqual({'A': 'ABC', 'B': 'DEF'}, asdict)

    def testSetDelItem(self):
        hs = JClass('java.util.HashSet')()
        hs.add('a')
        hs.add('b')
        hs.add('c')
        self.assertIn('a', hs)
        del hs['a']
        self.assertNotIn('a', hs)

    def testHashMapCtor(self):
        HashMap = JClass('java.util.HashMap')
        dc = dict()
        dc['fred'] = 1
        dc['george'] = 2
        dc['paul'] = 3
        hm = HashMap(dc)
        for p, v in dc.items():
            self.assertEqual(hm[p], v)

    def testHashMapPutAll(self):
        HashMap = JClass('java.util.HashMap')
        hm = HashMap()
        dc = dict()
        dc['fred'] = 1
        dc['george'] = 2
        dc['paul'] = 3
        hm.putAll(dc)
        for p, v in dc.items():
            self.assertEqual(hm[p], v)

    def testHashMapConvert(self):
        HashMap = JClass('java.util.HashMap')
        hm = HashMap()
        hm['fred'] = 1
        hm['george'] = 2
        hm['paul'] = 3
        dc = dict(hm)
        for p, v in hm.items():
            self.assertEqual(dc[p], v)

    def testMapABC(self):
        from collections.abc import Mapping, Sized, Iterable, Container
        hm = JClass('java.util.HashMap')()
        self.assertIsInstance(hm, Sized)
        self.assertIsInstance(hm, Iterable)
        self.assertIsInstance(hm, Container)
        self.assertIsInstance(hm, Mapping)

    def testMapContains(self):
        hm = JClass('java.util.HashMap')()
        hm['fred'] = 1
        hm['george'] = 2
        hm['paul'] = 3
        self.assertTrue("fred" in hm)
        self.assertFalse("sally" in hm)

    def testMapNoConversion(self):
        hm = JClass("java.util.HashMap")()
        self.assertFalse(object() in hm)
        with self.assertRaises(KeyError):
            hm[object()]


class CollectionEnumerationCase(common.JPypeTestCase):

    def testEnumeration(self):
        st = JClass('java.util.StringTokenizer')("this is a test")
        out = []
        for i in st:
            out.append(str(i))
        self.assertEqual(len(i), 4)
        self.assertEqual(" ".join(out), "this is a test")
