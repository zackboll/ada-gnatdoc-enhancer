package Profile_Conformance is
   type Item is tagged null record;
   type Other_Item is tagged null record;
   type Mode is (Automatic, Manual);
   Default_Count : constant Integer := 7;
   Deferred_Count : constant Integer;

   procedure Literals (Label : String := "a""b"; Gain : Float := 1.0);
   procedure Named (Count : Integer := Default_Count; Enabled : Boolean := False; Setting : Mode := Automatic);
   procedure Class_Wide (Value : Item'Class);
   procedure Visit (Action : not null access procedure (Value : in out Item; Count : Integer));
   procedure Visit (Action : access protected function (Value : Other_Item; Count : Integer) return Mode);
   procedure Object_Access (Value : access Item);
   procedure Respelling (Gain : Float := 1.00);
   procedure Scientific (Gain : Float := 1.0E0);
   procedure Deferred (Count : Integer := Deferred_Count);
   procedure Selected (Enabled : Boolean := Standard.False);
   function Ordinary (Count : Integer := 1) return Integer;
   function Expression_Body (Count : Integer) return Integer;
private
   Deferred_Count : constant Integer := 7;
end Profile_Conformance;