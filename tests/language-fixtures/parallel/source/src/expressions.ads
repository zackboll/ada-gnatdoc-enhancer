--  SPDX-License-Identifier: Apache-2.0
--  Ada 2012 forms, beside the genuine reserved words SOME and ALL.
package Expressions is

   --  Completed by an expression function in the body.
   --  @param Value A value.
   --  @return Whether it exceeds one.
   function Parallel (Value : Integer) return Boolean;

   --  An expression function with a quantified expression.
   --  @param Value A value.
   --  @return Whether some number up to it overlaps.
   function Any_Parallel (Value : Integer) return Boolean is
     (for some Index in 1 .. Value => Parallel (Index));

   --  A precondition that names the word.
   --  @param Value A value.
   --  @return The same value.
   function Checked (Value : Integer) return Integer
     with Pre => Parallel (Value) and then (for all Index in 2 .. Value => Parallel (Index));

end Expressions;
