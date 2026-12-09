package body Expression_Fixture is
   function Mark (Value : in out Integer) return Character is (')');

   function Read (Value : String) return String is
     (Value & """; end Expression_Fixture; function Fake");

   function Read (Value : Expression_Fixture.Pair) return Expression_Fixture.Pair is
     (Left => Integer'Max ((Value.Left), Value.Right), Right => Value.Right);

   function Read (Value : Float) return Float is
   begin
      return Value;
   end Read;

   function Read
     (Value : in Standard.Integer := 1) return Standard.Integer is
     (if Value > 0 then Value else (1));  -- ); end Expression_Fixture;

   function Read return Boolean is (True) with Refined_Post => Read'Result;

   function Local_Declaration return Integer is
     (declare X : constant Integer := 2; begin X);

   function Inline_Completion return Integer is (3);
end Expression_Fixture;