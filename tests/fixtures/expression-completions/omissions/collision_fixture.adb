package body Collision_Fixture with Refined_State => (State => Hidden) is
   Hidden : Integer := 8;
   function Ordinary_First return Integer is begin return 1; end Ordinary_First; function Expression_Second return Integer is (2);
   function Expression_First return Integer is (3); function Ordinary_Second return Integer is begin return 4; end Ordinary_Second;
   function Collision_First return Integer is (5); function Collision_Second return Integer is (6);
   function Local_Declaration return Integer is (declare X : constant Integer := 7; begin X);
   function Unsupported_Aspect return Integer is (Hidden) with Refined_Global => Hidden;
   function Read (Value : Float) return Float is (Value + Float (Hidden)) with Refined_Global => Hidden;
   function Read (Value : Integer) return Integer is (Value + Hidden) with Refined_Global => Hidden;
end Collision_Fixture;