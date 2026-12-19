package body Character_Defaults is

   Last : Character := ' ';

   procedure Put
     (Value : Character := Character'('A')) is
   begin
      Last := Value;
   end Put;

   function Get return Character is
   begin
      return Last;
   end Get;

end Character_Defaults;
