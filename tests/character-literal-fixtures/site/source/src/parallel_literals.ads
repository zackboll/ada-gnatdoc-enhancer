--  Parallel is a name for GNAT in every language version (not for RM 2.9).
package Parallel_Literals is

   type Parallel is ('(', ')', ';');

   procedure Put (Value : Parallel := Parallel'(')'));

   function Get return Parallel;

end Parallel_Literals;
