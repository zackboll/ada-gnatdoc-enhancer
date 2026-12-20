package body Defaults is

   Last : Character := ' ';

   procedure Put
     (Value : Character := Character'('A')) is
   begin
      Last := Value;
   end Put;

   function Get return Character is (Last);

end Defaults;
