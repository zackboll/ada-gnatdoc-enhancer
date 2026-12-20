--  The same declarations with names instead of character literals.
package Identifier_Controls is

   Letter : constant Character := 'A';
   Open : constant Character := '(';
   Close : constant Character := ')';

   --  A qualified name.
   procedure Put_Letter (Value : Character := Character'(Letter));
   procedure Put_Open (Value : Character := Character'(Open));
   procedure Put_Close (Value : Character := Character'(Close));

   --  A selected type name.
   procedure Put_Standard (Value : Character := Standard.Character'(Close));

   --  A qualified expression over several lines, with a comment before the tick.
   procedure Put_Lines
     (Value : Character :=
        Character  --  the type
        '(Open));

   --  Attribute references.
   function Position return Natural is (Character'Pos (Character'(Close)));

   --  A subtype constraint.
   subtype Bracket is Character range Character'(Open) .. Character'(Close);

   --  A qualified array aggregate.
   type Pair is array (1 .. 2) of Character;
   function Make return Pair is (Pair'(Open, Close));

   --  Overloads that differ in the qualified type.
   procedure Mark (Value : Character := Character'(Open));
   procedure Mark (Value : Wide_Character := Wide_Character'Val (40));

   --  The last public declaration.
   function Last return Character;

private

   Hidden : constant Character := Character'(Close);

end Identifier_Controls;
