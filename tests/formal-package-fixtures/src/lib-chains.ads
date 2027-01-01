with Lib.Products;
with Lib.Vectors;
generic
   type Real_Type is digits <>;
   with package Left is new Lib.Vectors (Real_Type, 3);
   with package Right is new Lib.Vectors (Element_Type => Real_Type, Length => 3);
   with package Any is new Lib.Vectors (<>);
   with package Products is new
     Lib.Products (Real_Type, Left, Right, Any, others => <>);
package Lib.Chains is
   type Pair is record
      First  : Left.Vector;
      Second : Right.Vector;
   end record;
   function Swap (Value : Pair) return Pair;
   function Pick (Value : Any.Vector) return Left.Vector;
   function Hidden (Left : Real_Type; Value : Right.Vector) return Real_Type;
   generic
      with package Left is new Lib.Vectors (Real_Type, 4);
   package Inner is
      function Same (Value : Left.Vector) return Right.Vector;
   end Inner;
end Lib.Chains;
