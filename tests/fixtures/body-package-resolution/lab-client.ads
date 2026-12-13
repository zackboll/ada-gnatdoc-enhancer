with Ada.Containers.Vectors;
with Lab.Types;
with Lab.Other;
package Lab.Client is
   package View renames Types;
   package First is new Ada.Containers.Vectors (Positive, Integer);
   package Second is new Ada.Containers.Vectors (Positive, Integer);
   package Chain renames View;

   procedure Visit (Value : View.Item);
   procedure Visit (Value : Other.Item);
   function Size (Value : First.Vector) return Natural;
   function Size (Value : Second.Vector) return Natural;
   procedure Combined (Value : Types.Item'Class; Callback : not null access function
                        (Item : View.Item) return First.Vector);
   procedure Unsupported (Value : Chain.Item);
   function Historic return Integer;
   procedure Frozen (Value : Float := 1.0);
end Lab.Client;