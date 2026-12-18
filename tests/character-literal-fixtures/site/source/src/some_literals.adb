pragma Ada_2005;

package body Some_Literals is

   Last : Some := Some'(')');

   procedure Put (Value : Some := Some'('(')) is
   begin
      Last := Value;
   end Put;

   function Get return Some is
   begin
      return Last;
   end Get;

end Some_Literals;
