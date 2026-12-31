with Lib.Vectors;
generic
   type Real_Type is digits <>;
   with package Left is new Lib.Vectors (Element_Type => Real_Type, Length => 3);
   with package Right is new Lib.Vectors (Real_Type, others => <>);
   with package Any is new Lib.Vectors (<>);
   Scale : Real_Type := 1.0;
package Lib.Products is
   function Dot (L : Left.Vector; R : Right.Vector) return Real_Type;
   subtype Alias is Left.Vector;
   generic
      with package Inner is new Lib.Vectors (Real_Type, Length => 4);
      Offset : Inner.Vector;
      Step : in Real_Type := 0.5;
   package Nested is
      function Shift (V : Inner.Vector; W : Left.Vector) return Real_Type;
      function Pick (V : Any.Vector) return Inner.Vector;
      procedure Reset (V : in out Inner.Vector; By : Real_Type := 1.0);
   end Nested;
end Lib.Products;
