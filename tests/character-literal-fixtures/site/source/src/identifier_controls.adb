package body Identifier_Controls is

   Current : Character := Character'(Letter);

   procedure Put_Letter (Value : Character := Character'(Letter)) is
   begin
      Current := Value;
   end Put_Letter;

   procedure Put_Open (Value : Character := Character'(Open)) is
   begin
      Current := Value;
   end Put_Open;

   procedure Put_Close (Value : Character := Character'(Close)) is
   begin
      Current := Value;
   end Put_Close;

   procedure Put_Standard (Value : Character := Standard.Character'(Close)) is
   begin
      Current := Value;
   end Put_Standard;

   procedure Put_Lines
     (Value : Character :=
        Character  --  the type
        '(Open)) is
   begin
      Current := Value;
   end Put_Lines;

   procedure Mark (Value : Character := Character'(Open)) is
   begin
      Current := Value;
   end Mark;

   procedure Mark (Value : Wide_Character := Wide_Character'Val (40)) is
   begin
      Current := Character'Val (Wide_Character'Pos (Value) mod 256);
   end Mark;

   function Last return Character is
   begin
      return Current;
   end Last;

end Identifier_Controls;
