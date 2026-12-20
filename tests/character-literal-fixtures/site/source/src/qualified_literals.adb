package body Qualified_Literals is

   Current : Character := Character'(' ');

   procedure Put_Letter (Value : Character := Character'('A')) is
   begin
      Current := Value;
   end Put_Letter;

   procedure Put_Open (Value : Character := Character'('(')) is
   begin
      Current := Value;
   end Put_Open;

   procedure Put_Close (Value : Character := Character'(')')) is
   begin
      Current := Value;
   end Put_Close;

   procedure Put_Semicolon (Value : Character := Character'(';')) is
   begin
      Current := Value;
   end Put_Semicolon;

   procedure Put_Comma (Value : Character := Character'(',')) is
   begin
      Current := Value;
   end Put_Comma;

   procedure Put_Space (Value : Character := Character'(' ')) is
   begin
      Current := Value;
   end Put_Space;

   procedure Put_Apostrophe (Value : Character := Character'(''')) is
   begin
      Current := Value;
   end Put_Apostrophe;

   procedure Put_Quotation (Value : Character := Character'('"')) is
   begin
      Current := Value;
   end Put_Quotation;

   procedure Put_Standard (Value : Character := Standard.Character'(')')) is
   begin
      Current := Value;
   end Put_Standard;

   procedure Put_Lines
     (Value : Character :=
        Character  --  the type
        '(';')) is
   begin
      Current := Value;
   end Put_Lines;

   procedure Put_Split
     (Value : Character := Character'
        (')')) is
   begin
      Current := Value;
   end Put_Split;

   function Get return Character is
   begin
      return Current;
   end Get;

   procedure Mark (Value : Character := Character'('(')) is
   begin
      Current := Value;
   end Mark;

   procedure Mark (Value : Wide_Character := Wide_Character'(')')) is
   begin
      Current := Character'Val (Wide_Character'Pos (Value) mod 256);
   end Mark;

   procedure Mark (Value : Symbol := Symbol'(';')) is
   begin
      Current := (if Value = Symbol'(';') then ';' else Current);
   end Mark;

   function Last return Character is
   begin
      return Character'(Current);
   end Last;

end Qualified_Literals;
