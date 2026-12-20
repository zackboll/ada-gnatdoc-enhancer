package body Entity_Kinds is

   procedure Draw (Item : Shape; Pen : Character := Character'(',')) is
   begin
      Current := Pen;
   end Draw;

   function "+" (Left, Right : Cell) return Cell is
   begin
      return (Value => (if Left.Value = ';' then Right.Value else Left.Value));
   end "+";

   procedure Swap (Left, Right : in out Element) is
      Temporary : constant Element := Left;
   begin
      Left := Right;
      Right := Temporary;
   end Swap;

   function Last return Character is
   begin
      return Current;
   end Last;

end Entity_Kinds;
