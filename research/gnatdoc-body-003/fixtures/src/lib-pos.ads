--  BODY-003 positive controls: each callable exercises one proposed rule.
with Ada.Containers.Vectors;
with Lib.Shared;
package Lib.Pos is
   type Mode is (Fast, Slow);
   Default_Limit : constant Integer := 7;
   type Item is new Shared.Base with null record;
   type Buffer is array (Positive range <>) of Integer;
   package Item_Vectors is new Ada.Containers.Vectors (Positive, Integer);

   --  E1 enclosing abbreviation (Shared denotes Lib.Shared)
   function Status (Value : Integer) return Shared.Outcome;
   --  E2 package renaming in the body (spelled R.Report there)
   function Last_Report return Lib.Shared.Report;
   --  E3 literal defaults
   procedure Open (Path : String; Label : String := ""; Ratio : Float := 1.0);
   --  E4 name defaults (Standard literal, own constant, own enumeration literal)
   procedure Configure (Enabled : Boolean := False; Limit : Integer := Default_Limit;
                        Speed : Mode := Fast);
   --  E5 class-wide subtype mark
   function Describe (Object : Shared.Base'Class) return Integer;
   --  E6 anonymous access-to-subprogram formal
   procedure Visit (Data : Buffer; Process : not null access procedure (Values : Buffer));
   --  E8 spec-owned generic instance
   function Count (List : Item_Vectors.Vector) return Natural;
   --  E9 use-visible result mark in the body (USE Lib.Shared there)
   function Check (Value : Integer) return Lib.Shared.Outcome;
   --  E7/E10 overloads distinguished only by formal names and explicit aliasing
   procedure Close (Value : in out Item);
   procedure Close (Handle : in out Buffer);
end Lib.Pos;
