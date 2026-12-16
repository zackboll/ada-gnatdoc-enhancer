--  SPDX-License-Identifier: Apache-2.0
--  A type named with the word.
package Kinds is

   --  A scalar type.
   type Some is range 0 .. 9;

   --  Its first value.
   Zero : constant Some := 0;

   --  The following value.
   --  @param Item A value.
   --  @return The next one.
   function Next (Item : Some) return Some;

end Kinds;
