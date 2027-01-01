generic
   type Element_Type is private;
   Length : Positive;
package Lib.Vectors is
   type Vector is array (1 .. Length) of Element_Type;
end Lib.Vectors;
