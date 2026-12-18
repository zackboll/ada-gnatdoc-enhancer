with Ada.Unchecked_Deallocation;

--  The entities GNATdoc lists, with qualified character literals.
package Entity_Kinds is

   --  An exception.
   Failure : exception;

   --  A constant and a variable.
   Limit : constant Character := Character'(')');
   Current : Character := Character'('(');

   --  Types and a subtype.
   type Count is range 0 .. 10;
   type Codes is array (Count) of Character;
   type Cell is record
      Value : Character := Character'(';');
   end record;
   type Shape is tagged private;
   type Drawable is interface;
   type Cell_Access is access all Cell;
   subtype Small is Count range 0 .. 3;

   --  Subprograms: ordinary, operator, null, abstract, expression.
   procedure Draw (Item : Shape; Pen : Character := Character'(','));
   function "+" (Left, Right : Cell) return Cell;
   procedure Reset is null;
   procedure Paint (Item : Drawable; Pen : Character := Character'(')')) is abstract;
   function Twice (Value : Count) return Count is (Value * 2);

   --  A generic subprogram and an instance of it.
   generic
      type Element is private;
   procedure Swap (Left, Right : in out Element);
   procedure Free is new Ada.Unchecked_Deallocation (Cell, Cell_Access);

   --  After all of them.
   function Last return Character;

private

   type Shape is tagged null record;

end Entity_Kinds;
