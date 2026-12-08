package Expression_Fixture is
   type Pair is record
      Left, Right : Integer;
   end record;

   function Read return Boolean;
   function Read (Value : Integer := 1) return Integer with Post => Read'Result > 0;
   function Read (Value : Float) return Float;
   function Read (Value : Pair) return Pair;
   function Read (Value : String) return String;
   function Mark (Value : in out Integer) return Character;
   function Local_Declaration return Integer;
   function Inline_Completion return Integer with Inline;
   function In_Spec return Integer is (3);
end Expression_Fixture;