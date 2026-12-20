package body Parallel_Literals is

   Last : Parallel := Parallel'('(');

   procedure Put (Value : Parallel := Parallel'(')')) is
   begin
      Last := Value;
   end Put;

   function Get return Parallel is
   begin
      return Last;
   end Get;

end Parallel_Literals;
