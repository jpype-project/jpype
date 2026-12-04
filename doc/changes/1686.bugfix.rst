A Java field whose name starts with ``_`` is now set through the class as
the Java field, as it already was through an instance.  Assigning to it on the
class used to store a Python attribute that hid the field.  Other ``_`` names,
and JPype's own class attributes such as ``_hints``, are still Python
attributes.
