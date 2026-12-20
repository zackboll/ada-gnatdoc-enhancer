with Qualified_Literals;

--  Another package's type, qualified by its selected name.
package Literal_Users is

   procedure Use_Symbol (Value : Qualified_Literals.Symbol := Qualified_Literals.Symbol'(';'));

   function Close return Qualified_Literals.Symbol;

   function Pair_Of return Qualified_Literals.Pair is
     (Qualified_Literals.Pair'(Character'(')'), Character'('(')));

end Literal_Users;
