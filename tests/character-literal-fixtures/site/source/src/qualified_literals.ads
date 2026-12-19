--  Qualified character literals in public declarations.
package Qualified_Literals is

   --  A qualified letter.
   procedure Put_Letter (Value : Character := Character'('A'));

   --  Qualified delimiters.
   procedure Put_Open (Value : Character := Character'('('));
   procedure Put_Close (Value : Character := Character'(')'));
   procedure Put_Semicolon (Value : Character := Character'(';'));
   procedure Put_Comma (Value : Character := Character'(','));
   procedure Put_Space (Value : Character := Character'(' '));

   --  Qualified apostrophe and quotation mark.
   procedure Put_Apostrophe (Value : Character := Character'('''));
   procedure Put_Quotation (Value : Character := Character'('"'));

   --  A selected type name.
   procedure Put_Standard (Value : Character := Standard.Character'(')'));

   --  A qualified expression over several lines, with a comment before the tick.
   procedure Put_Lines
     (Value : Character :=
        Character  --  the type
        '(';'));

   --  A tick at the end of a line.
   procedure Put_Split
     (Value : Character := Character'
        (')'));

   --  Attribute references next to character literals.
   function Position return Natural is (Character'Pos (Character'(')')));
   function Following return Character is (Character'Succ (';'));
   function From_Code return Character is
     (Character'Val (Character'Pos ('(') + 1));

   --  A constant initializer, followed by a callable.
   Default : constant Character := Character'(')');
   function Get return Character;

   --  A subtype constraint.
   subtype Bracket is Character range Character'('(') .. Character'(')');

   --  A qualified array aggregate and unqualified literal defaults.
   type Pair is array (1 .. 2) of Character;
   Parentheses : constant Pair := Pair'(Character'('('), ')');
   function Make (First : Character := '('; Second : Character := ')') return Pair is
     (Pair'(First, Second));

   --  An enumeration type with character literals.
   type Symbol is ('(', ')', ';', ',', ''', '"', ' ', Other);
   function First_Symbol return Symbol is (Symbol'('('));

   --  Overloads that differ in the qualified type.
   procedure Mark (Value : Character := Character'('('));
   procedure Mark (Value : Wide_Character := Wide_Character'(')'));
   procedure Mark (Value : Symbol := Symbol'(';'));

   --  A renaming of a subprogram of this package.
   procedure Put_Again (Value : Character := Character'(')')) renames Put_Close;

   --  The last public declaration.
   function Last return Character;

private

   Hidden : constant Character := Character'(')');
   function Hidden_Close return Character is (Character'(')'));

end Qualified_Literals;
