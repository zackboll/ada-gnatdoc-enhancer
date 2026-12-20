pragma Ada_2005;

--  Some is a name in Ada 2005, reserved from Ada 2012.
package Some_Literals is

   type Some is ('(', ')', ';');

   procedure Put (Value : Some := Some'('('));

   function Get return Some;

end Some_Literals;
