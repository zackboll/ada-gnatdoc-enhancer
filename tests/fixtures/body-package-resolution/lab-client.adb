package body Lab.Client is
   package Renamed renames Types;

   procedure Visit (Value : Lab.Other.Item) is
   begin
      null;
   end Visit;

   procedure Visit (Value : Renamed.Item) is
   begin
      null;
   end Visit;

   function Size (Value : Second.Vector) return Natural is (Natural (Value.Length));
   function Size (Value : First.Vector) return Natural is (Natural (Value.Length));

   procedure Combined (Value : Renamed.Item'Class; Callback : not null access function
                        (Item : Lab.Types.Item) return First.Vector) is
   begin
      null;
   end Combined;

   procedure Unsupported (Value : Lab.Types.Item) is
   begin
      null;
   end Unsupported;

   function Historic return Integer is (42);
   procedure Frozen (Value : Float := 1.0) is
   begin
      null;
   end Frozen;
end Lab.Client;