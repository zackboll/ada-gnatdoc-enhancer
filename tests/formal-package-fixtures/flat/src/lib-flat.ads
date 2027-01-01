with Lib.Vectors;
generic
   type Real_Type is digits <>;
   with package Left is new Lib.Vectors (Real_Type, 3);
package Lib.Flat is
   function Same (V : Left.Vector) return Left.Vector;
end Lib.Flat;
