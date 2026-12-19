package body Literal_Users is

   use type Qualified_Literals.Symbol;

   Last : Qualified_Literals.Symbol := Qualified_Literals.Other;

   procedure Use_Symbol (Value : Qualified_Literals.Symbol := Qualified_Literals.Symbol'(';')) is
   begin
      Last := Value;
   end Use_Symbol;

   function Close return Qualified_Literals.Symbol is
   begin
      return (if Last = Qualified_Literals.Other then Qualified_Literals.Symbol'(')') else Last);
   end Close;

end Literal_Users;
