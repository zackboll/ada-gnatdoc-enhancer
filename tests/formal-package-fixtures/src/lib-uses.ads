with Lib.Products;
with Lib.Vectors;
package Lib.Uses is
   package R3 is new Lib.Vectors (Real, 3);
   package W3 is new Lib.Vectors (Wide, 3);
   package R4 is new Vectors (Length => 4, Element_Type => Real);
   package Alias renames R3;
   package Real_Products is new Products (Real, Alias, R4, W3);
   package Shifts is new Real_Products.Nested (R4, (others => 0.0));
   function Last (V : Alias.Vector) return W3.Vector;
end Lib.Uses;
